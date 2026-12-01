"""
backend.py  -  Flask backend for the demo app
---------------------------------------------
The frontend talks only to this server; it controls the recorder
(4 Movesense IMUs + PLUX EMG) and runs process_session() after each Stop.
Endpoints and JSON shapes follow the "Backend API - Endpoints Table" doc.

Install once:  py -m pip install flask flask-cors bleak
Run:           py backend.py            (Mac: .venv/bin/python backend.py)
Base URL:      http://localhost:5000/api

Errors always come back as {"error": "<code>", "message": "<text for the user>"}.
"""

import json
import re
import threading
import traceback

from flask import Flask, jsonify, request
from flask_cors import CORS

from movesense_recorder import IMU_RATES, MovesenseRecorder, RecorderError
from processing import process_session

HOST, PORT = "127.0.0.1", 5000

app = Flask(__name__)
CORS(app)                                  # the frontend may run on another port
rec = MovesenseRecorder()

# Processing after Stop: session_id -> "processing" | "done" | "failed"
processing = {}
processing_lock = threading.Lock()

HTTP_CODES = {
    "invalid_request": 400, "invalid_position": 400, "invalid_rate": 400,
    "session_not_found": 404, "sensor_not_found": 404, "results_not_found": 404,
    "already_recording": 409, "not_connected": 409, "positions_missing": 409, "not_recording": 409,
}


class ApiError(Exception):
    def __init__(self, code, message, http=None):
        super().__init__(message)
        self.code, self.message = code, message
        self.http = http or HTTP_CODES.get(code, 500)


@app.errorhandler(ApiError)
def handle_api_error(e):
    return jsonify(error=e.code, message=e.message), e.http


@app.errorhandler(RecorderError)
def handle_recorder_error(e):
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


def session_path(session_id: str):
    """Folder of a session; refuses anything that is not a plain folder name."""
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", session_id or ""):
        raise ApiError("session_not_found", f"Unknown session {session_id}")
    folder = rec.sessions_dir / session_id
    if not (folder / "session.json").is_file():
        raise ApiError("session_not_found", f"Unknown session {session_id}")
    return folder


def devices_json() -> dict:
    d = rec.devices()
    return {
        "imus": [{"serial": i["serial"], "position": i["position"], "state": i["state"],
                  "movement": i["movement"]} for i in d["imus"]],
        "emg": {"state": "ready" if d["emg"]["sdk_found"] else "not_available",
                "channels": d["emg"]["channels"]},
    }


def run_processing(session_id: str, folder):
    """Runs in a background thread after Stop; writes results.json."""
    try:
        results = process_session(folder)
        (folder / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        state = "done"
    except Exception as e:
        traceback.print_exc()
        (folder / "results_error.json").write_text(
            json.dumps({"error": "processing_failed", "message": str(e) or type(e).__name__},
                       indent=2), encoding="utf-8")
        state = "failed"
    with processing_lock:
        processing[session_id] = state


# --- Endpoints -----------------------------------------------------------------
@app.get("/api/health")                                      # 1
def health():
    return jsonify(ok=True)


@app.post("/api/connect")                                    # 2
def connect():
    rec.connect()
    return jsonify(devices_json())


@app.get("/api/devices")                                     # 3
def devices():
    return jsonify(devices_json())


@app.put("/api/devices/<serial>/position")                   # 4
def set_position(serial):
    data = body()
    if "position" not in data:
        raise ApiError("invalid_position", "Send {\"position\": \"right_wrist\"} (or null to clear)")
    return jsonify(rec.set_position(serial, data["position"]))


@app.post("/api/sessions/start")                             # 5
def start():
    data = body()
    try:
        imu_rate = int(data.get("imu_rate", 104))
    except (TypeError, ValueError):
        raise ApiError("invalid_rate", f"imu_rate must be one of {IMU_RATES}")
    session_id = rec.start(participant=str(data.get("participant", "")),
                           exercise=str(data.get("exercise", "")),
                           imu_rate=imu_rate,
                           emg=bool(data.get("emg", False)),
                           require_all=bool(data.get("require_all", False)))
    return jsonify(session_id=session_id, state="starting")


@app.get("/api/status")                                      # 6
def status():
    st = rec.status()
    state, session_id = st["state"], st["session_id"]
    last = st["last_session_id"]
    if not rec.running and last:
        with processing_lock:
            p = processing.get(last)
        if p == "processing":
            state, session_id = "processing", last
        elif p == "done" and state != "error":
            state, session_id = "done", last
        elif p == "failed":
            state, session_id = "error", last
    return jsonify(state=state,
                   session_id=session_id,
                   elapsed_s=st["elapsed_s"],
                   imu_samples=st["imu_samples"],
                   emg_samples=st["emg_samples"],
                   message=st["message"],
                   error=st["error"],
                   connected_imus=st["connected"],
                   max_imus=st["max_sensors"])


@app.post("/api/sessions/stop")                              # 7
def stop():
    session_id = rec.status()["session_id"]
    folder = rec.stop()
    session_id = session_id or folder.name
    with processing_lock:
        processing[session_id] = "processing"
    threading.Thread(target=run_processing, args=(session_id, folder), daemon=True).start()
    return jsonify(session_id=session_id, state="processing")


@app.get("/api/sessions/<session_id>/results")               # 8
def results(session_id):
    folder = session_path(session_id)
    with processing_lock:
        p = processing.get(session_id)
    if p == "processing":
        return jsonify(session_id=session_id, state="processing"), 202
    if (folder / "results.json").is_file():
        return jsonify(json.loads((folder / "results.json").read_text(encoding="utf-8")))
    if (folder / "results_error.json").is_file():
        err = json.loads((folder / "results_error.json").read_text(encoding="utf-8"))
        return jsonify(error="processing_failed", message=err.get("message", "")), 500
    raise ApiError("results_not_found",
                   "No results for this session (it was not stopped normally)")


@app.get("/api/sessions")                                    # 9
def sessions():
    out = []
    if rec.sessions_dir.is_dir():
        for folder in sorted(rec.sessions_dir.iterdir(), reverse=True):
            info_file = folder / "session.json"
            if not info_file.is_file():
                continue
            try:
                info = json.loads(info_file.read_text(encoding="utf-8"))
            except ValueError:
                continue
            out.append({"session_id": folder.name,
                        "participant": info.get("participant"),
                        "exercise": info.get("exercise"),
                        "started_at": info.get("started_at"),
                        "has_results": (folder / "results.json").is_file()})
    return jsonify(out)


@app.post("/api/disconnect")                                 # 10
def disconnect():
    rec.disconnect()
    return jsonify(ok=True)


if __name__ == "__main__":
    print(f"Backend running on http://localhost:{PORT}/api  (Ctrl+C to stop)")
    try:
        # debug/reloader off: a second copy of the program would fight over the sensors
        app.run(host=HOST, port=PORT, debug=False, use_reloader=False, threaded=True)
    finally:
        rec.close()
