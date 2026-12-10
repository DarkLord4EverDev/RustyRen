# RustyRen migration instructions

These instructions extend the upstream Ren'Py `/AGENTS.md`; they do not replace it. Follow both. If a migration instruction conflicts with an upstream compatibility or contribution rule, preserve upstream behavior and document the conflict before proceeding.

## Project goal

RustyRen is an incremental Rust migration of the original Ren'Py engine. Work in this fork must preserve the upstream implementation as the behavioral baseline while introducing Rust behind narrow, reversible boundaries.

## Non-negotiable rules

- Do not replace or rewrite the root upstream `AGENTS.md`.
- Preserve upstream source history, attribution, copyright notices, and license headers.
- Do not make broad mechanical Python-to-Rust translations.
- Do not change Ren'Py behavior merely to make a Rust API easier.
- Do not remove Python implementations or fallback paths until parity is demonstrated.
- Do not create a Cargo workspace until a concrete first Rust component and its boundary are understood.
- Every migration proposal must identify affected upstream modules, callers, tests, serialization/persistence concerns, and fallback behavior.
- Keep migration-only docs under `docs/rustyren/`; keep upstream documentation in its existing locations.
- Do not claim the engine builds or tests pass until the user or CI has actually run the commands.

## Migration workflow

1. Read root `AGENTS.md` and relevant upstream documentation.
2. Record the exact upstream base commit being studied.
3. Trace the behavior through implementation, callers, tests, and data formats.
4. Define observable compatibility requirements and fixtures.
5. Propose the smallest viable Rust boundary.
6. Keep the original Python path available.
7. Implement only after the boundary is accepted and the baseline can be reproduced.
8. Run focused tests, then broader tests when practical; record exact commands and outcomes.

## AI-assisted work

Ren'Py's contribution policy requires a human to understand changes, affected code, and copyright implications. AI-generated code is not a substitute for that review. Keep changes small enough for meaningful human review, explain them clearly, and do not prepare an upstream pull request for unreviewed work.
