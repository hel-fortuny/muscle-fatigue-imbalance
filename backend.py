"""
backend.py  -  Flask backend for the baseline-session demo
-----------------------------------------------------------
Endpoints from the Demo Plan, saving everything as in RECORDING_CONVENTION.md:

    data/sessions/<Username>_<YYYY-MM-DD>_<HHMM>/
        session.json
        EMG/<STEP>_<YYYY-MM-DD>_<HHMMSS>_EMG.csv
        IMU/<STEP>_<YYYY-MM-DD>_<HHMMSS>_IMU_<position>.csv
        ANALYSIS/results.json + fig_*.png       (written by the processing on Analyse)

Install once:  py -3.13 -m pip install flask flask-cors bleak numpy scipy pandas matplotlib
Run:           py -3.13 backend.py           (Mac: .venv/bin/python backend.py)
Base URL:      http://localhost:5000/api
App:           put the frontend (index.html, js, css) in a folder "frontend/" next to this
               file and open http://localhost:5000/ (or run it elsewhere: CORS is on)

Two session types (RECORDING_CONVENTION.md §8): POST /api/session with
  "session_type": "baseline" (default; REST, MVC, SET_1-3, FAIL_1-3) or
  "session_type": "workout"  (SET_1 only, 8 reps; needs a baseline of the same user).
Recording, Analyse and Results work the same for both; a workout's results.json
compares the set with the baseline (app.comparison).

Plan endpoints                       Extra helpers
  POST /api/profile                    GET  /api/health
  POST /api/connect                    GET  /api/profile/<user_id>
  POST /api/session                    GET  /api/steps          (?session_type=workout; steps + protocol texts)
  POST /api/record/start               GET  /api/status         (live state while recording)
  POST /api/record/stop                POST /api/weight         (dumbbell_kg, §4 step 9)
  POST /api/analyse                    POST /api/answer         (reps_in_reserve)
  GET  /api/results/<session_id>       GET  /api/sessions, GET /api/files/<session_id>/<folder>/<file>
                                       GET  /api/devices, PUT /api/devices/<serial>/position
                                       POST /api/disconnect

Errors always come back as {"error": "<code>", "message": "<text for the user>"}.
"""

import json
import os
import re
import threading
import traceback
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from convention import (POSITIONS, PROTOCOLS, SESSIONS_DIR, STEPS_BY_TYPE, WORKOUT_REPS, Session,
                        check_username, find_baseline, norm_session_type, norm_step)
from movesense_recorder import DEFAULT_IMU_RATE, HERE, IMU_RATES, MovesenseRecorder, RecorderError
from processing import process_session
from step_recording import start_step, stop_step

HOST = os.environ.get("RECORDER_HOST", "127.0.0.1")
PORT = int(os.environ.get("RECORDER_PORT", "5000"))
USERS_DIR = HERE / "data" / "users"
FRONTEND_DIR = HERE / "frontend"
FITNESS_LEVELS = ("beginner", "intermediate", "advanced")

app = Flask(__name__)
CORS(app)                                   # the app may also run on another port
rec = MovesenseRecorder()
lock = threading.Lock()
current = {}                                # the recording in progress: session, step, t0, files

