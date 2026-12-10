from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


DEPENDENCIES = (
    "assimp", "avformat", "avcodec", "swscale", "swresample", "avutil",
    "SDL3_image", "SDL3", "avif", "aom", "yuv", "jpeg", "png", "webp",
    "webpmux", "webpdemux", "sharpyuv", "fribidi", "harfbuzz",
    "brotlidec", "brotlicommon", "freetype", "ffi", "dl", "ssl",
    "crypto", "lzma", "bz2", "util", "z", "pthread", "m",
)


def run(command: list[str], *, env: dict[str, str] | None = None) -> None:
    subprocess.run(command, check=True, env=env)


def main() -> None:
    repo = Path(__file__).resolve().parents[2]
    builder = Path(os.environ["RENPY_BUILD_DIR"]).resolve()
    rust_source = repo / "ci" / "rust-integration" / "abi_probe.rs"

    sys.path.insert(0, str(builder))
    from renpybuild.context import Context
    from tasks.librenpy import build as build_librenpy
    from tasks.renpython import build as build_renpython, link_linux

    with tempfile.TemporaryDirectory(prefix="rustyren-renpython-link-") as temporary:
        root = Path(temporary)
        runtime = root / "runtime"
        runtime.mkdir()

        for filename in ("librenpy_inittab.c", "librenpython.map", "renpython_posix.c", "launcher_posix.c"):
            shutil.copy2(builder / "runtime" / filename, runtime)

        # This minimal runtime object deliberately exercises the builder's real
        # link task without pretending to be a complete CPython embedding build.
        (runtime / "librenpython.c").write_text(
            """
#include <stdint.h>
void init_librenpy(void);
extern uint32_t rustyren_c_wrapper(uint32_t);

int renpython_main(int argc, char **argv)
{
    (void) argc;
    (void) argv;
    init_librenpy();
    return rustyren_c_wrapper(41) == 42 ? 0 : 1;
}

int launcher_main(int argc, char **argv)
{
    (void) argc;
    (void) argv;
    init_librenpy();
    return rustyren_c_wrapper(UINT32_MAX) == 0 ? 0 : 2;
}
""",
            encoding="utf-8",
        )

        renpy_src = root / "renpy" / "src"
        renpy_src.mkdir(parents=True)
        (renpy_src / "Setup").write_text("probe abi_probe_extension.c\n", encoding="utf-8")
        (renpy_src / "Setup.tfd").write_text("", encoding="utf-8")
        (renpy_src / "Python.h").write_text(
            "#include <stddef.h>\n"
            "#define PyMODINIT_FUNC void *\n"
            "struct _inittab { const char *name; void *(*initfunc)(void); };\n"
            "int PyImport_ExtendInittab(struct _inittab *);\n",
            encoding="utf-8",
        )
        (renpy_src / "abi_probe_extension.c").write_text(
            """
#include <stdint.h>
extern uint32_t rustyren_abi_probe(uint32_t value);

uint32_t rustyren_c_wrapper(uint32_t value)
{
    return rustyren_abi_probe(value);
}

void *PyInit_probe(void)
{
    return 0;
}
""",
            encoding="utf-8",
        )

        extensions = root / "extensions"
        extensions.mkdir()
        (extensions / "Setup").write_text("", encoding="utf-8")
        brotli = root / "source" / "brotli"
        brotli.mkdir(parents=True)
        (brotli / "Setup").write_text("", encoding="utf-8")

        os.environ["RENPY_RUST_SOURCE"] = str(rust_source)
        os.environ["RENPY_RUST_TARGETS"] = "linux/x86_64"

        context = Context("linux", "x86_64", root, argparse.Namespace(nostrip=False))
        context.set_names("arch", "build", "librenpy")
        context.env("CC", "cc")
        context.env("CXX", "c++")
        context.env("AR", "ar")
        context.env("CFLAGS", "-O2 -fPIC")
        context.env("CXXFLAGS", "-O2 -fPIC")
        (context.install / "lib").mkdir(parents=True, exist_ok=True)

        build_librenpy(context)

        install_lib = context.install / "lib"
        archive = install_lib / "librenpy.a"
        members = subprocess.check_output(["ar", "t", str(archive)], text=True).splitlines()
        expected = {"inittab.o", "abi_probe_extension.o", "rustyren_rust_probe.o"}
        if not expected.issubset(set(members)):
            raise SystemExit(f"librenpy archive members missing: expected {expected}, got {members}")

        # Supply link-only stand-ins for unrelated third-party dependencies.
        # They intentionally contain no implementation and are not packaged.
        python_stub = root / "python_stub.c"
        python_stub.write_text(
            """
struct _inittab { const char *name; void *(*initfunc)(void); };
int PyImport_ExtendInittab(struct _inittab *entries) { (void) entries; return 0; }
""",
            encoding="utf-8",
        )
        run(["cc", "-shared", "-fPIC", "-I", str(renpy_src), str(python_stub),
             "-o", str(install_lib / "libpython3.12.so")])

        for dependency in DEPENDENCIES:
            run(["cc", "-shared", "-fPIC", "-x", "c", "/dev/null",
                 "-o", str(install_lib / f"lib{dependency}.so")])

        context.set_names("arch", "build", "renpython")
        context.var("pythonver", "python3.12")
        distlib = root / "dist" / "lib" / "py3-linux-x86_64"
        context.var("dlpa", distlib)
        context.env("CC", "cc")
        context.env("CXX", "c++")
        context.env("CFLAGS", "-O2 -fPIC")
        context.env("CDFLAGS", "-O2")
        context.env("LDFLAGS", f"-L{install_lib}")
        context.env("STRIP", "strip")

        build_renpython(context)
        link_linux(context)

        build_dir = Path(context.build)
        for executable_name in ("python", "renpy"):
            executable = build_dir / executable_name
            if not executable.is_file():
                raise SystemExit(f"renpython link task did not produce {executable}")
            run([str(executable)], env={
                **os.environ,
                "LD_LIBRARY_PATH": f"{install_lib}:{build_dir}",
            })

        for packaged_name in ("librenpython.so", "python", "pythonw", "renpy"):
            if not (distlib / packaged_name).is_file():
                raise SystemExit(f"renpython link task did not stage {packaged_name}")

        print("PASS: real librenpy task archived the C wrapper and Rust object.")
        print("PASS: real renpython.link_linux task linked librenpython.so and both launchers.")
        print("PASS: python and renpy launchers called through the linked Rust/C ABI.")
        print("PASS: Linux distribution staging copied the expected runtime files.")


if __name__ == "__main__":
    main()
