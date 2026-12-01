"""
backend.py  -  Flask backend for the baseline-session demo
-----------------------------------------------------------
Endpoints from the Demo Plan ("How the communication works"), plus a few
helpers marked (extra). The app only talks to this server; the server controls
the Movesense IMUs and the PLUX EMG, saves every step into the session folder,
runs the quick quality check after each Stop and process_session() on Analyse.

Install once:  py -m pip install flask flask-cors bleak
Run:           py backend.py            (Mac: .venv/bin/python backend.py)
Base URL:      http://localhost:5000/api
App:           put the frontend (index.html, js, css) in a folder "frontend/"
               next to this file and open http://localhost:5000/

Plan endpoints                       Extra helpers
  POST /api/profile                    GET  /api/health
  POST /api/connect                    GET  /api/profile/<user_id>
  POST /api/session                    GET  /api/steps
  POST /api/record/start               GET  /api/status
  POST /api/record/stop                POST /api/answer
  POST /api/analyse                    GET  /api/devices, PUT /api/devices/<serial>/position
  GET  /api/results/<session_id>       GET  /api/sessions, GET /api/files/<session_id>/<file>
                                       POST /api/disconnect

Errors always come back as {"error": "<code>", "message": "<text for the user>"}.
"""

import json
import re
import shutil
import threading
import traceback
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from movesense_recorder import (DEFAULT_IMU_RATE, HERE, IMU_RATES, SESSIONS_DIR,
                                MovesenseRecorder, RecorderError, write_json)
from processing import process_session
from quality import check_recording

HOST, PORT = "127.0.0.1", 5000
USERS_DIR = HERE / "data" / "users"
FRONTEND_DIR = HERE / "frontend"

# Baseline session steps (Demo Plan, "Baseline session the app guides")
STEPS = ["rest",
         "mvc_right_1", "mvc_right_2", "mvc_right_3",
         "mvc_left_1", "mvc_left_2", "mvc_left_3",
         "light_set",
         "fixed_set_1", "fixed_set_2", "fixed_set_3",
         "failure_set_1", "failure_set_2", "failure_set_3"]
FITNESS_LEVELS = ("beginner", "intermediate", "advanced")

app = Flask(__name__)
CORS(app)                                  # the app may also run on another port
rec = MovesenseRecorder()
lock = threading.Lock()                    # protects session.json / profile writes
current = {"session_id": None, "step": None, "weight_kg": None}   # the recording in progress

HTTP_CODES = {
    "invalid_request": 400, "invalid_position": 400, "invalid_rate": 400, "unknown_step": 400,
    "invalid_profile": 400, "not_found": 404,
    "session_not_found": 404, "user_not_found": 404, "sensor_not_found": 404,
    "results_not_found": 404, "file_not_found": 404,
    "already_recording": 409, "not_connected": 409, "positions_missing": 409, "not_recording": 409,
}


class ApiError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


@app.errorhandler(ApiError)
@app.errorhandler(RecorderError)
def handle_known_error(e):
    return jsonify(error=e.code, message=e.message), HTTP_CODES.get(e.code, 500)


@app.errorhandler(404)
def handle_not_found(_e):
    return jsonify(error="not_found", message="Unknown endpoint"), 404


@app.errorhandler(405)
def handle_wrong_method(_e):
    return jsonify(error="method_not_allowed", message="Wrong HTTP method for this endpoint"), 405


@app.errorhandler(Exception)
def handle_unexpected(e):
    traceback.print_exc()
    return jsonify(error="server_error", message=str(e) or type(e).__name__), 500


# --- Helpers -----------------------------------------------------------------
def body() -> dict:
    data = request.get_json(silent=True)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ApiError("invalid_request", "The request body must be a JSON object")
    return data


def required(data, key):
    if data.get(key) in (None, ""):
        raise ApiError("invalid_request", f"'{key}' is missing")
    return data[key]


