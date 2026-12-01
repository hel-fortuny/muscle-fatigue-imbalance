"""
test_recorder.py  -  record one step from the terminal, no window, no backend
------------------------------------------------------------------------------
Records one step into a new session folder exactly as in RECORDING_CONVENTION.md
(EMG/, IMU/, session.json), runs the quick quality check and prints the result.
Sensor positions come from sensor_positions.json (set them once in movesense_app.py).

Examples:
  py -3.13 test_recorder.py                           # step REST, 20 s, IMU only
  py -3.13 test_recorder.py --step MVC_R1 --seconds 8
  py -3.13 test_recorder.py --emg                     # with the PLUX EMG hub
  py -3.13 test_recorder.py --seconds 0               # record until Ctrl+C
"""

import argparse
import time

from convention import STEPS, Session
from movesense_recorder import DEFAULT_IMU_RATE, IMU_RATES, MovesenseRecorder, RecorderError
from step_recording import start_step, stop_step


def main():
    p = argparse.ArgumentParser(description="Record one step with MovesenseRecorder")
    p.add_argument("--step", default="REST", type=str.upper, choices=STEPS)
    p.add_argument("--username", default="Test")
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

        session = Session.create(args.username, imu_rate_hz=args.rate)
        t0, files = start_step(rec, session, args.step, imu_rate=args.rate, emg=args.emg,
                               require_all=args.require_all)
        print(f"Recording {args.step} into {session.folder} ...")

        ready_at = None
        try:
            while rec.running:
                st = rec.status()
                if st["state"] == "recording" and ready_at is None:
                    ready_at = time.time()
                    print("\nReady to lift" + ("  (Ctrl+C to stop)" if not args.seconds else ""))
                samples = "  ".join(f"{k} {v}" for k, v in st["imu_samples"].items())
                emg = f"  EMG {st['emg_samples']}" if st["emg_samples"] is not None else ""
                print(f"\r  {st['elapsed_s']:4d} s  {samples}{emg}".ljust(110), end="", flush=True)
                if ready_at and args.seconds and time.time() - ready_at >= args.seconds:
                    break
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass

        result = stop_step(rec, session, args.step, t0, files)
        print()
        if result["error"]:
            print(f"Stopped with an error: {result['error']['message']}")
        print(f"Status {result['status']}, duration {result['duration_s']} s")
        q = result["quality"]
        print(f"Quality: {q['message']}" + (f"  {q['issues']}" if q["issues"] else ""))
        print("Files:\n  " + "\n  ".join(result["files"]))
        print(f"Session folder: {session.folder}")
    except (RecorderError, ValueError) as e:
        print(f"\nError: {getattr(e, 'message', e)}")
    finally:
        rec.close()


if __name__ == "__main__":
    main()
