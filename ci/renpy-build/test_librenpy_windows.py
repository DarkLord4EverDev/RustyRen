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
    llvm_mingw = Path(os.environ["LLVM_MINGW_DIR"]).resolve()
    rust_source = repo / "ci" / "rust-integration" / "abi_probe.rs"

    sys.path.insert(0, str(builder))
    from renpybuild.context import Context
    from tasks.librenpy import build

    bin_dir = llvm_mingw / "bin"
    sysroot = llvm_mingw / "x86_64-w64-mingw32"
    clang = bin_dir / "x86_64-w64-mingw32-clang"
    clangxx = bin_dir / "x86_64-w64-mingw32-clang++"
    llvm_ar = bin_dir / "llvm-ar"
    llvm_ranlib = bin_dir / "llvm-ranlib"
    llvm_readobj = bin_dir / "llvm-readobj"

    for tool in (clang, clangxx, llvm_ar, llvm_ranlib, llvm_readobj):
        if not tool.is_file():
            raise SystemExit(f"Required LLVM-MinGW tool missing: {tool}")

    with tempfile.TemporaryDirectory(prefix="rustyren-windows-librenpy-") as temporary:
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
        os.environ["RENPY_RUST_TARGETS"] = "windows/x86_64"

        context = Context("windows", "x86_64", root, argparse.Namespace())
        context.set_names("arch", "build", "librenpy")

        pyinit_flags = (
            f"-target x86_64-w64-mingw32 --sysroot {sysroot} "
            "-fPIC -pthread"
        )
        context.env("CC", f"{clang} {pyinit_flags}")
        context.env("CXX", f"{clangxx} {pyinit_flags}")
        context.env("AR", str(llvm_ar))
        context.env("RANLIB", str(llvm_ranlib))
        context.env("CFLAGS", "-O2 -fPIC -pthread")
        context.env("CXXFLAGS", "-O2 -fPIC -pthread")
        (context.install / "lib").mkdir(parents=True, exist_ok=True)

        build(context)

        archive = context.install / "lib" / "librenpy.a"
        if not archive.is_file():
            raise SystemExit(f"Windows librenpy task did not produce {archive}")

        members = subprocess.check_output([str(llvm_ar), "t", str(archive)], text=True).splitlines()
        expected = {"inittab.o", "rustyren_rust_probe.o"}
        if not expected.issubset(set(members)):
            raise SystemExit(f"Windows archive members missing: expected {expected}, got {members}")

        link_main = root / "windows_link_main.c"
        link_main.write_text(
            """
#include <stdint.h>
#include "Python.h"

extern uint32_t rustyren_c_wrapper(uint32_t);
void init_librenpy(void);

int PyImport_ExtendInittab(struct _inittab *entries)
{
    (void) entries;
    return 0;
}

int main(void)
{
    init_librenpy();

    if (rustyren_c_wrapper(41) != 42)
        return 1;

    if (rustyren_c_wrapper(UINT32_MAX) != 0)
        return 2;

    return 0;
}
""",
            encoding="utf-8",
        )

        executable = root / "rustyren-windows-x86_64-probe.exe"
        subprocess.run(
            [
                str(clang),
                *pyinit_flags.split(),
                "-std=c11",
                "-O2",
                "-I",
                str(renpy_src),
                str(link_main),
                str(repo / "ci" / "rust-integration" / "abi_probe_wrapper.c"),
                "-Wl,--whole-archive",
                str(archive),
                "-Wl,--no-whole-archive",
                "-o",
                str(executable),
            ],
            check=True,
        )

        headers = subprocess.check_output([str(llvm_readobj), "--file-headers", str(executable)], text=True)
        if "IMAGE_FILE_MACHINE_AMD64" not in headers:
            raise SystemExit(f"Expected an AMD64 PE executable, got:\n{headers}")

        print("PASS: Windows x86_64 librenpy task archived the Rust object.")
        print("PASS: LLVM-MinGW linked the archive into an AMD64 PE executable.")


if __name__ == "__main__":
    main()
