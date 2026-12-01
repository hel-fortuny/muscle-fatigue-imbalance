"""
test_backend.py  -  walk through the baseline flow by calling the endpoints
----------------------------------------------------------------------------
profile -> connect -> session -> steps (start/stop + quality) -> weight / answers
-> analyse -> results, plus checks that wrong requests are refused.
Files end up as in RECORDING_CONVENTION.md.

Start the backend first in another terminal:   py -3.13 backend.py
Then run:                                      py -3.13 test_backend.py

Options:
  --seconds 5         recording length per step after "Ready to lift"
  --all-steps         record all 13 steps (default: REST, MVC_R1, MVC_L1, FAIL_1, SET_1)
  --emg               also record EMG (PLUX hub connected)
  --username Test     Username for the session folder (letters, digits, '-')
  --base http://localhost:5000/api

Analyse runs the real EMG processing; it needs real EMG with MVC trials for
both arms, so with --emg off it is expected to report a processing error.
Uses only the Python standard library (no extra install).
"""

import argparse
import json
import time
import urllib.error
import urllib.request

BASE = "http://localhost:5000/api"
checks = []


def call(method, path, body=None, expect=(200,), quiet=False):
    """Send one request, print it, and check the HTTP code."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            code, payload = r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        code, payload = e.code, json.loads(e.read() or b"null")
    except urllib.error.URLError as e:
        raise SystemExit(f"Cannot reach the backend at {BASE} ({e.reason}). Is 'py -3.13 backend.py' running?")
    ok = code in expect
    if not quiet or not ok:
        print(f"[{'OK  ' if ok else 'FAIL'}] {method} {path} -> {code}")
        print("       " + json.dumps(payload, ensure_ascii=False)[:500])
    checks.append((f"{method} {path}", ok))
    return code, payload


def record(session_id, step, seconds, emg):
    code, _ = call("POST", "/record/start", {"session_id": session_id, "step": step, "emg": emg})
    if code != 200:
        raise SystemExit("record/start failed - see the message above.")
    ready_at = None
    for _ in range(300):
        _, st = call("GET", "/status", quiet=True)
        if st["state"] == "error":
            print("   recording error:", st["message"])
            break
        if st["state"] == "recording" and ready_at is None:
            ready_at = time.time()
        if ready_at and time.time() - ready_at >= seconds:
            break
        time.sleep(0.5)
    _, stopped = call("POST", "/record/stop", quiet=True)
    print(f"   {step:7s} status={stopped.get('status')}  quality={stopped.get('quality', {}).get('message')}  "
          f"files={len(stopped.get('files', []))}")
    return stopped


def main():
    global BASE
    p = argparse.ArgumentParser()
    p.add_argument("--base", default=BASE)
    p.add_argument("--seconds", type=int, default=5)
    p.add_argument("--all-steps", action="store_true")
    p.add_argument("--emg", action="store_true")
    p.add_argument("--username", default="Test")
    args = p.parse_args()
    BASE = args.base.rstrip("/")

    print("== health"); call("GET", "/health")
    print("== profile")
    call("POST", "/profile", {"fitness_level": "expert"}, expect=(400,))
    call("POST", "/profile", {"username": "Test_User", "fitness_level": "beginner"}, expect=(400,))
    _, prof = call("POST", "/profile", {"username": args.username, "age": 25, "height": 170,
                                        "weight": 65, "fitness_level": "beginner"})
    user_id = prof["user_id"]

    print("== connect (scanning, takes ~10 s)")
    _, conn = call("POST", "/connect", {"emg": args.emg})
    if not conn["imu"]["connected"]:
        raise SystemExit("No IMU connected - wake the sensors and run again.")
    if args.emg and not conn["emg"]["connected"]:
        raise SystemExit("EMG not connected: " + conn["emg"]["message"])

    print("== session")
    _, sess = call("POST", "/session", {"user_id": user_id})
    session_id = sess["session_id"]
    call("POST", "/session", {"user_id": "U999"}, expect=(404,))

    print("== wrong requests must be refused")
    call("POST", "/record/start", {"session_id": session_id, "step": "JUMPING"}, expect=(400,))
    call("POST", "/record/stop", expect=(409,))

    _, st = call("GET", "/steps", quiet=True)
    steps = st["steps"] if args.all_steps else ["REST", "MVC_R1", "MVC_L1", "FAIL_1", "SET_1"]
    print(f"== recording {len(steps)} steps, {args.seconds} s each")
    for step in steps:
        if step == "FAIL_1":
            call("POST", "/weight", {"session_id": session_id, "dumbbell_kg": 4}, quiet=True)
        record(session_id, step, args.seconds, args.emg)
        if step.startswith("FAIL_"):
            call("POST", "/answer", {"session_id": session_id, "step": step, "reps_in_reserve": 0}, quiet=True)

    print("== redo REST (the first REST becomes status 'redo'); a second start must give 409")
    call("POST", "/record/start", {"session_id": session_id, "step": "REST", "emg": args.emg})
    call("POST", "/record/start", {"session_id": session_id, "step": "REST"}, expect=(409,))
    time.sleep(2)
    call("POST", "/record/stop", quiet=True)

    print("== analyse (real EMG processing)")
    code, res = call("POST", "/analyse", {"session_id": session_id}, expect=(200, 500))
    if code == 200:
        print("== results"); call("GET", f"/results/{session_id}")
    else:
        print("   (processing error - expected without real EMG)")
    call("GET", "/results/does_not_exist", expect=(404,))
    print("== sessions"); call("GET", f"/sessions?user_id={user_id}")
    print("== disconnect"); call("POST", "/disconnect")

    failed = [name for name, ok in checks if not ok]
    print(f"\nSession folder: data/sessions/{session_id}")
    print("ALL CHECKS PASSED" if not failed else f"{len(failed)} FAILED: {failed}")


if __name__ == "__main__":
    main()
