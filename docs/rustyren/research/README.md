# RustyRen migration research

Research notes must identify the upstream commit examined and distinguish verified facts from hypotheses. Trace source, callers, tests, and compatibility consequences. Do not present a proposed migration boundary as accepted until its risks and fallback are understood.


## Current assessments

- [0002: First Rust boundary candidates](0002-first-rust-boundary.md) compares stable FNV hashing, lexer helpers, and color operations. It recommends the hash functions as the first proof-of-integration candidate, pending human approval and a portable build plan.
