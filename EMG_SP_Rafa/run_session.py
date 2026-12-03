"""
run_session.py - process one recording session in one command
==============================================================

    .venv/bin/python EMG_SP_Rafa/run_session.py <session folder> [--no-figures]

<session folder> is a folder as the recording app writes it (RECORDING_CONVENTION.md), e.g.
data/sessions/maynard_2026-12-01_1612/ with EMG/, IMU/ and session.json.

Processing is the same hook the backend calls on POST /api/analyse (processing.py), so the output
is exactly what the app gets: <session>/ANALYSIS/results.json + fig_*.png, plus the IMU pipeline's
imu_results.json, imu_repetitions.csv and figures (IMU_SP_Lucas).
The terminal shows the takeaways, the warnings and the block the app reads (results.app).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
from emg_pipeline import analyse_baseline, is_session_folder  # noqa: E402


def run(folder, make_figures=True) -> dict:
    """Process a session folder like the backend does. Returns results.json."""
    folder = Path(folder)
    if not is_session_folder(folder):
        sys.exit(f"{folder} is not a session folder (no EMG/ subfolder, see RECORDING_CONVENTION.md)")
    if not make_figures:
        return analyse_baseline(folder, make_figures=False)
    sys.path.insert(0, str(REPO))
    from processing import process_session              # the backend's hook (POST /api/analyse)
    return process_session(folder)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Process a recording session folder.")
    ap.add_argument("folder", type=Path)
    ap.add_argument("--no-figures", action="store_true")
    args = ap.parse_args()

    res = run(args.folder, make_figures=not args.no_figures)
    print(f"Results: {args.folder / 'ANALYSIS' / 'results.json'}")
    print("\nTakeaways:", *[f"  - {t}" for t in res["takeaways"]], sep="\n")
    if res["summary"]["quality"]["warnings"]:
        print("Warnings:", *[f"  - {w}" for w in res["summary"]["quality"]["warnings"]], sep="\n")
    print("\nFor the app (results.json -> \"app\"):")
    print(json.dumps(res["app"], indent=2, ensure_ascii=False))
