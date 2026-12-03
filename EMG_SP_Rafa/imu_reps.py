"""
imu_reps.py - IMU rep boundaries and lifting speed for the EMG pipeline
=======================================================================

The shared file between IMU SP and EMG SP:

    <session>/ANALYSIS/imu_reps.csv   one row per rep per arm, times on the shared time_ms clock

    recording            <STEP>_<YYYY-MM-DD>_<HHMMSS>, the recording the rep belongs to
    step, side, rep      e.g. FAIL_1, right, 1
    start_ms             rep start (arm starts lifting)
    lift_end_ms          top of the curl: end of the lifting phase, start of the lowering phase
    end_ms               rep end (arm back down)
    duration_s, lift_s   whole rep, lifting phase
    lift_angle_deg       forearm rotation while lifting = range of motion of the rep (degrees)
    peak_speed_dps       highest wrist rotation speed in the rep (deg/s)
    mean_lift_speed_dps  mean wrist rotation speed in the lifting phase (deg/s)

This module is a stand-in until IMU_SP_Lucas writes this file itself. It applies Lucas's own
rep detection (IMU_SP_Lucas/imu_pipeline.py: preprocess_recording + detect_repetitions) to the
wrist sensors of a session folder (RECORDING_CONVENTION.md). Lucas's file is imported, not changed.

One addition to Lucas's detection: movements before and after the set (picking up or putting
down the dumbbell) are also detected as reps. A full curl rotates the forearm about 110-165 deg
up and the same down; those movements mostly rotate less than 60 deg. Reps whose total rotation
(up + down) is below half of the recording's median are dropped. Partial reps near failure
(about 70-100 deg up) are kept, as a smaller range of motion is itself a sign of fatigue.

Run:  .venv/bin/python EMG_SP_Rafa/imu_reps.py <session folder>
"""

from __future__ import annotations

import re
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd

WRIST = {"right": "right-wrist", "left": "left-wrist"}
COLUMNS = ["recording", "step", "side", "rep", "start_ms", "lift_end_ms", "end_ms",
           "duration_s", "lift_s", "lift_angle_deg", "peak_speed_dps", "mean_lift_speed_dps"]
FILE_NAME = "imu_reps.csv"
MIN_ROTATION_FRACTION = 0.5       # DEMO: keep reps rotating >= half the median rep (up + down)


def _lucas():
    """Lucas's imu_pipeline module. Its figure import (IMU_plotting_2) does not exist in the repo
    and is not needed here, so a placeholder is used for that one import."""
    folder = str(Path(__file__).resolve().parent.parent / "IMU_SP_Lucas")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    try:
        import imu_pipeline
    except ModuleNotFoundError as e:
        if e.name != "IMU_plotting_2":
            raise
        sys.modules["IMU_plotting_2"] = types.ModuleType("IMU_plotting_2")
        try:
            import imu_pipeline
        finally:
            sys.modules.pop("IMU_plotting_2", None)
    return imu_pipeline


def wrist_reps(csv_path, side: str) -> list[dict]:
    """Reps of one wrist IMU recording, with times on the shared time_ms clock."""
    lucas = _lucas()
    df = pd.read_csv(csv_path)
    t = df["time_ms"].to_numpy(float)
    fs = 1000.0 / float(np.median(np.diff(t)))
    grid = np.arange(t[0], t[-1], 1000.0 / fs)           # the detection assumes a fixed sample rate
    gyro = np.column_stack([np.interp(grid, t, df[f"gyro_{a}"]) for a in "xyz"])
    acc = np.column_stack([np.interp(grid, t, df[f"acc_{a}"]) for a in "xyz"])
    rec = lucas.Recording(sensor_id="", side=side, recording_id=Path(csv_path).stem,
                          time_s=(grid - grid[0]) / 1000.0, acc=acc, gyro=gyro,
                          sample_rate_hz=fs, source=Path(csv_path).name)

    _, gyro_f, _ = lucas.preprocess_recording(rec)
    rows = _reps(lucas, gyro_f, fs, grid, side, flip=False)
    if _lifting_is_flipped(rows, df, t):
        rows = _reps(lucas, gyro_f, fs, grid, side, flip=True)
    return rows


