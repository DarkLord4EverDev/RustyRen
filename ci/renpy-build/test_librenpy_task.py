from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig
import tempfile


def main() -> None:
    repo = Path(__file__).resolve().parents[2]
    builder = Path(os.environ["RENPY_BUILD_DIR"]).resolve()
    rust_source = repo / "ci" / "rust-integration" / "abi_probe.rs"

    if not rust_source.is_file():
        raise SystemExit(f"Rust probe source not found: {rust_source}")

    sys.path.insert(0, str(builder))

    from renpybuild.context import Context
    from tasks.librenpy import build

    with tempfile.TemporaryDirectory(prefix="rustyren-librenpy-") as temporary:
        root = Path(temporary)

        runtime = root / "runtime"
        runtime.mkdir()
        shutil.copy2(builder / "runtime" / "librenpy_inittab.c", runtime)

        for directory in (
            root / "renpy" / "src",
            root / "extensions",
            root / "source" / "brotli",
        ):
            directory.mkdir(parents=True)
            (directory / "Setup").write_text("", encoding="utf-8")

        (root / "renpy" / "src" / "Setup.tfd").write_text("", encoding="utf-8")

        os.environ["RENPY_RUST_SOURCE"] = str(rust_source)
        os.environ["RENPY_RUST_TARGETS"] = "linux/x86_64"
        context = Context("linux", "x86_64", root, argparse.Namespace())
        context.set_names("arch", "build", "librenpy")

        # Use the runner's native tools for this host integration test.
        context.env("CC", "cc")
        context.env("CXX", "c++")
        context.env("AR", "ar")
        context.env("CFLAGS", f"-O2 -I{sysconfig.get_path('include')}")
        context.env("CXXFLAGS", "-O2")

        (context.install / "lib").mkdir(parents=True, exist_ok=True)

        build(context)

        archive = context.install / "lib" / "librenpy.a"
        if not archive.is_file():
            raise SystemExit(f"librenpy task did not produce {archive}")

        members = subprocess.check_output(["ar", "t", str(archive)], text=True).splitlines()
        if "rustyren_rust_probe.o" not in members:
            raise SystemExit(f"Rust object missing from librenpy.a: {members}")

        executable = root / "rustyren-archive-probe"
        subprocess.run(
            [
                "cc",
                "-std=c11",
                "-O2",
                str(repo / "ci" / "rust-integration" / "abi_probe_main.c"),
                str(repo / "ci" / "rust-integration" / "abi_probe_wrapper.c"),
                str(archive),
                "-o",
                str(executable),
            ],
            check=True,
        )
        subprocess.run([str(executable)], check=True)

        print("PASS: actual renpy-build librenpy task archived and linked the Rust object.")

    # A non-selected target must keep the existing C-only archive path.
    with tempfile.TemporaryDirectory(prefix="rustyren-librenpy-fallback-") as temporary:
        root = Path(temporary)
        runtime = root / "runtime"
        runtime.mkdir()
        shutil.copy2(builder / "runtime" / "librenpy_inittab.c", runtime)

        for directory in (
            root / "renpy" / "src",
            root / "extensions",
            root / "source" / "brotli",
        ):
            directory.mkdir(parents=True)
            (directory / "Setup").write_text("", encoding="utf-8")

        (root / "renpy" / "src" / "Setup.tfd").write_text("", encoding="utf-8")

        os.environ["RENPY_RUST_SOURCE"] = str(rust_source)
        os.environ["RENPY_RUST_TARGETS"] = "linux/x86_64"
        context = Context("linux", "aarch64", root, argparse.Namespace())
        context.set_names("arch", "build", "librenpy")
        context.env("CC", "cc")
        context.env("CXX", "c++")
        context.env("AR", "ar")
        context.env("CFLAGS", f"-O2 -I{sysconfig.get_path('include')}")
        context.env("CXXFLAGS", "-O2")
        (context.install / "lib").mkdir(parents=True, exist_ok=True)

        build(context)

        archive = context.install / "lib" / "librenpy.a"
        members = subprocess.check_output(["ar", "t", str(archive)], text=True).splitlines()
        if "rustyren_rust_probe.o" in members:
            raise SystemExit("Rust object was added to a target not listed in RENPY_RUST_TARGETS.")

        print("PASS: non-selected target retained the C-only archive path.")


if __name__ == "__main__":
    main()
