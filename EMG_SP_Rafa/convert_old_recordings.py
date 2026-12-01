"""
convert_old_recordings.py - turn old OpenSignals exports into a session folder (RECORDING_CONVENTION.md)

    .venv/bin/python EMG_SP_Rafa/convert_old_recordings.py Recordings/Lucas_Baseline_Measurement Lucas 5

writes data/sessions/<Username>_<date>_<HHMM>/ with EMG/<STEP>_<date>_<HHMMSS>_EMG.csv and session.json.
Date and time come from the OpenSignals file headers. There is no IMU data in the old recordings.
Used to test the processing on the new structure.
"""

import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from emg_pipeline import _load_opensignals  # noqa: E402

STEP_NAMES = [  # old name pattern -> step name
    (r"mvc_r(\d)", "MVC_R{}"),
    (r"mvc_l(\d)", "MVC_L{}"),
    (r"rest", "REST"),
    (r"reps2fail_(\d)", "FAIL_{}"),
    (r"reps_(\d)", "SET_{}"),
]


def step_name(stem: str) -> str | None:
    s = stem.lower()
    for pattern, name in STEP_NAMES:
        m = re.search(pattern, s)
        if m:
            return name.format(*m.groups())
    return None


def header_time(path: Path) -> tuple[str, str]:
    """('2026-11-23', '134541') from the OpenSignals header."""
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("# {"):
                h = next(iter(json.loads(line[2:]).values()))
                hh, mm, ss = (int(float(x)) for x in h["time"].split(":"))   # e.g. "14:16:1.245"
                return h["date"], f"{hh:02d}{mm:02d}{ss:02d}"
    raise ValueError(f"no header in {path}")


def convert(src, username, dumbbell_kg=None, root="data/sessions") -> Path:
    files = []
    for p in sorted(Path(src).rglob("*.txt")):
        step = step_name(p.stem)
        if step:
            files.append((header_time(p), step, p))
    if not files:
        raise SystemExit(f"no OpenSignals files found in {src}")
    files.sort()
    (date, time), _, _ = files[0]
    session = Path(root) / f"{username}_{date}_{time[:4]}"
    (session / "EMG").mkdir(parents=True, exist_ok=True)
    (session / "IMU").mkdir(exist_ok=True)

    recordings = []
    for (d, t), step, p in files:
        right, left, fs = _load_opensignals(p)
        name = f"{step}_{d}_{t}_EMG.csv"
        time_ms = np.arange(len(right)) * 1000 / fs
        np.savetxt(session / "EMG" / name, np.column_stack([time_ms, right, left]),
                   delimiter=",", header="time_ms,right_mV,left_mV", comments="", fmt="%.6f")
        recordings.append({"step": step, "start": f"{d}T{t[:2]}:{t[2:4]}:{t[4:]}",
                           "duration_s": round(len(right) / fs, 1), "status": "ok",
                           "files": [f"EMG/{name}"], "converted_from": str(p)})
        print(f"  {p.name:28s} -> EMG/{name}")

    info = {"session_id": session.name, "username": username,
            "created": recordings[0]["start"], "emg_rate_hz": int(fs), "imu_rate_hz": None,
            "recordings": recordings}
    (session / "session.json").write_text(json.dumps(info, indent=2), encoding="utf-8")

    set_steps = [r["step"] for r in recordings if r["step"].startswith(("SET_", "FAIL_"))]
    exercise = {"exercise": "biceps_curl", "equipment": "dumbbell", "arms": "both",
                "weight_kg": dumbbell_kg, "weight_is_per_hand": True,
                "steps": {s: {"weight_kg": dumbbell_kg} for s in sorted(set_steps)}}
    (session / "exercise.json").write_text(json.dumps(exercise, indent=2), encoding="utf-8")
    return session


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: convert_old_recordings.py <old recordings folder> <Username> [<dumbbell kg>]")
    kg = float(sys.argv[3]) if len(sys.argv) > 3 else None
    print("Session folder:", convert(sys.argv[1], sys.argv[2], kg))
