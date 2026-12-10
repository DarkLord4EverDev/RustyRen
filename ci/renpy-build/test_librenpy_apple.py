from __future__ import annotations

import argparse
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile


TARGETS = (
    ("mac", "x86_64", "macosx", "x86_64-apple-darwin14", "-mmacosx-version-min=10.10", "MACOS", "x86_64"),
    ("mac", "arm64", "macosx", "arm64-apple-macos11", "-mmacosx-version-min=11.0", "MACOS", "arm64"),
    ("ios", "arm64", "iphoneos", "arm64-apple-ios15.0", "-miphoneos-version-min=15.0", "IOS", "arm64"),
    ("ios", "sim-arm64", "iphonesimulator", "arm64-apple-ios15.0-simulator", "-mios-simulator-version-min=15.0", "IOSSIMULATOR", "arm64"),
    ("ios", "sim-x86_64", "iphonesimulator", "x86_64-apple-ios15.0-simulator", "-mios-simulator-version-min=15.0", "IOSSIMULATOR", "x86_64"),
)


def run_checked(command: list[str]) -> str:
    return subprocess.check_output(command, text=True).strip()


def make_fixture(root: Path, builder: Path) -> Path:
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

    return renpy_src


def write_sdk_archive(path: Path, mode: str, sdk_name: str, *, include_tbd: bool = False) -> None:
    with tarfile.open(path, mode) as archive:
        directory = tarfile.TarInfo(f"{sdk_name}/")
        directory.type = tarfile.DIRTYPE
        directory.mode = 0o755
        archive.addfile(directory)

        settings = tarfile.TarInfo(f"{sdk_name}/SDKSettings.plist")
        settings_data = b"<plist><dict/></plist>\n"
        settings.mode = 0o644
        settings.size = len(settings_data)
        archive.addfile(settings, io.BytesIO(settings_data))

        if include_tbd:
            tbd = tarfile.TarInfo(f"{sdk_name}/usr/lib/libfixture.tbd")
            tbd_data = b"targets: [ arm64-ios, arm64e-ios, arm64e.x1-ios ]\n"
            tbd.mode = 0o644
            tbd.size = len(tbd_data)
            archive.addfile(tbd, io.BytesIO(tbd_data))


def exercise_builder_sdk_tasks(builder: Path) -> None:
    from renpybuild.context import Context
    from tasks.toolchain import build_ios, build_ios_sim, build_mac

    with tempfile.TemporaryDirectory(prefix="rustyren-apple-sdk-tasks-") as temporary:
        root = Path(temporary)
        tars = root / "tars"
        tars.mkdir()

        write_sdk_archive(tars / "MacOSX12.3.sdk.tar.bz2", "w:bz2", "MacOSX.sdk")
        write_sdk_archive(
            tars / "iPhoneOS.sdk.tar.gz",
            "w:gz",
            "iPhoneOS.sdk",
            include_tbd=True,
        )
        write_sdk_archive(
            tars / "iPhoneSimulator.sdk.tar.gz",
            "w:gz",
            "iPhoneSimulator.sdk",
        )

        def run_task(platform: str, arch: str, name: str, function, sdk_name: str) -> Path:
            context = Context(platform, arch, root, argparse.Namespace())
            context.set_names("cross", name, "toolchain")
            function(context)

            cross = Path(context.expand("{{ cross }}"))
            sdk_link = cross / "sdk"
            if not sdk_link.is_symlink() or os.readlink(sdk_link) != sdk_name:
                raise SystemExit(
                    f"{platform}/{arch}: expected SDK link sdk -> {sdk_name}, "
                    f"got {os.readlink(sdk_link) if sdk_link.is_symlink() else 'no symlink'}"
                )
            if not (cross / sdk_name).is_dir():
                raise SystemExit(f"{platform}/{arch}: extracted SDK directory is missing")
            return cross

        for arch in ("x86_64", "arm64"):
            run_task("mac", arch, "build_mac", build_mac, "MacOSX.sdk")

        ios_sdk = run_task("ios", "arm64", "build_ios", build_ios, "iPhoneOS.sdk")
        rewritten = (ios_sdk / "iPhoneOS.sdk" / "usr" / "lib" / "libfixture.tbd").read_text(
            encoding="utf-8"
        )
        if "[ arm64-ios, arm64e-ios ]" not in rewritten or "arm64e.x1-ios" in rewritten:
            raise SystemExit(f"iOS SDK compatibility rewrite was not applied: {rewritten}")

        for arch in ("sim-arm64", "sim-x86_64"):
            run_task("ios", arch, "build_ios_sim", build_ios_sim, "iPhoneSimulator.sdk")

    print("PASS: pinned renpy-build macOS, iOS, and iOS Simulator SDK tasks unpacked their expected archive layouts.")
    print("PASS: the iOS SDK task applied its arm64e.x1-ios compatibility rewrite.")


