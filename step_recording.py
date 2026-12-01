"""
step_recording.py  -  record one step of a session, as in RECORDING_CONVENTION.md §5
-------------------------------------------------------------------------------------
Used by backend.py, movesense_app.py and test_recorder.py, so a Start/Stop
gives the same files and session.json entries whichever program runs it.

    t0, files = start_step(rec, session, "MVC_R1", imu_rate=104, emg=True)
    ...
    result = stop_step(rec, session, "MVC_R1", t0, files)
    # {"status": "ok"|"failed", "files": [...], "duration_s": .., "quality": {...}}
"""

import time
from datetime import datetime

from convention import Session, norm_step, recording_files, recording_prefix
from quality import check_recording


def start_step(rec, session: Session, step, imu_rate=104, emg=False, require_all=False):
    """Name the files from the step and T0 (rule 1), start both sensors, list the recording."""
    step = norm_step(step)
    positions = rec.ready_positions(require_all=require_all)
    t0 = datetime.now()
    files = recording_files(recording_prefix(step, t0), positions, emg)
    first = files["emg"] or next(iter(files["imu"].values()))
    if (session.folder / first).exists():             # a redo within the same second
        time.sleep(1.05 - t0.microsecond / 1e6)
        t0 = datetime.now()
        files = recording_files(recording_prefix(step, t0), positions, emg)

    rec.start({"emg": session.folder / files["emg"] if files["emg"] else None,
               "imu": {p: session.folder / f for p, f in files["imu"].items()}},
              imu_rate=imu_rate, step=step)
    session.start_recording(step, t0, files)
    serials = {i["serial"]: i["position"] for i in rec.devices()["imus"] if i["usable"] and i["position"]}
    session.update(lambda d: d.update(imu_rate_hz=imu_rate,
                                      imu_positions={**d.get("imu_positions", {}), **serials}))
    return t0, files


def stop_step(rec, session: Session, step, t0, files):
    """Stop both sensors, run the quality check, set status ok/failed in session.json."""
    info = rec.stop()
    quality = check_recording(info)
    names = [f for f in [files["emg"], *files["imu"].values()] if f]
    missing = [n for n in names if not (session.folder / n).is_file() or (session.folder / n).stat().st_size == 0]
    status = "failed" if info["error"] or missing else "ok"
    session.finish_recording(step, t0, status, info["duration_s"], quality["message"])
    return {"status": status, "files": names, "duration_s": info["duration_s"], "quality": quality,
            "error": info["error"]}
