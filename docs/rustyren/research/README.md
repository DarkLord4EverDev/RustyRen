# RustyRen migration research

Research notes must identify the upstream commit examined and distinguish verified facts from hypotheses. Trace source, callers, tests, and compatibility consequences. Do not present a proposed migration boundary as accepted until its risks and fallback are understood.


## Current assessments

- [0002: First Rust boundary candidates](0002-first-rust-boundary.md) compares stable FNV hashing, lexer helpers, and color operations. It recommends the hash functions as the first proof-of-integration candidate.
- [0003: Rust build integration](0003-rust-build-integration.md) records the human-approved order: solve cross-platform build and packaging integration first, optimize CI, then implement the FNV compatibility prototype.
- [0004: Ren'Py build integration design](0004-renpy-build-integration-design.md) maps the actual release-builder task graph and proposes adding a per-target Rust object to the existing `librenpy.a` archive. It awaits approval before patching the builder.