HTTP_CODES = {
    "invalid_request": 400, "invalid_position": 400, "invalid_rate": 400, "unknown_step": 400,
    "invalid_profile": 400, "invalid_session_type": 400,
    "not_found": 404, "session_not_found": 404, "user_not_found": 404, "sensor_not_found": 404,
    "results_not_found": 404, "file_not_found": 404,
    "already_recording": 409, "not_connected": 409, "positions_missing": 409, "not_recording": 409,
    "emg_not_connected": 409, "emg_failed": 409, "no_baseline": 409,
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


def plain(value, code, what):
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", str(value or "")):
        raise ApiError(code, f"Unknown {what} {value}")
    return str(value)


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def get_session(session_id) -> Session:
    folder = SESSIONS_DIR / plain(session_id, "session_not_found", "session")
    if not (folder / "session.json").is_file():
        raise ApiError("session_not_found", f"Unknown session {session_id}")
    return Session(folder)


def get_step(value, session: Session = None) -> str:
    """A step of this session's type (baseline: REST ... FAIL_3, workout: SET_1)."""
    try:
        return norm_step(value, session.session_type if session else None)
    except ValueError as e:
        raise ApiError("unknown_step", str(e))


def get_session_type(value) -> str:
    try:
        return norm_session_type(value)
    except ValueError as e:
        raise ApiError("invalid_session_type", str(e))


def imu_positions() -> dict:
    """serial -> position of the connected IMUs (for session.json)."""
    return {i["serial"]: i["position"] for i in rec.devices()["imus"] if i["usable"] and i["position"]}


# --- Plan endpoints --------------------------------------------------------------
@app.post("/api/profile")
def create_profile():
    """age, height, weight, fitness_level (+ optional username, name) -> user_id"""
    data = body()
    level = str(required(data, "fitness_level")).lower()
    if level not in FITNESS_LEVELS:
        raise ApiError("invalid_profile", f"fitness_level must be one of {', '.join(FITNESS_LEVELS)}")
    profile = {"age": number(data, "age", 10, 100),
               "height_cm": number(data, "height", 100, 230),
               "weight_kg": number(data, "weight", 30, 250),
               "fitness_level": level}
    with lock:
        USERS_DIR.mkdir(parents=True, exist_ok=True)
        taken = [int(p.name[1:]) for p in USERS_DIR.glob("U[0-9]*") if p.name[1:].isdigit()]
        user_id = f"U{max(taken, default=0) + 1:02d}"
        username = str(data.get("username") or user_id).strip()
        try:
            check_username(username)
        except ValueError as e:
            raise ApiError("invalid_profile", str(e))
        (USERS_DIR / user_id).mkdir()
        saved = {"user_id": user_id, "username": username, "name": str(data.get("name", "")).strip(),
                 **profile, "created_at": datetime.now().astimezone().isoformat(timespec="seconds")}
        (USERS_DIR / user_id / "profile.json").write_text(json.dumps(saved, indent=2, ensure_ascii=False),
                                                          encoding="utf-8")
    return jsonify(user_id=user_id, profile=saved)


LOW_BATTERY = 20        # % - below this the app should ask to charge the sensor


def battery_status(level):
    """IMU battery readings are rough until nearly empty, so the app gets ok / low / None."""
    if level is None or level < 0:
        return None
    return "low" if level < LOW_BATTERY else "ok"


def imu_info(i: dict) -> dict:
    return {"serial": i["serial"], "position": i["position"], "state": i["state"],
            "usable": i["usable"], "battery": i.get("battery"),
            "battery_status": battery_status(i.get("battery"))}


def emg_info(d: dict, message: str = None) -> dict:
    emg = d["emg"]
    connected = bool(emg.get("connected"))
    return {"connected": connected, "state": emg.get("state", "not connected"),
            "battery": emg.get("battery"), "battery_status": battery_status(emg.get("battery")),
            "message": message or ("PLUX hub connected" if connected else "PLUX hub not connected")}


@app.post("/api/connect")
def connect():
    """Connect the IMUs and the PLUX hub; both stay connected until /api/disconnect.
    Can be called again: sensors that dropped are reconnected, and the reply says
    which ones are (still) not connected. Send {"emg": false} to skip the PLUX hub."""
    data = body()
    rec.connect()
    message = None
    if data.get("emg", True):
        try:
            rec.connect_emg()                    # opens the hub once and keeps it open
        except RecorderError as e:
            message = e.message
    else:
        message = "EMG skipped"
    devices = rec.devices()
    usable = [i for i in devices["imus"] if i["usable"]]
    return jsonify(
        imu={"connected": bool(usable), "count": len(usable), "expected": rec.max_sensors,
             "all_connected": len(usable) == rec.max_sensors,
             "sensors": [imu_info(i) for i in devices["imus"]]},
        emg=emg_info(devices, message),
    )


@app.post("/api/session")
def create_session():
    """user_id (+ optional session_type "baseline" | "workout", dumbbell_kg, imu_rate) -> session_id;
    creates the session folder. A workout needs a baseline of the same user (else 409 no_baseline);
    its dumbbell_kg defaults to the baseline's."""
    data = body()
    user_id = plain(required(data, "user_id"), "user_not_found", "user")
    session_type = get_session_type(data.get("session_type"))
    path = USERS_DIR / user_id / "profile.json"
    if not path.is_file():
        raise ApiError("user_not_found", f"Unknown user {user_id}")
    profile = read_json(path)
    dumbbell_kg = number(data, "dumbbell_kg", 0, 100)
    extra = {"user_id": user_id}
    if session_type == "workout":
        baseline = find_baseline(user_id, profile["username"], SESSIONS_DIR)
        if baseline is None:
            raise ApiError("no_baseline", "Record a baseline session first: a workout is compared with it")
        extra["baseline_session_id"] = baseline.session_id
        if dumbbell_kg is None:
            dumbbell_kg = baseline.read().get("dumbbell_kg")
    session = Session.create(
        profile["username"],
        profile={k: profile.get(k) for k in ("age", "height_cm", "weight_kg", "fitness_level")},
        dumbbell_kg=dumbbell_kg,
        imu_rate_hz=int(data.get("imu_rate", DEFAULT_IMU_RATE)),
        imu_positions=imu_positions(),
        sessions_dir=SESSIONS_DIR,
        extra=extra,
        session_type=session_type,
    )
    return jsonify(session_id=session.session_id, folder=str(session.folder), session_type=session_type,
                   steps=STEPS_BY_TYPE[session_type], dumbbell_kg=dumbbell_kg,
                   baseline_session_id=extra.get("baseline_session_id"))


@app.post("/api/record/start")
def record_start():
    """session_id, step (e.g. "MVC_R1") (+ optional emg, imu_rate, require_all) -> recording started"""
    data = body()
    session = get_session(required(data, "session_id"))
    step = get_step(required(data, "step"), session)
    try:
        imu_rate = int(data.get("imu_rate", DEFAULT_IMU_RATE))
    except (TypeError, ValueError):
        raise ApiError("invalid_rate", f"imu_rate must be one of {IMU_RATES}")
    emg = bool(data["emg"]) if "emg" in data else rec.plux_sdk_found()   # send "emg": false for IMU only
    if rec.running:
        raise ApiError("already_recording", "A recording is already running")
    if emg and not rec.emg_connected:
        raise ApiError("emg_not_connected",
                       "The PLUX hub is not connected. Switch it on and press Connect again.")
    if "dumbbell_kg" in data:
        session.set_dumbbell(number(data, "dumbbell_kg", 0, 100))
    t0, files = start_step(rec, session, step, imu_rate=imu_rate, emg=emg,
                           require_all=bool(data.get("require_all", False)))
    current.update(session=session, step=step, t0=t0, files=files)
    return jsonify(recording=True, session_id=session.session_id, step=step,
                   start_time=t0.astimezone().isoformat(timespec="milliseconds"), emg=emg,
                   files=[f for f in [files["emg"], *files["imu"].values()] if f])


@app.post("/api/record/stop")
def record_stop():
    """-> file names, duration, status, quick quality check ("OK" or "redo: ...")"""
    if not current:
        rec.stop()                                 # raises not_recording if nothing runs
        raise ApiError("not_recording", "No recording of a session is running")
    session, step, t0, files = current["session"], current["step"], current["t0"], current["files"]
    result = stop_step(rec, session, step, t0, files)
    current.clear()
    return jsonify(session_id=session.session_id, step=step, status=result["status"],
                   files=result["files"], duration_s=result["duration_s"], quality=result["quality"])


@app.post("/api/analyse")
def analyse():
    """session_id -> runs the processing; returns when ANALYSIS/results.json is ready"""
    session = get_session(required(body(), "session_id"))
    if rec.running and current.get("session") and current["session"].folder == session.folder:
        raise ApiError("already_recording", "Stop the recording before analysing")
    try:
        returned = process_session(session.folder)
    except Exception as e:
        traceback.print_exc()
        return jsonify(error="processing_failed", message=str(e) or type(e).__name__), 500
    out = session.folder / "ANALYSIS" / "results.json"
    if not out.is_file():
        if not isinstance(returned, dict):
            return jsonify(error="processing_failed", message="process_session() did not write results.json"), 500
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(returned, indent=2, ensure_ascii=False), encoding="utf-8")
    return results(session.session_id)


