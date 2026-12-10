# Research 0002: First Rust boundary candidates

**Status:** Candidate assessment; no migration boundary accepted yet  
**Upstream source commit:** `17004727c7f7f7fb48a3b010d60eeb3a20db01f9`  
**Fork baseline:** `master` after Phase 0 CI merge  
**Files inspected:** `renpy/astsupport.pyx`, `renpy/astsupport.pyi`, `renpy/ast.py`, `renpy/python.py`, `renpy/lexer.py`, `renpy/lexersupport.pyx`, `renpy/color.py`, `testcases/pytests/test_astsupport.py`, `testcases/pytests/test_lexer.py`, `setup.py`, `scripts/setuplib.py`, `pyproject.toml`, root `AGENTS.md`

## Verified observations

### Stable hash functions

`renpy/astsupport.pyx` implements `hash32` and `hash64` using FNV-1a.

- Both functions convert non-exact-`str` values with Python `str(s)`.
- They iterate Python Unicode code points, not UTF-8 bytes.
- Unsigned C integer arithmetic supplies modulo overflow at 32 or 64 bits.
- The exact offset bases and primes are part of the persisted behavior.
- The source comment explicitly identifies `.rpyc` and persistent files as consumers of stable hashes.

Direct call sites found in the inspected source:

- `renpy/ast.py`: `hash32` is used to populate expression hash metadata when no `PyExpr` hash is available.
- `renpy/ast.py`: `hash64` is used to look up and store hashed translation-seen identifiers.
- `renpy/python.py`: `hash64` is used for compile-cache keys when source is not already a `PyExpr`.
- `renpy/astsupport.pyx`: `hash32` is also used by `PyExpr` construction and `make_pyexpr`.

The hand-written `renpy/astsupport.pyi` declares both functions as accepting `Any` and returning `int`. Existing `testcases/pytests/test_astsupport.py` covers PyExpr pickling and strictness but does not directly test hash outputs.

### Other candidate boundaries

- `renpy/lexersupport.pyx` contains small helpers such as `match_whitespace`, but they are already native Cython functions. The more complex string matcher includes prefix, multiline, nested f-string, and source-position behavior.
- `renpy/color.py` is pure Python, but `Color` exposes a broad tuple-compatible API, multiple color-space conversions, arithmetic, normalization, and cached properties. Its behavior surface is materially larger.

### Build integration

- `pyproject.toml` deliberately leaves its PEP 517 `[build-system]` block commented out because build isolation makes Ren'Py's build too slow.
- `setup.py` registers `renpy.astsupport` through the custom Cython helper.
- `scripts/setuplib.py` turns the Cython queue into setuptools `Extension` objects and performs the custom native build.
- The current GitHub Actions native validation covers Ubuntu 26.04. It does not yet establish the full Linux/macOS/Windows packaging matrix.

## Candidate assessment

### Candidate A — `hash32` and `hash64` (recommended proof-of-integration)

This is a narrow, deterministic algorithmic boundary. It offers a useful first test of Rust-to-Python integration without changing AST classes, `.rpyc` schemas, or Python call sites, provided the public function names and signatures remain stable.

Required parity:

1. Preserve `str(s)` coercion for non-string inputs.
2. Iterate Unicode code points exactly as the current Cython code does; do not hash UTF-8 bytes.
3. Use wrapping multiplication modulo (2^{32}) and (2^{64}).
4. Preserve FNV-1a offsets, primes, return values, and public signatures.
5. Add golden vectors for empty, ASCII, BMP, non-BMP, and coercion inputs.
6. Add differential tests that compare Rust and Cython results.
7. Keep Cython available as a selectable fallback until parity is demonstrated on supported platforms.

This is not assumed to improve performance: the current implementation is already native Cython. Its value is a small, high-signal Rust integration and compatibility proof.

### Candidate B — `match_whitespace`

The function is small, but already native Cython and has limited value as a migration proof. Migrating the entire lexer helper module would be much riskier because string and f-string handling has significantly more complex behavior.

### Candidate C — `renpy.color.Color`

The module is pure Python, but the class's public behavior surface is broad and is likely to require a much larger parity suite. It is not the preferred first boundary.

## Unresolved build decision

No Rust integration approach is selected yet. Options to investigate include:

1. A separate Rust Python extension module built and bundled beside Cython modules.
2. A Rust static library linked into an existing extension and exposed through a small Cython wrapper.
3. Another minimal approach that fits Ren'Py's actual Linux, macOS, and Windows packaging flows.

Do not add a Cargo workspace, PyO3/maturin dependency, or platform-specific build assumptions until this is resolved. A single Ubuntu CI build is not sufficient evidence for a portable engine migration.

## Recommendation

Treat `hash32` / `hash64` as the leading candidate for the first Rust proof-of-integration, but do not begin implementation until a human maintainer confirms the boundary and the build integration plan.

If approved, the first implementation should be a reversible prototype: retain the Cython implementation, compare both implementations with golden and differential tests, and enable Rust only after supported-platform CI is in place.

## Current conclusion

No engine code, public API, AST schema, `.rpyc` format, or Cargo workspace has been changed. This note records a candidate, not an accepted migration decision.
