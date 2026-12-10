# RustyRen project state

**Phase:** Phase 0 — upstream baseline and migration research  
**Rust implementation:** Not started  
**Last verified:** 2026-12-10

## Repository and upstream

- Fork: https://github.com/DarkLord4EverDev/RustyRen
- Parent: https://github.com/renpy/renpy
- Default branch: `master`
- Upstream and fork master both point to `17004727c7f7f7fb48a3b010d60eeb3a20db01f9` at verification time.
- Working branch: `work/DarkLord4EverDev/phase-0-baseline`
- The root source tree is the original Ren'Py engine. Its upstream Git history is preserved.

## Version notes

The current upstream master source reports development version `8.99.99` in `setup.py` and `pyproject.toml`. The latest stable release observed during setup is Ren'Py 8.6.2, tag `8.6.2.26112614`.

Do not treat the stable release tag as the current source baseline: this fork's master is synchronized to the newer upstream master commit above. We will use the fork's exact base commit as the initial reproducibility baseline, then separately decide which stable release(s) are compatibility targets.

## Verified source map

- `renpy/lexer.py`: logical-line handling and lexer implementation; imports compiled helpers from `renpy.astsupport` and `renpy.lexersupport`.
- `renpy/parser.py`: Ren'Py statement and expression parsing; consumes the lexer and constructs `renpy.ast` nodes.
- `renpy/ast.py`: statement AST classes and behavior.
- `renpy/script.py`: script discovery/loading, analysis, compilation and serialized script handling.
- `renpy/execution.py`: runtime contexts and AST execution coordination.
- `renpy/python.py`: Python stores, script Python execution support and rollback-related rewriting.
- `testcases/pytests/`: upstream pytest suite, including parser tests.
- `setup.py`: builds numerous Cython/C extension modules, including `renpy.astsupport`, `renpy.lexersupport`, display, audio, text, SDL3 and other native components.

## Important compatibility constraints

The upstream agent guide documents that AST classes are persisted in compiled `.rpyc` files and displayable classes participate in save data. Script Python, stores, rollback, prediction, reload and public `renpy.*` APIs are tightly coupled. These are migration constraints, not implementation details that can be discarded.

The parser front end is not an isolated parser library: it relies on Python expressions, Ren'Py AST classes, lexer helpers, source locations, error formatting, and downstream script analysis/serialization.

## Phase 0 acceptance criteria

- [x] Verify the fork is a real fork of `renpy/renpy`.
- [x] Verify fork master matches upstream master at a recorded commit.
- [x] Create a migration branch without modifying upstream source files.
- [ ] Clone the fork locally and record the local toolchain.
- [ ] Complete the upstream development setup using the official instructions.
- [ ] Run an upstream smoke test and a focused pytest selection.
- [ ] Record exact test commands, results, and environment.
- [ ] Select the first Rust migration boundary based on dependency and compatibility research.

## Next step

Reproduce the unmodified upstream development environment on the Fedora laptop. Do not add Rust implementation code until the baseline can be run and tested locally.