@app.get("/api/results/<session_id>")
def results(session_id):
    """-> ANALYSIS/results.json + links to the figures"""
    session = get_session(session_id)
    path = session.folder / "ANALYSIS" / "results.json"
    if not path.is_file():
        raise ApiError("results_not_found", "No results yet - run POST /api/analyse first")
    data = read_json(path)
    figures = {name: f"/api/files/{session_id}/ANALYSIS/{name}" for name in data.get("figures", [])
               if (session.folder / "ANALYSIS" / name).is_file()}
    return jsonify(session_id=session_id, results=data, figures=figures)


# --- Extra helpers ---------------------------------------------------------------
@app.get("/api/health")
def health():
    return jsonify(ok=True)

# Added by Nora for frontend integration and demo testing.
# Returns existing EMG analysis results to allow testing of the
# frontend without connecting sensors or running a new analysis.
# Intended for development and demo purposes only.

@app.get("/api/demo/results")
def demo_results():
    path = (
        HERE
        / "EMG_SP_Rafa"
        / "output"
        / "Lucas_Baseline_Measurement"
        / "results.json"
    )

    if not path.is_file():
        return jsonify(
            error="demo_results_not_found",
            message="Demo results file is missing"
        ), 404

    return jsonify(read_json(path))


@app.get("/api/profile/<user_id>")
def get_profile(user_id):
    path = USERS_DIR / plain(user_id, "user_not_found", "user") / "profile.json"
    if not path.is_file():
        raise ApiError("user_not_found", f"Unknown user {user_id}")
    return jsonify(read_json(path))


