# Research 0004: Integrating Rust into the official Ren'Py archive builder

**Status:** Build-system design proposal; awaiting human approval before patching the builder  
**Ren'Py baseline:** `17004727c7f7f7fb48a3b010d60eeb3a20db01f9`  
**renpy-build baseline:** `renpy/renpy-build@6916f3b9b8fec1d71de0ea90f8ce4e956b65fec8`

## Findings

The CI probe established that a dependency-free `no_std` Rust object can be archived beside C objects and that the Rust compiler can emit object files for every target in the official build matrix. The remaining question is how to make the official `renpy-build` task graph produce and include that object.

The current release builder provides a narrow integration point:

1. `renpybuild.__main__.build()` iterates the task registry in import order, then iterates the platform/architecture pairs.
2. `tasks/__init__.py` imports each task module in the order it should run.
3. `tasks/librenpy.py` registers `build` as an `arch` task for all platforms. It reads the generated Setup files, compiles the listed C/C++ sources into objects, adds `inittab.o`, and archives the object list into `librenpy.a`.
4. `renpy-build` configures the correct archive tool through `AR`: LLVM's `llvm-ar` for native, Windows, Android, macOS, and iOS builds; Emscripten's `emar` for web. macOS and iOS use Darwin archive format.

This means a Rust task can run immediately before `librenpy.build`, compile one target-specific object, and place it in the per-platform install directory. The `librenpy.build` task can append that object to its existing archive list. No extra Python extension or shared Rust runtime is required.

## Proposed task integration

### 1. Add a Rust build task before librenpy

Add `tasks/rust.py` and import it in `tasks/__init__.py` immediately before `librenpy`.

The task should be:

- `kind="arch"` so it runs once for each platform/architecture pair.
- `platforms="all"` so web/WASM is not silently excluded.
- ordered before `tasks.librenpy.build`.
- deterministic and idempotent, with a target-specific output under `{{ install }}/lib/`.

The task compiles a Rust source file to an object file using `rustc --crate-type lib --emit=obj`, `--target`, and `-C panic=abort`. It then copies the object to a stable path such as `{{ install }}/lib/rustyren_astsupport.o`.

### 2. Add the object to librenpy.a

Modify `tasks/librenpy.py` so the existing `objects` list includes the Rust object if it exists. The object must be passed to the existing `AR` command, not nested as a separate archive.

The Python module name and Cython extension remain unchanged. The Cython-generated C source owns Python object conversion and calls the Rust function through a narrow C ABI.

### 3. Use explicit Rust target triples

Do not reuse `host_platform` directly. The release builder's compiler triples are not always Rust target triples. Use an explicit mapping:

| renpy-build platform | renpy-build arch | Rust target |
| --- | --- | --- |
| linux | x86_64 | `x86_64-unknown-linux-gnu` |
| linux | aarch64 | `aarch64-unknown-linux-gnu` |
| windows | x86_64 | `x86_64-pc-windows-gnu` |
| mac | x86_64 | `x86_64-apple-darwin` |
| mac | arm64 | `aarch64-apple-darwin` |
| android | x86_64 | `x86_64-linux-android` |
| android | arm64_v8a | `aarch64-linux-android` |
| android | armeabi_v7a | `armv7-linux-androideabi` |
| ios | arm64 | `aarch64-apple-ios` |
| ios | sim-x86_64 | `x86_64-apple-ios` |
| ios | sim-arm64 | `aarch64-apple-ios-sim` |
| web | wasm | `wasm32-unknown-emscripten` |

This mapping matches the target triples that passed the CI object-generation probe.

### 4. Provision Rust without bloating each build

The current `renpy-build/prepare.sh` installs Ubuntu packages, LLVM 22, Python tooling, and uv; it does not install Rust.

Proposed policy:

- Pin one Rust toolchain version in the RustyRen build configuration (the probe currently runs Rust 1.100.1).
- Install the host Rust toolchain once during build preparation.
- Add only the target standard library needed by the selected platform/architecture, checking whether it is already installed first.
- Do not run `rustup target add` unconditionally for every build.
- In GitHub Actions, cache target standard-library directories by Rust version and target triple. The probe now skips `rustup target add` when the matching cache is restored.
- Keep Rust dependency-free for the initial FNV component; no Cargo registry downloads are needed.

The builder's `build.sh` must expose the installed Rust toolchain on `PATH` for task subprocesses. The production implementation should fail with a clear prerequisite error if the pinned compiler is unavailable; it must not silently omit the Rust object.

## Compatibility and fallback policy

- Preserve the current Cython implementation as the authoritative fallback until the Rust object is built and linked on all required targets.
- Do not change `renpy.astsupport` imports or Python APIs in this integration phase.
- The first production Rust function must use a C ABI and no Rust standard-library runtime.
- For web/WASM, the current builder uses Emscripten's `emar`; the probe has only proven Rust object generation, not an Emscripten archive/link. The Rust task must be tested with the actual `emar` path before the web target can switch away from Cython.
- macOS/iOS use Darwin archive mode; those archive commands must be tested with the Rust Mach-O object, not assumed to behave like ELF.
- Android and Windows need archive/symbol verification with the actual target toolchain.
- No claim of game compatibility is permitted until a packaged Ren'Py runtime loads and executes the Rust-backed function.

## Proposed validation sequence

1. Create a pinned CI fixture that checks out `renpy-build@6916f3b9b8fec1d71de0ea90f8ce4e956b65fec8`, applies a small RustyRen patch, and runs the actual `librenpy.build` task with a synthetic Setup file and Rust ABI probe.
2. Verify the resulting `librenpy.a` contains the Rust symbol with the builder's actual archive tool.
3. Run representative archive tests for Linux, Android, Windows, Apple/Darwin, and Emscripten/WASM.
4. Verify the task order and per-platform install path are correct for the full task graph.
5. Only then add the real FNV implementation and Cython wrapper.

This fixture should not run the full multi-platform Ren'Py release build on every pull request. It should reuse the existing target-specific Rust caches and run the full release build only on scheduled/manual/release workflows.

## Decision requested

Approve or reject this integration approach:

- Add a small Rust task to the official builder's task graph before `librenpy.build`.
- Have that task compile a target-specific `no_std` object and place it in the platform install directory.
- Append the object to the existing `librenpy.a` archive.
- Pin the Rust toolchain and install target libraries lazily, with CI caches.
- Keep Cython as fallback until cross-target archive/link and packaged-runtime tests pass.

No patch to `renpy-build`, no Cargo workspace, and no engine Rust source has been added in this research step.
