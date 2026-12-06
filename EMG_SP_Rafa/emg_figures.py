"""
emg_figures.py - PNG figures for the analysis page (called by emg_pipeline.analyse_session)

  fig_compare.png     workout only: this set vs the baseline sets (lifting speed, range of motion, effort)
  fig_signal.png      first set to failure (workout: the set): muscle activity of both arms, every rep marked
  fig_fatigue.png     baseline only: per rep muscle-signal speed (median frequency) and effort (%MVC)
  fig_asymmetry.png   per rep: which arm works harder, for every set
  fig_sets.png        baseline only: reps per set + average effort per arm

Colours: left arm = blue, right arm = orange in every figure.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import MaxNLocator

LEFT, RIGHT = "#257de0", "#f47230"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BAND = "#efefef"
COLORS = {"left": LEFT, "right": RIGHT}
NAMES = {"left": "Left arm", "right": "Right arm"}

plt.rcParams.update({
    "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
    "font.size": 11, "text.color": INK, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.edgecolor": AXIS, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.major.size": 0, "ytick.major.size": 0,
    "legend.frameon": False, "lines.linewidth": 2, "axes.axisbelow": True,
})


def _set_title(s: dict) -> str:
    return f"Set to failure {s['index']}" if s["kind"] == "failure" else f"Normal set {s['index']}"


def _legend(ax, loc="upper left"):
    ax.legend(loc=loc, ncol=2, handlelength=1.2, fontsize=10, labelcolor=INK2)


def _end_label(ax, x, y, side):
    ax.annotate(NAMES[side].split()[0], (x, y), xytext=(6, 0), textcoords="offset points",
                va="center", fontsize=10, color=INK2)


def fig_signal(rec: dict, set_result: dict, mvc_rms: dict, path: Path):
    from emg_pipeline import envelope, preprocess
    fs = rec["fs"]
    fig, ax = plt.subplots(figsize=(11, 3.8))
    t = np.arange(len(rec["right_mV"])) / fs
    for side in ("left", "right"):
        env = envelope(preprocess(rec[f"{side}_mV"], fs), fs, 1.5) * np.sqrt(np.pi / 2)   # ~RMS level
        ax.plot(t, 100 * env / mvc_rms[side], color=COLORS[side], lw=1.3, label=NAMES[side])
    for r in set_result["reps"]:
        if r["rep"] % 2:
            ax.axvspan(r["t_start_s"], r["t_end_s"], color=BAND, zorder=0, lw=0)
        if r["rep"] == 1 or r["rep"] % 5 == 0:
            ax.text(r["t_peak_s"], 1.0, str(r["rep"]), transform=ax.get_xaxis_transform(),
                    ha="center", va="bottom", fontsize=9, color=INK2)
    ax.set_xlim(0, t[-1])
    ax.set_ylim(bottom=0)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Muscle activity (% MVC)")
    ax.set_title(f"{_set_title(set_result)}: {set_result['n_reps']} reps detected (shaded bands, numbered)",
                 pad=18)
    _legend(ax, "upper right")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def fig_fatigue(sets: list, path: Path):
    fail = [s for s in sets if s["kind"] == "failure" and "fatigue" in s]
    if not fail:
        return False
    fig, axs = plt.subplots(2, len(fail), figsize=(4.2 * len(fail) + 1, 6.4), squeeze=False,
                            sharey="row")
    for j, s in enumerate(fail):
        reps = np.array([r["rep"] for r in s["reps"]])
        for side in ("left", "right"):
            mdf = np.array([r[side]["mdf_hz"] for r in s["reps"]])
            rel = 100 * mdf / s["fatigue"][side]["mdf_start_hz"]
            smooth = np.convolve(np.pad(rel, 1, mode="edge"), np.ones(3) / 3, mode="valid")
            ax = axs[0, j]
            ax.plot(reps, rel, color=COLORS[side], lw=0, marker="o", ms=3, alpha=0.35)
            ax.plot(reps, smooth, color=COLORS[side], label=NAMES[side])
            onset = s["fatigue"][side]["onset_rep"]
            if onset:
                ax.plot(onset, smooth[onset - 1], marker="v", ms=9, color=COLORS[side],
                        markeredgecolor="white", markeredgewidth=1.5, zorder=5)
            eff = [r[side]["rms_pct_mvc"] for r in s["reps"]]
            axs[1, j].plot(reps, eff, color=COLORS[side], label=NAMES[side])
            if j == len(fail) - 1:
                _end_label(axs[0, j], reps[-1], smooth[-1], side)
                _end_label(axs[1, j], reps[-1], eff[-1], side)
        axs[0, j].axhline(100, color=AXIS, lw=1, zorder=0)
        axs[0, j].axhline(90, color=AXIS, lw=1, ls=":", zorder=0)
        axs[0, j].set_title(f"{_set_title(s)} ({s['n_reps']} reps)", fontsize=11)
        axs[1, j].set_xlabel("Rep")
        for ax in axs[:, j]:
            ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    axs[0, 0].set_ylabel("Signal speed\n(% of first 3 reps)")
    axs[1, 0].set_ylabel("Effort per rep\n(% MVC)")
    axs[0, -1].text(1, 89, "10 % drop", va="top", fontsize=9, color=INK2)
    _legend(axs[0, 0], "lower left")
    fig.suptitle("Fatigue: the muscle signal slows down (top) and effort rises (bottom)",
                 x=0.01, ha="left", fontweight="bold", fontsize=13)
    fig.text(0.01, 0.005, "Signal speed = median frequency of the EMG. ▼ = fatigue onset "
             "(stays ≥ 10 % below the start). Dots = single reps, line = 3-rep average.",
             fontsize=9, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return True


def fig_asymmetry(sets: list, path: Path, watch_pct=10):
    sets = [s for s in sets if "asymmetry" in s]
    fig, axs = plt.subplots(1, len(sets), figsize=(2.6 * len(sets) + 1.5, 4.2), sharey=True,
                            gridspec_kw={"width_ratios": [max(s["n_reps"], 8) for s in sets]})
    axs = np.atleast_1d(axs)
    lim = max(40, max(abs(r["symmetry_index_pct"]) for s in sets for r in s["reps"]) * 1.1)
    for ax, s in zip(axs, sets):
        reps = [r["rep"] for r in s["reps"]]
        si = np.array([r["symmetry_index_pct"] for r in s["reps"]])
        ax.axhspan(-watch_pct, watch_pct, color=BAND, zorder=0, lw=0)
        ax.bar(reps, si, width=0.8, color=[RIGHT if v > 0 else LEFT for v in si], zorder=2)
        ax.axhline(0, color=AXIS, lw=1, zorder=3)
        ax.set_title(f"{_set_title(s)}\nmean {abs(s['asymmetry']['mean_si_pct']):.0f} % "
                     f"{'right' if s['asymmetry']['mean_si_pct'] > 0 else 'left'}", fontsize=10,
                     fontweight="normal")
        ax.set_xlabel("Rep")
        ax.set_ylim(-lim, lim)
        ax.set_xlim(0.3, max(reps) + 0.7)
        ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=4))
    axs[0].set_ylabel("← left works harder    right works harder →\n(difference in % MVC, %)")
    axs[0].text(0.5, watch_pct, f"±{watch_pct} % = balanced", fontsize=8, color=INK2, va="bottom")
    fig.suptitle("Left–right balance per rep (relative to each arm's own maximum)",
                 x=0.01, ha="left", fontweight="bold", fontsize=13)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def fig_sets(sets: list, path: Path):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.8), gridspec_kw={"width_ratios": [1, 1.4]})
    names = [("F" if s["kind"] == "failure" else "N") + str(s["index"]) for s in sets]
    x = np.arange(len(sets))
    bars = a1.bar(x, [s["n_reps"] for s in sets], width=0.6, color=INK2)
    a1.bar_label(bars, fontsize=10, color=INK, padding=2)
    a1.set_xticks(x, names)
    a1.set_title("Reps per set")
    a1.set_ylabel("Reps")
    a1.text(0, -0.2, "F = set to failure, N = normal set", transform=a1.transAxes,
            fontsize=9, color=INK2)

    w = 0.38
    for k, side in enumerate(("left", "right")):
        vals = [s.get("effort_pct_mvc", {}).get(side, np.nan) for s in sets]
        a2.bar(x + (k - 0.5) * (w + 0.02), vals, width=w, color=COLORS[side], label=NAMES[side])
    a2.set_xticks(x, names)
    a2.set_title("Average effort per rep")
    a2.set_ylabel("% MVC")
    _legend(a2, "upper right")
    a2.set_ylim(0, max(s.get("effort_pct_mvc", {}).get(sd, 0) for s in sets for sd in COLORS) * 1.25)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def fig_compare(cmp: dict, path: Path):
    """Workout set vs baseline sets: lifting speed, range of motion, effort, per arm."""
    from matplotlib.patches import Patch
    panels = [("lifting_speed_dps", "Lifting speed", "°/s"),
              ("rom_deg", "Range of motion", "°"),
              ("effort_pct_mvc", "Effort (estimate)", "% MVC")]
    def light(hex_color, amount=0.6):            # solid lighter shade (no see-through gridlines)
        rgb = np.array([int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]) / 255
        return tuple(rgb + (1 - rgb) * amount)

    fig, axs = plt.subplots(1, 3, figsize=(12, 4.4))
    w = 0.36
    for ax, (key, title, unit) in zip(axs, panels):
        top = 0
        for i, side in enumerate(("left", "right")):
            p = cmp["per_side"][side]
            base, now = p.get(f"baseline_{key}"), p.get(key)
            if base is None or now is None:
                continue
            ax.bar(i - w / 2 - 0.01, base, width=w, color=light(COLORS[side]))
            ax.bar(i + w / 2 + 0.01, now, width=w, color=COLORS[side])
            change = round(100 * (now - base) / base)
            ax.annotate("0 %" if change == 0 else f"{change:+d} %", (i + w / 2 + 0.01, now), xytext=(0, 3),
                        textcoords="offset points", ha="center", va="bottom", fontsize=10, color=INK)
            top = max(top, base, now)
        ax.set_xticks([0, 1], [NAMES["left"], NAMES["right"]])
        ax.set_title(title)
        ax.set_ylabel(unit)
        ax.set_ylim(0, top * 1.2 if top else 1)
    fig.legend(handles=[Patch(color=light(INK2), label="Baseline sets"), Patch(color=INK2, label="This set")],
               loc="upper right", ncol=2, fontsize=10, labelcolor=INK2, frameon=False)
    fig.suptitle("This set compared with your baseline", x=0.01, ha="left", fontweight="bold", fontsize=13)
    fig.text(0.01, 0.005, f"Baseline = average of {', '.join(cmp['baseline_sets'])} ({cmp['baseline_session_id']}). "
             "Labels: change from the baseline. Effort uses the baseline's maximum test, so it is an estimate.",
             fontsize=9, color=INK2)
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def make_all(results: dict, main_rec: dict | None, mvc_rms: dict, out_dir: Path) -> list[str]:
    out_dir = Path(out_dir)
    sets = results["sets"]
    made = []
    cmp = results["summary"].get("comparison")
    if cmp:                                   # workout: comparison first; one set, so no "reps per set" chart
        fig_compare(cmp, out_dir / "fig_compare.png")
        made.append("fig_compare.png")
    main_set = next((s for s in sets if s["kind"] == "failure"), sets[0] if sets else None)
    if main_rec is not None and main_set is not None:
        fig_signal(main_rec, main_set, mvc_rms, out_dir / "fig_signal.png")
        made.append("fig_signal.png")
    if fig_fatigue(sets, out_dir / "fig_fatigue.png"):
        made.append("fig_fatigue.png")
    if any("asymmetry" in s for s in sets):
        fig_asymmetry(sets, out_dir / "fig_asymmetry.png")
        made.append("fig_asymmetry.png")
    if sets and not cmp:
        fig_sets(sets, out_dir / "fig_sets.png")
        made.append("fig_sets.png")
    return made
