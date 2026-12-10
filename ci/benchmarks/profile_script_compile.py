#!/usr/bin/env python3
"""Profile a cold Ren'Py script compilation using the repository's test game.

This is a diagnostic baseline, not a performance gate. It profiles the actual
Ren'Py bootstrap/compile/lint path after native extensions have been built.
"""

from __future__ import annotations

import cProfile
import os
from pathlib import Path
import platform
import pstats
import runpy
import sys
import time


ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "testcases" / "game"


def main() -> None:
    output_dir = Path(os.environ.get("RENPY_PROFILE_OUTPUT", ROOT / "tmp" / "renpy-profile"))
    output_dir.mkdir(parents=True, exist_ok=True)

    profile_path = output_dir / "script-compile.prof"
    summary_path = output_dir / "script-compile.txt"

    script_files = sorted(GAME.rglob("*.rpy"))
    corpus_bytes = sum(path.stat().st_size for path in script_files)

    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

    script_path = ROOT / "renpy.py"
    sys.argv = [str(script_path), "--compile", str(GAME), "lint"]

    profiler = cProfile.Profile()
    started = time.perf_counter()

    try:
        profiler.enable()
        try:
            # runpy installs a temporary __main__ module for renpy.py. Ren'Py
            # expects path_to_gamedir and the other launcher hooks on that
            # module, which the cProfile command-line runner does not provide.
            runpy.run_path(str(script_path), run_name="__main__")
        except SystemExit as exc:
            if exc.code not in (None, 0):
                raise
    finally:
        profiler.disable()
        profiler.dump_stats(str(profile_path))

    elapsed = time.perf_counter() - started
    stats = pstats.Stats(str(profile_path))
    rows = []

    for (filename, line, function), (_primitive, calls, total, cumulative, _callers) in stats.stats.items():
        normalized = filename.replace("\\", "/")
        if "/renpy/" not in normalized and not normalized.endswith("/renpy.py"):
            continue

        try:
            display_name = str(Path(filename).resolve().relative_to(ROOT))
        except ValueError:
            display_name = filename

        rows.append((cumulative, total, calls, display_name, line, function))

    rows.sort(reverse=True)

    summary = [
        "Ren'Py script compilation profile",
        f"Python: {sys.version.split()[0]}",
        f"Platform: {platform.platform()}",
        f"Wall time: {elapsed:.3f} seconds",
        f"Script files: {len(script_files)}",
        f"Script source bytes: {corpus_bytes}",
        "Command: renpy.py --compile testcases/game lint",
        "",
        "Top Ren'Py Python functions by cumulative time:",
    ]

    for cumulative, total, calls, filename, line, function in rows[:30]:
        summary.append(
            f"{cumulative:9.4f}s cumulative  {total:9.4f}s self  "
            f"{calls:8d} calls  {filename}:{line} ({function})"
        )

    summary_text = "\n".join(summary) + "\n"
    summary_path.write_text(summary_text, encoding="utf-8")
    print(summary_text, end="")
    print(f"Profile data: {profile_path}")


if __name__ == "__main__":
    main()
