from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def main() -> None:
    repo = Path(__file__).resolve().parents[2]
    builder = Path(os.environ["RENPY_BUILD_DIR"]).resolve()
    emsdk_dir = Path(os.environ["EMSDK_DIR"]).resolve()
    rust_source = repo / "ci" / "rust-integration" / "abi_probe.rs"

    if not (emsdk_dir / "emsdk").is_file():
        raise SystemExit(f"Emscripten SDK entry point not found: {emsdk_dir / 'emsdk'}")
    if not (emsdk_dir / "upstream" / "emscripten" / "emcc").is_file():
        raise SystemExit("Emscripten 5.0.2 compiler is not installed in the cached SDK directory.")

    sys.path.insert(0, str(builder))
    from renpybuild.context import Context
    from tasks.librenpy import build

    with tempfile.TemporaryDirectory(prefix="rustyren-web-wasm-librenpy-") as temporary:
        root = Path(temporary)
        cross = root / "tmp" / "cross.web-wasm"
        cross.parent.mkdir(parents=True, exist_ok=True)
        cross.symlink_to(emsdk_dir, target_is_directory=True)

        runtime = root / "runtime"
        runtime.mkdir()
        shutil.copy2(builder / "runtime" / "librenpy_inittab.c", runtime)

        renpy_src = root / "renpy" / "src"
        renpy_src.mkdir(parents=True)
        (renpy_src / "Setup").write_text("", encoding="utf-8")
        (renpy_src / "Python.h").write_text(
            "#include <stddef.h>\n"
            "struct _inittab { const char *name; void *(*initfunc)(void); };\n"
            "int PyImport_ExtendInittab(struct _inittab *);\n",
            encoding="utf-8",
        )

        extensions = root / "extensions"
        extensions.mkdir()
        (extensions / "Setup").write_text("", encoding="utf-8")

        brotli = root / "source" / "brotli"
        brotli.mkdir(parents=True)
        (brotli / "Setup").write_text("", encoding="utf-8")

        os.environ["RENPY_RUST_SOURCE"] = str(rust_source)
        os.environ["RENPY_RUST_TARGETS"] = "web/wasm"
        os.environ["EM_CACHE"] = os.environ["EMSCRIPTEN_CACHE"]

        context = Context("web", "wasm", root, argparse.Namespace())
        context.set_names("arch", "build", "librenpy")
        emscripten_pyx = context.install / "emscripten_pyx"
        emscripten_pyx.mkdir(parents=True, exist_ok=True)
        (emscripten_pyx / "Setup").write_text("", encoding="utf-8")
        context.env("EM_COMPILER_WRAPPER", "")
        context.env("EM_CACHE", os.environ["EM_CACHE"])
        context.env("CFLAGS", "-O2")
        context.env("CXXFLAGS", "-O2")

        (context.install / "lib").mkdir(parents=True, exist_ok=True)
        build(context)

        archive = context.install / "lib" / "librenpy.a"
        if not archive.is_file():
            raise SystemExit(f"Web librenpy task did not produce {archive}")

        emscripten_bin = Path(context.expand("{{ emscriptenbin }}"))
        emcc = emscripten_bin / "emcc"
        emar = emscripten_bin / "emar"

        members = subprocess.check_output([str(emar), "t", str(archive)], text=True).splitlines()
        expected = {"inittab.o", "rustyren_rust_probe.o"}
        if not expected.issubset(set(members)):
            raise SystemExit(f"Web archive members missing: expected {expected}, got {members}")

        link_main = root / "web_link_main.c"
        link_main.write_text(
            """
#include <stdint.h>
#include "Python.h"

extern uint32_t rustyren_c_wrapper(uint32_t);
void init_librenpy(void);

int PyImport_ExtendInittab(struct _inittab *entries)
{
    (void) entries;
    return 0;
}

int main(void)
{
    init_librenpy();

    if (rustyren_c_wrapper(41) != 42)
        return 1;

    if (rustyren_c_wrapper(UINT32_MAX) != 0)
        return 2;

    return 0;
}
""",
            encoding="utf-8",
        )

        javascript = root / "rustyren-web-wasm-probe.js"
        subprocess.run(
            [
                str(emcc),
                "-O2",
                "-sEXIT_RUNTIME=1",
                "-sENVIRONMENT=node",
                "-I",
                str(renpy_src),
                str(link_main),
                str(repo / "ci" / "rust-integration" / "abi_probe_wrapper.c"),
                "-Wl,--whole-archive",
                str(archive),
                "-Wl,--no-whole-archive",
                "-o",
                str(javascript),
            ],
            env=context.environ,
            check=True,
        )

        wasm = javascript.with_suffix(".wasm")
        if not wasm.is_file():
            raise SystemExit(f"Emscripten did not produce the expected WebAssembly module: {wasm}")

        file_output = subprocess.check_output(["file", str(wasm)], text=True)
        if "WebAssembly" not in file_output:
            raise SystemExit(f"Expected a WebAssembly module, got: {file_output}")

        node = shutil.which("node", path=context.environ.get("PATH"))
        if node is None:
            raise SystemExit("Node.js is not available in the Emscripten environment.")

        subprocess.run([node, str(javascript)], env=context.environ, check=True)

        print("PASS: Emscripten librenpy task archived the Rust object.")
        print("PASS: emcc linked the archive into a WebAssembly module.")
        print("PASS: Node.js executed the Rust/C ABI probe successfully.")


if __name__ == "__main__":
    main()
