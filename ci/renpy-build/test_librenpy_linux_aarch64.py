from __future__ import annotations

import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile


def main() -> None:
    repo = Path(__file__).resolve().parents[2]
    builder = Path(os.environ["RENPY_BUILD_DIR"]).resolve()
    rust_source = repo / "ci" / "rust-integration" / "abi_probe.rs"

    for tool in ("clang-22", "clang++-22", "llvm-ar-22", "llvm-readelf-22", "lld-22", "ccache"):
        if not shutil.which(tool):
            raise SystemExit(f"The release-builder LLVM tool is missing: {tool}")

    sys.path.insert(0, str(builder))
    from renpybuild.context import Context
    from tasks.librenpy import build
    from tasks.sysroot import install_linux

    with tempfile.TemporaryDirectory(prefix="rustyren-linux-aarch64-librenpy-") as temporary:
        root = Path(temporary)
        runtime = root / "runtime"
        runtime.mkdir()
        shutil.copy2(builder / "runtime" / "librenpy_inittab.c", runtime)

        renpy_src = root / "renpy" / "src"
        renpy_src.mkdir(parents=True)
        (renpy_src / "Setup").write_text("", encoding="utf-8")
        (renpy_src / "Setup.tfd").write_text("", encoding="utf-8")
        (renpy_src / "Python.h").write_text(
            "#include <stddef.h>\n"
            "struct _inittab { const char *name; void *(*initfunc)(void); };\n"
            "int PyImport_ExtendInittab(struct _inittab *);\n",
            encoding="utf-8",
        )

        extensions = root / "extensions"
        extensions.mkdir()
        (extensions / "Setup").write_text("", encoding="utf-8")
        source = root / "source"
        brotli = source / "brotli"
        brotli.mkdir(parents=True)
        (brotli / "Setup").write_text("", encoding="utf-8")
        # install_linux() resolves this helper relative to Context.root/source,
        # not relative to the checked-out renpy-build repository.
        shutil.copy2(builder / "source" / "make_links_relative.py", source)

        os.environ["RENPY_RUST_SOURCE"] = str(rust_source)
        os.environ["RENPY_RUST_TARGETS"] = "linux/aarch64"

        # Keep the builder's temporary state under renpy-build/tmp so the
        # debootstrap package cache can be reused by GitHub Actions.
        os.environ["RENPY_BUILD_TMP"] = str(builder / "tmp" / "rustyren-linux-aarch64")
        context = Context("linux", "aarch64", root, argparse.Namespace())
        context.set_names("arch", "build", "librenpy")

        # Invoke the exact Jammy sysroot task used by renpy-build. This sets
        # context.sysroot through build_environment and populates it via
        # debootstrap, rather than borrowing the runner's cross-GCC sysroot.
        install_linux(context)
        sysroot = Path(context.get("sysroot"))
        required = (
            sysroot / "usr/include/stdio.h",
            sysroot / "usr/lib/aarch64-linux-gnu/Scrt1.o",
            sysroot / "usr/lib/aarch64-linux-gnu/crti.o",
            sysroot / "usr/lib/aarch64-linux-gnu/libc.so",
        )
        missing = [str(path) for path in required if not path.exists()]
        if missing:
            raise SystemExit(f"Ren'Py Jammy AArch64 sysroot is missing required development files: {missing}")

        (context.install / "lib").mkdir(parents=True, exist_ok=True)
        print(f"Release-builder C compiler: {context.environ['CC']}")
        print(f"Release-builder archiver: {context.environ['AR']}")
        print(f"Ren'Py Jammy AArch64 sysroot: {sysroot}")

        build(context)

        archive = context.install / "lib" / "librenpy.a"
        archiver = shlex.split(context.environ["AR"])[0]
        members = subprocess.check_output([archiver, "t", str(archive)], text=True).splitlines()
        expected = {"inittab.o", "rustyren_rust_probe.o"}
        if not expected.issubset(set(members)):
            raise SystemExit(f"Linux aarch64 archive members missing: expected {expected}, got {members}")

        python_stub = root / "python_import_stub.c"
        python_stub.write_text(
            """
struct _inittab { const char *name; void *(*initfunc)(void); };
int PyImport_ExtendInittab(struct _inittab *entries)
{
    (void) entries;
    return 0;
}
""",
            encoding="utf-8",
        )

        compiler = shlex.split(context.environ["CC"])
        clang_executable = root / "rustyren-linux-aarch64-clang-probe"
        subprocess.run(
            compiler
            + [
                "-std=c11",
                "-O2",
                "-fPIE",
                "-Wl,--no-undefined",
                "-I",
                str(renpy_src),
                str(repo / "ci" / "rust-integration" / "abi_probe_main.c"),
                str(repo / "ci" / "rust-integration" / "abi_probe_wrapper.c"),
                str(python_stub),
                "-Wl,--whole-archive",
                str(archive),
                "-Wl,--no-whole-archive",
                "-o",
                str(clang_executable),
            ],
            check=True,
        )

        readelf = shlex.split(context.environ["READELF"])[0]
        for executable in (clang_executable,):
            header = subprocess.check_output([readelf, "-h", str(executable)], text=True)
            for expected in ("ELF64", "little endian", "AArch64"):
                if expected not in header:
                    raise SystemExit(
                        f"Expected an ELF64 little-endian AArch64 Linux executable; "
                        f"missing {expected!r}:\n{header}"
                    )

        print("PASS: release-builder Clang 22 compiled the AArch64 C wrapper.")
        print("PASS: release-builder LLVM archiver included the matching Rust object.")
        print("PASS: release-builder Clang 22 and LLD linked against the actual Ren'Py Jammy AArch64 sysroot.")
        print("NOTE: The cross-compiled executable is inspected, not run on the x86_64 runner.")


if __name__ == "__main__":
    main()
