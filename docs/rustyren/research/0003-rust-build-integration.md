# Research 0003: Rust build integration before the first migration

**Status:** Integration research; no implementation or build-system choice approved  
**Baseline:** Ren'Py source commit `17004727c7f7f7fb48a3b010d60eeb3a20db01f9`  
**Research branch:** `work/DarkLord4EverDev/first-rust-boundary-research`

## Decision order

The first Rust migration remains `renpy.astsupport.hash32` / `hash64`, but implementation is explicitly blocked until the integration path is understood. The work order is:

1. Map every supported build and packaging path.
2. Choose the least invasive Rust integration that works across those paths.
3. Optimize and verify the GitHub Actions build pipeline and caches.
4. Prove the Rust artifact can be built, linked, packaged, and loaded on supported targets.
5. Only then implement the FNV parity prototype, retaining Cython as fallback.

This order avoids optimizing for the Ubuntu CI build while accidentally breaking Ren'Py's actual distribution builds.

## Verified build-system constraints

### Source checkout build

The repository's `README.rst` states that development scripts run on Linux, macOS, and Windows. The official `renpy/renpy-build` README identifies the release build host as Ubuntu 24.04 and lists these distribution targets:

- Linux/macOS use the custom `setup.py` / `scripts/setuplib.py` flow and discover system libraries through `pkg-config` (or explicit compiler/linker flags).
- Windows uses llvm-mingw and a branch-matched `lib/py3-windows-x86_64/dev` directory. `setuplib.package_flags()` links the prebuilt `renpyall` library and does not use pkg-config there.
- `setup.py` registers Cython extensions and then asks `setuplib.generate_setup_files()` to emit static-build Setup files.
- `scripts/setuplib.py` turns extension metadata into setuptools `Extension` objects for a development build. Its current metadata and Setup-file generation are designed around C/C++ source lists and platform library flags.

Official distribution targets from the current `renpy-build` README:

| Platform | Architectures |
| --- | --- |
| Linux | x86_64, aarch64 |
| Windows | x86_64 |
| macOS | x86_64, arm64 |
| Android | x86_64, arm64_v8a, armeabi_v7a |
| iOS | arm64, simulator x86_64, simulator arm64 |
| Web | wasm |

The release builder uses its own LLVM/Clang cross-toolchain setup, Android NDK r29, Apple SDKs, and Emscripten. The target triples therefore need to be mapped to the builder's actual compiler/linker environment rather than inferred from ordinary host builds.
- `pyproject.toml` deliberately does not enable PEP 517 build isolation; changing build backends or introducing a mandatory isolated build step would conflict with the existing low-overhead workflow.

### Distribution build

The README explicitly says `setup.py` does not support cross-compiling and points to `renpy/renpy-build` for cross-platform distribution builds, including Android, iOS, and web runtime components.

This means a successful local-style extension build or an Ubuntu-only CI job is insufficient. The current `renpy-build` implementation provides a concrete integration seam: `tasks/librenpy.py` reads the generated `src/Setup` entries, compiles each listed C/C++ source into an object for the selected target, and archives the objects into `librenpy.a`. Its `extensions/README.rst` describes the extension mechanism as C-source based and explicitly excludes web. The web target has a separate Emscripten Cython build task. The release builder does not currently document a Rust compilation or Rust archive integration. This makes the generated Setup/source-to-object/archive pipeline the critical seam to prototype.

## Integration options

### A. Separate Rust Python extension (PyO3 / abi3)

**Advantages**
- Natural Python module boundary and independent Rust tests.
- Can use standard Rust/Python packaging tooling on conventional desktop targets.

**Risks**
- Adds another native extension artifact that must be placed and loaded correctly in Ren'Py's packaged runtime.
- PyO3/maturin or setuptools-rust changes must coexist with Ren'Py's custom setup and static Setup-file generation.
- Does not automatically solve cross-compilation or the Android/iOS/web distribution targets.
- An abi3 choice does not remove target ABI, linker, packaging, or platform support requirements.

**Assessment:** Not the default until the distribution pipeline proves it can package and load this module on every required target.

### B. Rust object code behind a narrow C ABI, included in the existing built-in module archive

**Advantages**
- Preserves the existing `renpy.astsupport` Python module name and public API.
- Avoids adding a second importable extension module or shipping a Rust shared-library dependency.
- A `no_std` Rust implementation that accepts already-decoded Unicode code points can avoid Python bindings, allocation, and Rust runtime dependencies.
- The release builder already compiles source objects and archives them into `librenpy.a`, so a per-target Rust object could potentially join the same archive.

**Risks**
- `tasks/librenpy.py` currently compiles source files listed in Setup as C/C++ and archives the resulting objects. It needs a build task or explicit object-input support for Rust.
- The ordinary extension Setup format is documented as C source files; simply adding a Rust source path will not work.
- Rust target triples and linker configuration must match each release-builder target, especially Android, iOS simulators, and Emscripten.
- The web target's Cython/module pipeline differs from native desktop/mobile targets; a Cython fallback may need to remain there until a WASM Rust object is proven.
- The direct `setup.py` developer build also needs a deliberate policy: Rust toolchain requirement, optional Rust path, or Cython fallback.

**Assessment:** Strongest candidate for a low-overhead integration, but it still needs a minimal per-target object/archive spike. Prefer a `no_std` object over a nested static archive if the target toolchains support it cleanly.

