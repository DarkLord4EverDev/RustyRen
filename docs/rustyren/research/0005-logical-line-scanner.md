# Research 0005: logical-line scanner boundary

**Status:** Baseline and compatibility investigation; no Rust boundary accepted yet  
**Upstream source baseline:** `17004727c7f7f7fb48a3b010d60eeb3a20db01f9`  
**Fork baseline commit:** `c629e8f75746000b17cd76ee9f2c232e06c9a599`  
**Files inspected:** `renpy/lexer.py`, `renpy/lexersupport.pyx`, `renpy/parser.py`, `testcases/pytests/test_lexer.py`, `testcases/pytests/test_parser.py`, `ci/benchmarks/profile_script_compile.py`

## Profile motivation

The representative `testcases/game` cold script-compilation profile recorded 116 calls to `renpy.lexer.list_logical_lines`, with 0.2040 seconds cumulative time and 0.1436 seconds self time. This is a better candidate for investigation than the rejected Rust `LocationFixer.fix` experiment, which was 20–26% slower than Python.

The profile is diagnostic and machine-dependent. It identifies a candidate, not a guaranteed speedup.

## Current function responsibilities

`list_logical_lines(filename, filedata=None, linenumber=1)` currently combines several layers:

1. Mutates the module-level `original_filename`, then derives an elided filename and munging prefix.
2. Builds a string-munging callback and reads source either from `filedata` or the filesystem.
3. Converts `_ren.py` input through `ren_py_to_rpy`.
4. Adds sentinel newlines and skips an optional Unicode BOM.
5. Scans the complete Unicode string, maintaining physical and logical line numbers, physical-line start offsets, output fragments, and an open-parenthesis stack.
6. Delegates token recognition to Cython helpers in `renpy.lexersupport`: `match_whitespace`, `match_logical_word`, `match_string`, and `match_operator`.
7. Applies filename/string munging, strips comments, joins fragments, and creates the output `(filename, line, text)` tuples.
8. Raises `ParseError` for unterminated strings, unmatched or mismatched parentheses, invalid line continuations, and disallowed control characters.

The scanner's observable contract includes exact output text, tuple ordering, physical line numbers, filename munging, and the precise `ParseError` fields and source text. The `_ren.py` transform and string munging are not part of a safe first Rust boundary.

## Call path

`renpy.parser` imports `list_logical_lines` and calls it while parsing script files, passing both the filename and optional in-memory file data. The returned triples feed logical-line grouping and then the parser. Changes therefore affect parsing, linting, compilation, and user-visible syntax diagnostics.

## Existing native helpers

`renpy.lexersupport.pyx` already implements whitespace, logical-word, operator, and string matching in Cython using CPython's compact Unicode access macros. In particular, `match_string` contains the nested f-string, format-specifier, escaped-character, and newline logic. Reimplementing it casually in Rust risks subtle parser incompatibilities.

A Rust scanner that calls each helper through Python/FFI may simply replace Python-loop overhead with repeated boundary crossings. A Rust implementation that reimplements the helpers must prove exact behavior for Unicode identifiers, prefixes, nested f-strings, comments inside f-strings, and escaped newlines. Benchmarking must decide whether either approach is worthwhile.

## Proposed experiment sequence

1. Add focused baseline tests for exact logical-line tuples and error metadata before changing implementation.
2. Add a repeatable native-CI benchmark over the in-memory `testcases/game` script corpus. Exclude filesystem read time from the timed region, but retain filename handling, `_ren.py` conversion, and munging in the end-to-end measurement.
3. Profile the benchmark and separate scanner cost from existing Cython matcher calls and preprocessing.
4. Prototype only a narrow scanning core behind an opt-in backend. Keep the Python scanner authoritative and available as fallback.
5. Differentially compare all output tuples and error type/message/location/source text across the corpus and adversarial fixtures.
6. Retain the Rust path only if it produces a repeatable material speedup on representative workloads without increasing compatibility risk.

## Initial compatibility fixture inventory

- Blank lines, comments, indentation, and CRLF/CR normalization.
- Parenthesized logical lines spanning multiple physical lines.
- Explicit backslash-newline continuation.
- Single, double, triple-quoted, raw, byte, and formatted strings.
- Nested f-strings, escaped braces, format specifications, and comments inside f-string expressions.
- Unicode identifiers and strings containing `__` that trigger Ren'Py string munging.
- `_ren.py` conversion and preservation of source line numbers.
- Unterminated strings, unmatched closing parentheses, mismatched pairs, unclosed opening parentheses, invalid continuations, tabs, and other control characters.
- Non-default initial `linenumber` values and filenames requiring munging/elision.

## Decision

The next work is characterization and measurement, not a wholesale lexer rewrite. No Rust implementation boundary is approved by this note. Keep all existing Python and Cython behavior unchanged until the benchmark and differential tests establish a small, profitable boundary.
