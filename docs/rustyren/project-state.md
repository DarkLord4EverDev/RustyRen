# RustyRen project state

**Phase:** Phase 1 — Rust build integration research  
**Rust implementation:** Not started; integration research first  
**Last verified:** 2026-12-11

## Current migration assessment

- Research notes: [0002 — First Rust boundary candidates](research/0002-first-rust-boundary.md), [0003 — Rust build integration](research/0003-rust-build-integration.md), and [0004 — Real renpy-build archive audit](research/0004-renpy-build-archive-audit.md).
- The user approved the sequence: cross-platform build integration and CI optimization first; FNV implementation second.
- First migration candidate remains stable FNV-1a `hash32` / `hash64` in `renpy/astsupport.pyx`.
- No Cargo workspace, Rust source, or engine code has been added. The existing Cython implementation remains authoritative.
- The official `renpy-build` target matrix includes Linux x86_64/aarch64, Windows x86_64, macOS x86_64/arm64, Android x86_64/arm64/armeabi-v7a, iOS device/simulator targets, and web/WASM.
- The release builder's `tasks/librenpy.py` compiles Setup-listed C/C++ sources into objects and archives them into `librenpy.a`. Its extension documentation describes C-source extensions for desktop/mobile targets and excludes web; web has a separate Emscripten Cython task.
- A CI-only `no_std` Rust/C ABI probe now passes: the host object links through a C wrapper in a `librenpy`-shaped archive, and object generation succeeds for all 11 non-host targets in the official matrix. See [research 0003](research/0003-rust-build-integration.md).
- The initial host-only probe proved object generation and host archive linking. Subsequent target-specific probes now exercise the actual `renpy-build` archive task across Linux, Android, Windows, Apple, and Emscripten families; remaining limits are listed below. No engine Rust code or Cargo workspace has been added.
- A task-level probe now applies an opt-in patch to pinned `renpy-build` commit `6916f3b9b8fec1d71de0ea90f8ce4e956b65fec8`, invokes the real `tasks.librenpy.build` task, verifies the Rust object is in `librenpy.a`, and links/runs a C ABI executable. See [research 0004](research/0004-renpy-build-archive-audit.md) and [run 48628922003](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48628922003).
- The task harness also verifies that a non-selected `linux/aarch64` target omits the Rust object when only `linux/x86_64` is enabled. Both Rust probe workflows pin Rust 1.100.1.
- The Android arm64 follow-up now runs the same task with NDK r29's `aarch64-linux-android21-clang` and `llvm-ar`, links the archive into an AArch64 executable, and verifies 16 KB LOAD alignment. See [research 0004](research/0004-renpy-build-archive-audit.md) and [run 48631428158](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48631428158). The executable is not run on Android; packaged runtime compatibility remains unproven.
- The Android probe now covers all three builder ABIs: `arm64_v8a`, `x86_64`, and `armeabi_v7a`. NDK r29 builds and links the Rust object for each ABI, verifies the ELF machine type, and checks 16 KB LOAD alignment. See [PR #14](https://github.com/DarkLord4EverDev/RustyRen/pull/14) and [run 48649268366](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48649268366). These executables are inspected, not run on devices.
- Linux aarch64 now has a target-matched Rust archive/final-link probe using Ubuntu's AArch64 GCC cross toolchain and `aarch64-unknown-linux-gnu`. The resulting ELF is inspected but not run. This is not yet the release builder's custom Clang/sysroot path. See [run 48649268366](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48649268366).
- The Windows x86_64 follow-up now runs the actual builder task with the pinned LLVM-MinGW 20241217 toolchain, archives the Rust object, and links the archive into an AMD64 PE executable. See [research 0004](research/0004-renpy-build-archive-audit.md) and [run 48632276597](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48632276597). The PE executable is inspected but not run.
- The Apple Xcode SDK probe now archives and links Rust/C objects for macOS x86_64/arm64 and iOS device arm64 plus simulator arm64/x86_64. See [research 0004](research/0004-renpy-build-archive-audit.md) and [run 48635875656](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48635875656). This uses Xcode SDKs and explicit architecture flags, not the release builder's osxcross SDK archives.
- The apparent Apple arm64 `host_platform` mismatch is legacy metadata: source inspection confirms the actual compiler flags use explicit correct arm64 triples, and the Xcode probe now tests those exact triples. The real remaining Apple compatibility issue is macOS x86_64: Rust 1.100.1's minimum is 10.12 while the builder's C target is 10.10. Keep Cython on macOS x86_64 until the deployment floor is deliberately resolved.
- The Emscripten follow-up now runs the actual `tasks.librenpy.build` task with Emscripten 5.0.2, archives the Rust object, links a WebAssembly module, and executes the result with Node. See [research 0004](research/0004-renpy-build-archive-audit.md) and [run 48638473070](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48638473070).
- The Linux x86_64 follow-up now runs the actual `tasks.renpython.build` and `tasks.renpython.link_linux` tasks after building `librenpy.a`. The generated `python` and `renpy` launchers both execute a minimal Rust/C ABI check, and the task stages the expected distribution files. Unrelated native libraries are link-only stubs, so this is not a full runtime build. See [PR #12](https://github.com/DarkLord4EverDev/RustyRen/pull/12) and [run 48646659566](https://github.com/DarkLord4EverDev/RustyRen/actions/runs/48646659566).
- Linux x86_64 archive-to-launcher linking, Linux aarch64 archive linking, all three Android ABIs, Windows x86_64, Apple Xcode SDK, and Emscripten minimal archive/link paths are now demonstrated. The Apple release-builder SDK archives, macOS x86_64 deployment-floor compatibility, full browser packaging, and packaged game/runtime compatibility remain unproven. Keep Cython as fallback for web and macOS x86_64.
- The builder is a separate `renpy/renpy-build` repository, so RustyRen alone cannot change official builder behavior. A decision on an upstream contribution versus a maintained builder fork is still required before production release integration.

## Repository and upstream

- Fork: https://github.com/DarkLord4EverDev/RustyRen
- Parent: https://github.com/renpy/renpy
- Default branch: `master`
- Upstream and fork master both pointed to `17004727c7f7f7fb48a3b010d60eeb3a20db01f9` at initial verification.
- Research branch: `work/DarkLord4EverDev/phase-0-baseline`
- CI baseline PR: [#1](https://github.com/DarkLord4EverDev/RustyRen/pull/1), squash-merged into `master` on 2026-12-10. The source branch `work/DarkLord4EverDev/github-ci-baseline` is now historical.
- The root source tree and root `AGENTS.md` remain upstream-owned; migration documentation stays under `docs/rustyren/`.

## Version and build notes

- The current upstream master source reports development version `8.99.99` in `setup.py` and `pyproject.toml`.
- The project requires Python `>=3.12.8,<3.13`.
- The upstream README documents Ubuntu/Debian build dependencies: a C/C++ toolchain, Python development headers, Assimp, FFmpeg development libraries, HarfBuzz, FreeType, FriBidi, SDL3, SDL3_image, libpng, and pkg-config.
- `setup.py` generates Cython sources and compiles the native extension modules. The documented development workflow is `uv sync` followed by `./run.sh --build`; the latter builds without launching the graphical engine.
- Do not treat a Python syntax check or a successful extension build alone as proof of complete game/runtime compatibility.

## GitHub Actions validation strategy

Workflow: `.github/workflows/ci.yml`

All required work runs on GitHub-hosted runners. The workflow has a small change-classification job followed by independent validation jobs. Documentation-only changes are filtered out. Feature-branch pushes do not launch duplicate push runs; pull requests are validated through the pull-request event. Superseded runs on the same ref are cancelled.

### Pull request tier

- Classify changed paths before starting expensive jobs.
- Python source validation runs for Python changes and workflow changes.
- Native build and parser tests run for C/Cython/native build inputs, parser/lexer/AST changes, test changes, native dependency manifest changes, and workflow changes.
- Rust formatting, Clippy, and tests run when a Cargo workspace or Rust source paths are introduced.
- Python-only changes outside the parser/native boundary avoid the native extension build.
- A full validation path remains available through manual dispatch.

### Main-branch tier

Every push to `master` runs Python source validation and the native extension build/parser tests. This provides a full baseline after merged changes, even when the pull-request tier selected only targeted checks.

### Scheduled and release tier

A weekly scheduled run, published release, or manual dispatch runs the full upstream pytest suite after building the native extensions. This is the comprehensive regression tier; it is not substituted for the focused PR checks.

### Jobs and caching

1. **Classify changed components**
   - Uses the pull request base SHA and checked-out head SHA to classify changed paths.
   - Non-PR events force the main-branch/full validation path.
2. **Python source validation** (Ubuntu 24.04)
   - Sets up Python 3.12.
   - Compiles Python sources under `renpy/`, `scripts/`, and `testcases/pytests/`.
   - Runs the dependency-light upstream checksum test.
   - Uses setup-python's pip cache.
3. **Native extension build and parser tests** (Ubuntu 26.04)
   - Ubuntu 26.04 is required because Ubuntu 24.04's Noble repositories do not provide `libsdl3-dev` or `libsdl3-image-dev`.
   - Reads the apt dependency list from `ci/native-packages.txt`.
   - Caches downloaded `.deb` files only, excluding apt's protected `partial` directory. The runner owns the archive directory before cache restore; the key rotates weekly and falls back to the latest compatible package cache.
   - Caches ccache objects under its default `~/.cache/ccache` directory; the cache is bounded to 300 MB and uses per-commit keys with restore prefixes.
   - Reuses uv's dependency cache, keyed from `pyproject.toml`.
   - Installs upstream development dependencies with `uv sync`.
   - Builds native extensions with `uv run --no-sync ./run.sh --build`.
   - Runs `testcases/pytests/test_parser.py`; the scheduled/release tier additionally runs `python -m pytest -q testcases/pytests`.
4. **Rust validation**
   - Prepared for the first Cargo workspace.
   - Runs rustfmt, Clippy with warnings denied, and workspace tests.
   - Uses a Cargo registry/git/build cache.
   - No Cargo workspace is created until a first Rust boundary is selected.

### Measured baseline and cache findings

On 2026-12-10, the earlier native workflow revision completed successfully:
- Python 3.12 source compilation and checksum test passed.
- Native dependencies installed on Ubuntu 26.04.
- `uv sync` passed.
- `uv run --no-sync ./run.sh --build` passed.
- The parser suite passed: **14 tests**.

The first optimized run (workflow run `48612764608`) also passed both jobs and all 14 parser tests. Its logs exposed two cache implementation defects:
- ccache was pointed at the literal `~/.cache/ccache` environment string, so its expected directory was not created and no compiler cache was saved.
- The apt cache included `/var/cache/apt/archives/partial`, which caused the cache-save tar step to fail due to permissions.
- The uv cache restored successfully (about 2 MB in the observed run).

The corrected workflow run (`48615741496`) completed successfully. The apt cache saved about 86 MB of downloaded packages, and the ccache archive saved about 34 MB; the uv cache restored about 2 MB. The first ccache population reported 2 hits and 75 misses among 77 cacheable compiler calls (63 calls were uncacheable). A follow-up run (`48617026778`) restored the ccache archive and produced 77/77 (100%) cache hits for the repeated native compilation; the native build and 14 parser tests passed again. The apt archive restore initially failed because the cache action's runner user could not write into the root-owned `/var/cache/apt/archives` directory. The workflow now gives the runner ownership before restore, rotates the apt cache key weekly, and retains restore prefixes for both the current key format and the original cache. Run `48618345239` verified the fix: the 82 MB apt archive restored successfully, the 33 MB ccache archive restored, and the uv cache restored. The native build and all 14 parser tests passed again. The compiler cache reported 76/77 hits before the build and 77/77 hits after it.

After the apt cache permission fix, native dependency installation completed in about 16–28 seconds with the 82 MB package cache restored. The first clean native build took roughly 2.5 minutes; subsequent ccache-backed builds completed in roughly 20 seconds with all cacheable compiler calls hitting. A prebuilt GHCR image is not justified yet: the warmed dependency setup is inexpensive, while maintaining a second image would add versioning and compatibility work. Reconsider only if future measurements show dependency installation becoming a material bottleneck.

The post-merge `master` run (`48619311073`, commit `fe7dbe4b30e9becf6d4e95f8b87ccb8745c42264`) passed source validation, the native extension build, and all 14 focused parser tests. Because GitHub Actions cache scopes are branch-aware, the first `master` run did not reuse the pull-request caches; it successfully populated the `master` cache scope for future pushes.

The workflow does not package the launcher or prove complete game/runtime compatibility.

## Phase 0 acceptance criteria

- [x] Verify the fork is a real fork of `renpy/renpy`.
- [x] Verify fork master matches upstream master at a recorded commit.
- [x] Create migration and CI branches without modifying upstream engine files.
- [x] Add the first GitHub-hosted source-validation workflow.
- [x] Verify the source-validation job on GitHub.
- [x] Map the native dependency list and build command to upstream documentation.
- [x] Detect and document missing SDL3 packages on Ubuntu 24.04.
- [x] Run the native build and focused parser tests on GitHub using Ubuntu 26.04.
- [x] Record the successful native baseline commands and results.
- [x] Verify ccache saves, restores on a subsequent run, and produces 77/77 compiler-cache hits.
- [x] Verify the apt cache restores successfully after fixing directory ownership and adding weekly rotation.
- [ ] Verify change classification skips the native job for unrelated Python-only changes.
- [ ] Verify scheduled/release full-suite validation.
- [ ] Select the first Rust migration boundary based on dependency and compatibility research.

## Next step

Validate Linux aarch64 with the release builder's own Clang/sysroot and the Apple release builder's osxcross SDK archives. Resolve macOS x86_64's 10.10 deployment floor versus the Rust target's 10.12 minimum. Then move from link-only fixtures to a complete packaged Ren'Py runtime/game compatibility test on a representative target. Keep Rust opt-in and Cython authoritative until those tests pass. The path-aware integration workflow is in place; validate its target-only selection with a Linux-only test PR. Then choose an upstream `renpy-build` contribution versus a maintained builder fork. Only after those gates are resolved should the reversible FNV parity prototype begin. All required work remains in GitHub; no local device/compiler setup is required.
