"""
emg_pipeline.py - EMG analysis of a baseline session (biceps curls, both arms)
==============================================================================

Input : a session folder as defined in RECORDING_CONVENTION.md, as the recording app writes it
            <Username>_<YYYY-MM-DD>_<HHMM>/EMG/<STEP>_<YYYY-MM-DD>_<HHMMSS>_EMG.csv
                                          IMU/<STEP>_<YYYY-MM-DD>_<HHMMSS>_IMU_<position>.csv
                                          session.json
        What each recording is (REST / MVC_R1 / SET_2 / FAIL_3 ...) is its step name, see classify().
Output: results.json + PNG figures, in <session>/ANALYSIS/ (or the given output folder),
        see analyse_baseline().

Run:    .venv/bin/python EMG_SP_Rafa/emg_pipeline.py <session folder> [<output folder>]
Backend: from emg_pipeline import process_session; process_session(<session folder>)

Steps
  1. load + ADC -> mV, flag clipped samples
  2. band-pass 20-450 Hz + 50 Hz notch
  3. MVC per arm  = highest 500 ms moving RMS over that arm's MVC trials
  4. reps         = from the IMU pipeline (IMU_SP_Lucas, run by imu_reps.py; ANALYSIS/imu_repetitions.csv),
                    one window per arm, on the shared time_ms clock. Without IMU data: bursts in the
                    combined left+right EMG envelope (both arms curl together)
  5. per rep      = RMS as %MVC, median frequency, FInsm5 per arm + symmetry index
                    (analyse_rep() works on one rep alone, so the same code can run live)
  6. per set      = fatigue (change from the first to the last reps), asymmetry, tempo
  7. session      = summary, plain-language takeaways, figures, app summary

Thresholds marked DEMO are our own choices for the demo, not values from the literature.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

import numpy as np
from scipy import signal

FS_DEFAULT = 1000                 # Hz, biosignalsplux setting
CLIP_MV = 1.49                    # sensor range is about +-1.5 mV

BAND_HZ = (20, 450)
MVC_WINDOW_S = 0.5
N_REF_REPS = 3                    # reps averaged for "start" and "end" of a set

# DEMO thresholds
FATIGUE_CLEAR_PCT, FATIGUE_MILD_PCT = 10, 5        # median-frequency drop
AMPLITUDE_RISE_PCT = 10                            # RMS rise that confirms fatigue
ONSET_DROP_PCT = 10                                # onset: MDF stays this far below start
MIN_REPS_FOR_FATIGUE = 10                          # shorter sets: values only, no verdict
ASYM_WATCH_PCT, ASYM_NOTABLE_PCT = 10, 20          # |symmetry index|
FATIGUE_ASYM_PP = 3                                # MDF-drop difference between arms
VELOCITY_ASYM_PP = 5                               # IMU velocity-loss difference between arms


# --------------------------------------------------------------------------- loading

def _load_csv(path: Path):
    """EMG/<...>_EMG.csv: time_ms, right_mV, left_mV (the recorder already converted to mV)."""
    import pandas as pd
    df = pd.read_csv(path)
    missing = {"time_ms", "right_mV", "left_mV"} - set(df.columns)
    if missing:
        raise ValueError(f"{path.name}: missing column(s) {sorted(missing)}")
    return df["right_mV"].to_numpy(float), df["left_mV"].to_numpy(float), df["time_ms"].to_numpy(float)


EMG_FILE_RE = re.compile(r"^(?P<step>[A-Z0-9_]+?)_(?P<date>\d{4}-\d{2}-\d{2})_(?P<time>\d{6})_EMG\.csv$")


def is_session_folder(folder) -> bool:
    """True for a session folder following RECORDING_CONVENTION.md (has an EMG/ subfolder)."""
    return (Path(folder) / "EMG").is_dir()


def find_recordings(folder) -> list[dict]:
    """Every EMG recording of a session folder, EMG/<STEP>_<YYYY-MM-DD>_<HHMMSS>_EMG.csv,
    with its step name as label. Only the latest recording of each step is used; recordings
    that session.json marks as "redo" or "failed" are skipped."""
    folder = Path(folder)
    if not is_session_folder(folder):
        raise ValueError(f"{folder} is not a session folder (no EMG/ subfolder, see RECORDING_CONVENTION.md)")

    info_file = folder / "session.json"
    info = json.loads(info_file.read_text(encoding="utf-8")) if info_file.is_file() else {}
    skipped = {Path(f).name for r in info.get("recordings", [])
               if r.get("status") in ("redo", "failed") for f in r.get("files", [])}
    latest = {}
    for p in sorted((folder / "EMG").glob("*_EMG.csv")):
        m = EMG_FILE_RE.match(p.name)
        if not m or p.name in skipped:
            continue
        stamp = m["date"] + m["time"]
        if m["step"] not in latest or stamp > latest[m["step"]][0]:
            latest[m["step"]] = (stamp, p)
    fs = info.get("emg_rate_hz") or FS_DEFAULT
    return [{"path": p, "label": step, "fs": fs} for step, (_, p) in sorted(latest.items())]


def load_recording(rec: dict) -> dict:
    right, left, time_ms = _load_csv(rec["path"])
    fs = float(rec["fs"])
    return {**rec, "fs": fs, "right_mV": right, "left_mV": left, "time_ms": time_ms,
            "recording": rec["path"].name.removesuffix("_EMG.csv"),  # <STEP>_<date>_<time>, = recording_id in imu_repetitions.csv
            "duration_s": len(right) / fs,
            "clipping_pct": {"right": 100 * float(np.mean(np.abs(right) >= CLIP_MV)),
                             "left": 100 * float(np.mean(np.abs(left) >= CLIP_MV))}}


STEP_RE = re.compile(r"^(?:(?P<rest>REST)|MVC_(?P<side>[RL])(?P<mvc>\d+)|(?P<kind>SET|FAIL)_(?P<n>\d+))$")


def classify(step: str) -> dict:
    """Recording type from its step name: REST | MVC_R1..3 / MVC_L1..3 | SET_1..3 | FAIL_1..3."""
    m = STEP_RE.match(step)
    if not m:
        return {"kind": "unknown", "side": None, "index": 1}
    if m["rest"]:
        return {"kind": "rest", "side": None, "index": 1}
    if m["side"]:
        return {"kind": "mvc", "side": "right" if m["side"] == "R" else "left", "index": int(m["mvc"])}
    return {"kind": "failure" if m["kind"] == "FAIL" else "set", "side": None, "index": int(m["n"])}


# --------------------------------------------------------------------------- signal basics

def preprocess(x, fs):
    x = np.asarray(x, float) - np.mean(x)
    b, a = signal.butter(4, BAND_HZ, btype="band", fs=fs)
    x = signal.filtfilt(b, a, x)
    b, a = signal.iirnotch(50, 30, fs=fs)
    return signal.filtfilt(b, a, x)


def envelope(x, fs, cutoff_hz=3.0):
    b, a = signal.butter(2, cutoff_hz, fs=fs)
    return signal.filtfilt(b, a, np.abs(x))


def moving_rms(x, fs, window_s):
    n = max(1, int(window_s * fs))
    return np.sqrt(np.convolve(x ** 2, np.ones(n) / n, mode="valid"))


def rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


def spectrum_features(x, fs) -> dict:
    """Median frequency (Hz) and Dimitrov's FInsm5 of one segment."""
    f, p = signal.welch(x, fs=fs, nperseg=min(256, len(x)))
    keep = (f >= BAND_HZ[0]) & (f <= BAND_HZ[1])
    f, p = f[keep], p[keep]
    cum = np.cumsum(p)
    mdf = float(np.interp(cum[-1] / 2, cum, f))
    finsm5 = float(np.sum(p / f) / np.sum(p * f ** 5))
    return {"mdf_hz": mdf, "finsm5": finsm5}


