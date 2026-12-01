#!/usr/bin/env python3
"""Run every data-collection script, then build the inventory and SOURCES.md."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils import append_log, now_ist_str  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable
SCRIPTS = [
    "collect_yfinance.py",
    "collect_boc.py",
    "collect_wowa.py",
    "collect_smartcentres.py",
    "extract_smartcentres_fundamentals.py",
    "build_inventory.py",
]


def main() -> int:
    append_log(f"run_collection.py starting with {PYTHON}")
    overall = 0
    for script in SCRIPTS:
        path = Path(__file__).resolve().parent / script
        append_log(f"Running {script}")
        result = subprocess.run([PYTHON, str(path)], cwd=str(ROOT))
        if result.returncode != 0:
            append_log(f"{script} exited with {result.returncode}", "ERROR")
            overall = result.returncode
        else:
            append_log(f"{script} completed successfully")
    append_log(f"run_collection.py finished at {now_ist_str()} with overall status {overall}")
    return overall


if __name__ == "__main__":
    raise SystemExit(main())