def plain_id(value, code, what):
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", str(value or "")):
        raise ApiError(code, f"Unknown {what} {value}")
    return str(value)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def session_folder(session_id) -> Path:
    folder = SESSIONS_DIR / plain_id(session_id, "session_not_found", "session")
    if not (folder / "session.json").is_file():
        raise ApiError("session_not_found", f"Unknown session {session_id}")
    return folder


def update_session(folder: Path, change):
    """Read session.json, let change(data) modify it, write it back."""
    with lock:
        data = read_json(folder / "session.json")
        change(data)
        write_json(folder / "session.json", data)
        return data


def number(data, key, low, high):
    value = data.get(key)
    if value in (None, ""):
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ApiError("invalid_request", f"'{key}' must be a number")
    if not low <= value <= high:
        raise ApiError("invalid_request", f"'{key}' must be between {low} and {high}")
    return value


# --- Plan endpoints --------------------------------------------------------------
@app.post("/api/profile")
def create_profile():
    """name, age, height, weight, fitness level -> user_id"""
    data = body()
    level = str(required(data, "fitness_level")).lower()
    if level not in FITNESS_LEVELS:
        raise ApiError("invalid_profile", f"fitness_level must be one of {', '.join(FITNESS_LEVELS)}")
    profile = {"name": str(required(data, "name")).strip(),
               "age": number(data, "age", 10, 100),
               "height_cm": number(data, "height", 100, 230),
               "weight_kg": number(data, "weight", 30, 250),
               "fitness_level": level}
    with lock:
        USERS_DIR.mkdir(parents=True, exist_ok=True)
        taken = [int(p.name[1:]) for p in USERS_DIR.glob("U[0-9]*") if p.name[1:].isdigit()]
        user_id = f"U{max(taken, default=0) + 1:02d}"
        (USERS_DIR / user_id).mkdir()
        profile = {"user_id": user_id, **profile, "created_at": datetime.now().astimezone().isoformat()}
        write_json(USERS_DIR / user_id / "profile.json", profile)
    return jsonify(user_id=user_id, profile=profile)


@app.post("/api/connect")
def connect():
    """Connect the IMUs and check the PLUX hub -> connected yes/no for each.
    Send {"emg": false} to skip the EMG check (e.g. on Windows)."""
    data = body()
    devices = rec.connect()
    imus = [i for i in devices["imus"] if i["usable"]]
    if data.get("emg", True):
        emg = rec.check_emg()
    else:
        emg = {"connected": False, "message": "EMG check skipped"}
    return jsonify(
        imu={"connected": bool(imus), "count": len(imus), "expected": rec.max_sensors,
             "sensors": [{k: i[k] for k in ("serial", "position", "state")} for i in devices["imus"]]},
        emg=emg,
    )


@app.post("/api/session")
def create_session():
    """user_id -> session_id (creates the session folder)"""
    user_id = plain_id(required(body(), "user_id"), "user_not_found", "user")
    if not (USERS_DIR / user_id / "profile.json").is_file():
        raise ApiError("user_not_found", f"Unknown user {user_id}")
    with lock:
        base = f"{user_id}_{datetime.now():%Y-%m-%d_%H%M}"
        session_id, n = base, 2
        while (SESSIONS_DIR / session_id).exists():
            session_id, n = f"{base}_{n}", n + 1
        folder = SESSIONS_DIR / session_id
        folder.mkdir(parents=True)
        write_json(folder / "session.json", {
            "session_id": session_id, "user_id": user_id,
            "date": datetime.now().astimezone().isoformat(timespec="seconds"),
            "steps": STEPS, "weights": {}, "answers": {}, "recordings": {},
        })
    return jsonify(session_id=session_id, folder=str(folder))