@app.get("/api/steps")
def steps():
    """Recorded steps in order + the protocol with instructions and timers.
    ?session_type=baseline (default, 13 steps, §4) or ?session_type=workout (SET_1, §8)."""
    session_type = get_session_type(request.args.get("session_type"))
    return jsonify(session_type=session_type, steps=STEPS_BY_TYPE[session_type],
                   protocol=PROTOCOLS[session_type],
                   reps=WORKOUT_REPS if session_type == "workout" else None)


@app.get("/api/status")
def status():
    """Live state during a recording (poll about once per second)."""
    st = rec.status()
    return jsonify(state=st["state"], message=st["message"], error=st["error"],
                   session_id=current["session"].session_id if current else None,
                   step=st["step"], elapsed_s=st["elapsed_s"], imu_samples=st["imu_samples"],
                   emg_samples=st["emg_samples"], connected_imus=st["connected"],
                   max_imus=st["max_sensors"], emg_connected=rec.emg_connected)


@app.post("/api/weight")
def weight():
    """session_id, dumbbell_kg -> saved in session.json (§4 step 9 "Choose your weight")."""
    data = body()
    session = get_session(required(data, "session_id"))
    kg = number(data, "dumbbell_kg", 0, 100)
    if kg is None:
        raise ApiError("invalid_request", "'dumbbell_kg' is missing")
    session.set_dumbbell(kg)
    return jsonify(session_id=session.session_id, dumbbell_kg=kg)


@app.post("/api/answer")
def answer():
    """session_id, step, reps_in_reserve -> session.json "answers" (e.g. FAIL_1)."""
    data = body()
    session = get_session(required(data, "session_id"))
    step = get_step(required(data, "step"), session)
    key ="reps_in_reserve" if "reps_in_reserve" in data else "reps_left"
    reps = number(data, key, 0, 50)
    if reps is None:
        raise ApiError("invalid_request", "'reps_in_reserve' is missing")
    reps = int(reps) if reps == int(reps) else reps
    session.set_answer(step, reps)
    return jsonify(session_id=session.session_id, step=step, reps_in_reserve=reps)


