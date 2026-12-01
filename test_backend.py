"""
test_backend.py  -  call every endpoint in order and print the answers
----------------------------------------------------------------------
Start the backend first in another terminal:   py backend.py
Then run:                                      py test_backend.py

Options:
  --seconds 20        how long to record after "Ready to lift"
  --emg               also record EMG (Mac with PLUX hub)
  --participant P01   --exercise curls
  --base http://localhost:5000/api

Uses only the Python standard library (no extra install).
"""

import argparse
import json
import time
import urllib.error
import urllib.request

BASE = "http://localhost:5000/api"
results_ok = []


def call(method, path, body=None, expect=(200,), quiet=False):
    """Send one request, print it, and check the HTTP code."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            code, payload = r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        code, payload = e.code, json.loads(e.read() or b"null")
    except urllib.error.URLError as e:
        raise SystemExit(f"Cannot reach the backend at {BASE} ({e.reason}). Is 'py backend.py' running?")
    ok = code in expect
    if not quiet or not ok:
        mark = "OK  " if ok else "FAIL"
        print(f"[{mark}] {method} {path} -> {code}")
        print("       " + json.dumps(payload, ensure_ascii=False)[:400])
    results_ok.append((f"{method} {path}", ok))
    return code, payload


def main():
    global BASE
    p = argparse.ArgumentParser()
    p.add_argument("--base", default=BASE)
    p.add_argument("--seconds", type=int, default=10)
    p.add_argument("--emg", action="store_true")
    p.add_argument("--participant", default="test")
    p.add_argument("--exercise", default="curls")
    args = p.parse_args()
    BASE = args.base.rstrip("/")

    print("== 1 health");  call("GET", "/health")
    print("== 2 connect (scanning, takes ~10 s)")
    _, dev = call("POST", "/connect")
    print("== 3 devices"); _, dev = call("GET", "/devices")

    imus = [i for i in dev.get("imus", []) if i["state"] == "connected"]
    if not imus:
        raise SystemExit("No IMU connected - wake the sensors and run again.")
    missing = [i["serial"] for i in imus if not i["position"]]
    if missing:
        print(f"!! No position for {missing}. Set them in movesense_app.py "
              "(or with PUT /api/devices/<serial>/position) and run again.")

    print("== 4 position: wrong value must give 400 and change nothing")
    call("PUT", f"/devices/{imus[0]['serial']}/position", {"position": "nose"}, expect=(400,))
    print("== 4 position: set the same position again (no change)")
    call("PUT", f"/devices/{imus[0]['serial']}/position", {"position": imus[0]["position"]})

    print("== 5 start")
    code, started = call("POST", "/sessions/start",
                         {"participant": args.participant, "exercise": args.exercise,
                          "imu_rate": 104, "emg": args.emg})
    if code != 200:
        raise SystemExit("Start failed - see the message above.")
    session_id = started["session_id"]
    print("== 5 start again while recording must give 409")
    call("POST", "/sessions/start", {"participant": "x"}, expect=(409,))

    print(f"== 6 status (polling until 'recording', then {args.seconds} s)")
    t_ready = None
    for _ in range(600):
        _, st = call("GET", "/status", quiet=True)
        if st["state"] == "error":
            print("Recording error:", st["message"]); break
        if st["state"] == "recording" and t_ready is None:
            t_ready = time.time(); print("   Ready to lift")
        print(f"   {st['state']:10} {st['elapsed_s']:3d} s  imu={st['imu_samples']}  "
              f"emg={st['emg_samples']}  {st['message']}")
        if t_ready and time.time() - t_ready >= args.seconds:
            break
        time.sleep(1)

    print("== 7 stop");  call("POST", "/sessions/stop")
    print("== 7 stop again must give 409"); call("POST", "/sessions/stop", expect=(409,))

    print("== 8 results (202 while processing, then 200)")
    for _ in range(60):
        code, res = call("GET", f"/sessions/{session_id}/results", expect=(200, 202), quiet=True)
        if code != 202:
            break
        time.sleep(1)
    call("GET", f"/sessions/{session_id}/results")
    print("== 8 unknown session must give 404")
    call("GET", "/sessions/does_not_exist/results", expect=(404,))
    print("== 6 status after processing"); call("GET", "/status")

    print("== 9 sessions"); call("GET", "/sessions")
    print("== 10 disconnect"); call("POST", "/disconnect")

    failed = [name for name, ok in results_ok if not ok]
    print("\n" + ("ALL CHECKS PASSED" if not failed else f"{len(failed)} FAILED: {failed}"))


if __name__ == "__main__":
    main()