def main() -> None:
    repo = Path(__file__).resolve().parents[2]
    builder = Path(os.environ["RENPY_BUILD_DIR"]).resolve()
    rust_source = repo / "ci" / "rust-integration" / "abi_probe.rs"

    sys.path.insert(0, str(builder))
    from renpybuild.context import Context
    from tasks.librenpy import build

    # Exercise the exact pinned builder SDK extraction tasks with small,
    # deterministic archive fixtures. The link probes below use real Xcode SDKs.
    exercise_builder_sdk_tasks(builder)

    clang = Path(run_checked(["xcrun", "--find", "clang"]))
    ar = Path("/usr/bin/ar")
    vtool = Path(run_checked(["xcrun", "--find", "vtool"]))
    lipo = Path(run_checked(["xcrun", "--find", "lipo"]))

    builder_run = (builder / "renpybuild" / "run.py").read_text(encoding="utf-8")

    for platform, arch, sdk_name, clang_target, min_flag, expected_platform, expected_arch in TARGETS:
        sdk = Path(run_checked(["xcrun", "--sdk", sdk_name, "--show-sdk-path"]))
        target_key = f"{platform}/{arch}"

        with tempfile.TemporaryDirectory(prefix=f"rustyren-{platform}-{arch}-") as temporary:
            root = Path(temporary)
            renpy_src = make_fixture(root, builder)

            os.environ["RENPY_RUST_SOURCE"] = str(rust_source)
            os.environ["RENPY_RUST_TARGETS"] = target_key

            context = Context(platform, arch, root, argparse.Namespace())
            context.set_names("arch", "build", "librenpy")
            pyobjus = context.install / "pyobjus"
            pyobjus.mkdir(parents=True, exist_ok=True)
            (pyobjus / "Setup").write_text("", encoding="utf-8")

            # The pinned builder's Apple arm64 host_platform values currently use
            # "arm-apple-darwin"; this probe deliberately uses Xcode's explicit
            # architecture/SDK flags to test the ABI independently of osxcross.
            builder_host = context.expand("{{ host_platform }}")
            if clang_target not in builder_run:
                raise SystemExit(
                    f"{target_key}: expected explicit compiler target {clang_target} "
                    "was not found in the pinned builder run.py"
                )
            print(f"Builder host_platform metadata for {target_key}: {builder_host}")
            print(f"Using the pinned builder compiler target: {clang_target}")

            compiler_flags = f"-target {clang_target} -isysroot {sdk} {min_flag}"
            context.env("CC", f"{clang} {compiler_flags}")
            context.env("CXX", f"{clang} {compiler_flags}")
            darwin_ar = root / "darwin-ar"
            darwin_ar.write_text(
                "#!/bin/sh\n"
                "if [ \"$1\" = \"--format=darwin\" ]; then shift; fi\n"
                "exec /usr/bin/ar \"$@\"\n",
                encoding="utf-8",
            )
            darwin_ar.chmod(0o755)
            context.env("AR", str(darwin_ar))
            context.env("SDKROOT", str(sdk))
            context.env("CFLAGS", "-O2 -fPIC")
            context.env("CXXFLAGS", "-O2 -fPIC")

            (context.install / "lib").mkdir(parents=True, exist_ok=True)
            build(context)

            archive = context.install / "lib" / "librenpy.a"
            members = subprocess.check_output([str(ar), "t", str(archive)], text=True).splitlines()
            expected_members = {"inittab.o", "rustyren_rust_probe.o"}
            if not expected_members.issubset(set(members)):
                raise SystemExit(
                    f"{target_key}: expected archive members {expected_members}, got {members}"
                )

            link_main = root / "apple_link_main.c"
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

            executable = root / f"rustyren-{platform}-{arch}-probe"
            subprocess.run(
                [
                    str(clang),
                    "-target",
                    clang_target,
                    "-isysroot",
                    str(sdk),
                    min_flag,
                    "-O2",
                    "-I",
                    str(renpy_src),
                    str(link_main),
                    str(repo / "ci" / "rust-integration" / "abi_probe_wrapper.c"),
                    "-Wl,-all_load",
                    str(archive),
                    "-o",
                    str(executable),
                ],
                check=True,
            )

            architectures = run_checked([str(lipo), "-info", str(executable)])
            if expected_arch not in architectures:
                raise SystemExit(f"{target_key}: unexpected Mach-O architecture: {architectures}")

            load_commands = run_checked(["/usr/bin/otool", "-l", str(executable)])
            if expected_platform == "MACOS" and "LC_VERSION_MIN_MACOSX" in load_commands:
                print(f"NOTE: {target_key} uses the legacy LC_VERSION_MIN_MACOSX load command.")
            else:
                build_info = run_checked([str(vtool), "-show-build", str(executable)])
                if f"platform {expected_platform}" not in build_info:
                    raise SystemExit(
                        f"{target_key}: expected platform {expected_platform}, got:\n{build_info}"
                    )

            if target_key == "mac/x86_64":
                print(
                    "WARNING: Rust 1.100.1's x86_64-apple-darwin object has a 10.12 "
                    "minimum, while the pinned builder currently links macOS x86_64 at 10.10. "
                    "The link succeeds, but macOS 10.10 runtime compatibility is not proven."
                )

            if builder_host.startswith("arm-") and expected_arch == "arm64":
                print(
                    "NOTE: host_platform is legacy metadata here; the pinned builder's "
                    "actual compiler invocation uses the explicit AArch64/arm64 target above."
                )

            print(f"PASS: {target_key} archived and linked Rust/C objects.")
            print(f"PASS: Mach-O architecture {expected_arch}; platform {expected_platform}.")


if __name__ == "__main__":
    main()
