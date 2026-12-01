"""
processing.py  -  PLACEHOLDER for the processing team
-----------------------------------------------------
The backend calls process_session(session_dir) after every Stop and sends the
returned dictionary to the frontend (GET /api/sessions/<id>/results).

This version only reads the session's length and returns EXAMPLE numbers in the
agreed shape, so the backend and the frontend can be built and tested now.
The processing team replaces the body of process_session() with the real
calculations (reps from the IMUs, fatigue and imbalance from the EMG).

Keep:
  * the function name and its argument (the session folder)
  * the shape of the returned dictionary (see the endpoints doc, #8),
    or update the doc and tell the frontend when it changes
  * raise an exception if the session cannot be processed; the backend turns
    it into a 500 'processing_failed' error with your message

Session folder contents:
  <position>_imu.csv   session_ms, datetime, acc_x..z (m/s2), gyro_x..z (deg/s), magn_x..z (uT)
  emg.csv              session_ms, sample_seq, emg_right_raw, emg_left_raw   (1000 Hz, if recorded)
  session.json         participant, exercise, imu_rate_hz, sensors {position: serial}, ...
"""

import csv
import json
from pathlib import Path


def process_session(session_dir) -> dict:
    session_dir = Path(session_dir)
    info = json.loads((session_dir / "session.json").read_text(encoding="utf-8"))

    duration_s = 0.0
    for imu_file in session_dir.glob("*_imu.csv"):
        with open(imu_file, newline="", encoding="utf-8") as f:
            rows = csv.DictReader(f)
            last = None
            for last in rows:
                pass
            if last:
                duration_s = max(duration_s, float(last["session_ms"]) / 1000)

    # ---- EXAMPLE VALUES - replace with the real processing -------------------
    return {
        "session_id": info["session_id"],
        "placeholder": True,               # remove when the real processing is in
        "duration_s": round(duration_s, 1),
        "reps": {"left": 15, "right": 15},
        "fatigue": {
            "left": {"fatigue_index": 62, "emg_median_freq_change_percent": -14.2},
            "right": {"fatigue_index": 48, "emg_median_freq_change_percent": -9.8},
        },
        "imbalance": {"emg_rms_percent": 12.5, "range_of_motion_percent": 6.1,
                      "weaker_side": "left"},
    }
