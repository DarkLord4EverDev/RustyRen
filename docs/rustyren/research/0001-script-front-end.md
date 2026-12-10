# Research 0001: Ren'Py script front end

**Status:** Initial source survey  
**Upstream commit:** `17004727c7f7f7fb48a3b010d60eeb3a20db01f9`  
**Files inspected:** `renpy/lexer.py`, `renpy/parser.py`, `renpy/ast.py`, `renpy/script.py`, `renpy/execution.py`, `testcases/pytests/test_parser.py`, `setup.py`

## Verified observations

1. `renpy/lexer.py` owns logical-line processing and the lexer-facing API. It imports `PyExpr`, `make_pyexpr`, and compiled matching helpers from `renpy.astsupport` and `renpy.lexersupport`.
2. `renpy/parser.py` imports the lexer API, Ren'Py AST module, expression wrapper `PyExpr`, and parameter helpers. It constructs Ren'Py AST nodes for statements.
3. `renpy/ast.py` defines statement nodes. The upstream agent guide explicitly warns that AST classes are persisted in compiled `.rpyc` files.
4. `renpy/script.py` discovers and loads script files, manages analysis/compression, and serializes compiled script state.
5. `renpy/execution.py` manages runtime contexts that execute AST nodes.
6. `renpy/python.py` supplies Python store behavior, execution support, and rollback-related rewriting.
7. `setup.py` compiles `renpy.astsupport` and `renpy.lexersupport` as native extensions along with many other modules.
8. Existing parser tests are under `testcases/pytests/test_parser.py`; the project configures pytest to use `testcases/pytests`.

## Dependency sketch

```text
.rpy source
   |
   v
renpy.lexer  ----> renpy.astsupport / renpy.lexersupport (native helpers)
   |
   v
renpy.parser ----> Python expression wrappers + renpy.ast nodes
                         |
                         v
                    renpy.script
                         |
                         v
                  renpy.execution
                         |
                         v
                   game runtime
```

This is a high-level map, not a complete call graph. The parser also has many statement-specific dependencies and participates in translation, analysis, linting, compilation, and error reporting.

## Migration implications

- Replacing the parser or AST first would be high risk: parser output feeds runtime execution and persisted `.rpyc` state.
- Python expressions are embedded in Ren'Py scripts; a Rust parser cannot assume all expressions can be evaluated by a Rust expression engine.
- Source locations and exact parse-error behavior are user-visible compatibility surfaces.
- Existing compiled helpers mean even the lexer is not a pure-Python leaf.
- A first Rust experiment should target a narrowly specified, deterministic component with a stable input/output contract and differential fixtures, not replace the complete parser.

## Open research

- Trace all lexer helper calls and the behavior implemented in the Cython modules.
- Inventory parser test coverage and identify gaps suitable for golden fixtures.
- Map AST serialization and backward-compatibility requirements.
- Determine whether any lexer subroutine can be extracted without changing global parser state or source-location semantics.
- Identify the project's supported Python ABI and how native modules are loaded in development.

## Current conclusion

The script front end is a promising research area because it is foundational and testable, but there is not enough evidence yet to select it as the first Rust subsystem. No implementation boundary is accepted by this note.
