#!/usr/bin/env python3
"""Benchmark Ren'Py logical-line scanning on the in-memory test-game corpus.

This is a diagnostic baseline, not a performance gate. Source files are read
before timing so filesystem latency does not dominate the scanner measurement.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "testcases" / "game"

# Running this file directly puts ci/benchmarks on sys.path, not the repository
# root. Add the root explicitly so the in-tree Ren'Py package is importable.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
REPEATS = 7


def main() -> None:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

    import renpy

    renpy.import_all()

    from renpy.lexer import list_logical_lines

    paths = sorted(
        path
        for path in GAME.rglob("*")
        if path.is_file() and (path.suffix == ".rpy" or path.name.endswith("_ren.py"))
    )
    if not paths:
        raise SystemExit(f"No Ren'Py script files found under {GAME}")

    corpus = [
        (str(path), path.read_text(encoding="utf-8"))
        for path in paths
    ]
    corpus_bytes = sum(len(text.encode("utf-8")) for _, text in corpus)

    # Warm imports, caches, and the interpreter before collecting samples.
    for filename, source in corpus:
        list_logical_lines(filename, source)

    samples = []
    output_digest = None
    output_lines = 0

    for _ in range(REPEATS):
        started = time.perf_counter()
        digest = hashlib.sha256()
        line_count = 0

        for filename, source in corpus:
            lines = list_logical_lines(filename, source)
            line_count += len(lines)
            digest.update(repr(lines).encode("utf-8"))

        elapsed = time.perf_counter() - started
        samples.append(elapsed)
        current_digest = digest.hexdigest()

        if output_digest is not None and current_digest != output_digest:
            raise AssertionError("Logical-line output changed between benchmark passes.")

        output_digest = current_digest
        output_lines = line_count

    median_seconds = statistics.median(samples)
    metadata = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "files": len(corpus),
        "source_bytes_utf8": corpus_bytes,
        "logical_lines_per_pass": output_lines,
        "repeats": REPEATS,
        "median_seconds_per_pass": round(median_seconds, 6),
        "median_ns_per_source_byte": round(median_seconds * 1_000_000_000 / max(corpus_bytes, 1), 3),
        "median_source_bytes_per_second": round(corpus_bytes / max(median_seconds, 1e-12), 2),
        "output_digest": output_digest,
        "backend": "Python list_logical_lines baseline",
    }

    output_dir = Path(
        os.environ.get(
            "RENPY_LOGICAL_LINES_BENCHMARK_OUTPUT",
            ROOT / "tmp" / "renpy-logical-lines-benchmark",
        )
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "benchmark.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    summary = [
        "Ren'Py logical-line scanner benchmark",
        f"Python: {metadata['python']}",
        f"Platform: {metadata['platform']}",
        f"Files: {metadata['files']}",
        f"UTF-8 source bytes: {metadata['source_bytes_utf8']}",
        f"Logical lines per pass: {metadata['logical_lines_per_pass']}",
        f"Repeats: {metadata['repeats']}",
        f"Median seconds/pass: {metadata['median_seconds_per_pass']:.6f}",
        f"Median ns/source byte: {metadata['median_ns_per_source_byte']:.3f}",
        f"Median source bytes/second: {metadata['median_source_bytes_per_second']:.2f}",
        f"Output digest: {metadata['output_digest']}",
    ]
    summary_text = "\n".join(summary) + "\n"
    (output_dir / "benchmark.txt").write_text(summary_text, encoding="utf-8")
    print(summary_text, end="")
    print(f"Benchmark artifacts: {output_dir}")


if __name__ == "__main__":
    main()