### C. Rust source compiled as part of the C/C++ extension build

**Advantages**
- Could keep a single extension artifact and avoid Python extension packaging changes.

**Risks**
- Requires a stable supported Rust-to-C/C++ build mechanism across Ren'Py's compiler toolchains.
- Does not avoid target-specific Rust toolchains or the need to teach the distribution builder how to cross-compile Rust.
- May couple the Rust compiler invocation to setuptools/Cython internals.

**Assessment:** Keep as a comparison option; do not assume it is simpler than a target-specific object integrated with the existing archive.

## Required integration proof

Before the FNV implementation begins, the integration spike must answer all of the following:

1. **Target inventory:** Which targets are built by the source checkout, official distribution pipeline, and supported community build paths? Include Linux, macOS, Windows, Android, iOS, and web/WASM where applicable.
2. **Toolchain mapping:** For each target, identify the Rust target triple, linker, C ABI, minimum OS/SDK, and whether the distribution builder already provisions that toolchain.
3. **Artifact lifecycle:** Establish where Rust outputs are built, staged, linked, stripped, signed, and bundled. Avoid shipping a separate Rust runtime dependency if a static archive is viable.
4. **Fallback:** Keep the current Cython implementation available at build time and make the Rust path opt-in until all required target builds and parity tests pass.
5. **Reproducibility:** Pin the Rust toolchain and dependencies; make offline/locked builds possible; avoid fetching dependencies during each target build.
6. **CI design:** Separate fast Rust formatting/unit checks from expensive native integration builds. Cache Cargo registry/git/build outputs with keys including toolchain, target, and dependency lockfile. Avoid duplicate compilation between jobs by building once per target and passing artifacts only when that is cheaper than rebuilding.
7. **Compatibility tests:** Verify the produced extension imports and executes in the actual packaged Ren'Py runtime, not only in a standalone Python environment.
8. **License and provenance:** Audit every new crate and build tool, pin versions, and retain upstream licensing and attribution.

## CI optimization principles

- Keep the existing lightweight classifier and run Rust checks only when Rust/build integration files change.
- Do not add Rust setup or Cargo dependency downloads to Python-only and documentation-only jobs.
- Use a pinned toolchain and `--locked` for deterministic builds.
- Cache the Cargo registry and git checkouts separately from target-specific build outputs; include OS, target triple, toolchain version, and lockfile hash in keys.
- Prefer one build per target and reuse its artifact for downstream packaging/tests rather than compiling repeatedly.
- Measure cold and warm runs before adding container images or more elaborate caching.
- Keep the existing verified apt, uv, and ccache optimizations; do not invalidate them as part of the Rust experiment.
- Add macOS and Windows integration runners only when the spike has a concrete artifact to build. Do not mistake a matrix that merely runs `cargo check` for packaging coverage.


## CI-only integration spike results

The first integration probe is implemented under `ci/rust-integration/`. It is deliberately independent of engine code and has no Cargo dependencies.

- Workflow: [Rust Integration Probe](../../../.github/workflows/rust-integration-probe.yml).
- Successful run: [48624154188](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48624154188).
- The host probe compiled a `no_std` Rust object, archived it beside a C wrapper in a `librenpy`-shaped static archive, linked a C executable, and verified normal and wrapping `u32` results.
- Cross-target object generation passed for all 11 non-host targets in the official matrix: Linux aarch64; Windows x86_64; macOS x86_64/arm64; Android x86_64/arm64/armv7; iOS device/simulator x86_64/arm64; and Emscripten/WASM.
- The probe does **not** prove cross-target linking, final `renpy-build` integration, or packaged game/runtime compatibility.

### Cache behavior

The initial target-specific cache stored each target's Rust standard-library directory. Restoring that directory and then running `rustup target add` again caused a component conflict because the rustup component manifest is outside the cached target directory. The workflow now skips `rustup target add` on a cache hit and uses the restored target files directly. The subsequent run passed all target object builds.

This keeps the caches target-scoped and the jobs parallel, rather than serializing all target downloads into one job. The cache key includes the Rust toolchain version and target triple.

### Existing CI impact

- The existing CI workflow passed on run [48624153262](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48624153262): Python source validation, the native extension build, and all 14 focused parser tests.
- The native classifier now treats changes to `.github/workflows/ci.yml` as native-build relevant, rather than treating every workflow file as a native engine change. Editing the standalone Rust probe workflow therefore does not needlessly trigger the full Ren'Py native build.
- The existing apt, uv, and ccache optimizations remain intact.

## Current recommendation

Investigate option B first as a `no_std` object-file integration, while retaining A only if the existing archive path proves unsuitable. Avoid PyO3/maturin unless a separate Python extension becomes necessary. Do not add a production Cargo workspace or engine Rust implementation in this research step.

The next concrete task is to map the `renpy-build` target/build pipeline and determine whether it can consume a per-target Rust static archive (or whether the integration must happen at a different packaging layer). Once that is established, document the chosen design and implement a minimal CI-only spike before touching `hash32` or `hash64`.

## Conclusion

The human-approved priority is **integration and build optimization first, FNV implementation second**. The FNV functions remain the first migration candidate, not an authorization to bypass the platform/build integration gate.
