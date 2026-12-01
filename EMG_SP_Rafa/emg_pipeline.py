"""
emg_pipeline.py - EMG analysis of a baseline session (biceps curls, both arms)
==============================================================================

Input : a session folder as defined in RECORDING_CONVENTION.md
            <Username>_<YYYY-MM-DD>_<HHMM>/EMG/<STEP>_<YYYY-MM-DD>_<HHMMSS>_EMG.csv  (+ session.json)
        or a folder of old OpenSignals .txt exports (e.g. Lucas_MVC_R1.txt, Lucas_Reps2Fail_2.txt).
        What each recording is (rest / MVC / set) is read from its name, see classify().
Output: results.json + PNG figures, in <session>/ANALYSIS/ for a session folder
        (or the given output folder), see analyse_baseline().

Run:    .venv/bin/python EMG_SP_Rafa/emg_pipeline.py <session folder> [<output folder>]
Backend: from emg_pipeline import process_session; process_session(<session folder>)

Steps
  1. load + ADC -> mV, flag clipped samples
  2. band-pass 20-450 Hz + 50 Hz notch
  3. MVC per arm  = highest 500 ms moving RMS over that arm's MVC trials
  4. reps         = bursts in the combined left+right envelope (both arms curl together)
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
ADC_BITS = 16
VCC_V, GAIN = 3.0, 1000           # biosignalsplux EMG transfer function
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


# --------------------------------------------------------------------------- loading

def adc_to_mv(adc):
    return ((np.asarray(adc, float) / 2 ** ADC_BITS) - 0.5) * VCC_V / GAIN * 1000


def _load_opensignals(path: Path):
    header = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.startswith("#"):
                break
            if line.startswith("# {"):
                header = next(iter(json.loads(line[2:]).values()))
    data = np.loadtxt(path, comments="#")
    cols = header.get("column", ["nSeq", "DI", "CH1", "CH5"])
    right = data[:, cols.index("CH1")]     # CH1 = right biceps
    left = data[:, cols.index("CH5")]      # CH5 = left biceps
    return adc_to_mv(right), adc_to_mv(left), header.get("sampling rate", FS_DEFAULT)


def _load_csv(path: Path, fs: float):
    import pandas as pd
    df = pd.read_csv(path)
    cols = {c.lower(): c for c in df.columns}

    def pick(side):
        mv = [c for c in cols if side in c and "mv" in c]
        raw = [c for c in cols if side in c and "raw" in c]
        if mv:
            return df[cols[mv[0]]].to_numpy(float)
        if raw:
            return adc_to_mv(df[cols[raw[0]]].to_numpy(float))
        raise ValueError(f"{path.name}: no '{side}' EMG column in {list(df.columns)}")

    return pick("right"), pick("left"), fs


EMG_FILE_RE = re.compile(r"^(?P<step>[A-Z0-9_]+?)_(?P<date>\d{4}-\d{2}-\d{2})_(?P<time>\d{6})_EMG\.csv$")


def is_session_folder(folder) -> bool:
    """True for a session folder following RECORDING_CONVENTION.md (has an EMG/ subfolder)."""
    return (Path(folder) / "EMG").is_dir()


def find_recordings(folder) -> list[dict]:
    """Every EMG recording in `folder`, with its step name as label.

    Session folder (RECORDING_CONVENTION.md): EMG/<STEP>_<YYYY-MM-DD>_<HHMMSS>_EMG.csv.
      Only the latest recording of each step is used; recordings that session.json marks
      as "redo" or "failed" are skipped.
    Any other folder: OpenSignals .txt exports, labelled by file name (old recordings).
    """
    folder = Path(folder)
    if not is_session_folder(folder):
        return [{"path": p, "label": p.stem, "format": "opensignals"}
                for p in sorted(folder.rglob("*.txt"))]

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
    return [{"path": p, "label": step, "format": "csv", "fs": fs}
            for step, (_, p) in sorted(latest.items())]


def load_recording(rec: dict) -> dict:
    if rec["format"] == "opensignals":
        right, left, fs = _load_opensignals(rec["path"])
    else:
        right, left, fs = _load_csv(rec["path"], rec["fs"])
    return {**rec, "fs": float(fs), "right_mV": right, "left_mV": left,
            "duration_s": len(right) / fs,
            "clipping_pct": {"right": 100 * float(np.mean(np.abs(right) >= CLIP_MV)),
                             "left": 100 * float(np.mean(np.abs(left) >= CLIP_MV))}}


def classify(label: str) -> dict:
    """Recording type from its name: rest | mvc | failure | set (+ side, number)."""
    s = label.lower()
    num = re.findall(r"\d+", s)
    index = int(num[-1]) if num else 1
    m = re.search(r"mvc[_\- ]?(right|left|r|l)", s)
    if m:
        return {"kind": "mvc", "side": "right" if m.group(1).startswith("r") else "left",
                "index": index}
    if "rest" in s:
        return {"kind": "rest", "side": None, "index": index}
    if "fail" in s:
        return {"kind": "failure", "side": None, "index": index}
    if re.search(r"rep|set|fixed|light", s):
        return {"kind": "set", "side": None, "index": index}
    return {"kind": "unknown", "side": None, "index": index}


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


def analyse_set(rec: dict, mvc_rms_mv: dict) -> dict:
    fs = rec["fs"]
    right, left = preprocess(rec["right_mV"], fs), preprocess(rec["left_mV"], fs)
    reps = []
    for i, (s, p, e) in enumerate(detect_reps(right, left, fs), start=1):
        f = analyse_rep(right[s:e], left[s:e], mvc_rms_mv, fs)
        reps.append({"rep": i, "t_start_s": s / fs, "t_peak_s": p / fs, "t_end_s": e / fs,
                     "duration_s": (e - s) / fs, **f})
    out = {"name": rec["label"], "kind": rec["kind"], "index": rec["index"],
           "duration_s": rec["duration_s"], "n_reps": len(reps), "reps": reps,
           "clipping_pct": rec["clipping_pct"]}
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
        if fat["faster_fatiguing_side"]:
            t.append(f"Across your sets to failure, your {fat['faster_fatiguing_side']} arm tired faster "
                     "than your other arm.")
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
    fatigue = {}
    for side in ("left", "right"):
        change = main["fatigue"][side]["mdf_change_pct"] if main else None
        fatigue[side] = {"fatigue_index": None if change is None else int(np.clip(-5 * change, 0, 100)),
                         "emg_median_freq_change_percent": None if change is None else round(change, 1)}
    asym = summary["asymmetry"]
    return {"reps": {"left": main["n_reps"] if main else 0, "right": main["n_reps"] if main else 0},
            "fatigue": fatigue,
            "imbalance": {"emg_rms_percent": round(abs(asym["mean_si_pct"]), 1),
                          "range_of_motion_percent": None,          # from the IMU (Lucas)
                          "weaker_side": asym["harder_working_side"]}}


def process_session(session_dir) -> dict:
    """Entry point for the backend: analyse a session folder, write <session>/ANALYSIS/."""
    return analyse_baseline(session_dir)


def analyse_baseline(folder, out_dir=None, make_figures=True) -> dict:
    folder = Path(folder)
    out_dir = Path(out_dir) if out_dir else (folder / "ANALYSIS" if is_session_folder(folder) else folder)
    out_dir.mkdir(parents=True, exist_ok=True)

    recs = []
    for r in find_recordings(folder):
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

    sets = [analyse_set(r, mvc_rms) for r in sorted(
        (r for r in recs if r["kind"] in ("failure", "set")),
        key=lambda r: (r["kind"] == "failure", r["index"]))]      # protocol order: normal sets, then failure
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
    if is_session_folder(folder):
        misnamed = [p.name for p in (folder / "EMG").iterdir()
                    if p.is_file() and not EMG_FILE_RE.match(p.name)]
        if misnamed:
            quality["warnings"].append("Files in EMG/ that do not follow RECORDING_CONVENTION.md "
                                       f"and were skipped: {', '.join(sorted(misnamed))}")

    # Exercise + weight per step (exercise.json, RECORDING_CONVENTION.md §7)
    ex_file = folder / "exercise.json"
    exercise = json.loads(ex_file.read_text(encoding="utf-8")) if ex_file.is_file() else None
    if exercise:
        for s in sets:
            s["weight_kg"] = exercise.get("steps", {}).get(s["name"], {}).get("weight_kg",
                                                                              exercise.get("weight_kg"))
    elif is_session_folder(folder):
        quality["warnings"].append("exercise.json is missing: exercise and weight unknown")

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
        "app": app_summary(summary, sets),
        "figures": [],
    }
    if make_figures:
        from emg_figures import make_all
        main_rec = next((r for r in recs if r["kind"] == "failure" and r["index"] == 1), None)
        results["figures"] = make_all(results, main_rec, mvc_rms, out_dir)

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
