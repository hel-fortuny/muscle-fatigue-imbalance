"""
test_recorder.py  -  record a session from the terminal, no window
-------------------------------------------------------------------
Checks that MovesenseRecorder works on its own (the way the Flask backend
will use it). Sensor positions come from sensor_positions.json (set them
once in movesense_app.py).

Examples:
  py test_recorder.py                              # 20 s, 104 Hz, IMU only
  py test_recorder.py --participant P01 --exercise curls --seconds 60
  py test_recorder.py --rate 52 --emg              # with PLUX EMG (Mac only)
  py test_recorder.py --require-all                # refuse if not all 4 IMUs connect
"""

import argparse
import time

from movesense_recorder import DEFAULT_IMU_RATE, IMU_RATES, MovesenseRecorder, RecorderError


def main():
    p = argparse.ArgumentParser(description="Record one session with MovesenseRecorder")
    p.add_argument("--participant", default="test")
    p.add_argument("--exercise", default="")
    p.add_argument("--seconds", type=int, default=20, help="recording length after 'Ready to lift'")
    p.add_argument("--rate", type=int, default=DEFAULT_IMU_RATE, choices=IMU_RATES)
    p.add_argument("--emg", action="store_true", help="also record EMG from the PLUX hub")
    p.add_argument("--require-all", action="store_true", help="need all 4 IMUs connected")
    args = p.parse_args()

    rec = MovesenseRecorder()
    try:
        print("Scanning and connecting (wake the sensors)...")
        for imu in rec.connect()["imus"]:
            print(f"  {imu['serial']}  {imu['position'] or '(no position)':12}  {imu['state']}")
        print(rec.status()["message"])

        session_id = rec.start(participant=args.participant, exercise=args.exercise,
                               imu_rate=args.rate, emg=args.emg, require_all=args.require_all)
        print(f"Session {session_id} starting...")

        recording_since = None
        while True:
            st = rec.status()
            if st["state"] == "error":
                print(f"\nStopped with an error: {st['message']}")
                break
            if st["state"] == "recording" and recording_since is None:
                recording_since = time.time()
                print("Ready to lift - recording")
            samples = "  ".join(f"{k} {v}" for k, v in st["imu_samples"].items())
            emg = f"  EMG {st['emg_samples']}" if st["emg_samples"] is not None else ""
            print(f"\r  {st['elapsed_s']:4d} s  {samples}{emg}   ", end="", flush=True)
            if recording_since and time.time() - recording_since >= args.seconds:
                break
            time.sleep(0.5)

        if rec.running:
            folder = rec.stop()
            print(f"\nSaved in {folder}")
    except RecorderError as e:
        print(f"\nRecorder error ({e.code}): {e.message}")
    except KeyboardInterrupt:
        print("\nStopping...")
        if rec.running:
            print(f"Saved in {rec.stop()}")
    finally:
        rec.close()


if __name__ == "__main__":
    main()
