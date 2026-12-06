"""
quality.py  -  quick signal quality check after every Stop (Marissa's task)
---------------------------------------------------------------------------
The backend calls check_recording(info) right after each Stop and returns the
result in the POST /api/record/stop answer, so the app can show "OK" or
"Redo" (RECORDING_CONVENTION.md §5). The short message is also saved as
"quality" in session.json.

This is a BASIC working version so the flow can be tested now. Marissa can
refine the checks and thresholds; keep the function name, the argument and
the shape of the returned dictionary:

    {"status": "OK" | "redo",
     "message": "OK" | "redo: check electrodes" | ...,   # short text for the app / session.json
     "issues": ["EMG left: no signal", ...]}             # details

`info` is what MovesenseRecorder.stop() returns: file paths in info["files"]
({"emg": path or None, "imu": {position: path}}), duration_s, imu_rate_hz, error.

Checks (must finish within ~2 s):
  * the recorder reported no error (sensor disconnected, EMG stopped)
  * every IMU file exists, has enough samples and no gaps longer than 100 ms
  * EMG: enough samples, signal present, no clipping, 50 Hz mains share not dominant
"""

import csv
import math
from pathlib import Path

IMU_MIN_FRACTION = 0.8          # at least 80 % of the expected samples
IMU_MAX_GAP_MS = 100
# No "late start" check: the recorder only says "Ready to lift" once EMG and IMU data arrive,
# so the wait after Start (3-10 s in real sessions) is not missing data. If no data comes at
# all, the recorder itself stops with an error (STARTUP_TIMEOUT_S in movesense_recorder.py).
EMG_RATE_HZ = 1000
EMG_MIN_FRACTION = 0.9
EMG_FLAT_STD_MV = 0.0005        # below this the channel carries no signal (a dead channel is 0.0000;
                                # a relaxed muscle at REST is ~0.0025-0.005)
EMG_CLIP_MV = 1.49              # sensor range is about +-1.5 mV (as in emg_pipeline.py)
EMG_CLIP_FRACTION = 0.02        # more than 2 % of samples at the limits (MVC/FAIL reach ~1 %)
EMG_MAINS_SHARE = 0.5           # 50 Hz component > 50 % of the signal power


def _columns(path: Path, names):
    with open(path, newline="", encoding="utf-8") as f:
        out = {n: [] for n in names}
        for r in csv.DictReader(f):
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


def check_recording(info: dict) -> dict:
    issues, electrode_problem = [], False

    if info.get("error"):
        issues.append(info["error"]["message"])

    for position, name in info["files"]["imu"].items():
        path = Path(name)
        if not path.is_file():
            issues.append(f"IMU {position}: file missing")
            continue
        t = _columns(path, ["time_ms"])["time_ms"]
        if len(t) < 2:
            issues.append(f"IMU {position}: no data")
            continue
        expected = (t[-1] - t[0]) / 1000 * info["imu_rate_hz"]
        if len(t) < IMU_MIN_FRACTION * expected:
            issues.append(f"IMU {position}: only {len(t)} of ~{int(expected)} samples")
        gaps = [b - a for a, b in zip(t, t[1:])]
        if gaps and max(gaps) > IMU_MAX_GAP_MS:
            issues.append(f"IMU {position}: data gap of {max(gaps):.0f} ms")

    if info["files"].get("emg"):
        path = Path(info["files"]["emg"])
        if not path.is_file():
            issues.append("EMG: file missing")
        else:
            emg = _columns(path, ["time_ms", "right_mV", "left_mV"])
            t, n = emg["time_ms"], len(emg["time_ms"])
            if n < 2:
                issues.append("EMG: no data")
            else:
                if n < EMG_MIN_FRACTION * (t[-1] - t[0]) / 1000 * EMG_RATE_HZ:
                    issues.append(f"EMG: only {n} samples")
            for side in ("right", "left"):
                mv = emg[f"{side}_mV"]
                if not mv:
                    continue
                if _std(mv) < EMG_FLAT_STD_MV:
                    issues.append(f"EMG {side}: no signal")
                    electrode_problem = True
                    continue
                clipped = sum(1 for v in mv if abs(v) >= EMG_CLIP_MV) / len(mv)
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
    elif any("IMU" in i for i in issues):
        message = "redo: check the IMU sensors"
    else:
        message = "redo: " + issues[0]
    return {"status": "redo", "message": message, "issues": issues}
