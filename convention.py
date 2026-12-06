"""
convention.py  -  names, steps and session.json as defined in RECORDING_CONVENTION.md
-------------------------------------------------------------------------------------
Shared by backend.py, movesense_app.py and test_recorder.py, so every part
saves sessions the same way. Change the convention here (and in the .md),
never in the individual scripts.

    data/sessions/<Username>_<YYYY-MM-DD>_<HHMM>/
        session.json
        EMG/<STEP>_<YYYY-MM-DD>_<HHMMSS>_EMG.csv
        IMU/<STEP>_<YYYY-MM-DD>_<HHMMSS>_IMU_<position>.csv     (one per IMU)
        ANALYSIS/results.json, fig_*.png                         (written by processing only)
"""

import json
import re
import threading
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SESSIONS_DIR = HERE / "data" / "sessions"

# --- §2 IMU positions -------------------------------------------------------
POSITIONS = ("left-wrist", "left-arm", "right-wrist", "right-arm")


def norm_position(position):
    """Accept 'left_wrist' / 'Left-Wrist' etc. and return 'left-wrist' (or '' if empty)."""
    return (position or "").strip().lower().replace("_", "-")


# --- §4 Step order: what the app shows ----------------------------------------
# step=None rows are timers only (nothing is recorded).
PROTOCOL = [
    {"step": None, "instruction": "Sensors on: electrodes on both biceps, IMUs on both wrists and both "
                                  "upper arms.", "recording": None, "then": None, "check_connection": True},
    {"step": None, "instruction": "Sit down and relax for 5 minutes.", "recording": None, "then": "5 min timer",
     "timer_s": 300},
    {"step": "REST", "instruction": "Sit still, arms relaxed on your legs.", "recording": "30 s",
     "duration_s": 30, "then": None},
    {"step": "MVC_R1", "instruction": "Right arm. Elbow at 90°, palm up. On Go, pull up as hard as you can "
                                      "for 5 seconds.", "recording": "~8 s", "duration_s": 8, "rest_s": 60},
    {"step": "MVC_R2", "instruction": "same", "recording": "~8 s", "duration_s": 8, "rest_s": 60},
    {"step": "MVC_R3", "instruction": "same", "recording": "~8 s", "duration_s": 8, "rest_s": 60},
    {"step": "MVC_L1", "instruction": "Same for the left arm.", "recording": "~8 s", "duration_s": 8, "rest_s": 60},
    {"step": "MVC_L2", "instruction": "same", "recording": "~8 s", "duration_s": 8, "rest_s": 60},
    {"step": "MVC_L3", "instruction": "same", "recording": "~8 s", "duration_s": 8, "rest_s": 120},
    {"step": None, "instruction": "Choose your weight (suggestion for beginners: 3 kg women / 6 kg men). "
                                  "Saved in session.json.", "recording": None, "choose_weight": True},
    {"step": "SET_1", "instruction": "Both arms together, 8 reps, one curl every ~3 seconds.",
     "recording": "~30 s", "rest_s": 120},
    {"step": "SET_2", "instruction": "same", "recording": "~30 s", "rest_s": 120},
    {"step": "SET_3", "instruction": "same", "recording": "~30 s", "rest_s": 120},
    {"step": "FAIL_1", "instruction": "Same weight, both arms together, one curl every ~3 seconds, until you "
                                      "cannot do another rep.", "recording": "until failure", "rest_s": 120},
    {"step": "FAIL_2", "instruction": "same", "recording": "until failure", "rest_s": 120},
    {"step": "FAIL_3", "instruction": "same", "recording": "until failure", "rest_s": 0},
]
STEPS = [row["step"] for row in PROTOCOL if row["step"]]          # the 13 recorded steps, in order
EXERCISE = "biceps_curl"
EMG_RATE_HZ = 1000


def norm_step(step):
    """'mvc_r1' -> 'MVC_R1'; raises ValueError for names not in §4."""
    s = (step or "").strip().upper()
    if s not in STEPS:
        raise ValueError(f"Unknown step '{step}'. Valid steps: {', '.join(STEPS)}")
    return s


# --- §2 Names ---------------------------------------------------------------
USERNAME_RE = re.compile(r"^[A-Za-z0-9-]+$")


