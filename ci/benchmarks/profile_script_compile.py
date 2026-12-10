#!/usr/bin/env python3
"""Profile a cold Ren'Py script compilation using the repository's test game.

This is a diagnostic baseline, not a performance gate. It profiles the actual
Ren'Py bootstrap/compile/lint path after native extensions have been built.
"""

from __future__ import annotations

import os
from pathlib import Path
import platform
import pstats
import subprocess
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

    env = os.environ.copy()
    env.setdefault("SDL_VIDEODRIVER", "dummy")
    env.setdefault("SDL_AUDIODRIVER", "dummy")

    command = [
        sys.executable,
        "-m",
        "cProfile",
        "-o",
        str(profile_path),
        str(ROOT / "renpy.py"),
        "--compile",
        str(GAME),
        "lint",
    ]

    started = time.perf_counter()
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    elapsed = time.perf_counter() - started

    if result.returncode:
        sys.stderr.write(result.stdout[-12000:])
        sys.stderr.write(result.stderr[-12000:])
        raise SystemExit(f"Ren'Py compile/lint profiling command failed: {result.returncode}")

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