@app.post("/api/record/start")
def record_start():
    """session_id, step name (+ optional weight_kg, imu_rate, emg) -> recording started"""
    data = body()
    folder = session_folder(required(data, "session_id"))
    step = str(required(data, "step"))
    if step not in STEPS:
        raise ApiError("unknown_step", f"Unknown step '{step}'. Valid steps: {', '.join(STEPS)}")
    try:
        imu_rate = int(data.get("imu_rate", DEFAULT_IMU_RATE))
    except (TypeError, ValueError):
        raise ApiError("invalid_rate", f"imu_rate must be one of {IMU_RATES}")
    weight = number(data, "weight_kg", 0, 100)
    emg = bool(data["emg"]) if "emg" in data else rec.plux_sdk_found()
    if rec.running:
        raise ApiError("already_recording", "A recording is already running")

    # Redo: move the files of an earlier attempt of this step to redo/
    old = read_json(folder / "session.json")["recordings"].get(step)
    if old:
        redo_dir = folder / "redo"
        redo_dir.mkdir(exist_ok=True)
        attempt = len({p.name.split("_")[0] for p in redo_dir.glob(f"attempt*_{step}_*")}) + 1
        names = list(old["files"]["imu"].values()) + ([old["files"]["emg"]] if old["files"].get("emg") else [])
        for name in names:
            if (folder / name).is_file():
                shutil.move(str(folder / name), str(redo_dir / f"attempt{attempt}_{name}"))

    started = rec.start(folder, step=step, imu_rate=imu_rate, emg=emg)
    current.update(session_id=folder.name, step=step, weight_kg=weight)
    return jsonify(recording=True, session_id=folder.name, step=step,
                   start_time=datetime.now().astimezone().isoformat(timespec="milliseconds"),
                   emg=emg, files=started["files"])


@app.post("/api/record/stop")
def record_stop():
    """-> file names, duration, quick quality check ("OK" or "redo: ...")"""
    info = rec.stop()
    folder = Path(info["folder"])
    quality = check_recording(folder, info)
    entry = {k: info[k] for k in ("files", "started_at", "stopped_at", "duration_s", "imu_rate_hz",
                                  "sensors", "imu_samples", "emg", "emg_rate_hz", "emg_channels",
                                  "emg_samples", "error")}
    entry["weight_kg"] = current["weight_kg"]
    entry["quality"] = quality
    step = info["step"]

    def change(data):
        data["recordings"][step] = entry
        if current["weight_kg"] is not None:
            data["weights"][step] = current["weight_kg"]
    update_session(folder, change)
    current.update(session_id=None, step=None, weight_kg=None)

    files = list(info["files"]["imu"].values()) + ([info["files"]["emg"]] if info["files"].get("emg") else [])
    return jsonify(session_id=folder.name, step=step, files=files,
                   duration_s=info["duration_s"], quality=quality)


@app.post("/api/analyse")
def analyse():
    """session_id -> runs the processing; returns when results.json is ready"""
    folder = session_folder(required(body(), "session_id"))
    if rec.running and current["session_id"] == folder.name:
        raise ApiError("already_recording", "Stop the recording before analysing")
    try:
        returned = process_session(folder)
    except Exception as e:
        traceback.print_exc()
        return jsonify(error="processing_failed", message=str(e) or type(e).__name__), 500
    if not (folder / "results.json").is_file():
        if not isinstance(returned, dict):
            return jsonify(error="processing_failed",
                           message="process_session() did not write results.json"), 500
        write_json(folder / "results.json", returned)
    update_session(folder, lambda d: d.update(analysed_at=datetime.now().astimezone().isoformat(timespec="seconds")))
    return results(folder.name)


@app.get("/api/results/<session_id>")
def results(session_id):
    """-> results.json + links to the figures"""
    folder = session_folder(session_id)
    if not (folder / "results.json").is_file():
        raise ApiError("results_not_found", "No results yet - run POST /api/analyse first")
    data = read_json(folder / "results.json")
    figures = {name: f"/api/files/{session_id}/{name}" for name in data.get("figures", [])
               if (folder / name).is_file()}
    return jsonify(session_id=session_id, results=data, figures=figures)


# --- Extra helpers ---------------------------------------------------------------
@app.get("/api/health")
def health():
    return jsonify(ok=True)