def check_username(username):
    """Letters, digits and '-' only (no spaces, no '_': '_' separates the parts)."""
    if not USERNAME_RE.match(username or ""):
        raise ValueError("Username may only contain letters, digits and '-' (no spaces, no '_')")
    return username


def session_folder_name(username, created: datetime):
    return f"{check_username(username)}_{created:%Y-%m-%d_%H%M}"


def recording_prefix(step, t0: datetime):
    """<STEP>_<YYYY-MM-DD>_<HHMMSS>: same for the EMG file and the IMU files of one recording."""
    return f"{norm_step(step)}_{t0:%Y-%m-%d_%H%M%S}"


def recording_files(prefix, positions, emg: bool) -> dict:
    """Relative paths inside the session folder."""
    return {"emg": f"EMG/{prefix}_EMG.csv" if emg else None,
            "imu": {p: f"IMU/{prefix}_IMU_{norm_position(p)}.csv" for p in positions}}


def iso(dt: datetime):
    return dt.isoformat(timespec="seconds")


# --- §6 session.json -----------------------------------------------------------
class Session:
    """A session folder and its session.json (thread-safe updates)."""

    _lock = threading.Lock()

    def __init__(self, folder):
        self.folder = Path(folder)
        self.file = self.folder / "session.json"

    @property
    def session_id(self):
        return self.folder.name

    @classmethod
    def create(cls, username, profile=None, dumbbell_kg=None, imu_rate_hz=None, imu_positions=None,
               sessions_dir=None, extra=None):
        """New <Username>_<YYYY-MM-DD>_<HHMM>/ with EMG/, IMU/ and session.json."""
        sessions_dir = sessions_dir or SESSIONS_DIR
        now = datetime.now()
        base = session_folder_name(username, now)
        with cls._lock:
            folder, n = Path(sessions_dir) / base, 2
            while folder.exists():                      # second session in the same minute
                folder, n = Path(sessions_dir) / f"{base}-{n}", n + 1
            (folder / "EMG").mkdir(parents=True)
            (folder / "IMU").mkdir()
            data = {"session_id": folder.name, "username": username, "created": iso(now),
                    "profile": profile or {}, "exercise": EXERCISE, "dumbbell_kg": dumbbell_kg,
                    "emg_rate_hz": EMG_RATE_HZ, "imu_rate_hz": imu_rate_hz,
                    "imu_positions": imu_positions or {}, "recordings": [], "answers": {}}
            if extra:
                data.update(extra)
            cls._write(folder / "session.json", data)
        return cls(folder)

    def read(self) -> dict:
        return json.loads(self.file.read_text(encoding="utf-8"))

    def update(self, change):
        """change(data) edits the dict in place; written back atomically under a lock."""
        with self._lock:
            data = self.read()
            change(data)
            self._write(self.file, data)
            return data

    @staticmethod
    def _write(path, data):
        tmp = Path(path).with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)

    # Recordings ------------------------------------------------------------
    def start_recording(self, step, t0: datetime, files: dict):
        """Listed with status 'recording' until Stop (rule 3: not 'ok' before Stop)."""
        entry = {"step": step, "start": iso(t0), "duration_s": None, "status": "recording",
                 "files": [f for f in [files["emg"], *files["imu"].values()] if f], "quality": None}
        self.update(lambda d: d["recordings"].append(entry))

    def finish_recording(self, step, t0: datetime, status, duration_s, quality_message, extra=None):
        """Set status ok/failed. When ok, earlier ok recordings of the same step become 'redo'."""
        start = iso(t0)

        def change(d):
            for r in d["recordings"]:
                if r["step"] == step and r["start"] == start:
                    r.update(status=status, duration_s=duration_s, quality=quality_message, **(extra or {}))
                elif status == "ok" and r["step"] == step and r["status"] == "ok":
                    r["status"] = "redo"
        return self.update(change)

    def mark_unfinished_failed(self):
        """After a crash: recordings still 'recording' were never stopped."""
        def change(d):
            for r in d["recordings"]:
                if r["status"] == "recording":
                    r["status"] = "failed"
        self.update(change)

    def set_answer(self, step, reps_in_reserve):
        self.update(lambda d: d["answers"].update({step: {"reps_in_reserve": reps_in_reserve}}))

    def set_dumbbell(self, kg):
        self.update(lambda d: d.update(dumbbell_kg=kg))

    def recording_running(self) -> bool:
        return any(r["status"] == "recording" for r in self.read()["recordings"])
