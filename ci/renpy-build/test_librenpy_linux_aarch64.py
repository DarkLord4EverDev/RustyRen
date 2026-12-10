from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def main() -> None:
    repo = Path(__file__).resolve().parents[2]
    builder = Path(os.environ["RENPY_BUILD_DIR"]).resolve()
    rust_source = repo / "ci" / "rust-integration" / "abi_probe.rs"

    cc = shutil.which("aarch64-linux-gnu-gcc")
    cxx = shutil.which("aarch64-linux-gnu-g++")
    ar = shutil.which("aarch64-linux-gnu-ar")
    readelf = shutil.which("aarch64-linux-gnu-readelf") or shutil.which("readelf")
    if not all((cc, cxx, ar, readelf)):
        raise SystemExit("The AArch64 cross compiler, archiver, and readelf are required.")

    sys.path.insert(0, str(builder))
    from renpybuild.context import Context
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
        context.env("CC", cc)
        context.env("CXX", cxx)
        context.env("AR", ar)
        context.env("CFLAGS", "-O2 -fPIC")
        context.env("CXXFLAGS", "-O2 -fPIC")
        (context.install / "lib").mkdir(parents=True, exist_ok=True)

        build(context)

        archive = context.install / "lib" / "librenpy.a"
        members = subprocess.check_output([ar, "t", str(archive)], text=True).splitlines()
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

        executable = root / "rustyren-linux-aarch64-probe"
        subprocess.run(
            [
                cc,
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
                str(executable),
            ],
            check=True,
        )

        header = subprocess.check_output([readelf, "-h", str(executable)], text=True)
        for expected in ("ELF64", "little endian", "AArch64"):
            if expected not in header:
                raise SystemExit(
                    f"Expected an ELF64 little-endian AArch64 Linux executable; "
                    f"missing {expected!r}:\\n{header}"
                )

        print("PASS: Linux aarch64 librenpy task archived the matching Rust object.")
        print("PASS: AArch64 cross linker linked the archive into an AArch64 ELF executable.")
        print("NOTE: The cross-compiled executable is inspected, not run on the x86_64 runner.")


if __name__ == "__main__":
    main()
