"""
imu_reps.py - the bridge from the IMU pipeline (IMU_SP_Lucas) to the EMG pipeline
==================================================================================

Pipeline order: recording -> IMU SP -> EMG SP. run_imu_pipeline() runs Lucas's IMU pipeline
(IMU_SP_Lucas/imu_pipeline.py: run_pipeline) on the session and reads its rep table, so the EMG can be
measured inside the IMU's reps.

Written by the IMU pipeline into <session>/ANALYSIS/:
    imu_results.json          per recording and wrist: reps, speeds, fatigue, left-right asymmetry
    imu_repetitions.csv       one row per rep per wrist (used here, see below)
    fig_<Set>_<side>_<recording>.png, fig_imu_left_right_comparison.png   Lucas's figures

Columns of imu_repetitions.csv used by the EMG pipeline (times on the shared time_ms clock, the same clock
as the EMG files of that recording):
    recording_id, side, rep
    start_ms, lift_end_ms, end_ms    rep start, top of the curl, rep end
    duration_s, lift_s               whole rep, lifting phase
    lift_angle_deg                   forearm rotation while lifting = range of motion (degrees)
    peak_lift_angular_speed          highest wrist rotation speed while lifting (deg/s)
    mean_lift_angular_speed          mean wrist rotation speed while lifting (deg/s)
"""

from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

import pandas as pd

REPS_FILE = "imu_repetitions.csv"
RESULTS_FILE = "imu_results.json"
COLUMNS = {   # imu_repetitions.csv column -> name used in emg_pipeline
    "start_ms": "start_ms", "lift_end_ms": "lift_end_ms", "end_ms": "end_ms",
    "duration_s": "duration_s", "lift_s": "lift_s", "lift_angle_deg": "lift_angle_deg",
    "peak_lift_angular_speed": "peak_speed_dps", "mean_lift_angular_speed": "mean_lift_speed_dps",
}


def _lucas():
    """Lucas's imu_pipeline module (IMU_SP_Lucas/ next to this folder)."""
    folder = str(Path(__file__).resolve().parent.parent / "IMU_SP_Lucas")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import imu_pipeline
    return imu_pipeline


def run_imu_pipeline(session_dir, out_dir) -> dict:
    """Run the IMU pipeline on a session folder, writing into out_dir.

    Returns {"reps": {(recording, side): [rep rows]}, "figures": [...], "warnings": [...], "files": [...]}.
    """
    lucas = _lucas()
    out_dir = Path(out_dir)
    with contextlib.redirect_stdout(io.StringIO()):          # keep the terminal output short
        output = lucas.run_pipeline(Path(session_dir), out_dir)

    safe = lucas.imu_figures._safe_name
    dynamic = [g for g in output["recordings"] if not g["condition"].startswith("mvc")]
    mvc = [g for g in output["recordings"] if g["condition"].startswith("mvc")]
    names = ["fig_imu_left_right_comparison.png"] + [
        f"fig_{safe(g['label'])}_{side}_{safe(g['recording_id'])}.png"
        for g in dynamic + mvc for side in g["sides"]]
    return {"reps": read_imu_reps(out_dir / REPS_FILE),
            "figures": [n for n in names if (out_dir / n).is_file()],
            "warnings": output.get("warnings", []),
            "files": [RESULTS_FILE, REPS_FILE]}


def read_imu_reps(path) -> dict:
    """{(recording, side): [rep rows sorted by start]} from imu_repetitions.csv (empty if unusable)."""
    path = Path(path)
    if not path.is_file() or path.stat().st_size == 0:
        return {}
    df = pd.read_csv(path)
    if df.empty or not set(COLUMNS) <= set(df.columns):      # e.g. written by an older IMU pipeline
        return {}
    df = df.rename(columns=COLUMNS)
    keep = ["rep", *COLUMNS.values()]
    return {(rec, side): g.sort_values("start_ms")[keep].to_dict("records")
            for (rec, side), g in df.groupby(["recording_id", "side"])}
