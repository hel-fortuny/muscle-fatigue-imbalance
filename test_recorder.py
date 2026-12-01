"""
test_recorder.py  -  record one step from the terminal, no window, no backend
------------------------------------------------------------------------------
Checks that MovesenseRecorder works on its own: it records one step into a
test session folder, runs the quick quality check and prints the result.
Sensor positions come from sensor_positions.json (set them once in movesense_app.py).

Examples:
  py test_recorder.py                               # step "rest", 20 s, 104 Hz, IMU only
  py test_recorder.py --step mvc_right_1 --seconds 5
  py test_recorder.py --emg                         # with PLUX EMG (Mac only)
  py test_recorder.py --seconds 0                   # record until Ctrl+C
"""

import argparse
import time

from movesense_recorder import (DEFAULT_IMU_RATE, IMU_RATES, MovesenseRecorder, RecorderError,
                                new_session_folder, write_json)
from quality import check_recording


def main():
    p = argparse.ArgumentParser(description="Record one step with MovesenseRecorder")
    p.add_argument("--step", default="rest")
    p.add_argument("--seconds", type=int, default=20,
                   help="recording length after 'Ready to lift' (0 = until Ctrl+C)")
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
        if args.emg:
            print("EMG:", rec.check_emg()["message"])

        folder = new_session_folder("test")
        rec.start(folder, step=args.step, imu_rate=args.rate, emg=args.emg,
                  require_all=args.require_all)
        print(f"Recording step '{args.step}' into {folder} ...")

        ready_at = None
        try:
            while rec.running:
                st = rec.status()
                if st["state"] == "recording" and ready_at is None:
                    ready_at = time.time()
                    print("Ready to lift" + ("  (Ctrl+C to stop)" if not args.seconds else ""))
                samples = "  ".join(f"{k} {v}" for k, v in st["imu_samples"].items())
                emg = f"  EMG {st['emg_samples']}" if st["emg_samples"] is not None else ""
                print(f"\r  {st['elapsed_s']:4d} s  {samples}{emg}".ljust(100), end="", flush=True)
                if ready_at and args.seconds and time.time() - ready_at >= args.seconds:
                    break
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass

        info = rec.stop()
        print()
        if info["error"]:
            print(f"Stopped with an error: {info['error']['message']}")
        quality = check_recording(folder, info)
        info["quality"] = quality
        write_json(folder / "recording.json", info)
        print(f"Duration {info['duration_s']} s, samples {info['imu_samples']}"
              + (f", EMG {info['emg_samples']}" if info["emg"] else ""))
        print(f"Quality: {quality['message']}" + (f"  {quality['issues']}" if quality["issues"] else ""))
        print(f"Saved in {folder}")
    except RecorderError as e:
        print(f"\nRecorder error ({e.code}): {e.message}")
    finally:
        rec.close()


if __name__ == "__main__":
    main()
