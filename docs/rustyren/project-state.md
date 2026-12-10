# RustyRen project state

**Phase:** Phase 0 — GitHub-hosted baseline validation  
**Rust implementation:** Not started  
**Last verified:** 2026-12-10

## Repository and upstream

- Fork: https://github.com/DarkLord4EverDev/RustyRen
- Parent: https://github.com/renpy/renpy
- Default branch: `master`
- Upstream and fork master both pointed to `17004727c7f7f7fb48a3b010d60eeb3a20db01f9` at initial verification.
- Research branch: `work/DarkLord4EverDev/phase-0-baseline`
- Current CI branch: `work/DarkLord4EverDev/github-ci-baseline`
- The root source tree and root `AGENTS.md` remain upstream-owned; migration documentation stays under `docs/rustyren/`.

## Version and build notes

- The current upstream master source reports development version `8.99.99` in `setup.py` and `pyproject.toml`.
- The project requires Python `>=3.12.8,<3.13`.
- The upstream README documents Ubuntu/Debian build dependencies: a C/C++ toolchain, Python development headers, Assimp, FFmpeg development libraries, HarfBuzz, FreeType, FriBidi, SDL3, SDL3_image, libpng, and pkg-config.
- `setup.py` generates Cython sources and compiles the native extension modules. The documented development workflow is `uv sync` followed by `./run.sh --build`; the latter builds without launching the graphical engine.
- The CI native-build job uses the upstream dependency list and then runs the focused parser tests against the compiled extensions.
- Do not treat a Python syntax check or a successful extension build alone as proof of complete game/runtime compatibility.

## GitHub Actions baseline

Workflow: `.github/workflows/ci.yml`

The workflow has two independent jobs on GitHub-hosted Ubuntu runners. Pull requests are validated once; feature-branch pushes do not launch a duplicate push run. Documentation-only changes are filtered out, while workflow and source changes still trigger CI. Concurrency cancels superseded runs for the same ref.

1. **Python source validation**
   - Sets up Python 3.12.
   - Compiles Python sources under `renpy/`, `scripts/`, and `testcases/pytests/`.
   - Runs the dependency-light upstream checksum test.
   - Uses the setup-python pip cache for the test runner.
2. **Native extension build and parser tests** (Ubuntu 26.04, required because Ubuntu 24.04's Noble repositories do not provide SDL3 development packages)
   - Reuses downloaded apt packages through an Actions cache.
   - Uses ccache for native compiler objects, with a bounded 300 MB cache and per-commit keys plus restore keys.
   - Reuses uv's dependency cache, keyed from the upstream pyproject.
   - Installs the upstream development dependency group with `uv sync`.
   - Builds the Cython/C extensions with `uv run --no-sync ./run.sh --build`.
   - Runs `testcases/pytests/test_parser.py` against the built extensions.

The first native attempt on Ubuntu 24.04 failed before compilation because Noble does not provide `libsdl3-dev` or `libsdl3-image-dev`. The job was moved to GitHub-hosted Ubuntu 26.04. On 2026-12-10, the native dependency installation, `uv sync`, `uv run --no-sync ./run.sh --build`, and focused parser test completed successfully on the earlier workflow revision. The current revision adds apt-package and compiler-object caching and removes duplicate feature-branch push runs; its first run must verify those optimizations. The workflow does not run the complete pytest suite, package the launcher, or validate all runtime/game behavior.

## Phase 0 acceptance criteria

- [x] Verify the fork is a real fork of `renpy/renpy`.
- [x] Verify fork master matches upstream master at a recorded commit.
- [x] Create migration and CI branches without modifying upstream engine files.
- [x] Add the first GitHub-hosted source-validation workflow.
- [x] Verify the source-validation job on GitHub.
- [x] Map the native dependency list and build command to upstream documentation.
- [x] Detect and document missing SDL3 packages on Ubuntu 24.04.
- [x] Run the native build and focused parser tests on GitHub using Ubuntu 26.04.
- [x] Resolve the Ubuntu 24.04 SDL3 package availability issue by moving the native job to Ubuntu 26.04.
- [x] Record the successful native baseline commands and results.
- [ ] Verify apt, ccache, and uv caching on the optimized workflow revision.
- [ ] Select the first Rust migration boundary based on dependency and compatibility research.

## Next step

Verify the optimized workflow and cache behavior, then expand the GitHub-hosted regression baseline beyond the parser. Continue source research to identify a small, deterministic Rust component with a well-defined compatibility boundary. Do not create a Rust workspace until that boundary is selected. No local checkout, compiler, SDK, or device setup is required for the project workflow.