def line_noise_share(x_raw_mv, fs) -> float:
    """% of power at 48-52 Hz in the unfiltered signal (50 Hz mains)."""
    f, p = signal.welch(np.asarray(x_raw_mv) - np.mean(x_raw_mv), fs=fs, nperseg=1024)
    band = (f >= 20) & (f <= 450)
    mains = (f >= 48) & (f <= 52)
    return 100 * float(p[mains].sum() / p[band].sum())


# --------------------------------------------------------------------------- reps

def detect_reps(right, left, fs) -> list[tuple[int, int, int]]:
    """(start, peak, end) sample indices of each rep, from both arms together."""
    e = sum(envelope(x, fs, 0.8) / np.percentile(envelope(x, fs), 95) for x in (right, left))
    lo, hi = np.percentile(e, 5), np.percentile(e, 95)
    peaks, props = signal.find_peaks(e, distance=int(2.0 * fs), prominence=0.25 * (hi - lo),
                                     height=lo + 0.3 * (hi - lo))
    if len(peaks) == 0:
        return []
    peaks = peaks[props["peak_heights"] >= 0.5 * np.median(props["peak_heights"])]
    period = int(np.median(np.diff(peaks))) if len(peaks) > 1 else int(3 * fs)
    quiet = lo + 0.15 * (hi - lo)

    bounds = [int(a + np.argmin(e[a:b])) for a, b in zip(peaks[:-1], peaks[1:])]
    first = max(0, peaks[0] - period // 2)
    below = np.where(e[first:peaks[0]] < quiet)[0]
    start0 = first + int(below[-1]) if len(below) else first
    last = min(len(e), peaks[-1] + period // 2)
    below = np.where(e[peaks[-1]:last] < quiet)[0]
    end_n = peaks[-1] + int(below[0]) if len(below) else last
    starts = [start0] + bounds
    ends = bounds + [end_n]
    return [(int(s), int(p), int(t)) for s, p, t in zip(starts, peaks, ends)]


def imu_rep_windows(rec: dict, imu: dict) -> list[dict] | None:
    """Rep windows from the IMU (imu_repetitions.csv), as EMG sample indices per arm.

    Each arm has its own IMU, so each arm gets its own window. Left and right reps are paired by
    time overlap (both arms curl together); a rep without a partner on the other arm is left out.
    None when this recording has no usable IMU reps: the EMG rep detection is used instead.
    """
    t = rec.get("time_ms")
    reps = {s: imu.get((rec["recording"], s), []) for s in ("right", "left")}
    if t is None or min(len(v) for v in reps.values()) < 3:
        return None

    def idx(ms):
        return int(np.clip(np.searchsorted(t, ms), 0, len(t) - 1))

    def overlap(a, b):
        return min(a["end_ms"], b["end_ms"]) - max(a["start_ms"], b["start_ms"])

    pairs, used = [], set()
    for r in reps["right"]:
        cands = [(overlap(r, l), i) for i, l in enumerate(reps["left"]) if i not in used and overlap(r, l) > 0]
        if cands:
            i = max(cands)[1]
            used.add(i)
            pairs.append({"right": r, "left": reps["left"][i]})
    windows = []
    for p in pairs:
        w = {}
        for side in ("right", "left"):
            r = p[side]
            w[side] = {"start": idx(r["start_ms"]), "lift_end": idx(r["lift_end_ms"]), "end": idx(r["end_ms"]),
                       "imu": {k: r[k] for k in ("duration_s", "lift_s", "lift_angle_deg",
                                                 "peak_speed_dps", "mean_lift_speed_dps")}}
        windows.append(w)
    return windows if len(windows) >= 3 else None


def _imu_set_metrics(reps: list[dict]) -> dict:
    """Movement fatigue of one arm over a set, from its IMU reps (first vs last reps, as for EMG)."""
    return {"n_reps": len(reps),
            "velocity_loss_pct": -_pct_change([r["mean_lift_speed_dps"] for r in reps]),
            "peak_velocity_loss_pct": -_pct_change([r["peak_speed_dps"] for r in reps]),
            "rom_loss_pct": -_pct_change([r["lift_angle_deg"] for r in reps]),
            "lift_duration_change_pct": _pct_change([r["lift_s"] for r in reps]),
            "mean_lift_speed_dps": float(np.mean([r["mean_lift_speed_dps"] for r in reps])),
            "mean_rom_deg": float(np.mean([r["lift_angle_deg"] for r in reps]))}


def analyse_rep(seg_right, seg_left, mvc_rms_mv: dict, fs) -> dict:
    """Features of ONE rep (filtered EMG of both arms). Used offline and, later, live."""
    out = {}
    for side, seg in (("right", seg_right), ("left", seg_left)):
        out[side] = {"rms_mV": rms(seg),
                     "rms_pct_mvc": 100 * rms(seg) / mvc_rms_mv[side],
                     **spectrum_features(seg, fs)}
    r, l = out["right"]["rms_pct_mvc"], out["left"]["rms_pct_mvc"]
    out["symmetry_index_pct"] = 100 * (r - l) / ((r + l) / 2)   # + right works harder, - left
    return out


# --------------------------------------------------------------------------- sets

def _pct_change(values, n_ref=N_REF_REPS):
    v = np.asarray(values, float)
    n = max(1, min(n_ref, len(v) // 3))
    start, end = v[:n].mean(), v[-n:].mean()
    return 100 * (end - start) / start


def _onset_rep(mdf, n_ref=N_REF_REPS):
    """First rep (1-based) from which the median frequency stays >= 10 % below the start."""
    mdf = np.asarray(mdf, float)
    if len(mdf) < 2 * n_ref + 2:
        return None
    rel = 100 * mdf / mdf[:n_ref].mean()
    smooth = np.convolve(np.pad(rel, 1, mode="edge"), np.ones(3) / 3, mode="valid")
    low = smooth < 100 - ONSET_DROP_PCT
    for i in range(n_ref, len(low) - 1):
        if low[i:].mean() >= 0.8 and low[i]:
            return i + 1
    return None


def _fatigue_level(mdf_change, rms_change):
    drop = -mdf_change
    level = ("clear" if drop >= FATIGUE_CLEAR_PCT else
             "mild" if drop >= FATIGUE_MILD_PCT else "none")
    return {"level": level, "confirmed_by_amplitude": bool(level != "none"
                                                           and rms_change >= AMPLITUDE_RISE_PCT)}


def analyse_set(rec: dict, mvc_rms_mv: dict, imu: dict | None = None) -> dict:
    """One set. Reps come from the IMU (imu_repetitions.csv) when available, else from the EMG itself."""
    fs = rec["fs"]
    right, left = preprocess(rec["right_mV"], fs), preprocess(rec["left_mV"], fs)
    reps = []
    windows = imu_rep_windows(rec, imu or {})
    if windows:
        for i, w in enumerate(windows, start=1):
            r, l = w["right"], w["left"]
            f = analyse_rep(right[r["start"]:r["end"]], left[l["start"]:l["end"]], mvc_rms_mv, fs)
            for side in ("right", "left"):
                f[side]["imu"] = w[side]["imu"]
            reps.append({"rep": i, "t_start_s": min(r["start"], l["start"]) / fs,
                         "t_peak_s": (r["lift_end"] + l["lift_end"]) / 2 / fs,     # top of the curl
                         "t_end_s": max(r["end"], l["end"]) / fs,
                         "duration_s": (r["end"] - r["start"] + l["end"] - l["start"]) / 2 / fs, **f})
    else:
        for i, (s, p, e) in enumerate(detect_reps(right, left, fs), start=1):
            f = analyse_rep(right[s:e], left[s:e], mvc_rms_mv, fs)
            reps.append({"rep": i, "t_start_s": s / fs, "t_peak_s": p / fs, "t_end_s": e / fs,
                         "duration_s": (e - s) / fs, **f})
    out = {"name": rec["label"], "kind": rec["kind"], "index": rec["index"],
           "duration_s": rec["duration_s"], "n_reps": len(reps), "reps": reps,
           "rep_source": "imu" if windows else "emg",
           "clipping_pct": rec["clipping_pct"]}
    if windows:
        out["imu"] = {side: _imu_set_metrics(imu[(rec["recording"], side)]) for side in ("left", "right")}
    if len(reps) < 3:
        out["note"] = "too few reps detected for fatigue analysis"
        return out

    durs = [r["duration_s"] for r in reps]
    out["time_under_tension_s"] = float(np.sum(durs))
    out["mean_rep_s"] = float(np.mean(durs))
    out["rep_duration_change_pct"] = _pct_change(durs)
    out["effort_pct_mvc"] = {s: float(np.mean([r[s]["rms_pct_mvc"] for r in reps]))
                             for s in ("left", "right")}
    out["fatigue"] = {}
    for side in ("left", "right"):
        mdf = [r[side]["mdf_hz"] for r in reps]
        amp = [r[side]["rms_pct_mvc"] for r in reps]
        mdf_change, rms_change = _pct_change(mdf), _pct_change(amp)
        slope = np.polyfit(np.arange(len(mdf)), 100 * np.asarray(mdf) / np.mean(mdf[:N_REF_REPS]), 1)[0]
        out["fatigue"][side] = {
            "mdf_start_hz": float(np.mean(mdf[:N_REF_REPS])),
            "mdf_change_pct": mdf_change,
            "mdf_slope_pct_per_rep": float(slope),
            "rms_change_pct": rms_change,
            "finsm5_change_pct": _pct_change([r[side]["finsm5"] for r in reps]),
            "onset_rep": _onset_rep(mdf),
            **(_fatigue_level(mdf_change, rms_change) if len(reps) >= MIN_REPS_FOR_FATIGUE
               else {"level": "not_assessed", "confirmed_by_amplitude": False})}
    si = [r["symmetry_index_pct"] for r in reps]
    n = max(1, min(N_REF_REPS, len(si) // 3))
    out["asymmetry"] = {"mean_si_pct": float(np.mean(si)),
                        "si_start_pct": float(np.mean(si[:n])),
                        "si_end_pct": float(np.mean(si[-n:]))}
    return out


# --------------------------------------------------------------------------- session

def _asym_level(si):
    a = abs(si)
    return "balanced" if a < ASYM_WATCH_PCT else "watch" if a < ASYM_NOTABLE_PCT else "notable"


def _summarise(mvc, sets, quality) -> dict:
    fail = [s for s in sets if s["kind"] == "failure" and "fatigue" in s]
    analysed = [s for s in sets if "asymmetry" in s]
    all_si = [r["symmetry_index_pct"] for s in analysed for r in s["reps"]]
    mean_si = float(np.mean(all_si)) if all_si else 0.0
    harder = "right" if mean_si > 0 else "left"

    summary = {"mvc_mV": {s: mvc[s]["rms_mV"] for s in ("left", "right")},
               "reps_per_failure_set": [s["n_reps"] for s in fail],
               "reps_per_set": [s["n_reps"] for s in sets if s["kind"] == "set"],
               "asymmetry": {"mean_si_pct": mean_si, "level": _asym_level(mean_si),
                             "harder_working_side": harder if abs(mean_si) >= ASYM_WATCH_PCT else None}}
    if fail:
        # Headline numbers from the first (fresh) failure set; later sets start pre-fatigued.
        main = fail[0]
        sides = ("left", "right")
        drop = {s: -main["fatigue"][s]["mdf_change_pct"] for s in sides}
        rise = {s: main["fatigue"][s]["rms_change_pct"] for s in sides}
        # Which arm tires faster: only when the mean difference over all failure sets is large
        # enough AND the same arm dropped more in most sets.
        diffs = [s["fatigue"]["right"]["mdf_change_pct"] - s["fatigue"]["left"]["mdf_change_pct"]
                 for s in fail]                                   # > 0: left dropped more
        mean_diff = float(np.mean(diffs))
        same_way = np.mean(np.sign(diffs) == np.sign(mean_diff)) > 0.5
        faster = (("left" if mean_diff > 0 else "right")
                  if abs(mean_diff) >= FATIGUE_ASYM_PP and same_way else None)
        si_growth = float(np.mean([abs(s["asymmetry"]["si_end_pct"]) - abs(s["asymmetry"]["si_start_pct"])
                                   for s in fail]))
        imu_fail = [s for s in fail if "imu" in s]
        if imu_fail:
            # Same rule for the IMU: the arm that lost more lifting speed, by enough, in most sets
            vdiffs = [s["imu"]["right"]["velocity_loss_pct"] - s["imu"]["left"]["velocity_loss_pct"]
                      for s in imu_fail]                          # > 0: right slowed down more
            vmean = float(np.mean(vdiffs))
            vsame = np.mean(np.sign(vdiffs) == np.sign(vmean)) > 0.5
            imu_main = imu_fail[0]["imu"]
            summary["movement"] = {
                "main_set": imu_fail[0]["name"],
                "velocity_loss_pct": {s: imu_main[s]["velocity_loss_pct"] for s in sides},
                "rom_loss_pct": {s: imu_main[s]["rom_loss_pct"] for s in sides},
                "velocity_loss_pct_per_set": {s: [x["imu"][s]["velocity_loss_pct"] for x in imu_fail]
                                              for s in sides},
                "faster_slowing_side": (("right" if vmean > 0 else "left")
                                        if abs(vmean) >= VELOCITY_ASYM_PP and vsame else None)}
        summary["fatigue"] = {
            "main_set": main["name"],
            "mdf_drop_pct": drop, "rms_rise_pct": rise,
            "level": {s: main["fatigue"][s]["level"] for s in sides},
            "onset_rep": {s: main["fatigue"][s]["onset_rep"] for s in sides},
            "mdf_drop_pct_per_set": {s: [-x["fatigue"][s]["mdf_change_pct"] for x in fail] for s in sides},
            "faster_fatiguing_side": faster,
            "asymmetry_growth_pp": si_growth}
    summary["quality"] = quality
    return summary


def build_takeaways(summary: dict, sets: list) -> list[str]:
    """Plain-language messages for the analysis page."""
    t = []
    fail = summary.get("reps_per_failure_set", [])
    if fail:
        reps = " → ".join(map(str, fail))
        t.append(f"You did {reps} reps in your sets to failure."
                 + (f" Your last set reached {round(100 * fail[-1] / fail[0])} % of the reps of your first,"
                    " so you had not fully recovered in the 2-minute breaks."
                    if len(fail) > 1 and fail[-1] < 0.8 * fail[0] else ""))

    fat = summary.get("fatigue")
    if fat:
        d = fat["mdf_drop_pct"]
        if max(d.values()) >= FATIGUE_MILD_PCT:
            t.append(f"Your biceps showed signs of fatigue in your first set: the muscle signal slowed down by "
                     f"{d['left']:.0f} % (left) and {d['right']:.0f} % (right) from the first to the last reps.")
        else:
            t.append("Your muscle signal changed little during your first set, so fatigue signs were small.")
        onsets = [o for o in fat["onset_rep"].values() if o]
        if onsets:
            t.append(f"Fatigue started to show from about rep {min(onsets)} of that set.")
        mov = summary.get("movement")
        if mov:
            v = mov["velocity_loss_pct"]
            t.append(f"You also slowed down: your lifting speed dropped {v['left']:.0f} % (left) and "
                     f"{v['right']:.0f} % (right) from the first to the last reps of that set.")
        emg_side = fat["faster_fatiguing_side"]
        imu_side = mov["faster_slowing_side"] if mov else None
        if emg_side and imu_side == emg_side:
            t.append(f"Across your sets to failure, your {emg_side} arm tired faster than your other arm: "
                     "both its muscle signal and its lifting speed show this.")
        elif emg_side and imu_side:
            t.append(f"Across your sets to failure, your {emg_side} arm's muscle signal showed more fatigue, "
                     f"but your {imu_side} arm slowed down more, so neither arm clearly tired faster.")
        elif emg_side or imu_side:
            side, by = (emg_side, "muscle signal") if emg_side else (imu_side, "lifting speed")
            t.append(f"Across your sets to failure, your {side} arm tired faster than your other arm "
                     f"(seen in its {by}).")
        else:
            t.append("Across your sets to failure, neither arm consistently tired faster than the other.")

    asym = summary["asymmetry"]
    if asym["level"] == "balanced":
        t.append(f"Your arms worked evenly: the difference in effort was only {abs(asym['mean_si_pct']):.0f} %.")
    else:
        side = asym["harder_working_side"]
        t.append(f"Your {side} arm worked {abs(asym['mean_si_pct']):.0f} % harder than your other arm "
                 f"compared to its own maximum. This often means the {side} arm is the weaker one.")
    if fat and fat["asymmetry_growth_pp"] >= 5:
        t.append("The difference between your arms grew as you got tired.")
    return t


def app_summary(summary: dict, sets: list) -> dict:
    """Same keys as the placeholder in processing.py (backend / frontend contract)."""
    fail = [s for s in sets if s["kind"] == "failure" and "fatigue" in s]
    main = fail[0] if fail else next((s for s in sets if "fatigue" in s), None)
    imu = main.get("imu") if main else None
    fatigue = {}
    for side in ("left", "right"):
        change = main["fatigue"][side]["mdf_change_pct"] if main else None
        fatigue[side] = {"fatigue_index": None if change is None else int(np.clip(-5 * change, 0, 100)),
                         "emg_median_freq_change_percent": None if change is None else round(change, 1),
                         "velocity_loss_percent": round(imu[side]["velocity_loss_pct"], 1) if imu else None}
    asym = summary["asymmetry"]
    rom = None
    if imu:   # left-right difference in range of motion, like emg_rms_percent
        r, l = imu["right"]["mean_rom_deg"], imu["left"]["mean_rom_deg"]
        rom = round(abs(100 * (r - l) / ((r + l) / 2)), 1)
    reps = ({s: imu[s]["n_reps"] for s in ("left", "right")} if imu else
            {s: main["n_reps"] if main else 0 for s in ("left", "right")})
    return {"main_set": main["name"] if main else None,
            "duration_s": round(main["duration_s"]) if main else None,
            "reps": reps,
            "fatigue": fatigue,
            "imbalance": {"emg_rms_percent": round(abs(asym["mean_si_pct"]), 1),
                          "range_of_motion_percent": rom,
                          "weaker_side": asym["harder_working_side"]}}


def process_session(session_dir) -> dict:
    """Entry point for the backend: analyse a session folder, write <session>/ANALYSIS/."""
    return analyse_baseline(session_dir)


def analyse_baseline(folder, out_dir=None, make_figures=True) -> dict:
    folder = Path(folder)
    found = find_recordings(folder)                 # raises if this is not a session folder
    out_dir = Path(out_dir) if out_dir else folder / "ANALYSIS"
    out_dir.mkdir(parents=True, exist_ok=True)

    recs = []
    for r in found:
        r.update(classify(r["label"]))
        recs.append(load_recording(r))
    unknown = [r["label"] for r in recs if r["kind"] == "unknown"]

    # MVC per arm (only the arm being tested)
    mvc = {}
    for side in ("left", "right"):
        trials = [r for r in recs if r["kind"] == "mvc" and r["side"] == side]
        if not trials:
            raise ValueError(f"no MVC recording for the {side} arm in {folder}")
        vals = {r["label"]: float(moving_rms(preprocess(r[f"{side}_mV"], r["fs"]), r["fs"], MVC_WINDOW_S).max())
                for r in trials}
        mvc[side] = {"rms_mV": max(vals.values()), "trials": vals}
    mvc_rms = {s: mvc[s]["rms_mV"] for s in mvc}

    # Signal quality
    quality = {"warnings": []}
    rest = next((r for r in recs if r["kind"] == "rest"), None)
    if rest:
        q = {}
        for side in ("left", "right"):
            noise = rms(preprocess(rest[f"{side}_mV"], rest["fs"]))
            q[side] = {"rest_noise_uV": 1000 * noise,
                       "snr_db": 20 * np.log10(mvc_rms[side] / noise),
                       "mains_50hz_pct": line_noise_share(rest[f"{side}_mV"], rest["fs"])}
            if q[side]["snr_db"] < 20:
                quality["warnings"].append(f"{side} arm: weak signal compared to noise; check the electrodes")
        quality["rest"] = q

    # IMU pipeline (IMU_SP_Lucas, via imu_reps.py): reps, lifting phase, speed, range of motion, figures
    set_recs = sorted((r for r in recs if r["kind"] in ("failure", "set")),
                      key=lambda r: (r["kind"] == "failure", r["index"]))   # protocol order: normal, failure
    imu, imu_analysis = {}, None
    if (folder / "IMU").is_dir():
        from imu_reps import run_imu_pipeline
        try:
            imu_analysis = run_imu_pipeline(folder, out_dir)
            imu = imu_analysis.pop("reps")
        except Exception as e:     # never lose the EMG analysis because of the IMU
            quality["warnings"].append(f"IMU pipeline failed ({e}); reps detected from the EMG instead")

    sets = [analyse_set(r, mvc_rms, imu) for r in set_recs]
    emg_only = [s["name"] for s in sets if s["rep_source"] == "emg" and imu]
    if emg_only:
        quality["warnings"].append(f"No usable IMU reps for {', '.join(emg_only)}; reps detected from the EMG")
    for s in sets:
        for side in ("left", "right"):
            if s["clipping_pct"][side] > 1:
                quality["warnings"].append(f"{s['name']}: {side} arm clipped {s['clipping_pct'][side]:.1f} % of samples")
    peak_pct = max((r[s]["rms_pct_mvc"] for st in sets for r in st["reps"] for s in ("left", "right")), default=0)
    if peak_pct > 100:
        quality["warnings"].append(
            f"Reps reached {peak_pct:.0f} % of the MVC test: the MVC test was probably not maximal, "
            "so %MVC values are relative to that test, not to true maximum strength")
    if unknown:
        quality["warnings"].append(f"Not recognised and skipped: {', '.join(unknown)}")
    misnamed = [p.name for p in (folder / "EMG").iterdir()
                if p.is_file() and not p.name.startswith(".") and not EMG_FILE_RE.match(p.name)]
    if misnamed:
        quality["warnings"].append("Files in EMG/ that do not follow RECORDING_CONVENTION.md "
                                   f"and were skipped: {', '.join(sorted(misnamed))}")

    # Exercise + weight per step: exercise.json (RECORDING_CONVENTION.md §7), else the
    # dumbbell_kg that the backend saves in session.json (POST /api/weight)
    ex_file, info_file = folder / "exercise.json", folder / "session.json"
    exercise = json.loads(ex_file.read_text(encoding="utf-8")) if ex_file.is_file() else None
    if exercise is None and info_file.is_file():
        info = json.loads(info_file.read_text(encoding="utf-8"))
        if info.get("dumbbell_kg") is not None:
            exercise = {"exercise": info.get("exercise"), "weight_kg": info["dumbbell_kg"],
                        "weight_is_per_hand": True, "source": "session.json"}
    if exercise:
        for s in sets:
            s["weight_kg"] = exercise.get("steps", {}).get(s["name"], {}).get("weight_kg",
                                                                              exercise.get("weight_kg"))
    else:
        quality["warnings"].append("Weight unknown: no exercise.json and no dumbbell_kg in session.json")

    summary = _summarise(mvc, sets, quality)
    results = {
        "session": folder.name,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "exercise": exercise,
        "recordings": [{"name": r["label"], "kind": r["kind"], "side": r["side"],
                        "duration_s": round(r["duration_s"], 1)} for r in recs],
        "mvc": mvc,
        "sets": sets,
        "summary": summary,
        "takeaways": build_takeaways(summary, sets),
        "app": {"session_id": folder.name, **app_summary(summary, sets)},
        "figures": [],
        "imu_analysis": imu_analysis,   # Lucas's IMU pipeline: its figures, warnings and files in ANALYSIS/
    }
    main_rec = next((r for r in set_recs if r["kind"] == "failure"), None)   # first failure set
    if make_figures:
        from emg_figures import make_all
        results["figures"] = make_all(results, main_rec, mvc_rms, out_dir)
    if imu_analysis:
        # Lucas's IMU figures for the app: left vs right wrist movement + the rep detection of the
        # first set to failure (left, right). All his figures stay listed in imu_analysis.figures.
        main_id = main_rec["recording"] if main_rec else None
        results["figures"] += [f for f in imu_analysis["figures"]
                               if f == "fig_imu_left_right_comparison.png"
                               or (main_id and f.endswith(f"_{main_id}.png"))]

    results = _jsonable(results)
    (out_dir / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return results


def _jsonable(o):
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return round(float(o), 3)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, Path):
        return str(o)
    return o


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    if len(sys.argv) < 2:
        sys.exit("usage: emg_pipeline.py <session folder> [<output folder>]")
    res = analyse_baseline(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print("\n".join(["Takeaways:"] + [f"  - {t}" for t in res["takeaways"]]))
    print("Warnings:", *res["summary"]["quality"]["warnings"], sep="\n  - ")
