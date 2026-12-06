"""
Bilateral IMU processing for biceps-curl and MVC protocol recordings (4 IMUs: wrist + upper arm, left + right).

Input : a session folder as defined in RECORDING_CONVENTION.md
            <Username>_<YYYY-MM-DD>_<HHMM>/IMU/<STEP>_<YYYY-MM-DD>_<HHMMSS>_IMU_<side>-<location>.csv  (+ session.json)
            side = left | right, location = wrist | arm
        or that session's IMU/ folder itself,
        or (legacy) a folder of paired OpenSignals *_<sensor_id>_imu_stream.json files.
        What each recording is (MVC / failure / set) is read from its step name, see classify().
        Only the latest recording per step and sensor is used; recordings that session.json marks
        as "redo" or "failed" are skipped.
Output: imu_results.json, imu_repetitions.csv, fatigue_and_imbalance_summary.txt and figures,
        in <session>/ANALYSIS/ for a session folder (or the --output folder).

Analysis runs on the wrist IMUs (ANALYSIS_LOCATION). The arm IMUs are loaded and listed in the results
but not analysed yet.

Reps (detect_curl_reps): one rep = one lifting + one lowering rotation around the curl axis. Two checks on
top of the peak detection:
  - movements that are not curls (picking up / putting down the dumbbell) rotate the forearm much less than
    a curl: reps rotating less than MIN_ROTATION_FRACTION of the recording's median rep are dropped;
  - lifting direction (gravity check): the arm hangs down at the start of the recording and at the start of
    every rep, so rep starts must be closer to that orientation (accelerometer) than the tops of the curl;
    if not, lifting and lowering were swapped and the detection is run with the direction reversed.
  - picking up and setting down the dumbbells (the start and end of every set recording) also rotate the
    wrist and can look like reps, so drop_handling_reps() removes up to HANDLING_MAX_PER_END reps at each end
    of a recording that are cut off from the curls by a long pause or barely change the forearm's
    orientation with respect to gravity (a curl swings the forearm from hanging to pointing up). What was
    removed is listed in imu_results.json (ignored_handling_reps) and drawn as grey bands in the figures.
Each rep also gets its lifting phase (start -> top of the curl), range of motion (lift_angle_deg) and mean
lifting speed, and its times on the shared session clock (start_ms, lift_end_ms, end_ms = time_ms in the
CSVs), which is the same clock as the EMG files of that recording.

Legacy protocol order (old JSON recordings only, labelled by position in chronological order):
  1-3 : MVC right arm  (sensor 213330002558)
  4-6 : MVC left arm   (sensor 201730001519)
  7-9 : Failure sets 1, 2, 3 (bilateral)
  10-12: 3 x 8-rep sets 1, 2, 3 (bilateral)

Dependencies:
  pip install numpy scipy pandas matplotlib

Usage:
  uv run python IMU_pipeline.py --input <session folder> [--output <output folder>]
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import imu_figures
import numpy as np
import pandas as pd
from scipy.signal import butter, find_peaks, sosfiltfilt

# Corrected sensor-to-side mapping verified against unilateral MVC trials 1-6:
#   213330002558 -> right wrist (recordings 1-3)
#   201730001519 -> left wrist  (recordings 4-6)
SENSOR_SIDES = {
    "213330002558": "right",
    "201730001519": "left",
}

# Axis polarity multipliers (x, y, z) applied immediately on load.
AXIS_SIGNS = {
    "left": (1.0, 1.0, 1.0),
    "right": (1.0, 1.0, 1.0),
}

# Chronological protocol definition (1-indexed order of sorted recording IDs)
PROTOCOL_STEPS = [
    {"step": 1, "condition": "mvc_right", "trial": 1, "label": "MVC Right 1", "is_mvc": True, "expected_reps": 0},
    {"step": 2, "condition": "mvc_right", "trial": 2, "label": "MVC Right 2", "is_mvc": True, "expected_reps": 0},
    {"step": 3, "condition": "mvc_right", "trial": 3, "label": "MVC Right 3", "is_mvc": True, "expected_reps": 0},
    {"step": 4, "condition": "mvc_left", "trial": 1, "label": "MVC Left 1", "is_mvc": True, "expected_reps": 0},
    {"step": 5, "condition": "mvc_left", "trial": 2, "label": "MVC Left 2", "is_mvc": True, "expected_reps": 0},
    {"step": 6, "condition": "mvc_left", "trial": 3, "label": "MVC Left 3", "is_mvc": True, "expected_reps": 0},
    {"step": 7, "condition": "failure", "trial": 1, "label": "Failure 1", "is_mvc": False, "expected_reps": None},
    {"step": 8, "condition": "failure", "trial": 2, "label": "Failure 2", "is_mvc": False, "expected_reps": None},
    {"step": 9, "condition": "failure", "trial": 3, "label": "Failure 3", "is_mvc": False, "expected_reps": None},
    {"step": 10, "condition": "set_8reps", "trial": 1, "label": "8-Rep Set 1", "is_mvc": False, "expected_reps": 8},
    {"step": 11, "condition": "set_8reps", "trial": 2, "label": "8-Rep Set 2", "is_mvc": False, "expected_reps": 8},
    {"step": 12, "condition": "set_8reps", "trial": 3, "label": "8-Rep Set 3", "is_mvc": False, "expected_reps": 8},
]

DEFAULT_SAMPLE_RATE_HZ = 52.0            # legacy JSON recordings
CSV_FALLBACK_SAMPLE_RATE_HZ = 104.0      # session CSVs: only used if the time column is unusable

# Session-folder input (RECORDING_CONVENTION.md)
IMU_FILE_RE = re.compile(
    r"^(?P<step>[A-Z0-9_]+?)_(?P<date>\d{4}-\d{2}-\d{2})_(?P<time>\d{6})"
    r"_IMU_(?P<side>left|right)-(?P<location>wrist|arm)\.csv$"
)
SIDES = ("left", "right")
ANALYSIS_LOCATION = "wrist"              # rep detection and metrics run on this IMU
SET_EXPECTED_REPS = None                 # reps per normal set, if fixed (None = not checked)
LOWPASS_HZ = 5.0
MIN_PHASE_DISTANCE_S = 0.65
MIN_REP_DURATION_S = 0.60
MAX_REP_DURATION_S = 8.0
MIN_ROTATION_FRACTION = 0.5              # keep reps rotating >= half the median rep (up + down)

# Onset thresholds for fatigue_and_imbalance_summary.txt
FATIGUE_VEL_LOSS_PCT = 20.0              # % drop in mean_lift_angular_speed vs baseline reps
FATIGUE_ROM_LOSS_PCT = 15.0              # % drop in lift_angle_deg vs baseline reps
FATIGUE_DUR_INCREASE_PCT = 25.0          # % increase in duration_s vs baseline reps
IMBALANCE_ASYM_PCT = 15.0                # % left-vs-right asymmetry threshold on a single rep

# Picking up / setting down the dumbbells (start and end of a recording): see drop_handling_reps()
HANDLING_MAX_PER_END = 2                 # remove at most this many reps from each end of a recording
HANDLING_MIN_SWING_FRACTION = 0.5        # curl = forearm swings >= half as far (vs gravity) as the median rep
HANDLING_PAUSE_FACTOR = 1.0              # a pause longer than this many median rep durations ...
HANDLING_MIN_PAUSE_S = 2.0               # ... and at least this long cuts the movement off from the curls
HANDLING_GAP_FACTOR = 3.0                # ... and longer than this many times the usual rest between curls
HANDLING_KEEP_AT_LEAST = 3               # never trim a recording below this many reps


@dataclass
class Recording:
    sensor_id: str
    side: str
    recording_id: str
    time_s: np.ndarray
    acc: np.ndarray
    gyro: np.ndarray
    sample_rate_hz: float
    source: str
    location: str = "wrist"
    t0_ms: float = 0.0                   # time_ms of the first sample (session CSVs: shared session clock)


def _xyz(item: dict[str, Any]) -> list[float]:
    return [float(item.get(axis, 0.0)) for axis in ("x", "y", "z")]


def apply_axis_signs(data: np.ndarray, side: str) -> np.ndarray:
    """Apply (x, y, z) sign multipliers for the given wrist side."""
    signs = np.asarray(AXIS_SIGNS.get(side, (-1.0, -1.0, -1.0)), dtype=float)
    return data * signs


def _extract_stream_packets(payload: dict, stream_key: str):
    packets = []
    for row in payload.get("data", []):
        block = row.get(stream_key, {})
        if not block:
            continue
        ts = block.get("Timestamp")
        acc = block.get("ArrayAcc", [])
        gyro = block.get("ArrayGyro", [])
        if ts is None:
            continue
        packets.append((float(ts), acc, gyro))
    return packets


def _expand_packets(packets, kind: str, fallback_fs: float):
    """Expand packet arrays into per-sample values and interpolated timestamps."""
    if not packets:
        return np.empty(0), np.empty((0, 3)), fallback_fs

    packet_ts = np.asarray([p[0] for p in packets], dtype=float)
    diffs = np.diff(packet_ts)
    diffs = diffs[diffs > 0]
    packet_interval = float(np.median(diffs)) if len(diffs) else 1000.0 / (fallback_fs / 4.0)

    times, values = [], []
    for i, (ts, acc_items, gyro_items) in enumerate(packets):
        items = acc_items if kind == "acc" else gyro_items
        if not items:
            continue
        next_ts = packets[i + 1][0] if i + 1 < len(packets) else ts + packet_interval
        offsets = np.linspace(0.0, max(0.0, next_ts - ts), len(items), endpoint=False)
        for offset, item in zip(offsets, items):
            times.append(ts + offset)
            values.append(_xyz(item))

    times = np.asarray(times, dtype=float)
    values = np.asarray(values, dtype=float)
    if len(times) > 1:
        dt = np.diff(times)
        dt = dt[dt > 0]
        fs = 1000.0 / float(np.median(dt)) if len(dt) else fallback_fs
    else:
        fs = fallback_fs
    return times, values, fs


def load_imu_recording(path: Path, sensor_id: str, side: str) -> Recording:
    payload = json.loads(path.read_text(encoding="utf-8"))
    packets = _extract_stream_packets(payload, "imu")
    if not packets:
        raise ValueError(f"No usable 'imu' packets in {path.name}")

    t_acc, acc, fs_acc = _expand_packets(packets, "acc", DEFAULT_SAMPLE_RATE_HZ)
    t_gyro, gyro, fs_gyro = _expand_packets(packets, "gyro", DEFAULT_SAMPLE_RATE_HZ)
    n = min(len(t_acc), len(t_gyro))
    if n < 20:
        raise ValueError(f"Too few IMU samples in {path.name}: {n}")

    acc = apply_axis_signs(acc[:n], side)
    gyro = apply_axis_signs(gyro[:n], side)

    time_s = (t_gyro[:n] - t_gyro[0]) / 1000.0
    fs = float(np.median([fs_acc, fs_gyro]))
    if not np.isfinite(fs) or fs <= 0 or fs > 500:
        fs = DEFAULT_SAMPLE_RATE_HZ

    return Recording(
        sensor_id=sensor_id,
        side=side,
        recording_id=path.name.split(f"_{sensor_id}_")[0],
        time_s=time_s,
        acc=acc,
        gyro=gyro,
        sample_rate_hz=fs,
        source=path.name,
    )


CSV_COLUMNS = ["time_ms", "acc_x", "acc_y", "acc_z", "gyro_x", "gyro_y", "gyro_z"]


def load_imu_csv(path: Path, side: str, location: str, recording_id: str) -> Recording:
    """One IMU CSV: time_ms, acc_x/y/z, gyro_x/y/z (+ magn_x/y/z, not used), one row per sample."""
    df = pd.read_csv(path)
    missing = [c for c in CSV_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"{path.name}: missing column(s) {missing}; found {list(df.columns)}")
    df = df.dropna(subset=CSV_COLUMNS).sort_values("time_ms")
    if len(df) < 20:
        raise ValueError(f"Too few IMU samples in {path.name}: {len(df)}")

    t_ms = df["time_ms"].to_numpy(float)
    acc = apply_axis_signs(df[["acc_x", "acc_y", "acc_z"]].to_numpy(float), side)
    gyro = apply_axis_signs(df[["gyro_x", "gyro_y", "gyro_z"]].to_numpy(float), side)

    dt = np.diff(t_ms)
    dt = dt[dt > 0]
    fs = 1000.0 / float(np.median(dt)) if len(dt) else CSV_FALLBACK_SAMPLE_RATE_HZ
    if not np.isfinite(fs) or fs <= 0 or fs > 500:
        fs = CSV_FALLBACK_SAMPLE_RATE_HZ

    # Samples arrive over Bluetooth at slightly uneven intervals (e.g. 7.7-11.7 ms at 104 Hz). The filters,
    # peak distances and angle sums below assume one sample every 1/fs, so re-sample onto an even grid.
    t_ms, keep = np.unique(t_ms, return_index=True)
    acc, gyro = acc[keep], gyro[keep]
    grid = np.arange(t_ms[0], t_ms[-1], 1000.0 / fs)
    acc = np.column_stack([np.interp(grid, t_ms, acc[:, i]) for i in range(3)])
    gyro = np.column_stack([np.interp(grid, t_ms, gyro[:, i]) for i in range(3)])
    t_ms = grid

    return Recording(
        sensor_id=f"{side}-{location}",
        side=side,
        recording_id=recording_id,
        time_s=(t_ms - t_ms[0]) / 1000.0,      # seconds from this file's first sample
        acc=acc,
        gyro=gyro,
        sample_rate_hz=fs,
        source=path.name,
        location=location,
        t0_ms=float(t_ms[0]),                  # time_ms = shared clock of all files of this recording (EMG too)
    )


def lowpass(data: np.ndarray, fs: float, cutoff_hz: float = LOWPASS_HZ):
    cutoff = min(cutoff_hz, fs * 0.45)
    if len(data) < 16 or cutoff <= 0:
        return data.copy()
    sos = butter(2, cutoff, btype="lowpass", fs=fs, output="sos")
    try:
        return sosfiltfilt(sos, data, axis=0)
    except ValueError:
        return data.copy()


def preprocess_recording(rec: Recording):
    """Remove initial gyro bias and low-pass filter all channels."""
    n_cal = max(5, min(len(rec.gyro), int(1.0 * rec.sample_rate_hz)))
    gyro_bias = np.median(rec.gyro[:n_cal], axis=0)
    gyro = rec.gyro - gyro_bias
    gyro_f = lowpass(gyro, rec.sample_rate_hz)
    acc_f = lowpass(rec.acc, rec.sample_rate_hz)
    return acc_f, gyro_f, gyro_bias


def _dominant_curl_axis(gyro_filtered: np.ndarray, flip: bool = False) -> np.ndarray:
    """Rotation around the main (curl) axis; the first movement in the file is taken as lifting (positive).
    flip=True reverses it (used when the gravity check finds that the first movement was not a lift)."""
    centered = gyro_filtered - np.mean(gyro_filtered, axis=0)
    _, _, vt = np.linalg.svd(centered, full_matrices=False)
    axis = vt[0]
    proj = centered @ axis
    active = np.abs(proj) > np.percentile(np.abs(proj), 75)
    if np.any(active):
        first_idx = int(np.argmax(active))
        window = proj[first_idx : min(len(proj), first_idx + 40)]
        if np.sum(window) < 0:
            proj = -proj
    return -proj if flip else proj


def _expand_to_zero_crossing(signal: np.ndarray, peak_idx: int, direction: int, max_samples: int) -> int:
    n = len(signal)
    sign_0 = np.sign(signal[peak_idx])
    idx = peak_idx
    steps = 0
    while 0 < idx < n - 1 and steps < max_samples:
        nxt = idx + direction
        if np.sign(signal[nxt]) != sign_0 or abs(signal[nxt]) < 0.05 * abs(signal[peak_idx]):
            return nxt
        idx = nxt
        steps += 1
    return idx


def detect_repetitions(gyro_filtered: np.ndarray, fs: float, flip: bool = False):
    magnitude = np.linalg.norm(gyro_filtered, axis=1)
    smooth_mag = lowpass(magnitude, fs, cutoff_hz=3.5)

    dom = lowpass(_dominant_curl_axis(gyro_filtered, flip), fs, cutoff_hz=3.0)
    ref_amp = float(np.percentile(np.abs(dom), 95))
    if ref_amp <= 0:
        return smooth_mag, np.empty(0, dtype=int), [], 0.0

    min_prominence = 0.25 * ref_amp
    min_height = 0.20 * ref_amp
    min_dist = max(1, int(MIN_PHASE_DISTANCE_S * fs))

    pos_peaks, _ = find_peaks(dom, height=min_height, prominence=min_prominence, distance=min_dist)
    neg_peaks, _ = find_peaks(-dom, height=min_height, prominence=min_prominence, distance=min_dist)

    reps = []
    used_peaks = []
    max_half_samples = int(4.0 * fs)

    for i, p_pos in enumerate(pos_peaks):
        next_pos = pos_peaks[i + 1] if i + 1 < len(pos_peaks) else len(dom)
        candidates = neg_peaks[(neg_peaks > p_pos) & (neg_peaks < next_pos)]
        if len(candidates) == 0:
            continue
        p_neg = int(candidates[np.argmax(-dom[candidates])])

        start = _expand_to_zero_crossing(dom, int(p_pos), direction=-1, max_samples=max_half_samples)
        end = _expand_to_zero_crossing(dom, p_neg, direction=+1, max_samples=max_half_samples)
        duration = (end - start) / fs

        if MIN_REP_DURATION_S <= duration <= MAX_REP_DURATION_S:
            reps.append((start, end))
            used_peaks.extend([int(p_pos), p_neg])

    peaks_arr = np.asarray(sorted(set(used_peaks)), dtype=int)
    return smooth_mag, peaks_arr, reps, min_height


def _curl_reps(gyro_filtered: np.ndarray, fs: float, flip: bool):
    """detect_repetitions + lifting phase, range of motion and the non-curl filter, for one direction."""
    _, _, bounds, threshold = detect_repetitions(gyro_filtered, fs, flip)
    curl = lowpass(_dominant_curl_axis(gyro_filtered, flip), fs, cutoff_hz=3.0)   # same signal as the detection
    reps = []
    for start, end in bounds:
        lift_peak = start + int(np.argmax(curl[start:end + 1]))
        down = np.where(curl[lift_peak:end + 1] <= 0)[0]          # top of the curl: rotation turns to lowering
        top = lift_peak + int(down[0]) if len(down) else lift_peak
        lower_peak = top + int(np.argmin(curl[top:end + 1]))
        reps.append({"start": start, "lift_peak": lift_peak, "top": top, "lower_peak": lower_peak, "end": end,
                     "lift_angle_deg": float(np.clip(curl[start:top + 1], 0, None).sum() / fs),
                     "rotation_deg": float(np.abs(curl[start:end + 1]).sum() / fs)})
    if reps:
        floor = MIN_ROTATION_FRACTION * float(np.median([r["rotation_deg"] for r in reps]))
        reps = [r for r in reps if r["rotation_deg"] >= floor]
    return reps, threshold


def _lifting_is_flipped(reps, acc: np.ndarray, fs: float) -> bool:
    """Gravity check: rep starts (arm hanging) must be closer to the orientation at the start of the
    recording (arm hanging) than the tops of the curl. If not, lifting and lowering are swapped."""
    if not reps:
        return False
    hanging = np.median(acc[:max(5, int(fs))], axis=0)

    def angle(i):
        a = np.median(acc[max(0, i - 5):i + 5], axis=0)
        cos = a @ hanging / (np.linalg.norm(a) * np.linalg.norm(hanging))
        return float(np.degrees(np.arccos(np.clip(cos, -1, 1))))

    return bool(np.median([angle(r["start"]) for r in reps]) > np.median([angle(r["top"]) for r in reps]))


def _gravity_angle(acc: np.ndarray, i: int, j: int) -> float:
    """Angle (degrees) between the gravity direction (accelerometer) around sample i and around sample j."""
    a = np.median(acc[max(0, i - 5):i + 5], axis=0)
    b = np.median(acc[max(0, j - 5):j + 5], axis=0)
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    if denom == 0:
        return float("nan")
    return float(np.degrees(np.arccos(np.clip(a @ b / denom, -1, 1))))


def drop_handling_reps(reps, acc: np.ndarray, fs: float):
    """Remove the pick-up / set-down of the dumbbells from the detected reps -> (kept, dropped).

    At the start of a recording the weights are picked up from the floor and at the end they are put back.
    That rotates the wrist too, so it can be detected as a rep. Only the first and last reps of a recording
    can be handling (at most HANDLING_MAX_PER_END at each end, and at least HANDLING_KEEP_AT_LEAST reps
    always stay). A rep at the edge is removed when
      1. pause: it is cut off from the next rep by a pause longer than HANDLING_PAUSE_FACTOR median rep
         durations (and >= HANDLING_MIN_PAUSE_S, and > HANDLING_GAP_FACTOR times the median rest between
         reps, so slow paced sets with long rests are not cut): people stand up and get ready before the
         first curl, and the weights are lowered only after the last curl. Curls follow each other in a
         steady rhythm.
      2. swing: the forearm hardly changes its orientation with respect to gravity between the start and the
         top of the rep (< HANDLING_MIN_SWING_FRACTION of the median rep). A curl swings the forearm from
         hanging to pointing up (about 100 degrees); bending to the floor with the arm hanging does not.
    Dropped reps are returned as dicts with the extra keys position ("start" | "end"), reason, swing_deg.
    """
    n = len(reps)
    if n <= HANDLING_KEEP_AT_LEAST:
        return reps, []
    swing = [_gravity_angle(acc, r["start"], r["top"]) for r in reps]
    ref_swing = float(np.nanmedian(swing))
    ref_dur = float(np.median([(r["end"] - r["start"]) / fs for r in reps]))

    def pause_after(i):      # seconds of rest between rep i and rep i + 1
        return (reps[i + 1]["start"] - reps[i]["end"]) / fs

    ref_gap = float(np.median([pause_after(i) for i in range(n - 1)]))
    pause_limit = max(HANDLING_MIN_PAUSE_S, HANDLING_PAUSE_FACTOR * ref_dur, HANDLING_GAP_FACTOR * ref_gap)

    lo, hi = 0, n            # reps[lo:hi] are kept
    why = {}
    # 1) pause: a block of 1..HANDLING_MAX_PER_END reps cut off from the rest by a long pause
    for k in range(HANDLING_MAX_PER_END):
        if n - (k + 1) < HANDLING_KEEP_AT_LEAST:
            break
        if pause_after(k) > pause_limit:
            lo = k + 1
            why.update({i: f"{pause_after(k):.1f} s pause before the curls" for i in range(lo)})
            break
    for k in range(HANDLING_MAX_PER_END):
        if (hi - lo) - (k + 1) < HANDLING_KEEP_AT_LEAST:
            break
        if pause_after(n - k - 2) > pause_limit:
            hi = n - k - 1
            why.update({i: f"{pause_after(n - k - 2):.1f} s pause after the curls" for i in range(hi, n)})
            break
    # 2) swing: peel reps off each end while they barely change the forearm's orientation
    limit = HANDLING_MIN_SWING_FRACTION * ref_swing
    while lo < HANDLING_MAX_PER_END and hi - lo > HANDLING_KEEP_AT_LEAST and swing[lo] < limit:
        why[lo] = f"forearm turned only {swing[lo]:.0f} deg vs gravity (typical rep {ref_swing:.0f} deg)"
        lo += 1
    while n - hi < HANDLING_MAX_PER_END and hi - lo > HANDLING_KEEP_AT_LEAST and swing[hi - 1] < limit:
        why[hi - 1] = f"forearm turned only {swing[hi - 1]:.0f} deg vs gravity (typical rep {ref_swing:.0f} deg)"
        hi -= 1

    dropped = [{**reps[i], "position": "start" if i < lo else "end", "reason": why[i], "swing_deg": swing[i]}
               for i in sorted(why)]
    return reps[lo:hi], dropped


def detect_curl_reps(acc_filtered: np.ndarray, gyro_filtered: np.ndarray, fs: float):
    """Reps as dicts with sample indices (start, lift_peak, top, lower_peak, end) and lift_angle_deg,
    plus the detection threshold and whether the lifting direction had to be reversed."""
    reps, threshold = _curl_reps(gyro_filtered, fs, flip=False)
    flipped = _lifting_is_flipped(reps, acc_filtered, fs)
    if flipped:
        reps, threshold = _curl_reps(gyro_filtered, fs, flip=True)
    return reps, threshold, flipped


def _loss(series: pd.Series, k: int):
    start, end = float(series.iloc[:k].mean()), float(series.iloc[-k:].mean())
    return round(100.0 * (start - end) / start, 2) if start > 0 else 0.0


def _compute_fatigue_metrics(df: pd.DataFrame) -> dict[str, Any]:
    """First vs last reps. Speeds are taken in the LIFTING phase only: near failure the weight is often
    lowered faster (dropped), so the peak speed of the whole rep rises while lifting slows down.
    Velocity loss = loss of mean lifting speed (Sanchez-Medina & Gonzalez-Badillo 2011)."""
    if df.empty or len(df) < 2:
        return {
            "initial_peak_speed": None,
            "final_peak_speed": None,
            "velocity_loss_percent": None,
            "peak_velocity_loss_percent": None,
            "rom_loss_percent": None,
            "duration_change_percent": None,
        }
    k = min(3, max(1, len(df) // 3))
    init_spd = float(df["peak_lift_angular_speed"].iloc[:k].mean())
    final_spd = float(df["peak_lift_angular_speed"].iloc[-k:].mean())

    init_dur = float(df["duration_s"].iloc[:k].mean())
    final_dur = float(df["duration_s"].iloc[-k:].mean())
    dur_change = round(100.0 * (final_dur - init_dur) / init_dur, 2) if init_dur > 0 else 0.0

    return {
        "initial_peak_speed": round(init_spd, 4),                               # peak lifting speed
        "final_peak_speed": round(final_spd, 4),
        "velocity_loss_percent": _loss(df["mean_lift_angular_speed"], k),       # mean lifting speed
        "peak_velocity_loss_percent": _loss(df["peak_lift_angular_speed"], k),  # peak lifting speed
        "rom_loss_percent": _loss(df["lift_angle_deg"], k),                     # range of motion while lifting
        "duration_change_percent": dur_change,
    }


def _detect_fatigue_onset(df: pd.DataFrame) -> dict[str, Any] | None:
    """Find the first rep where velocity loss, ROM loss, or duration slowdown crosses threshold."""
    if df.empty or len(df) < 3:
        return None

    k = min(3, max(1, len(df) // 3))
    base_vel = float(df["mean_lift_angular_speed"].iloc[:k].mean())
    base_rom = float(df["lift_angle_deg"].iloc[:k].mean())
    base_dur = float(df["duration_s"].iloc[:k].mean())

    for _, row in df.iloc[k:].iterrows():
        vel_loss = 100.0 * (base_vel - row["mean_lift_angular_speed"]) / base_vel if base_vel > 0 else 0.0
        rom_loss = 100.0 * (base_rom - row["lift_angle_deg"]) / base_rom if base_rom > 0 else 0.0
        dur_inc = 100.0 * (row["duration_s"] - base_dur) / base_dur if base_dur > 0 else 0.0

        triggers = []
        if vel_loss >= FATIGUE_VEL_LOSS_PCT:
            triggers.append(f"lifting speed -{vel_loss:.1f}%")
        if rom_loss >= FATIGUE_ROM_LOSS_PCT:
            triggers.append(f"ROM -{rom_loss:.1f}%")
        if dur_inc >= FATIGUE_DUR_INCREASE_PCT:
            triggers.append(f"rep duration +{dur_inc:.1f}%")

        if triggers:
            return {
                "rep": int(row["rep"]),
                "total_reps": len(df),
                "start_s": float(row["start_s"]),
                "end_s": float(row["end_s"]),
                "start_ms": float(row["start_ms"]),
                "triggers": triggers,
                "mean_lift_angular_speed": float(row["mean_lift_angular_speed"]),
                "baseline_lift_speed": round(base_vel, 4),
                "lift_angle_deg": float(row["lift_angle_deg"]),
                "baseline_rom_deg": round(base_rom, 2),
                "duration_s": float(row["duration_s"]),
                "baseline_duration_s": round(base_dur, 4),
            }
    return None


def _detect_imbalance_onset(left_df: pd.DataFrame, right_df: pd.DataFrame) -> dict[str, Any] | None:
    """Find the first paired rep where bilateral asymmetry exceeds IMBALANCE_ASYM_PCT."""
    n_paired = min(len(left_df), len(right_df))
    if n_paired == 0:
        return None

    for idx in range(n_paired):
        l_row = left_df.iloc[idx]
        r_row = right_df.iloc[idx]

        checks = {
            "lifting_speed": (l_row["mean_lift_angular_speed"], r_row["mean_lift_angular_speed"]),
            "peak_speed": (l_row["peak_angular_speed"], r_row["peak_angular_speed"]),
            "angular_activity": (l_row["integrated_angular_activity"], r_row["integrated_angular_activity"]),
            "rom_deg": (l_row["lift_angle_deg"], r_row["lift_angle_deg"]),
            "duration_s": (l_row["duration_s"], r_row["duration_s"]),
        }
        exceeded = {}
        for name, (lv, rv) in checks.items():
            asym = asymmetry_percent(float(lv), float(rv))
            if asym is not None and asym >= IMBALANCE_ASYM_PCT:
                exceeded[name] = (asym, float(lv), float(rv))

        if exceeded:
            return {
                "rep": int(l_row["rep"]),
                "paired_reps": n_paired,
                "left_total_reps": len(left_df),
                "right_total_reps": len(right_df),
                "left_time_s": (float(l_row["start_s"]), float(l_row["end_s"])),
                "right_time_s": (float(r_row["start_s"]), float(r_row["end_s"])),
                "left_start_ms": float(l_row["start_ms"]),
                "right_start_ms": float(r_row["start_ms"]),
                "exceeded": exceeded,
            }
    return None


def _write_onset_summary(
    output_dir: Path,
    all_results: list[dict[str, Any]],
    rep_tables_by_rec: dict[tuple[str, str], pd.DataFrame],
) -> Path:
    """Write a compact text summary of fatigue and imbalance onset next to the figures."""
    lines = [
        "FATIGUE & BILATERAL IMBALANCE ONSET SUMMARY",
        "=" * 46,
        f"Fatigue thresholds  : lifting speed -{FATIGUE_VEL_LOSS_PCT:.0f}%, "
        f"ROM -{FATIGUE_ROM_LOSS_PCT:.0f}%, or duration +{FATIGUE_DUR_INCREASE_PCT:.0f}% vs baseline",
        f"Imbalance threshold : >= {IMBALANCE_ASYM_PCT:.0f}% left-vs-right asymmetry on a rep",
        "",
    ]

    for group in all_results:
        if group["condition"].startswith("mvc"):
            continue

        rec_id = group["recording_id"]
        label = group["label"]
        lines.append(f"{label} ({rec_id})")
        lines.append("-" * len(lines[-1]))

        # 1. Per-side fatigue onset
        for side in SIDES:
            side_summary = group["sides"].get(side)
            df = rep_tables_by_rec.get((rec_id, side), pd.DataFrame())
            if not side_summary or df.empty:
                lines.append(f"  {side.title()} fatigue   : no dynamic reps detected")
                continue

            onset = _detect_fatigue_onset(df)
            total = len(df)
            if onset is None:
                lines.append(
                    f"  {side.title()} fatigue   : threshold not reached across {total} reps "
                    f"(end time {df['end_s'].iloc[-1]:.2f} s)"
                )
            else:
                lines.append(
                    f"  {side.title()} fatigue   : starts at rep {onset['rep']}/{total} "
                    f"at t = {onset['start_s']:.2f}-{onset['end_s']:.2f} s "
                    f"(clock {onset['start_ms']:.0f} ms) [{', '.join(onset['triggers'])}]"
                )
                lines.append(
                    f"                   values at rep {onset['rep']}: "
                    f"lift speed = {onset['mean_lift_angular_speed']:.2f} (base {onset['baseline_lift_speed']:.2f}), "
                    f"ROM = {onset['lift_angle_deg']:.1f} deg (base {onset['baseline_rom_deg']:.1f} deg), "
                    f"duration = {onset['duration_s']:.2f} s (base {onset['baseline_duration_s']:.2f} s)"
                )

        # 2. Bilateral imbalance onset
        left_df = rep_tables_by_rec.get((rec_id, "left"), pd.DataFrame())
        right_df = rep_tables_by_rec.get((rec_id, "right"), pd.DataFrame())
        if left_df.empty or right_df.empty:
            lines.append("  Imbalance       : N/A (requires both left and right wrist data)")
        else:
            imb = _detect_imbalance_onset(left_df, right_df)
            if imb is None:
                lines.append(
                    f"  Imbalance       : threshold not reached across {min(len(left_df), len(right_df))} paired reps"
                )
            else:
                details = ", ".join(
                    f"{k}: {asym:.1f}% (L={lv:.2f}, R={rv:.2f})"
                    for k, (asym, lv, rv) in imb["exceeded"].items()
                )
                lines.append(
                    f"  Imbalance       : starts at rep {imb['rep']} "
                    f"(L t = {imb['left_time_s'][0]:.2f}-{imb['left_time_s'][1]:.2f} s, "
                    f"R t = {imb['right_time_s'][0]:.2f}-{imb['right_time_s'][1]:.2f} s)"
                )
                lines.append(f"                   values at rep {imb['rep']}: {details}")

            if len(left_df) != len(right_df):
                lines.append(
                    f"  Rep count split : Left completed {len(left_df)} reps "
                    f"(ended {left_df['end_s'].iloc[-1]:.2f} s) vs Right {len(right_df)} reps "
                    f"(ended {right_df['end_s'].iloc[-1]:.2f} s)"
                )

        lines.append("")

    out_path = output_dir / "fatigue_and_imbalance_summary.txt"
    out_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return out_path


def analyse_one(rec: Recording, protocol: dict[str, Any]):
    acc_f, gyro_f, gyro_bias = preprocess_recording(rec)
    mag = np.linalg.norm(gyro_f, axis=1)
    smooth_mag = lowpass(mag, rec.sample_rate_hz, cutoff_hz=3.5)
    integrate = getattr(np, "trapezoid", getattr(np, "trapz", None))
    handling_reps, ignored = [], []

    if protocol["is_mvc"]:
        peaks = np.empty(0, dtype=int)
        rep_bounds = []
        threshold = None
        df = pd.DataFrame()
        trim = int(2.0 * rec.sample_rate_hz)
        hold_gyro = gyro_f[trim:-trim] if len(gyro_f) > 2 * trim + 10 else gyro_f
        hold_mag = np.linalg.norm(hold_gyro, axis=1)
        fatigue = _compute_fatigue_metrics(df)
        lifting_direction_reversed = None
        mvc_stability = {
            "hold_mean_angular_speed": round(float(np.mean(hold_mag)), 4),
            "hold_rms_angular_speed": round(float(np.sqrt(np.mean(hold_mag ** 2))), 4),
            "hold_max_angular_speed": round(float(np.max(hold_mag)), 4),
        }
    else:
        fs = rec.sample_rate_hz
        curl_reps, threshold, lifting_direction_reversed = detect_curl_reps(acc_f, gyro_f, fs)
        curl_reps, handling_reps = drop_handling_reps(curl_reps, acc_f, fs)   # pick-up / set-down of the weights
        rep_bounds = [(r["start"], r["end"]) for r in curl_reps]
        peaks = np.asarray(sorted(p for r in curl_reps for p in (r["lift_peak"], r["lower_peak"])), dtype=int)
        mvc_stability = None

        def clock_ms(i):        # shared session clock (time_ms in the CSVs, same as the EMG)
            return round(rec.t0_ms + 1000.0 * float(rec.time_s[i]), 1)

        ignored = [{"position": r["position"], "reason": r["reason"],
                    "start_s": round(float(rec.time_s[r["start"]]), 2), "end_s": round(float(rec.time_s[r["end"]]), 2),
                    "start_ms": clock_ms(r["start"]), "end_ms": clock_ms(r["end"]),
                    "gravity_swing_deg": round(r["swing_deg"], 1)} for r in handling_reps]

        rep_rows = []
        for rep_no, r in enumerate(curl_reps, start=1):
            start, top, end = r["start"], r["top"], r["end"]
            seg_mag = np.linalg.norm(gyro_f[start:end + 1], axis=1)
            lift_mag = np.linalg.norm(gyro_f[start:top + 1], axis=1)
            rep_rows.append({
                "rep": rep_no,
                "start_s": round(float(rec.time_s[start]), 4),
                "end_s": round(float(rec.time_s[end]), 4),
                "start_ms": clock_ms(start),
                "lift_end_ms": clock_ms(top),
                "end_ms": clock_ms(end),
                "duration_s": round(float(rec.time_s[end] - rec.time_s[start]), 4),
                "lift_s": round(float(rec.time_s[top] - rec.time_s[start]), 4),
                "lift_angle_deg": round(r["lift_angle_deg"], 2),
                "peak_angular_speed": round(float(np.max(seg_mag)), 4),
                "mean_angular_speed": round(float(np.mean(seg_mag)), 4),
                "peak_lift_angular_speed": round(float(np.max(lift_mag)), 4),
                "mean_lift_angular_speed": round(float(np.mean(lift_mag)), 4),
                "integrated_angular_activity": round(float(integrate(seg_mag, dx=1.0 / fs)), 4),
            })
        df = pd.DataFrame(rep_rows)
        fatigue = _compute_fatigue_metrics(df)

    summary = {
        "protocol_step": protocol["step"],
        "condition": protocol["condition"],
        "trial": protocol["trial"],
        "label": protocol["label"],
        "side": rec.side,
        "sensor_id": rec.sensor_id,
        "recording_id": rec.recording_id,
        "source_file": rec.source,
        "axis_signs_xyz": list(AXIS_SIGNS.get(rec.side, (-1.0, -1.0, -1.0))),
        "sample_rate_hz": round(rec.sample_rate_hz, 3),
        "duration_s": round(float(rec.time_s[-1]), 3),
        "sample_count": len(rec.time_s),
        "expected_repetitions": protocol["expected_reps"],
        "detected_repetitions": len(df),
        "ignored_handling_reps": ignored,      # pick-up / set-down removed from the reps (drop_handling_reps)
        "lifting_direction_reversed": lifting_direction_reversed,
        "mean_rep_duration_s": _mean(df, "duration_s"),
        "mean_lift_angle_deg": _mean(df, "lift_angle_deg"),
        "mean_lift_angular_speed": _mean(df, "mean_lift_angular_speed"),
        "mean_peak_angular_speed": _mean(df, "peak_angular_speed"),
        "mean_angular_speed": _mean(df, "mean_angular_speed"),
        "mean_integrated_angular_activity": _mean(df, "integrated_angular_activity"),
        "fatigue": fatigue,
        "mvc_stability": mvc_stability,
        "gyro_bias_xyz": [round(float(x), 5) for x in gyro_bias],
        "detection_threshold": round(float(threshold), 5) if threshold is not None else None,
    }
    signals = {
        "time_s": rec.time_s,
        "acc": acc_f,
        "gyro": gyro_f,
        "gyro_magnitude": mag,
        "smoothed_magnitude": smooth_mag,
        "peaks": peaks,
        "rep_bounds": rep_bounds,
        "discarded_bounds": [(r["start"], r["end"]) for r in handling_reps],
        "label": protocol["label"],
        "is_mvc": protocol["is_mvc"],
    }
    return summary, df, signals


def _mean(df: pd.DataFrame, column: str):
    if df.empty or column not in df:
        return None
    return round(float(df[column].mean()), 4)


def asymmetry_percent(left, right):
    if left is None or right is None:
        return None
    denom = (abs(left) + abs(right)) / 2.0
    if denom == 0:
        return 0.0
    return round(100.0 * abs(left - right) / denom, 2)


def discover_recordings(input_dir: Path):
    found = {}
    for path in input_dir.rglob("*_imu_stream.json"):
        match = re.match(r"(.+)_([0-9]{12})_imu_stream\.json$", path.name)
        if not match:
            continue
        recording_id, sensor_id = match.groups()
        if sensor_id not in SENSOR_SIDES:
            continue
        found.setdefault(recording_id, {})[sensor_id] = path
    return found


def _get_protocol_meta(index_zero_based: int) -> dict[str, Any]:
    if index_zero_based < len(PROTOCOL_STEPS):
        return PROTOCOL_STEPS[index_zero_based]
    step = index_zero_based + 1
    return {
        "step": step,
        "condition": "extra",
        "trial": step,
        "label": f"Recording {step}",
        "is_mvc": False,
        "expected_reps": None,
    }


def classify(label: str) -> dict[str, Any]:
    """Protocol info from a step name (same rules as emg_pipeline.classify): mvc | failure | set | rest | unknown."""
    s = label.lower()
    nums = re.findall(r"\d+", s)
    trial = int(nums[-1]) if nums else 1
    m = re.search(r"mvc[_\- ]?(right|left|r|l)", s)
    if m:
        side = "right" if m.group(1).startswith("r") else "left"
        return {"condition": f"mvc_{side}", "trial": trial, "label": f"MVC {side.title()} {trial}",
                "is_mvc": True, "expected_reps": 0}
    if "rest" in s:
        return {"condition": "rest", "trial": trial, "label": f"Rest {trial}", "is_mvc": False, "expected_reps": None}
    if "fail" in s:
        return {"condition": "failure", "trial": trial, "label": f"Failure {trial}",
                "is_mvc": False, "expected_reps": None}
    if re.search(r"rep|set|fixed|light", s):
        return {"condition": "set", "trial": trial, "label": f"Set {trial}",
                "is_mvc": False, "expected_reps": SET_EXPECTED_REPS}
    return {"condition": "unknown", "trial": trial, "label": label, "is_mvc": False, "expected_reps": None}


def is_session_folder(folder) -> bool:
    """True for a session folder following RECORDING_CONVENTION.md (has an IMU/ subfolder)."""
    return (Path(folder) / "IMU").is_dir()


def resolve_session_dir(folder) -> Path:
    """Accept the session folder or its IMU/ subfolder; return the session folder."""
    folder = Path(folder)
    if not is_session_folder(folder) and folder.resolve().name.upper() == "IMU" and any(folder.glob("*_IMU_*.csv")):
        return folder.resolve().parent
    return folder


def _find_legacy(folder: Path) -> list[dict[str, Any]]:
    """Old paired JSON recordings: the n-th recording (sorted by ID) is step n of PROTOCOL_STEPS."""
    groups = []
    for idx, (recording_id, sensor_files) in enumerate(sorted(discover_recordings(folder).items())):
        groups.append({
            "protocol": _get_protocol_meta(idx),
            "recording_id": recording_id,
            "files": {(SENSOR_SIDES[sid], "wrist"): path for sid, path in sensor_files.items()},
            "sensor_ids": {(SENSOR_SIDES[sid], "wrist"): sid for sid in sensor_files},
            "format": "json",
        })
    return groups


def find_recordings(folder) -> tuple[list[dict[str, Any]], list[str]]:
    """All analysable recordings in `folder` as groups (one group = one step, up to 4 IMU files), plus warnings.

    Session folder (RECORDING_CONVENTION.md): IMU/<STEP>_<YYYY-MM-DD>_<HHMMSS>_IMU_<side>-<location>.csv.
      Only the latest file per step and sensor is used; files that session.json marks as
      "redo" or "failed" are skipped. Groups are in chronological order.
    Any other folder: legacy paired JSON recordings, labelled by their position in time.
    """
    folder = Path(folder)
    if not is_session_folder(folder):
        return _find_legacy(folder), []

    info_file = folder / "session.json"
    info = json.loads(info_file.read_text(encoding="utf-8")) if info_file.is_file() else {}
    skipped = {Path(f).name for r in info.get("recordings", [])
               if r.get("status") in ("redo", "failed") for f in r.get("files", [])}

    latest, misnamed = {}, []              # (step, side, location) -> ((date, time), path)
    for p in sorted((folder / "IMU").iterdir()):
        if not p.is_file() or p.name.startswith("."):          # e.g. .DS_Store
            continue
        m = IMU_FILE_RE.match(p.name)
        if not m:
            misnamed.append(p.name)
            continue
        if p.name in skipped:
            continue
        key, stamp = (m["step"], m["side"], m["location"]), (m["date"], m["time"])
        if key not in latest or stamp > latest[key][0]:
            latest[key] = (stamp, p)

    by_step: dict[str, dict[str, Any]] = {}
    for (step, side, location), (stamp, path) in latest.items():
        g = by_step.setdefault(step, {"files": {}, "stamps": []})
        g["files"][(side, location)] = path
        g["stamps"].append(stamp)

    warnings, groups, not_analysed = [], [], []
    for step, g in sorted(by_step.items(), key=lambda kv: min(kv[1]["stamps"])):
        protocol = classify(step)
        if protocol["condition"] in ("rest", "unknown"):
            not_analysed.append(step)
            continue
        date, time = min(g["stamps"])
        if not protocol["is_mvc"]:      # MVC trials may be recorded one arm at a time
            absent = [f"{s}-{loc}" for s in SIDES for loc in ("wrist", "arm") if (s, loc) not in g["files"]]
            if absent:
                warnings.append(f"{step}: no file for {', '.join(absent)}")
        groups.append({"protocol": protocol, "recording_id": f"{step}_{date}_{time}",
                       "files": g["files"], "format": "csv"})
    for i, group in enumerate(groups, start=1):
        group["protocol"]["step"] = i       # position in the session, for display only

    if not_analysed:
        warnings.append(f"Not analysed (rest or not recognised from the name): {', '.join(not_analysed)}")
    if misnamed:
        warnings.append("Files in IMU/ that do not follow RECORDING_CONVENTION.md and were skipped: "
                        f"{', '.join(sorted(misnamed))}")
    return groups, warnings


def load_group(group: dict[str, Any]) -> dict[tuple[str, str], Recording]:
    """Load every IMU file of one group -> {(side, location): Recording}."""
    recs = {}
    for (side, location), path in group["files"].items():
        if group["format"] == "csv":
            recs[(side, location)] = load_imu_csv(path, side, location, group["recording_id"])
        else:
            recs[(side, location)] = load_imu_recording(path, group["sensor_ids"][(side, location)], side)
    return recs


def _fmt_pct(val: Any) -> str:
    return f"{val:.2f}%" if val is not None else "N/A"


def _print_rep_summary(all_results: list[dict[str, Any]]) -> None:
    print("\n--- Repetition Count Summary ---")
    for group in all_results:
        step = group["protocol_step"]
        label = group["label"]
        rec_id = group["recording_id"]
        sides = group["sides"]

        if group["condition"].startswith("mvc"):
            side_names = ", ".join(sides.keys()) if sides else "none"
            print(f"Step {step:2d} | {label:<12} ({rec_id}) -> Isometric MVC hold ({side_names})")
            continue

        left_reps = sides.get("left", {}).get("detected_repetitions")
        right_reps = sides.get("right", {}).get("detected_repetitions")
        expected = sides.get("left", sides.get("right", {})).get("expected_repetitions")

        left_str = f"{left_reps}" if left_reps is not None else "N/A"
        right_str = f"{right_reps}" if right_reps is not None else "N/A"
        exp_str = f" (expected {expected})" if expected is not None else ""
        print(f"Step {step:2d} | {label:<12} ({rec_id}) -> Left: {left_str} reps | Right: {right_str} reps{exp_str}")
        for side_name, s in sides.items():
            for ig in s.get("ignored_handling_reps", []):
                print(f"         ignored {side_name} {ig['position']} movement ({ig['start_s']:.1f}-{ig['end_s']:.1f} s):"
                      f" {ig['reason']}")
    print("--------------------------------")

    print("\n--- Summary of Dynamic Set Metrics ---")
    header = (
        f"{'Set':<13} | {'L Reps':>6} | {'R Reps':>6} | "
        f"{'L Vel Loss':>10} | {'R Vel Loss':>10} | "
        f"{'Peak Spd Asym':>13} | {'Activity Asym':>13}"
    )
    print(header)
    print("-" * len(header))
    for group in all_results:
        if group["condition"].startswith("mvc"):
            continue
        sides = group["sides"]
        left = sides.get("left", {})
        right = sides.get("right", {})
        asym = group.get("asymmetry", {})

        l_reps = left.get("detected_repetitions")
        r_reps = right.get("detected_repetitions")
        l_vloss = left.get("fatigue", {}).get("velocity_loss_percent")
        r_vloss = right.get("fatigue", {}).get("velocity_loss_percent")
        spd_asym = asym.get("peak_angular_speed_percent")
        act_asym = asym.get("integrated_angular_activity_percent")

        print(
            f"{group['label']:<13} | "
            f"{str(l_reps) if l_reps is not None else 'N/A':>6} | "
            f"{str(r_reps) if r_reps is not None else 'N/A':>6} | "
            f"{_fmt_pct(l_vloss):>10} | "
            f"{_fmt_pct(r_vloss):>10} | "
            f"{_fmt_pct(spd_asym):>13} | "
            f"{_fmt_pct(act_asym):>13}"
        )
    print("-" * len(header) + "\n")


def run_pipeline(input_dir: Path, output_dir: Path | None = None):
    session_dir = resolve_session_dir(input_dir)
    session_format = is_session_folder(session_dir)
    if output_dir is None:
        output_dir = session_dir / "ANALYSIS" if session_format else Path("IMU_ANALYSIS")
    output_dir.mkdir(parents=True, exist_ok=True)

    groups, warnings = find_recordings(session_dir)
    if not groups:
        if session_format:
            raise FileNotFoundError(
                f"No analysable recordings in {session_dir / 'IMU'}. Expected files named "
                "<STEP>_<YYYY-MM-DD>_<HHMMSS>_IMU_<side>-<location>.csv (see RECORDING_CONVENTION.md)."
            )
        raise FileNotFoundError(
            f"Nothing to analyse in {session_dir}. Pass a session folder (with an IMU/ subfolder) or a folder "
            "with extracted *_<sensor_id>_imu_stream.json files (OpenSignals ZIP)."
        )

    all_results = []
    all_rep_tables = []
    rep_tables_by_rec = {}
    plot_payload = {}
    for group in groups:
        protocol = group["protocol"]
        recording_id = group["recording_id"]
        group_result = {
            "protocol_step": protocol["step"],
            "condition": protocol["condition"],
            "trial": protocol["trial"],
            "label": protocol["label"],
            "recording_id": recording_id,
            "sensors": {},
            "sides": {},
        }
        recordings = load_group(group)
        for side in SIDES:
            for location in ("wrist", "arm"):
                rec = recordings.get((side, location))
                if rec is None:
                    continue
                group_result["sensors"][f"{side}_{location}"] = {
                    "source_file": rec.source,
                    "sample_rate_hz": round(rec.sample_rate_hz, 3),
                    "sample_count": len(rec.time_s),
                    "duration_s": round(float(rec.time_s[-1]), 3),
                }
                if location != ANALYSIS_LOCATION:
                    continue
                summary, reps, signals = analyse_one(rec, protocol)
                group_result["sides"][side] = summary
                if not reps.empty:
                    reps.insert(0, "protocol_step", protocol["step"])
                    reps.insert(1, "condition", protocol["condition"])
                    reps.insert(2, "trial", protocol["trial"])
                    reps.insert(3, "label", protocol["label"])
                    reps.insert(4, "recording_id", recording_id)
                    reps.insert(5, "side", side)
                    all_rep_tables.append(reps)
                    rep_tables_by_rec[(recording_id, side)] = reps.copy()
                plot_payload.setdefault(side, []).append((recording_id, signals))

        left = group_result["sides"].get("left", {})
        right = group_result["sides"].get("right", {})
        group_result["asymmetry"] = {
            "integrated_angular_activity_percent": asymmetry_percent(
                left.get("mean_integrated_angular_activity"),
                right.get("mean_integrated_angular_activity"),
            ),
            "peak_angular_speed_percent": asymmetry_percent(
                left.get("mean_peak_angular_speed"),
                right.get("mean_peak_angular_speed"),
            ),
            "rep_duration_percent": asymmetry_percent(
                left.get("mean_rep_duration_s"),
                right.get("mean_rep_duration_s"),
            ),
            "interpretation": (
                "Bilateral wrist-IMU movement differences; null for unilateral MVC trials."
            ),
        }
        all_results.append(group_result)

    rep_df = pd.concat(all_rep_tables, ignore_index=True) if all_rep_tables else pd.DataFrame()
    rep_df.to_csv(output_dir / "imu_repetitions.csv", index=False)

    limitations = [
        ("Rep detection and metrics use the wrist IMUs only; the arm IMUs are loaded but not analysed yet."
         if session_format else "One IMU per wrist cannot directly measure elbow joint angle or elbow ROM."),
        "Integrated angular-speed magnitude is a movement-activity proxy, not anatomical ROM.",
        "MVC trials are isometric holds; dynamic repetition counts are omitted for MVC.",
        "Picking up / setting down the dumbbells at the start and end of a recording is removed by a rule "
        "(drop_handling_reps); check the grey bands in the figures.",
        "Gyroscope units are retained as supplied; confirm device metadata before assigning deg/s.",
    ]
    output = {
        "method": "wrist IMU dominant-axis curl cycle detection; protocol-aware MVC, failure, and set analysis",
        "input_format": "session_csv" if session_format else "legacy_json",
        "session": session_dir.name,
        "analysed_location": ANALYSIS_LOCATION,
        "axis_signs_xyz": {side: list(signs) for side, signs in AXIS_SIGNS.items()},
        "protocol_steps": [g["protocol"] for g in groups],
        "measurement_limitations": limitations,
        "warnings": warnings,
        "recordings": all_results,
    }
    if not session_format:
        output["sensor_mapping"] = SENSOR_SIDES
    (output_dir / "imu_results.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    imu_figures.make_all(plot_payload, output_dir)
    summary_txt = _write_onset_summary(output_dir, all_results, rep_tables_by_rec)

    print(f"Processed {len(all_results)} recording group(s).")
    if warnings:
        print("Warnings:", *warnings, sep="\n  - ")
    _print_rep_summary(all_results)
    print(f"Results: {output_dir / 'imu_results.json'}")
    print(f"Repetitions: {output_dir / 'imu_repetitions.csv'}")
    print(f"Onset summary: {summary_txt}")
    return output


def process_session(session_dir) -> dict:
    """Entry point for the backend (same name as emg_pipeline.process_session): writes <session>/ANALYSIS/."""
    return run_pipeline(Path(session_dir))


def main():
    parser = argparse.ArgumentParser(description="Process bilateral IMU recordings (wrist + arm, left + right).")
    parser.add_argument("--input", default=Path("."), type=Path,
                        help="Session folder (or its IMU/ folder); legacy: folder with extracted JSON files")
    parser.add_argument("--output", default=None, type=Path,
                        help="Output folder (default: <session>/ANALYSIS, legacy: IMU_ANALYSIS)")
    args = parser.parse_args()
    run_pipeline(args.input, args.output)


if __name__ == "__main__":
    main()
