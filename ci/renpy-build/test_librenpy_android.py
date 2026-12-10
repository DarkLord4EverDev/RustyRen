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
    ndk = Path(os.environ["ANDROID_NDK_DIR"]).resolve()
    rust_source = repo / "ci" / "rust-integration" / "abi_probe.rs"

    if not (ndk / "toolchains" / "llvm" / "prebuilt" / "linux-x86_64").is_dir():
        raise SystemExit(f"Android NDK toolchain not found under {ndk}")

    sys.path.insert(0, str(builder))
    from renpybuild.context import Context
    from tasks.librenpy import build

    ndk_bin = ndk / "toolchains" / "llvm" / "prebuilt" / "linux-x86_64" / "bin"
    clang = ndk_bin / "aarch64-linux-android21-clang"
    clangxx = ndk_bin / "aarch64-linux-android21-clang++"
    llvm_ar = ndk_bin / "llvm-ar"

    for tool in (clang, clangxx, llvm_ar):
        if not tool.is_file():
            raise SystemExit(f"Required NDK tool missing: {tool}")

    with tempfile.TemporaryDirectory(prefix="rustyren-android-librenpy-") as temporary:
        root = Path(temporary)
        runtime = root / "runtime"
        runtime.mkdir()
        shutil.copy2(builder / "runtime" / "librenpy_inittab.c", runtime)

        renpy_src = root / "renpy" / "src"
        renpy_src.mkdir(parents=True)
        (renpy_src / "Setup").write_text("", encoding="utf-8")
        (renpy_src / "Python.h").write_text(
            "#include <stddef.h>\\n"\n            "struct _inittab { const char *name; void *(*initfunc)(void); };\n"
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
        os.environ["RENPY_RUST_TARGETS"] = "android/arm64_v8a"

        context = Context("android", "arm64_v8a", root, argparse.Namespace())
        context.set_names("arch", "build", "librenpy")

        pyjnius = Path(context.path("{{ pytmp }}/pyjnius"))
        pyjnius.mkdir(parents=True)
        (pyjnius / "Setup").write_text("", encoding="utf-8")

        context.env("CC", str(clang))
        context.env("CXX", str(clangxx))
        context.env("AR", str(llvm_ar))
        context.env("CFLAGS", "-O2 -fPIC")
        context.env("CXXFLAGS", "-O2 -fPIC")
        (context.install / "lib").mkdir(parents=True, exist_ok=True)

        build(context)

        archive = context.install / "lib" / "librenpy.a"
        if not archive.is_file():
            raise SystemExit(f"Android librenpy task did not produce {archive}")

        members = subprocess.check_output([str(llvm_ar), "t", str(archive)], text=True).splitlines()
        expected = {"inittab.o", "rustyren_rust_probe.o"}
        if not expected.issubset(set(members)):
            raise SystemExit(f"Android archive members missing: expected {expected}, got {members}")

        link_main = root / "android_link_main.c"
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

        executable = root / "rustyren-android-arm64-probe"
        subprocess.run(
            [
                str(clang),
                "-std=c11",
                "-O2",
                "-fPIE",
                "-I",
                str(renpy_src),
                str(link_main),
                str(repo / "ci" / "rust-integration" / "abi_probe_wrapper.c"),
                "-Wl,--whole-archive",
                str(archive),
                "-Wl,--no-whole-archive",
                "-Wl,-z,max-page-size=16384",
                "-o",
                str(executable),
            ],
            check=True,
        )

        header = subprocess.check_output(["readelf", "-h", str(executable)], text=True)
        if "AArch64" not in header:
            raise SystemExit(f"Expected an AArch64 Android executable, got:\n{header}")

        program_headers = subprocess.check_output(["readelf", "-l", str(executable)], text=True)
        if "0x4000" not in program_headers.lower():
            raise SystemExit(
                "Android executable does not show the expected 16 KB LOAD alignment:\n"
                + program_headers
            )

        print("PASS: Android arm64 librenpy task archived the Rust object.")
        print("PASS: NDK r29 linked the archive into an AArch64 Android executable.")
        print("PASS: executable LOAD segments use 16 KB alignment.")


if __name__ == "__main__":
    main()
