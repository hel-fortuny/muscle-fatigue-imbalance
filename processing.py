"""
processing.py  -  the backend's hook to the processing (Rafa + Lucas)
---------------------------------------------------------------------
POST /api/analyse calls process_session(session_folder). It must write
ANALYSIS/results.json and the figures into the session folder
(RECORDING_CONVENTION.md §7) and may also return the results.

Now:   EMG processing from EMG_SP_Rafa/emg_pipeline.py (MVC, %MVC, median
       frequency, fatigue, asymmetry, takeaways, figures).
Later: Lucas adds the IMU processing (reps from the gyroscope, speed loss) here,
       e.g. by adding his values to results.json after Rafa's step.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EMG_DIR = HERE / "EMG_SP_Rafa"


def process_session(session_dir) -> dict:
    session_dir = Path(session_dir)
    if str(EMG_DIR) not in sys.path:
        sys.path.insert(0, str(EMG_DIR))
    from emg_pipeline import process_session as emg_process      # writes ANALYSIS/results.json + figures

    results = emg_process(session_dir)

    # ---- IMU processing (Lucas): add values here, then save results.json again ----
    # results["imu"] = imu_process(session_dir)
    # (session_dir / "ANALYSIS" / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    return results


if __name__ == "__main__":
    # py processing.py data/sessions/<session folder>
    out = process_session(sys.argv[1])
    print(json.dumps(out.get("app", out), indent=2, ensure_ascii=False))
