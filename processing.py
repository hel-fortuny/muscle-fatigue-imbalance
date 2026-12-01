"""
processing.py  -  PLACEHOLDER for Rafa + Lucas ("process_session(folder) writing results.json")
-----------------------------------------------------------------------------------------------
The backend calls process_session(folder) when the user presses "Analyse"
(POST /api/analyse). It must write results.json (and the figures) into the
session folder. The analysis page reads results.json.

This version writes EXAMPLE numbers in the shape from the Demo Plan, so the
backend and the app can be tested now. Replace the body with the real
processing (MVC per arm, %MVC, median frequency, asymmetry per rep, rep
detection, speed loss). Keep the function name and argument, and the
results.json shape (or tell Nora when it changes). Raise an exception if the
session cannot be processed; the backend turns it into a 500 error.

Session folder:
  session.json                 user_id, date, weights, answers, step list, and per step:
                               "recordings": {step: {"files": {...}, "duration_s", "weight_kg", ...}}
  <step>_<position>_imu.csv    time_pc, time_ms, acc_x..z, gyro_x..z, magn_x..z
  <step>_emg.csv               time_pc, time_ms, sample_seq, emg_right_mV, emg_left_mV, raw values
"""

import json
from pathlib import Path


def process_session(folder) -> dict:
    folder = Path(folder)
    session = json.loads((folder / "session.json").read_text(encoding="utf-8"))
    weights = session.get("weights", {})

    # ---- EXAMPLE VALUES - replace with the real processing -------------------
    results = {
        "session_id": session["session_id"],
        "placeholder": True,                    # remove when the real processing is in
        "mvc_mV": {"left": 0.40, "right": 0.69},
        "sets": [
            {"step": "failure_set_1", "weight_kg": weights.get("failure_set_1", 4), "reps": 7,
             "speed_loss_pct": 38,
             "mdf_drop_pct": {"left": 26, "right": 24},
             "asymmetry_pct_per_rep": [-8, 4, -10, -15, -18, -44, -67],
             "fatigue_from_rep": 5},
        ],
        "summary": {"asymmetry_level": "watch", "weaker_side": "left"},
        "takeaways": ["Your left arm tired faster than your right in the last 3 reps."],
        "figures": [],                          # e.g. ["fig_fatigue.png", "fig_asymmetry.png"]
    }
    (folder / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results
