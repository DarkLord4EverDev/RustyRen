# Decision 0001: Incremental migration of Ren'Py to Rust

- **Status:** Accepted for RustyRen project direction
- **Date:** 2026-12-10

## Decision

RustyRen will be developed as an incremental migration of the original Ren'Py engine in this fork.

- Keep the upstream engine and Git history intact.
- Introduce Rust alongside the existing Python/Cython/C implementation.
- Migrate narrowly scoped subsystems only after their contracts and compatibility requirements are documented.
- Preserve the existing implementation as a fallback until the Rust replacement demonstrates parity.
- Validate changes against upstream tests and dedicated differential fixtures.
- Do not mechanically translate files or create a speculative Rust workspace before selecting a concrete first component.

## Consequences

This approach starts from a working, mature engine and reduces the need to recreate its public behavior from scratch. It also requires careful Python/Rust interoperability, upstream synchronization, serialization compatibility, and disciplined regression testing.

The decision does not yet select the first subsystem, Rust binding technology, crate layout, or long-term stable Ren'Py compatibility target.

## Evidence

- Upstream repository: https://github.com/renpy/renpy
- Fork baseline: `17004727c7f7f7fb48a3b010d60eeb3a20db01f9`
- Upstream instructions: root `AGENTS.md`
- Source survey: [Research 0001](../research/0001-script-front-end.md)
