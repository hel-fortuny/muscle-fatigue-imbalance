"""
quality.py  -  quick signal quality check after every Stop (Marissa's task)
---------------------------------------------------------------------------
The backend calls check_recording(folder, info) right after each step and
returns the result in the POST /api/record/stop answer, so the app can show
"OK" or "redo: ..." and offer the Redo button.

This is a BASIC working version so the flow can be tested now. Marissa can
refine the checks and thresholds; keep the function name, the arguments and
the shape of the returned dictionary:

    {"status": "OK" | "redo",
     "message": "OK" | "redo: check electrodes" | ...,   # short text for the app
     "issues": ["EMG left: no signal", ...]}             # details

Checks (must finish within ~2 s):
  * the recorder reported no error (sensor disconnected, EMG stopped)
  * every IMU file has enough samples and no gaps longer than 100 ms
  * EMG: enough samples, signal present, no clipping, 50 Hz mains share not dominant
"""

import csv
import math
from pathlib import Path

IMU_MIN_FRACTION = 0.8          # at least 80 % of the expected samples
IMU_MAX_GAP_MS = 100
EMG_MIN_FRACTION = 0.9
EMG_FLAT_STD_MV = 0.002         # below this the channel carries no signal
EMG_CLIP_FRACTION = 0.005       # more than 0.5 % of samples at the ADC limits
EMG_MAINS_SHARE = 0.5           # 50 Hz component > 50 % of the signal power
ADC_MAX = 2 ** 16 - 1


def _columns(path: Path, names):
    with open(path, newline="", encoding="utf-8") as f:
        rows = csv.DictReader(f)
        out = {n: [] for n in names}
        for r in rows:
            for n in names:
                out[n].append(float(r[n]))
    return out


def _std(values):
    if len(values) < 2:
        return 0.0
    m = sum(values) / len(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / len(values))


def _mains_share(values, fs=1000.0, f0=50.0):
    """Share of the signal power at 50 Hz (Goertzel)."""
    n = len(values)
    if n < 200:
        return 0.0
    m = sum(values) / n
    coeff = 2 * math.cos(2 * math.pi * f0 / fs)
    s1 = s2 = 0.0
    for v in values:
        s0 = (v - m) + coeff * s1 - s2
        s2, s1 = s1, s0
    power = s1 * s1 + s2 * s2 - coeff * s1 * s2
    amplitude = 2 * math.sqrt(max(power, 0.0)) / n
    variance = sum((v - m) ** 2 for v in values) / n
    return (amplitude ** 2 / 2) / variance if variance > 0 else 0.0


def check_recording(folder, info: dict) -> dict:
    folder = Path(folder)
    issues, electrode_problem = [], False

    if info.get("error"):
        issues.append(info["error"]["message"])

    duration = max(info.get("duration_s") or 0, 0.1)
    for position, name in info["files"]["imu"].items():
        path = folder / name
        if not path.is_file():
            issues.append(f"IMU {position}: file missing")
            continue
        t = _columns(path, ["time_ms"])["time_ms"]
        expected = duration * info["imu_rate_hz"]
        if len(t) < IMU_MIN_FRACTION * expected:
            issues.append(f"IMU {position}: only {len(t)} of ~{int(expected)} samples")
        gaps = [b - a for a, b in zip(t, t[1:])]
        if gaps and max(gaps) > IMU_MAX_GAP_MS:
            issues.append(f"IMU {position}: data gap of {max(gaps):.0f} ms")

    if info.get("emg"):
        path = folder / info["files"]["emg"]
        if not path.is_file():
            issues.append("EMG: file missing")
        else:
            emg = _columns(path, ["emg_right_mV", "emg_left_mV", "emg_right_raw", "emg_left_raw"])
            n = len(emg["emg_right_mV"])
            if n < EMG_MIN_FRACTION * duration * info.get("emg_rate_hz", 1000):
                issues.append(f"EMG: only {n} samples")
            for side in ("right", "left"):
                mv, raw = emg[f"emg_{side}_mV"], emg[f"emg_{side}_raw"]
                if not mv:
                    continue
                if _std(mv) < EMG_FLAT_STD_MV:
                    issues.append(f"EMG {side}: no signal")
                    electrode_problem = True
                    continue
                clipped = sum(1 for v in raw if v <= 0 or v >= ADC_MAX) / len(raw)
                if clipped > EMG_CLIP_FRACTION:
                    issues.append(f"EMG {side}: clipping ({clipped:.1%} of samples)")
                    electrode_problem = True
                if _mains_share(mv) > EMG_MAINS_SHARE:
                    issues.append(f"EMG {side}: mostly 50 Hz noise")
                    electrode_problem = True

    if not issues:
        return {"status": "OK", "message": "OK", "issues": []}
    if electrode_problem:
        message = "redo: check electrodes"
    elif any(i.startswith("IMU") or "IMU" in i for i in issues):
        message = "redo: check the IMU sensors"
    else:
        message = "redo: " + issues[0]
    return {"status": "redo", "message": message, "issues": issues}
