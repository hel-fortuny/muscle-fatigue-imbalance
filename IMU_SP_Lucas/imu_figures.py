"""Plotting functions for IMU_pipeline.py."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


def _safe_name(value):
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in str(value))


def make_all(payload, output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for side, recordings in payload.items():
        for recording_id, sig in recordings:
            _plot_detection(side, recording_id, sig, output_dir)
    _plot_side_comparison(payload, output_dir)


def _plot_detection(side, recording_id, sig, out):
    t = sig["time_s"]
    gyro = sig["gyro"]
    mag = sig["gyro_magnitude"]
    smooth = sig["smoothed_magnitude"]
    peaks = sig["peaks"]
    bounds = sig["rep_bounds"]
    label = sig.get("label", recording_id)

    fig, axes = plt.subplots(2, 1, figsize=(12, 7), sharex=True)
    for i, axis in enumerate(("x", "y", "z")):
        axes[0].plot(t, gyro[:, i], label=f"Gyro {axis}")
    axes[0].set_ylabel("Gyroscope signal (axis-flipped, device units)")
    axes[0].legend(ncol=3)
    axes[0].grid(True, alpha=0.25)

    axes[1].plot(t, mag, alpha=0.45, label="Magnitude")
    axes[1].plot(t, smooth, label="Smoothed magnitude")
    if len(peaks):
        axes[1].scatter(t[peaks], smooth[peaks], marker="x", label="Detected peaks")
    for start, end in bounds:
        axes[1].axvspan(t[start], t[end], alpha=0.15)
    for k, (start, end) in enumerate(sig.get("discarded_bounds", [])):   # pick-up / set-down, not counted as reps
        axes[1].axvspan(t[start], t[end], facecolor="0.6", alpha=0.35, hatch="//", edgecolor="0.4",
                        label="Ignored (pick-up / set-down)" if k == 0 else None)
    axes[1].set_xlabel("Time (s)")
    axes[1].set_ylabel("Angular-speed magnitude")
    axes[1].legend()
    axes[1].grid(True, alpha=0.25)
    fig.suptitle(f"{label} — {side.title()} wrist ({recording_id})")
    fig.tight_layout()
    fig.savefig(out / f"fig_{_safe_name(label)}_{side}_{_safe_name(recording_id)}.png", dpi=150)
    plt.close(fig)


def _plot_side_comparison(payload, out):
    # Compare the first bilateral dynamic recording available on both sides
    left_map = {rec_id: sig for rec_id, sig in payload.get("left", []) if not sig.get("is_mvc")}
    right_map = {rec_id: sig for rec_id, sig in payload.get("right", []) if not sig.get("is_mvc")}
    common_ids = sorted(set(left_map) & set(right_map))
    if not common_ids:
        return

    rec_id = common_ids[0]
    label = left_map[rec_id].get("label", rec_id)
    fig, ax = plt.subplots(figsize=(12, 4.5))
    ax.plot(left_map[rec_id]["time_s"], left_map[rec_id]["smoothed_magnitude"], label=f"Left ({label})")
    ax.plot(right_map[rec_id]["time_s"], right_map[rec_id]["smoothed_magnitude"], label=f"Right ({label})")
    ax.set_xlabel("Time from recording start (s)")
    ax.set_ylabel("Smoothed gyroscope magnitude")
    ax.set_title(f"Left vs. Right wrist movement — {label} ({rec_id})")
    ax.grid(True, alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out / "fig_imu_left_right_comparison.png", dpi=150)
    plt.close(fig)