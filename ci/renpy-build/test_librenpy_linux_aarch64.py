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

    cross_cc = shutil.which("aarch64-linux-gnu-gcc")
    if not cross_cc:
        raise SystemExit("The AArch64 GCC cross toolchain is required to provide a compatible sysroot.")

    for tool in ("clang-22", "clang++-22", "llvm-ar-22", "llvm-readelf-22", "lld-22", "ccache"):
        if not shutil.which(tool):
            raise SystemExit(f"The release-builder LLVM tool is missing: {tool}")

    sysroot_value = subprocess.check_output([cross_cc, "-print-sysroot"], text=True).strip()
    sysroot = Path(sysroot_value) if sysroot_value and sysroot_value != "/" else Path("/usr/aarch64-linux-gnu")
    if not (sysroot / "include").is_dir() or not (sysroot / "lib").is_dir():
        raise SystemExit(f"The AArch64 cross sysroot is incomplete: {sysroot}")

    sys.path.insert(0, str(builder))
    from renpybuild.context import Context
    from renpybuild.run import build_environment
    from tasks.librenpy import build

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
        brotli = root / "source" / "brotli"
        brotli.mkdir(parents=True)
        (brotli / "Setup").write_text("", encoding="utf-8")

        os.environ["RENPY_RUST_SOURCE"] = str(rust_source)
        os.environ["RENPY_RUST_TARGETS"] = "linux/aarch64"

        context = Context("linux", "aarch64", root, argparse.Namespace())
        context.set_names("arch", "build", "librenpy")
        # Exercise the builder's own Clang/LLVM command construction. The
        # final LLD probe below is freestanding; the GCC cross linker separately
        # verifies a conventional Linux executable against the installed sysroot.
        build_environment(context)
        (context.install / "lib").mkdir(parents=True, exist_ok=True)

        print(f"Release-builder C compiler: {context.environ['CC']}")
        print(f"Release-builder archiver: {context.environ['AR']}")
        print(f"AArch64 sysroot: {sysroot}")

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
                "-nostdlib",
                "-static",
                "-Wl,-e,main",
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

        # Also verify the archive links as a conventional Linux executable
        # with the distribution cross toolchain and its CRT/libc development files.
        gcc_executable = root / "rustyren-linux-aarch64-gcc-probe"
        subprocess.run(
            [
                cross_cc,
                "-std=c11",
                "-O2",
                "-fPIE",
                "-I",
                str(renpy_src),
                str(repo / "ci" / "rust-integration" / "abi_probe_main.c"),
                str(repo / "ci" / "rust-integration" / "abi_probe_wrapper.c"),
                str(python_stub),
                "-Wl,--whole-archive",
                str(archive),
                "-Wl,--no-whole-archive",
                "-o",
                str(gcc_executable),
            ],
            check=True,
        )

        readelf = shlex.split(context.environ["READELF"])[0]
        for executable in (clang_executable, gcc_executable):
            header = subprocess.check_output([readelf, "-h", str(executable)], text=True)
            for expected in ("ELF64", "little endian", "AArch64"):
                if expected not in header:
                    raise SystemExit(
                        f"Expected an ELF64 little-endian AArch64 Linux executable; "
                        f"missing {expected!r}:\\n{header}"
                    )

        print("PASS: release-builder Clang 22 compiled the AArch64 C wrapper.")
        print("PASS: release-builder LLVM archiver included the matching Rust object.")
        print("PASS: release-builder Clang 22 and LLD linked a freestanding AArch64 ELF.")
        print("PASS: the same archive linked with the AArch64 GCC toolchain and Linux CRT/libc.")
        print("NOTE: Cross-compiled executables are inspected, not run on the x86_64 runner.")


if __name__ == "__main__":
    main()