@app.get("/api/sessions")
def sessions():
    """All sessions (newest first); filter with ?user_id=U01, ?username=Lucas, ?session_type=workout."""
    user_id, username = request.args.get("user_id"), request.args.get("username")
    wanted_type = get_session_type(request.args["session_type"]) if request.args.get("session_type") else None
    out = []
    if SESSIONS_DIR.is_dir():
        for folder in SESSIONS_DIR.iterdir():
            try:
                s = read_json(folder / "session.json")
            except (OSError, ValueError):
                continue
            if "recordings" not in s or not isinstance(s["recordings"], list):
                continue
            if (user_id and s.get("user_id") != user_id) or (username and s.get("username") != username):
                continue
            kind = Session(folder).session_type
            if wanted_type and kind != wanted_type:
                continue
            done = {r["step"] for r in s["recordings"] if r.get("status") == "ok"}
            out.append({"session_id": s["session_id"], "username": s.get("username"),
                        "user_id": s.get("user_id"), "created": s.get("created"),
                        "session_type": kind, "baseline_session_id": s.get("baseline_session_id"),
                        "steps_done": [st for st in STEPS_BY_TYPE[kind] if st in done],
                        "has_results": (folder / "ANALYSIS" / "results.json").is_file()})
    out.sort(key=lambda s: s["created"] or "", reverse=True)    # folder names start with the username
    return jsonify(out)


@app.get("/api/files/<session_id>/<folder>/<name>")
def files(session_id, folder, name):
    """A file from EMG/, IMU/ or ANALYSIS/ of a session (e.g. a figure)."""
    session = get_session(session_id)
    if folder not in ("EMG", "IMU", "ANALYSIS") or not re.fullmatch(r"[A-Za-z0-9_\-.]+\.(png|json|csv)", name):
        raise ApiError("file_not_found", f"No file {folder}/{name}")
    directory = session.folder / folder
    if not (directory / name).is_file():
        raise ApiError("file_not_found", f"No file {folder}/{name} in this session")
    return send_from_directory(directory, name)


## added usable as argumnet /Nora 
@app.get("/api/devices")
def devices():
    d = rec.devices()
    return jsonify(imus=[{**imu_info(i), "movement": i["movement"]} for i in d["imus"]],
                   positions=list(POSITIONS),
                   emg={**emg_info(d), "sdk_found": d["emg"]["sdk_found"], "channels": d["emg"]["channels"]})


@app.put("/api/devices/<serial>/position")
def set_position(serial):
    data = body()
    if "position" not in data:
        raise ApiError("invalid_position", "Send {\"position\": \"right-wrist\"} (or null to clear)")
    return jsonify(rec.set_position(serial, data["position"]))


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
    if not FRONTEND_DIR.is_dir():
        return ("<p>Backend running. Put the app in a folder 'frontend/' next to backend.py, "
                "or call the API at /api/...</p>")
    target = FRONTEND_DIR / path
    if not target.is_file():
        target = FRONTEND_DIR / "index.html"
    return send_from_directory(FRONTEND_DIR, target.relative_to(FRONTEND_DIR).as_posix())


def recover_unfinished():
    """After a crash: recordings that were never stopped are marked 'failed' (rule 3)."""
    if SESSIONS_DIR.is_dir():
        for folder in SESSIONS_DIR.iterdir():
            if (folder / "session.json").is_file():
                try:
                    s = Session(folder)
                    if isinstance(s.read().get("recordings"), list) and s.recording_running():
                        s.mark_unfinished_failed()
                except (OSError, ValueError):
                    pass


if __name__ == "__main__":
    recover_unfinished()
    print(f"Backend running on http://localhost:{PORT}/api  (Ctrl+C to stop)")
    try:
        # debug/reloader off: a second copy of the program would fight over the sensors
        app.run(host=HOST, port=PORT, debug=False, use_reloader=False, threaded=True)
    finally:
        rec.close()
