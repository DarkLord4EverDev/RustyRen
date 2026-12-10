#!/usr/bin/env python3
"""Compare the opt-in Rust FNV backend with Ren'Py's original Cython loops.

This is a diagnostic benchmark, not a pass/fail performance gate. Both paths
hash the same Unicode code points and perform the same Python-call boundary.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import timeit

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CASES = (
    ("empty", ""),
    ("short-ascii-expression", "x + 1"),
    ("medium-ascii-expression", "renpy.store.score = renpy.store.score + 1"),
    ("long-ascii-expression", "result = " + " + ".join(f"item_{i}" for i in range(64))),
    ("bmp-unicode", 'label café: "café"'),
    ("non-bmp-unicode", 'label emoji: "😀"'),
)


def benchmark(function, value: str, loops: int, repeats: int = 7) -> float:
    """Return the median nanoseconds per call after a small warm-up."""

    for _ in range(100):
        function(value)

    samples = timeit.repeat(lambda: function(value), number=loops, repeat=repeats)
    return statistics.median(samples) * 1_000_000_000 / loops


def main() -> None:
    from renpy.astsupport import (
        _hash32_cython,
        _hash64_cython,
        _rust_hash_backend_enabled,
        hash32,
        hash64,
    )

    if not _rust_hash_backend_enabled():
        raise SystemExit("Rust hash backend is not enabled in this native extension build.")

    rustc = subprocess.check_output(["rustc", "--version"], text=True).strip()
    results = []

    for label, value in CASES:
        loops = max(2_000, min(50_000, 500_000 // max(1, len(value))))

        for bits, cython_function, rust_function in (
            (32, _hash32_cython, hash32),
            (64, _hash64_cython, hash64),
        ):
            expected = cython_function(value)
            actual = rust_function(value)

            if actual != expected:
                raise AssertionError(f"{label}: {bits}-bit Rust/Cython hash mismatch")

            cython_ns = benchmark(cython_function, value, loops)
            rust_ns = benchmark(rust_function, value, loops)
            speedup = cython_ns / rust_ns

            results.append(
                {
                    "case": label,
                    "length": len(value),
                    "bits": bits,
                    "loops_per_repeat": loops,
                    "cython_ns_per_call": round(cython_ns, 2),
                    "rust_ns_per_call": round(rust_ns, 2),
                    "rust_speedup": round(speedup, 4),
                }
            )

    output_dir = Path(os.environ.get("RENPY_HASH_BENCHMARK_OUTPUT", ROOT / "tmp" / "renpy-hash-benchmark"))
    output_dir.mkdir(parents=True, exist_ok=True)

    metadata = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "rustc": rustc,
        "backend": "Rust FNV-1a (Cython baseline retained)",
        "repeats": 7,
        "results": results,
    }

    (output_dir / "benchmark.json").write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )

    lines = [
        "Ren'Py FNV hash backend benchmark",
        f"Python: {metadata['python']}",
        f"Platform: {metadata['platform']}",
        f"Rust: {rustc}",
        "",
        "| Case | Bits | Length | Cython ns/call | Rust ns/call | Rust speedup |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    for item in results:
        lines.append(
            f"| {item['case']} | {item['bits']} | {item['length']} | "
            f"{item['cython_ns_per_call']:.2f} | {item['rust_ns_per_call']:.2f} | "
            f"{item['rust_speedup']:.3f}x |"
        )

    summary = "\n".join(lines) + "\n"
    (output_dir / "benchmark.md").write_text(summary, encoding="utf-8")
    print(summary, end="")
    print(f"Benchmark artifacts: {output_dir}")


if __name__ == "__main__":
    main()
