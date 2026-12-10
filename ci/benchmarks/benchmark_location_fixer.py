#!/usr/bin/env python3
"""Compare the Rust AST location fixer with the retained Python implementation."""

from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SOURCES = (
    (
        "small-expression",
        "(left + right) * call(value, option=[1, 2])",
        "eval",
        False,
    ),
    (
        "function-body",
        (
            "def calculate(left, right):\n"
            "    total = call(left + right, [1, 2, 3])\n"
            "    if total:\n"
            "        return wrap(total, option={'left': left, 'right': right})\n"
            "    return None\n"
        ),
        "exec",
        True,
    ),
    (
        "nested-calls",
        "result = " + "wrap(" * 16 + "value" + ")" * 16,
        "exec",
        False,
    ),
)

LINE_DELTA = 7
FIRST_COLUMN_DELTA = 4
REST_COLUMN_DELTA = 2
TREES_PER_SAMPLE = 250
REPEATS = 7


def make_tree(source: str, mode: str, remove_locations: bool) -> ast.AST:
    tree = ast.parse(source, mode=mode)

    if remove_locations:
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id in ("right", "left"):
                del node.lineno
                del node.col_offset

            if isinstance(node, (ast.Call, ast.List)):
                for attribute in ("end_lineno", "end_col_offset"):
                    if hasattr(node, attribute):
                        delattr(node, attribute)

    return tree


def fix_with_python(tree: ast.AST, fixer_type) -> None:
    fixer = fixer_type.__new__(fixer_type)
    fixer.line_delta = LINE_DELTA
    fixer.first_line_col_delta = FIRST_COLUMN_DELTA
    fixer.rest_line_col_delta = REST_COLUMN_DELTA
    fixer.fix(tree, 1 + LINE_DELTA, FIRST_COLUMN_DELTA)


def measure(source: str, mode: str, remove_locations: bool, fixer_type, rust: bool) -> float:
    samples = []

    for _ in range(REPEATS):
        trees = [
            make_tree(source, mode, remove_locations)
            for _ in range(TREES_PER_SAMPLE)
        ]

        start = time.perf_counter()

        if rust:
            for tree in trees:
                fixer_type(tree, LINE_DELTA, FIRST_COLUMN_DELTA, REST_COLUMN_DELTA)
        else:
            for tree in trees:
                fix_with_python(tree, fixer_type)

        elapsed = time.perf_counter() - start
        samples.append(elapsed * 1_000_000_000 / TREES_PER_SAMPLE)

    return statistics.median(samples)


def main() -> None:
    import renpy

    # Match the pytest conftest startup path before importing engine modules.
    renpy.import_all()

    from renpy.astsupport import _rust_hash_backend_enabled
    from renpy.python import LocationFixer

    if not _rust_hash_backend_enabled():
        raise SystemExit("Rust backend is not enabled in this native extension build.")

    results = []

    for label, source, mode, remove_locations in SOURCES:
        rust_tree = make_tree(source, mode, remove_locations)
        python_tree = make_tree(source, mode, remove_locations)

        LocationFixer(rust_tree, LINE_DELTA, FIRST_COLUMN_DELTA, REST_COLUMN_DELTA)
        fix_with_python(python_tree, LocationFixer)

        rust_dump = ast.dump(rust_tree, include_attributes=True)
        python_dump = ast.dump(python_tree, include_attributes=True)

        if rust_dump != python_dump:
            raise AssertionError(f"{label}: Rust/Python AST location mismatch")

        python_ns = measure(source, mode, remove_locations, LocationFixer, rust=False)
        rust_ns = measure(source, mode, remove_locations, LocationFixer, rust=True)

        results.append(
            {
                "case": label,
                "mode": mode,
                "missing_locations": remove_locations,
                "trees_per_sample": TREES_PER_SAMPLE,
                "repeats": REPEATS,
                "python_ns_per_tree": round(python_ns, 2),
                "rust_ns_per_tree": round(rust_ns, 2),
                "rust_speedup": round(python_ns / rust_ns, 4),
            }
        )

    output_dir = Path(
        os.environ.get(
            "RENPY_LOCATION_FIXER_BENCHMARK_OUTPUT",
            ROOT / "tmp" / "renpy-location-fixer-benchmark",
        )
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    metadata = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "rustc": subprocess.check_output(["rustc", "--version"], text=True).strip(),
        "backend": "Rust CPython C-API traversal vs retained Python recursion",
        "results": results,
    }

    (output_dir / "benchmark.json").write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )

    lines = [
        "Ren'Py LocationFixer benchmark",
        f"Python: {metadata['python']}",
        f"Platform: {metadata['platform']}",
        f"Rust: {metadata['rustc']}",
        "",
        "| Case | Mode | Missing locations | Python ns/tree | Rust ns/tree | Rust speedup |",
        "|---|---|---:|---:|---:|---:|",
    ]

    for item in results:
        lines.append(
            f"| {item['case']} | {item['mode']} | {item['missing_locations']} | "
            f"{item['python_ns_per_tree']:.2f} | {item['rust_ns_per_tree']:.2f} | "
            f"{item['rust_speedup']:.3f}x |"
        )

    summary = "\n".join(lines) + "\n"
    (output_dir / "benchmark.md").write_text(summary, encoding="utf-8")
    print(summary, end="")
    print(f"Benchmark artifacts: {output_dir}")


if __name__ == "__main__":
    main()