@app.get("/api/profile/<user_id>")
def get_profile(user_id):
    path = USERS_DIR / plain_id(user_id, "user_not_found", "user") / "profile.json"
    if not path.is_file():
        raise ApiError("user_not_found", f"Unknown user {user_id}")
    return jsonify(read_json(path))


@app.get("/api/steps")
def steps():
    return jsonify(steps=STEPS)


@app.get("/api/status")
def status():
    """Live state during a recording (poll about once per second)."""
    st = rec.status()
    return jsonify(state=st["state"], message=st["message"], error=st["error"],
                   session_id=current["session_id"], step=st["step"],
                   elapsed_s=st["elapsed_s"], imu_samples=st["imu_samples"],
                   emg_samples=st["emg_samples"],
                   connected_imus=st["connected"], max_imus=st["max_sensors"])


@app.post("/api/answer")
def answer():
    """session_id, step, reps_left -> saved in session.json "answers"."""
    data = body()
    folder = session_folder(required(data, "session_id"))
    step = str(required(data, "step"))
    if step not in STEPS:
        raise ApiError("unknown_step", f"Unknown step '{step}'")
    reps_left = number(data, "reps_left", 0, 50)
    if reps_left is None:
        raise ApiError("invalid_request", "'reps_left' is missing")
    update_session(folder, lambda d: d["answers"].update({step: reps_left}))
    return jsonify(session_id=folder.name, step=step, reps_left=reps_left)


@app.get("/api/devices")
def devices():
    d = rec.devices()
    return jsonify(imus=[{k: i[k] for k in ("serial", "position", "state", "movement")} for i in d["imus"]],
                   emg={"sdk_found": d["emg"]["sdk_found"], "channels": d["emg"]["channels"]})


@app.put("/api/devices/<serial>/position")
def set_position(serial):
    data = body()
    if "position" not in data:
        raise ApiError("invalid_position", "Send {\"position\": \"right_wrist\"} (or null to clear)")
    return jsonify(rec.set_position(serial, data["position"]))


@app.get("/api/sessions")
def sessions():
    user_id = request.args.get("user_id")
    out = []
    if SESSIONS_DIR.is_dir():
        for folder in sorted(SESSIONS_DIR.iterdir(), reverse=True):
            try:
                s = read_json(folder / "session.json")
            except (OSError, ValueError):
                continue
            if "user_id" not in s or (user_id and s["user_id"] != user_id):
                continue
            out.append({"session_id": s["session_id"], "user_id": s["user_id"], "date": s["date"],
                        "steps_done": [st for st in STEPS if st in s["recordings"]],
                        "has_results": (folder / "results.json").is_file()})
    return jsonify(out)


@app.get("/api/files/<session_id>/<name>")
def files(session_id, name):
    folder = session_folder(session_id)
    if not re.fullmatch(r"[A-Za-z0-9_\-]+\.(png|json|csv)", name) or not (folder / name).is_file():
        raise ApiError("file_not_found", f"No file {name} in this session")
    return send_from_directory(folder, name)


@app.post("/api/disconnect")
def disconnect():
    rec.disconnect()
    return jsonify(ok=True)


# --- The app (optional: serve the frontend from the same server) -------------------
@app.get("/")
@app.get("/<path:path>")
def frontend(path="index.html"):
    if path.startswith("api/"):
        raise ApiError("not_found", "Unknown endpoint")
    target = FRONTEND_DIR / path
    if not FRONTEND_DIR.is_dir():
        return ("<p>Backend running. Put the app in a folder 'frontend/' next to backend.py, "
                "or call the API at /api/...</p>")
    if not target.is_file():
        target = FRONTEND_DIR / "index.html"
    return send_from_directory(FRONTEND_DIR, target.relative_to(FRONTEND_DIR).as_posix())


if __name__ == "__main__":
    print(f"Backend running on http://localhost:{PORT}/api  (Ctrl+C to stop)")
    try:
        # debug/reloader off: a second copy of the program would fight over the sensors
        app.run(host=HOST, port=PORT, debug=False, use_reloader=False, threaded=True)
    finally:
        rec.close()
