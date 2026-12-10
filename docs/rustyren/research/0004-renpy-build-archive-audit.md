# Research 0004: Audit the real renpy-build archive pipeline

**Status:** Source audit complete; no builder fork or production integration approved  
**Ren'Py baseline:** `17004727c7f7f7fb48a3b010d60eeb3a20db01f9`  
**renpy-build baseline:** `6916f3b9b8fec1d71de0ea90f8ce4e956b65fec8` (2026-11-23)  
**Related probe:** [PR #3](https://github.com/DarkLord4EverDev/RustyRen/pull/3), merged as `fa7325ac7cd99616421ca4ba7542dc8da30d49e3`.

## Executive finding

The Rust object approach fits the shape of the existing Ren'Py archive build, but **the official release builder does not currently accept Rust source or object inputs**. The integration point is a small, explicit change to the separate `renpy/renpy-build` repository—not a change to Ren'Py's `setup.py` alone.

The existing probe proves that a `no_std` Rust object can be archived beside C objects and linked on the Linux host, and that Rust can emit objects for all 11 non-host target triples tested. It does not yet prove that the official builder's cross toolchains, archivers, final links, or packages accept those objects.

## Verified source behavior

The inspected upstream builder files are:

- [`tasks/librenpy.py`](https://github.com/renpy/renpy-build/blob/6916f3b9b8fec1d71de0ea90f8ce4e956b65fec8/tasks/librenpy.py)
- [`renpybuild/run.py`](https://github.com/renpy/renpy-build/blob/6916f3b9b8fec1d71de0ea90f8ce4e956b65fec8/renpybuild/run.py)
- [`renpybuild/context.py`](https://github.com/renpy/renpy-build/blob/6916f3b9b8fec1d71de0ea90f8ce4e956b65fec8/renpybuild/context.py)
- [`tasks/toolchain.py`](https://github.com/renpy/renpy-build/blob/6916f3b9b8fec1d71de0ea90f8ce4e956b65fec8/tasks/toolchain.py)
- [`tasks/emscripten_pyx.py`](https://github.com/renpy/renpy-build/blob/6916f3b9b8fec1d71de0ea90f8ce4e956b65fec8/tasks/emscripten_pyx.py)
- [`extensions/README.rst`](https://github.com/renpy/renpy-build/blob/6916f3b9b8fec1d71de0ea90f8ce4e956b65fec8/extensions/README.rst)

### Native archive task

`tasks/librenpy.py:build` is an architecture-scoped task. It:

1. Reads Setup files from the Ren'Py source tree, the builder's extensions directory, and platform-specific extension directories.
2. Parses each non-comment Setup line as a module name followed by source paths.
3. Builds a source-to-module mapping and derives the Python init symbol define for each module.
4. Compiles `.c` sources with `CC`; every other listed source is compiled with `CXX`.
5. Runs source compilation concurrently through `Context.run_group()`.
6. Compiles `inittab.c`, appends it to the object list, and creates `librenpy.a` with the platform's `AR`.
7. Copies the archive to the target install directory.

This is a clear insertion point for a Rust object: compile it as a separate build input, append the resulting object to the existing object list, and let the existing target archiver produce `librenpy.a`. A Rust file must **not** simply be added to a Setup line: the current parser treats it as a C++ source and invokes `CXX`.

### Target toolchain is already available to the task

`renpybuild/context.py` calls `build_environment(context)` when a task context is initialized. `renpybuild/run.py` then configures target-specific `CC`, `CXX`, `AR`, `RANLIB`, `CFLAGS`, `LDFLAGS`, SDK/sysroot paths, and deployment-target environment values.

The builder uses:
- LLVM/Clang for Linux cross-builds and macOS/iOS builds.
- llvm-mingw for Windows x86_64.
- Android NDK r29 for Android ABIs.
- Apple SDK archives for macOS and iOS device/simulator builds.
- Emscripten 5.0.2 for web/WASM.

The Rust integration must respect those existing target environments. The Rust target triple alone is not the complete configuration: Android API level, Apple minimum deployment versions, sysroot/SDK selection, and Emscripten final-link behavior must also match.

## Target mapping to validate

| renpy-build platform / architecture | Rust target candidate | Additional compatibility requirement |
| --- | --- | --- |
| Linux x86_64 | `x86_64-unknown-linux-gnu` | Match the builder sysroot and glibc baseline. |
| Linux aarch64 | `aarch64-unknown-linux-gnu` | Match the aarch64 sysroot and ABI. |
| Windows x86_64 | `x86_64-pc-windows-gnu` | Confirm LLVM-MinGW object and archive compatibility. |
| macOS x86_64 | `x86_64-apple-darwin` | Preserve the builder's macOS 10.10 deployment target. |
| macOS arm64 | `aarch64-apple-darwin` | Preserve the builder's macOS 11.0 deployment target. |
| Android x86_64 | `x86_64-linux-android` | Match NDK r29 and Android API 21. |
| Android arm64-v8a | `aarch64-linux-android` | Match NDK r29, API 21, and 16 KB page-size link policy. |
| Android armeabi-v7a | `armv7-linux-androideabi` | Confirm hard-float/ABI flags and API 21 against the NDK toolchain. |
| iOS device arm64 | `aarch64-apple-ios` | Match iOS 15.0 and the iPhoneOS SDK. |
| iOS simulator x86_64 | `x86_64-apple-ios` | Match iOS 15.0 and the iPhoneSimulator SDK. |
| iOS simulator arm64 | `aarch64-apple-ios-sim` | Match iOS 15.0 and the iPhoneSimulator SDK. |
| Web WASM | `wasm32-unknown-emscripten` | Use the builder's Emscripten 5.0.2 toolchain for final linking. |

These are candidate Rust triples, not a claim that the target builds are already compatible. In particular, the existing probe's object-only compilation does not validate deployment metadata, sysroot selection, archiver behavior, or final linking.

## Recommended minimal builder change

A future builder patch should keep the existing Setup format unchanged and add an explicit Rust-object input to `tasks/librenpy.py`. The first version should:

- Be opt-in (for example, a build environment switch) so the unmodified Cython/C implementation remains the default and fallback.
- Compile one tiny `#![no_std]` Rust source with `rustc --emit=obj`, using a reviewed platform/architecture-to-Rust-target mapping.
- Write to a unique object name to avoid collisions with C/C++ source stems.
- Append the Rust object to the same `objects` list before the existing archive command.
- Use no third-party Rust crates and no allocator, panic runtime, or Rust standard library.
- Fail with a clear diagnostic if Rust mode is explicitly enabled but the matching target component or compiler is missing; never silently ship a build without the Rust object.
- Keep the web target on its existing Cython path until an Emscripten archive-and-final-link test passes.
- Record Rust compiler version and target in the build log for reproducibility.

Do not implement this by changing the generic Setup parser to guess which source language a file uses. An explicit Rust input keeps existing extension behavior stable and makes it straightforward to disable the Rust path.

## Important repository boundary

`renpy-build` is a separate upstream repository. The RustyRen fork does not control its `tasks/librenpy.py` implementation. To ship Rust code in official-style release builds, one of these paths will be needed:

1. Maintain a RustyRen fork of `renpy-build` and pin the builder revision used for RustyRen release builds; or
2. Develop and validate a narrowly scoped upstream contribution to `renpy/renpy-build`, then use it once accepted and released.

A patch only in `DarkLord4EverDev/RustyRen` cannot change the behavior of the independently cloned official builder. Do not create a second maintained fork until the minimal patch is ready and the ownership/release workflow is agreed.

## CI optimization implications

The Rust integration probe workflow is correctly isolated from the existing Ren'Py native CI. Keep it that way.

For the eventual builder CI:
- Pin the Rust toolchain version instead of using an unbounded stable channel.
- Install only the Rust target needed by the current platform/architecture job.
- Cache target standard libraries by OS, Rust version, and target triple; skip `rustup target add` on a cache hit.
- Avoid compiling the Rust object once in a test job and again in a packaging job; pass the object artifact forward if that is cheaper than rebuilding.
- Keep target builds parallel, but do not run all targets on every Python-only PR.
- Do not add Cargo registry or dependency caches while the implementation remains dependency-free.
- Reuse the existing ccache, apt, and uv caches; do not invalidate them for Rust-only changes.
- Measure cold and warm runs before adding container images or more complex cache infrastructure.



### Android NDK source-of-truth check

The pinned builder code sets `ndk_version` to `android-ndk-r29` in `renpybuild/run.py`, uses the `aarch64-linux-android21-` Clang wrapper for arm64, sets `ANDROID_PLATFORM=android-21`, and adds `-Wl,-z,max-page-size=16384` to Android link flags.

There is a stale documentation mismatch: `tars/README.rst` still lists `android-ndk-r27c-linux.zip`, while the executable build code expects the r29 directory and `tasks/toolchain.py` unpacks `{{ndk_version}}-linux.zip`. The integration test follows the executable code, not the stale README entry.

The official r29 Linux archive is `https://dl.google.com/android/repository/android-ndk-r29-linux.zip` (NDK revision `29.0.14206865`, SHA-1 `87e2bb7e9be5d6a1c6cdf5ec40dd4e0c6d07c30b`). It is large, so the dedicated Android probe caches the checksum-pinned archive and the Rust target standard library; the ordinary Ren'Py CI does not download the NDK.

## Task-level integration probe

A temporary patch and test harness now exercise the actual upstream task without modifying the upstream repository:

- Patch: `ci/renpy-build/patches/0001-add-opt-in-rust-object.patch`.
- Harness: `ci/renpy-build/test_librenpy_task.py`.
- Workflow: [Ren'Py Builder Integration Probe](../../../.github/workflows/renpy-build-integration-probe.yml).
- Successful run: [48628922003](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48628922003).
- Pinned builder commit: `6916f3b9b8fec1d71de0ea90f8ce4e956b65fec8`.

The test checks out that exact builder revision, applies the opt-in patch, invokes the real `tasks.librenpy.build` function with a minimal synthetic source tree, and verifies that:

1. The builder compiles the Rust probe object with the host Rust target.
2. The existing archive task includes `rustyren_rust_probe.o` in `librenpy.a`.
3. A C wrapper and executable link against that archive.
4. The resulting executable runs and verifies the C ABI result, including `u32` wrapping behavior.
5. A second task invocation for `linux/aarch64`, with only `linux/x86_64` selected, omits the Rust object and preserves the C-only archive path.

This proves the actual builder task can carry a Rust object through its archive step on Linux x86_64. It is not a complete Ren'Py build, does not validate cross-target linking, and does not prove packaged runtime compatibility.

The patch is explicitly opt-in through both `RENPY_RUST_SOURCE` and a comma-separated `RENPY_RUST_TARGETS` list (for example, `linux/x86_64`). Only listed target/architecture pairs compile the Rust object; the non-selected-target fallback behavior is now covered by the same CI harness. Other targets retain the existing Cython path; in particular, web/WASM remains on Cython unless explicitly selected after a separate Emscripten final-link test. Both Rust probe workflows pin Rust 1.100.1 so target caches and object output are reproducible. The generic Setup parser is unchanged.


### Android arm64 archive and final-link result

The Android arm64 job now exercises the same pinned builder task using the builder's own target environment:

- Workflow run: [48631428158](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48631428158).
- Rust target: `aarch64-linux-android`, with Rust 1.100.1.
- C compiler: NDK r29 `aarch64-linux-android21-clang`.
- Archiver: the same NDK's `llvm-ar`.
- Target API: 21.
- Final-link page-size setting: `-Wl,-z,max-page-size=16384`.

The test invoked the actual `tasks.librenpy.build` task, confirmed that both `inittab.o` and `rustyren_rust_probe.o` were in `librenpy.a`, then linked the whole archive into an AArch64 Android executable. It checked the Rust/C ABI behavior at link time and verified the resulting ELF architecture and 16 KB LOAD alignment. The executable was **not run** because the GitHub runner is not an Android device/emulator.

The NDK archive's published SHA-1 was verified before extraction. Both the NDK archive and Android Rust target standard library were saved in GitHub Actions caches after the successful run. The normal Ren'Py CI remains unaffected by the NDK download.


### Windows x86_64 archive and final-link result

The Windows job exercises the pinned builder path with the exact LLVM-MinGW release selected by `renpy-build`:

- Workflow run: [48632276597](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48632276597).
- LLVM-MinGW release: `20241217`, UCRT, Ubuntu 20.04 x86_64 archive.
- Rust target: `x86_64-pc-windows-gnu`, with Rust 1.100.1.
- C compiler: `x86_64-w64-mingw32-clang` with the builder's target/sysroot flags.
- Archiver: LLVM-MinGW `llvm-ar`.

The test invoked the actual `tasks.librenpy.build` task, confirmed `inittab.o` and `rustyren_rust_probe.o` in `librenpy.a`, and linked the whole archive into an AMD64 PE executable. LLVM's PE file-header inspection confirmed `IMAGE_FILE_MACHINE_AMD64`. The executable was **not run** on the Linux runner.

The LLVM-MinGW release asset does not publish a digest in the GitHub release metadata. The workflow pins the immutable release tag and exact asset URL, checks the published byte size (88,422,244 bytes), and caches the archive. This is weaker than the checksum-verified Android NDK download and should be improved if upstream publishes a checksum.


### Apple SDK task, archive-layout, and link results

The macOS runner exercises the actual **tasks.librenpy.build** task and links the Rust/C archive for all five Apple targets using Xcode 16.4:

- Earlier Xcode-backed run: [48635875656](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48635875656).
- Builder SDK task audit: [PR #19](https://github.com/DarkLord4EverDev/RustyRen/pull/19), merged as **6b4891a603b614e2b55faea8ee7131cfb58774ae**.
- Latest Apple task and link run: [48662498706](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48662498706).
- macOS SDK: 15.5; iPhoneOS and iOS Simulator SDKs: 18.5.
- macOS: x86_64 and arm64.
- iOS: device arm64, simulator arm64, and simulator x86_64.

The test now directly invokes the pinned builder's **tasks.toolchain.build_mac**, **build_ios**, and **build_ios_sim** functions. Small deterministic fixture archives verify the expected SDK directory names, the resulting **sdk** symlinks, and the iOS .tbd rewrite that removes the unsupported **arm64e.x1-ios** target. The five link probes still use real Xcode SDKs and verify Mach-O architecture and platform metadata. The executables are **not run**.

This closes the task-logic and archive-layout test gap, but it does not validate the contents or provenance of the actual Apple SDK tarballs used by the release builder. The fixture archives are intentionally minimal so CI does not duplicate multi-gigabyte SDKs.

The **host_platform** values still look non-AArch64 for Apple arm64 targets, but the actual compiler invocations in pinned renpybuild/run.py use explicit, correct targets: **arm64-apple-macos11**, **arm64-apple-ios15.0**, and **arm64-apple-ios15.0-simulator**. The **host_platform** values are legacy metadata here, not a confirmed compiler-target blocker.

There is a separate macOS x86_64 deployment mismatch: Rust 1.100.1's target minimum is macOS 10.12, while the pinned builder still links C objects with **-mmacosx-version-min=10.10**. The link succeeds with a warning, but runtime compatibility on macOS 10.10 is not proven. Preserve the existing Cython implementation on macOS x86_64 unless the project explicitly raises its deployment floor to 10.12.

### Emscripten WebAssembly archive, link, and runtime result

The web probe uses the exact Emscripten 5.0.2 version selected by the pinned builder:

- Workflow run: [48638473070](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48638473070).
- Rust target: `wasm32-unknown-emscripten`, Rust 1.100.1.
- Emscripten: 5.0.2.
- The actual `tasks.librenpy.build` task archived both `inittab.o` and `rustyren_rust_probe.o`.
- `emcc` linked the archive into a WebAssembly module and JavaScript launcher.
- Node.js executed the resulting launcher successfully; the C wrapper called the Rust function and both normal and wrapping `u32` cases passed.

The Emscripten SDK and system-library cache are stored in GitHub Actions cache, so repeat runs do not reinstall the SDK. The first SDK setup took roughly two minutes; the second run restored it from cache.

This proves the Rust/C ABI and Emscripten final-link path for the minimal probe. It does **not** prove full Ren'Py web packaging, browser execution, or game compatibility. Keep Cython as the web fallback until those broader tests pass.


### Linux x86_64 runtime link and launcher staging result

The follow-up goes one step beyond the static archive and exercises the pinned builder's real runtime link tasks:

- Workflow run: [48646659566](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48646659566).
- The actual `tasks.librenpy.build` task archived a C extension wrapper and the Rust object together.
- The actual `tasks.renpython.build` task compiled the runtime object.
- The actual `tasks.renpython.link_linux` task linked `librenpython.so`, `python`, and `renpy`, then staged the expected runtime files under the Linux distribution library directory.
- Both generated launchers were executed and called through the linked C wrapper into the Rust ABI probe. The normal and wrapping `u32` cases passed.

To keep this test focused and fast, unrelated third-party libraries and the CPython import-table function are link-only stubs. The runtime C source is a minimal fixture that exposes the same launcher entry points, not the full upstream `librenpython.c`. This proves the builder's link/staging path carries and resolves a Rust archive object; it does **not** prove a full CPython embedding, complete Ren'Py runtime, or packaged game compatibility.


### Linux AArch64 archive and final-link result

The Linux AArch64 probe now exercises the pinned release builder's actual Jammy sysroot task and Clang/LLD link path:

- PR #18: [test: link Linux AArch64 against the real Jammy sysroot](https://github.com/DarkLord4EverDev/RustyRen/pull/18), merged as **064cf1f32dbdfebb441d7531ac6d7c950839b4d4**.
- Successful integration run: [48660645980](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48660645980).
- Rust target: **aarch64-unknown-linux-gnu**, Rust 1.100.1.
- The test invokes the pinned **tasks.sysroot.install_linux** task to populate the builder-configured Jammy arm64 sysroot using debootstrap.
- It verifies the sysroot contains libc headers, **Scrt1.o**, **crti.o**, and the **libc.so** linker script.
- The actual **tasks.librenpy.build** task archives **inittab.o** and **rustyren_rust_probe.o**.
- Release-builder Clang 22 and LLD link the archive against that Jammy sysroot. **readelf** confirms an ELF64, little-endian AArch64 executable.

The cross-compiled executable is inspected, not run on the x86_64 runner. The debootstrap package archive cache is keyed to the pinned upstream sysroot task to avoid repeating package downloads. This closes the previous gap where the final link used Ubuntu's cross-GCC sysroot instead of the release builder's configured sysroot.

### Android ABI matrix result

The Android probe now runs the actual `tasks.librenpy.build` task for every Android ABI in the pinned builder matrix:

| Builder architecture | Rust target | NDK r29 compiler wrapper |
| --- | --- | --- |
| `arm64_v8a` | `aarch64-linux-android` | `aarch64-linux-android21-clang` |
| `x86_64` | `x86_64-linux-android` | `x86_64-linux-android21-clang` |
| `armeabi_v7a` | `armv7-linux-androideabi` | `armv7a-linux-androideabi21-clang` |

For each ABI, the test confirms the Rust object is in `librenpy.a`, links the archive into an executable, checks the ELF machine type, and verifies 16 KB LOAD alignment using the builder's `-Wl,-z,max-page-size=16384` policy. See [run 48649268366](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48649268366).

The Android executables are inspected, not run on Android devices. The test uses a small C ABI wrapper and a stub `PyImport_ExtendInittab`; it is not a complete Android Ren'Py runtime or APK build.

## Remaining proof gates

1. [x] Build and archive the Rust object through the actual **librenpy** task for Linux x86_64.
2. [x] Build and archive target-matched Rust objects through the actual **librenpy** task for Android arm64-v8a, x86_64, and armeabi-v7a.
3. [x] Verify final linking for all three Android ABIs with NDK r29, API 21, and the builder's 16 KB page-size link setting.
4. [x] Exercise the pinned builder's macOS, iOS device, and iOS Simulator SDK extraction tasks with deterministic fixture archives; link all five Apple targets against real Xcode SDKs. The actual release-builder SDK archive payloads are still not validated.
5. [x] Verify Windows LLVM-MinGW archive and final-link behavior.
6. [x] Verify Emscripten archive, final-link, and Node runtime behavior for the minimal Rust/C ABI probe.
7. [x] Verify the Linux x86_64 renpython build/link/staging tasks resolve and execute a Rust-backed C ABI probe through both generated launchers. Third-party libraries and the runtime C source are test stubs.
8. [x] Validate Linux AArch64 archive/final linking with both a target-matched GNU cross toolchain and the release builder's own Jammy sysroot plus Clang 22/LLD.
9. Import and call the Rust-backed function in a complete packaged Ren'Py runtime for each supported family before removing any fallback.
10. Validate the actual upstream Apple SDK archive payloads and resolve the macOS x86_64 deployment-floor mismatch.
11. Profile and select the first real Ren'Py subsystem; establish parity tests and benchmarks before replacing any existing implementation.

## Recommendation

The minimal archive/link integration is demonstrated across Linux x86_64 and AArch64, all three Android ABIs, Windows x86_64, Apple Xcode SDK targets, and Emscripten. Linux x86_64 also reaches the actual renpython link and launcher staging tasks. The Linux AArch64 path now uses the release builder's actual Jammy sysroot and Clang 22/LLD. The pinned Apple SDK extraction tasks are exercised with deterministic archive fixtures, while the Apple link probes use real Xcode SDKs.

This is still not a production Ren'Py build: complete runtime packaging and game compatibility remain open; the actual release-builder Apple SDK archive payloads are not validated; and macOS x86_64's deployment-floor mismatch remains unresolved. Keep the builder hook opt-in and Cython authoritative until a complete runtime and game-compatibility gate passes.

### Profile results and first Rust component

The new CI profiler compiles and lints the 43-script test game (230,678 source bytes) in approximately 2.52 seconds on the Ubuntu runner. The top Python-level cumulative timings were:

| Function | Cumulative time |
|---|---:|
| renpy.python.py_compile | 1.259 s |
| renpy.script.finish_load | 1.244 s |
| renpy.script.update_bytecode | 1.220 s |
| renpy.script.load_file | 0.679 s |
| renpy.parser.parse | 0.562 s |
| LocationFixer.fix | 0.397 s |
| renpy.lexer.list_logical_lines | 0.161 s self time |

This is a startup/compile profile, not a runtime gameplay profile. cProfile does not expose the internal cost of Cython C functions in enough detail to conclude that the existing hash functions are or are not a hotspot.

The first Rust component is the existing FNV-1a implementation in **renpy.astsupport.hash32/hash64**. The Rust port must preserve the exact algorithm, Unicode-code-point iteration, 32/64-bit wrapping behavior, and non-string coercion semantics. This is a narrow Rust/Python boundary and compatibility proof, not a claim that changing the implementation necessarily improves performance. The initial runtime enablement is opt-in for Linux x86_64; other targets retain the Cython implementation until separately validated.

### FNV benchmark result

The Rust and Cython implementations were benchmarked in the Rust-enabled native CI build on Python 3.12.16, rustc 1.100.1, and an x86_64 Linux runner. Each case used the median of seven repeats. The ratio is Cython time divided by Rust time, so values above 1.0 favor Rust.

| Input | Bits | Cython ns/call | Rust ns/call | Rust speedup |
|---|---:|---:|---:|---:|
| Empty | 32 | 58.13 | 59.61 | 0.975x |
| Empty | 64 | 57.71 | 58.46 | 0.987x |
| Short ASCII | 32 | 60.86 | 59.47 | 1.023x |
| Short ASCII | 64 | 63.19 | 61.04 | 1.035x |
| Medium ASCII | 32 | 88.13 | 88.87 | 0.992x |
| Medium ASCII | 64 | 90.31 | 93.15 | 0.970x |
| Long ASCII | 32 | 868.67 | 876.51 | 0.991x |
| Long ASCII | 64 | 890.41 | 878.91 | 1.013x |
| BMP Unicode | 32 | 64.90 | 63.12 | 1.028x |
| BMP Unicode | 64 | 66.02 | 65.77 | 1.004x |
| Non-BMP Unicode | 32 | 64.76 | 63.28 | 1.023x |
| Non-BMP Unicode | 64 | 64.24 | 63.76 | 1.008x |

The measured range is 0.970x–1.035x: effectively parity, with no broad or material speedup. This is one diagnostic CI sample, not a stable performance gate, but it is sufficient to reject a default switch on performance grounds. Keep the Rust implementation opt-in as an ABI/integration proof and retain Cython as the production default. The storage-width-specialized Rust loops remove the larger Unicode regressions seen in the first measurement, but do not change that decision.

### LocationFixer experiment: no-go

A Rust implementation using the CPython C API was built and exercised through the real native extension. The archive-link probes and target compilation passed, and the benchmark verified identical AST location output against the retained Python implementation for all three cases. However, the Rust path was consistently slower:

| Case | Python ns/tree | Rust ns/tree | Rust speedup |
|---|---:|---:|---:|
| Small expression | 21,862.58 | 27,643.86 | 0.791x |
| Function body with missing locations | 61,454.83 | 75,097.98 | 0.818x |
| Nested calls | 71,312.58 | 85,485.60 | 0.834x |

The Rust path took approximately 20–26% longer. The implementation is therefore not merged and must not replace the Python path. The likely cost is the repeated CPython attribute, iterator, and reference-management calls, which outweigh the Python recursion frames removed by the port. Keep the original Python implementation as the production path.

### Next profile-driven candidate

In the same representative compile profile, `renpy.lexer.list_logical_lines` ran 116 times and accumulated 0.2040 seconds, including 0.1436 seconds of self time. Its whole-file scanner loop is a better next experiment than the AST location fixer. Before porting it, isolate the scanning core from file I/O, filename handling, and string munging; benchmark representative script files; and compare the complete logical-line tuples and parse errors exactly. Do not replace the full lexer until those compatibility checks pass.

Do not change unrelated digest formats:

- **renpy/loader.py get_hash()** uses zlib.adler32 for resource/image invalidation. FNV is not a drop-in replacement for this behavior.
- **renpy/script.py** uses MD5 digests in .rpyc integrity/compatibility handling. Preserve those digests to avoid serialized-file compatibility changes.

The FNV boundary remains an opt-in integration proof rather than a performance migration. The LocationFixer experiment was also rejected on performance grounds. The next investigation is the logical-line scanner, with a narrow Rust boundary and exact output/error parity as requirements.
