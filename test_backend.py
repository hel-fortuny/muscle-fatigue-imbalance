"""
test_backend.py  -  walk through the demo flow by calling the endpoints
------------------------------------------------------------------------
profile -> connect -> session -> record steps (start/stop + quality) -> answer
-> analyse -> results, plus a few checks that wrong requests are refused.

Start the backend first in another terminal:   py backend.py
Then run:                                      py test_backend.py

Options:
  --seconds 5         recording length per step after "Ready to lift"
  --all-steps         record all 14 baseline steps (default: 4 of them)
  --emg               also record EMG (Mac with PLUX hub)
  --base http://localhost:5000/api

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
        with urllib.request.urlopen(req, timeout=180) as r:
            code, payload = r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        code, payload = e.code, json.loads(e.read() or b"null")
    except urllib.error.URLError as e:
        raise SystemExit(f"Cannot reach the backend at {BASE} ({e.reason}). Is 'py backend.py' running?")
    ok = code in expect
    if not quiet or not ok:
        print(f"[{'OK  ' if ok else 'FAIL'}] {method} {path} -> {code}")
        print("       " + json.dumps(payload, ensure_ascii=False)[:500])
    checks.append((f"{method} {path}", ok))
    return code, payload


def record(session_id, step, seconds, emg, weight=None):
    body = {"session_id": session_id, "step": step, "emg": emg}
    if weight is not None:
        body["weight_kg"] = weight
    code, _ = call("POST", "/record/start", body)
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
            print(f"   {step}: Ready to lift")
        if ready_at and time.time() - ready_at >= seconds:
            break
        time.sleep(0.5)
    _, stopped = call("POST", "/record/stop")
    print(f"   {step}: quality -> {stopped.get('quality', {}).get('message')}")
    return stopped


def main():
    global BASE
    p = argparse.ArgumentParser()
    p.add_argument("--base", default=BASE)
    p.add_argument("--seconds", type=int, default=5)
    p.add_argument("--all-steps", action="store_true")
    p.add_argument("--emg", action="store_true")
    args = p.parse_args()
    BASE = args.base.rstrip("/")

    print("== health"); call("GET", "/health")
    print("== profile")
    call("POST", "/profile", {"name": "Test", "fitness_level": "expert"}, expect=(400,))
    _, prof = call("POST", "/profile", {"name": "Test User", "age": 25, "height": 170,
                                        "weight": 65, "fitness_level": "beginner"})
    user_id = prof["user_id"]
    call("GET", f"/profile/{user_id}")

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
    call("POST", "/record/start", {"session_id": session_id, "step": "jumping"}, expect=(400,))
    call("POST", "/record/stop", expect=(409,))

    _, all_steps = call("GET", "/steps")
    steps = all_steps["steps"] if args.all_steps else ["rest", "mvc_right_1", "fixed_set_1", "failure_set_1"]
    print(f"== recording {len(steps)} steps, {args.seconds} s each")
    for step in steps:
        weight = 4 if "set" in step else (1 if step == "light_set" else None)
        record(session_id, step, args.seconds, args.emg, weight)
        if step.startswith(("fixed_set", "failure_set")):
            call("POST", "/answer", {"session_id": session_id, "step": step, "reps_left": 2})

    print("== start while recording must give 409")
    call("POST", "/record/start", {"session_id": session_id, "step": "rest", "emg": args.emg})
    call("POST", "/record/start", {"session_id": session_id, "step": "rest"}, expect=(409,))
    time.sleep(1)
    call("POST", "/record/stop", quiet=True)
    print("   (that was also a redo of 'rest': the first attempt moved to redo/)")

    print("== analyse (runs process_session)")
    _, res = call("POST", "/analyse", {"session_id": session_id})
    print("== results"); call("GET", f"/results/{session_id}")
    call("GET", "/results/does_not_exist", expect=(404,))
    print("== sessions"); call("GET", f"/sessions?user_id={user_id}")
    print("== disconnect"); call("POST", "/disconnect")

    failed = [name for name, ok in checks if not ok]
    print(f"\nSession folder: data/sessions/{session_id}")
    print("ALL CHECKS PASSED" if not failed else f"{len(failed)} FAILED: {failed}")


if __name__ == "__main__":
    main()