def _lifting_is_flipped(rows, df, t) -> bool:
    """Gravity check of the lifting direction.

    Lucas's detection takes the direction of the first movement in the file as "lifting". When the
    file starts with another movement (e.g. picking up the dumbbell), lifting and lowering are
    swapped. The arm hangs down at the start of the recording and at the start of every real rep,
    so rep starts must be closer to that starting orientation than the tops of the curl.
    """
    if not rows:
        return False
    acc = df[["acc_x", "acc_y", "acc_z"]].to_numpy(float)
    hanging = np.median(acc[t < t[0] + 1000], axis=0)

    def angle(ms):
        i = int(np.searchsorted(t, ms))
        a = np.median(acc[max(0, i - 5):i + 5], axis=0)
        return np.degrees(np.arccos(np.clip(a @ hanging / np.linalg.norm(a) / np.linalg.norm(hanging), -1, 1)))

    return (np.median([angle(r["start_ms"]) for r in rows])
            > np.median([angle(r["lift_end_ms"]) for r in rows]))


def _reps(lucas, gyro_f, fs, grid, side, flip: bool) -> list[dict]:
    """Lucas's detect_repetitions, with the lifting direction reversed when flip=True."""
    original = lucas._dominant_curl_axis
    if flip:
        lucas._dominant_curl_axis = lambda g: -original(g)
    try:
        _, _, bounds, _ = lucas.detect_repetitions(gyro_f, fs)
        # Same curl-axis signal detect_repetitions uses: positive = lifting, negative = lowering
        curl = lucas.lowpass(lucas._dominant_curl_axis(gyro_f), fs, cutoff_hz=3.0)
    finally:
        lucas._dominant_curl_axis = original
    speed = np.linalg.norm(gyro_f, axis=1)

    rows = []
    for s, e in bounds:
        top = s + int(np.argmax(curl[s:e + 1]))
        down = np.where(curl[top:e + 1] <= 0)[0]
        lift_end = top + int(down[0]) if len(down) else top
        seg = curl[s:e + 1]
        rows.append({"side": side,
                     "start_ms": grid[s], "lift_end_ms": grid[lift_end], "end_ms": grid[e],
                     "duration_s": (grid[e] - grid[s]) / 1000, "lift_s": (grid[lift_end] - grid[s]) / 1000,
                     "lift_angle_deg": float(np.clip(curl[s:lift_end + 1], 0, None).sum() / fs),
                     "rotation_deg": float(np.abs(seg).sum() / fs),
                     "peak_speed_dps": float(speed[s:e + 1].max()),
                     "mean_lift_speed_dps": float(speed[s:lift_end + 1].mean())})
    if rows:
        floor = MIN_ROTATION_FRACTION * np.median([r["rotation_deg"] for r in rows])
        rows = [r for r in rows if r["rotation_deg"] >= floor]
    return [{**{k: v for k, v in r.items() if k != "rotation_deg"}, "rep": i}
            for i, r in enumerate(rows, start=1)]


def write_imu_reps(session_dir, recordings: list[str], out_dir=None) -> Path | None:
    """Add the reps of `recordings` (<STEP>_<date>_<time>) to <out_dir>/imu_reps.csv.

    Rows already in the file are kept (e.g. written by IMU_SP_Lucas); only recordings that are
    missing are added. Returns the file, or None when there are no wrist IMU files.
    """
    session_dir = Path(session_dir)
    out_dir = Path(out_dir) if out_dir else session_dir / "ANALYSIS"
    path = out_dir / FILE_NAME
    old = pd.read_csv(path) if path.is_file() else pd.DataFrame(columns=COLUMNS)
    done = set(old["recording"])

    rows = []
    for name in recordings:
        if name in done:
            continue
        step = re.match(r"^(.+?)_\d{4}-\d{2}-\d{2}_\d{6}$", name).group(1)
        for side, position in WRIST.items():
            f = session_dir / "IMU" / f"{name}_IMU_{position}.csv"
            if f.is_file():
                rows += [{"recording": name, "step": step, **r} for r in wrist_reps(f, side)]
    if not rows and old.empty:
        return None
    new = pd.DataFrame(rows, columns=COLUMNS)
    table = new if old.empty else pd.concat([old, new], ignore_index=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(path, index=False, float_format="%.3f")
    return path


def read_imu_reps(path) -> dict:
    """{(recording, side): [rep rows sorted by start]} from an imu_reps.csv file."""
    out = {}
    if not Path(path).is_file():
        return out
    for (name, side), g in pd.read_csv(path).groupby(["recording", "side"]):
        out[(name, side)] = g.sort_values("start_ms").to_dict("records")
    return out


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    from emg_pipeline import find_recordings
    if len(sys.argv) < 2:
        sys.exit("usage: imu_reps.py <session folder>")
    names = [r["path"].name.removesuffix("_EMG.csv") for r in find_recordings(sys.argv[1])
             if r["label"].startswith(("SET_", "FAIL_"))]
    print("Written:", write_imu_reps(sys.argv[1], names))
