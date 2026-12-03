"""
Bilateral wrist-IMU processing for biceps-curl and MVC protocol recordings.

Protocol order (chronological by recording timestamp):
  1–3 : MVC right arm  (sensor 213330002558)
  4–6 : MVC left arm   (sensor 201730001519)
  7–9 : Failure sets 1, 2, 3 (bilateral)
  10–12: 3 x 8-rep sets 1, 2, 3 (bilateral)

Dependencies:
  pip install numpy scipy pandas matplotlib

Usage:
  uv run python IMU_pipeline.py --input . --output IMU_ANALYSIS
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.signal import butter, find_peaks, sosfiltfilt

import IMU_plotting_2 as imu_figures

# Corrected sensor-to-side mapping verified against unilateral MVC trials 1-6:
#   213330002558 -> right wrist (recordings 1-3)
#   201730001519 -> left wrist  (recordings 4-6)
SENSOR_SIDES = {
    "213330002558": "right",
    "201730001519": "left",
}

# Axis polarity multipliers (x, y, z) applied immediately on load.
AXIS_SIGNS = {
    "left": (-1.0, -1.0, -1.0),
    "right": (-1.0, -1.0, -1.0),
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

DEFAULT_SAMPLE_RATE_HZ = 52.0
LOWPASS_HZ = 5.0
MIN_PHASE_DISTANCE_S = 0.65
MIN_REP_DURATION_S = 0.60
MAX_REP_DURATION_S = 8.0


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


def _dominant_curl_axis(gyro_filtered: np.ndarray) -> np.ndarray:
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
    return proj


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


def detect_repetitions(gyro_filtered: np.ndarray, fs: float):
    magnitude = np.linalg.norm(gyro_filtered, axis=1)
    smooth_mag = lowpass(magnitude, fs, cutoff_hz=3.5)

    dom = lowpass(_dominant_curl_axis(gyro_filtered), fs, cutoff_hz=3.0)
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


def _compute_fatigue_metrics(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty or len(df) < 2:
        return {
            "initial_peak_speed": None,
            "final_peak_speed": None,
            "velocity_loss_percent": None,
            "duration_change_percent": None,
        }
    k = min(3, max(1, len(df) // 3))
    init_spd = float(df["peak_angular_speed"].iloc[:k].mean())
    final_spd = float(df["peak_angular_speed"].iloc[-k:].mean())
    vel_loss = round(100.0 * (init_spd - final_spd) / init_spd, 2) if init_spd > 0 else 0.0

    init_dur = float(df["duration_s"].iloc[:k].mean())
    final_dur = float(df["duration_s"].iloc[-k:].mean())
    dur_change = round(100.0 * (final_dur - init_dur) / init_dur, 2) if init_dur > 0 else 0.0

    return {
        "initial_peak_speed": round(init_spd, 4),
        "final_peak_speed": round(final_spd, 4),
        "velocity_loss_percent": vel_loss,
        "duration_change_percent": dur_change,
    }


def analyse_one(rec: Recording, protocol: dict[str, Any]):
    acc_f, gyro_f, gyro_bias = preprocess_recording(rec)
    mag = np.linalg.norm(gyro_f, axis=1)
    smooth_mag = lowpass(mag, rec.sample_rate_hz, cutoff_hz=3.5)
    integrate = getattr(np, "trapezoid", getattr(np, "trapz", None))

    if protocol["is_mvc"]:
        peaks = np.empty(0, dtype=int)
        rep_bounds = []
        threshold = None
        df = pd.DataFrame()
        trim = int(2.0 * rec.sample_rate_hz)
        hold_gyro = gyro_f[trim:-trim] if len(gyro_f) > 2 * trim + 10 else gyro_f
        hold_mag = np.linalg.norm(hold_gyro, axis=1)
        fatigue = {
            "initial_peak_speed": None,
            "final_peak_speed": None,
            "velocity_loss_percent": None,
            "duration_change_percent": None,
        }
        mvc_stability = {
            "hold_mean_angular_speed": round(float(np.mean(hold_mag)), 4),
            "hold_rms_angular_speed": round(float(np.sqrt(np.mean(hold_mag ** 2))), 4),
            "hold_max_angular_speed": round(float(np.max(hold_mag)), 4),
        }
    else:
        smooth_mag, peaks, rep_bounds, threshold = detect_repetitions(gyro_f, rec.sample_rate_hz)
        mvc_stability = None
        rep_rows = []
        for rep_no, (start, end) in enumerate(rep_bounds, start=1):
            segment = gyro_f[start:end + 1]
            duration = (end - start) / rec.sample_rate_hz
            seg_mag = np.linalg.norm(segment, axis=1)
            integrated_activity = float(integrate(seg_mag, dx=1.0 / rec.sample_rate_hz))
            peak_speed = float(np.max(seg_mag))
            mean_speed = float(np.mean(seg_mag))
            rep_rows.append({
                "rep": rep_no,
                "start_s": round(float(rec.time_s[start]), 4),
                "end_s": round(float(rec.time_s[end]), 4),
                "duration_s": round(float(duration), 4),
                "peak_angular_speed": round(peak_speed, 4),
                "mean_angular_speed": round(mean_speed, 4),
                "integrated_angular_activity": round(integrated_activity, 4),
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
        "mean_rep_duration_s": _mean(df, "duration_s"),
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


def run_pipeline(input_dir: Path, output_dir: Path):
    output_dir.mkdir(parents=True, exist_ok=True)
    recording_groups = discover_recordings(input_dir)
    if not recording_groups:
        raise FileNotFoundError(
            "No paired-format *_<sensor_id>_imu_stream.json files found. "
            "Extract the OpenSignals ZIP first."
        )

    all_results = []
    all_rep_tables = []
    plot_payload = {}
    for idx, (recording_id, sensor_files) in enumerate(sorted(recording_groups.items())):
        protocol = _get_protocol_meta(idx)
        group_result = {
            "protocol_step": protocol["step"],
            "condition": protocol["condition"],
            "trial": protocol["trial"],
            "label": protocol["label"],
            "recording_id": recording_id,
            "sides": {},
        }
        for sensor_id, side in SENSOR_SIDES.items():
            path = sensor_files.get(sensor_id)
            if path is None:
                continue
            rec = load_imu_recording(path, sensor_id, side)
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

    output = {
        "method": "wrist IMU dominant-axis curl cycle detection; protocol-aware MVC, failure, and 8-rep set analysis",
        "sensor_mapping": SENSOR_SIDES,
        "axis_signs_xyz": {side: list(signs) for side, signs in AXIS_SIGNS.items()},
        "protocol_steps": PROTOCOL_STEPS,
        "measurement_limitations": [
            "One IMU per wrist cannot directly measure elbow joint angle or elbow ROM.",
            "Integrated angular-speed magnitude is a movement-activity proxy, not anatomical ROM.",
            "MVC trials (steps 1-6) are isometric holds; dynamic repetition counts are omitted for MVC.",
            "Gyroscope units are retained as supplied; confirm device metadata before assigning deg/s.",
        ],
        "recordings": all_results,
    }
    (output_dir / "imu_results.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    imu_figures.make_all(plot_payload, output_dir)

    print(f"Processed {len(all_results)} recording group(s).")
    _print_rep_summary(all_results)
    print(f"Results: {output_dir / 'imu_results.json'}")
    print(f"Repetitions: {output_dir / 'imu_repetitions.csv'}")
    return output


def main():
    parser = argparse.ArgumentParser(description="Process bilateral wrist IMU recordings.")
    parser.add_argument("--input", default=Path("."), type=Path, help="Directory containing extracted JSON files")
    parser.add_argument("--output", default=Path("IMU_ANALYSIS"), type=Path)
    args = parser.parse_args()
    run_pipeline(args.input, args.output)


if __name__ == "__main__":
    main()