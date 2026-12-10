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
- The native build uses Cython and platform libraries including SDL3, libpng, FFmpeg, Assimp, FreeType, HarfBuzz, and FriBidi.
- Do not treat a Python syntax check as a complete Ren'Py build or engine test.
- The initial CI workflow intentionally avoids compiling native extensions until the correct runner packages and build process are verified.

## GitHub Actions baseline

Workflow: `.github/workflows/ci.yml`

The first CI job runs on GitHub-hosted Ubuntu 24.04 with Python 3.12 and:
1. Compiles Python sources under `renpy/`, `scripts/`, and `testcases/pytests/`.
2. Runs the dependency-light upstream checksum test.
3. Uses read-only repository permissions, a bounded job timeout, and cancellation of superseded runs.

This is a bootstrap check only. It does not yet build Ren'Py's Cython/C extensions, execute the complete pytest suite, validate runtime behavior, or compile Rust.

## Phase 0 acceptance criteria

- [x] Verify the fork is a real fork of `renpy/renpy`.
- [x] Verify fork master matches upstream master at a recorded commit.
- [x] Create migration and CI branches without modifying upstream engine files.
- [x] Add the first GitHub-hosted source-validation workflow.
- [ ] Run the workflow on GitHub and inspect its actual result.
- [ ] Map native build dependencies to supported GitHub runner packages.
- [ ] Add a reproducible native build job and focused engine tests.
- [ ] Record the baseline CI commands and results.
- [ ] Select the first Rust migration boundary based on dependency and compatibility research.

## Next step

Run the new workflow on GitHub. Use its actual result to fix any CI issues, then extend the pipeline with native dependencies and focused engine tests. No local checkout, compiler, SDK, or device setup is required for the project workflow.
