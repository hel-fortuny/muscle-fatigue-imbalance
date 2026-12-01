"""
movesense_recorder.py  -  headless recorder for 4 Movesense IMUs + PLUX EMG
---------------------------------------------------------------------------
No window. Other code (the tkinter app, the Flask backend, a test script)
creates one MovesenseRecorder and calls its methods:

    from movesense_recorder import MovesenseRecorder, RecorderError

    rec = MovesenseRecorder()
    rec.connect()                               # scan + connect up to 4 IMUs
    rec.set_position("213330002558", "right_arm")
    session_id = rec.start(participant="P01", exercise="biceps_curls",
                           imu_rate=104, emg=True)
                           
    rec.status()                                # poll: state, timer, samples
    session_dir = rec.stop()                    # files closed, folder ready
    rec.close()

    
Every method is blocking and safe to call from any thread. Problems are raised
as RecorderError(code, message); the codes match the endpoints table.

Each recording goes into its own folder:
    data/sessions/<YYYY-MM-DD_HHMMSS>_<participant>_<exercise>/
        right_wrist_imu.csv  right_arm_imu.csv  left_wrist_imu.csv  left_arm_imu.csv
        emg.csv              (only when emg=True)
        session.json         (participant, rates, serial -> position, samples)

All files share `session_ms` = milliseconds since Start on the laptop clock,
so IMU and EMG can be aligned. Heart rate is not recorded (sensors on arms).

Needs: pip install bleak.  IMU firmware: gatt_sensordata_app 2.3.x.
EMG: PLUX SDK in plux_sdk/<platform folder> (the bundled one is macOS only).
"""

import asyncio
import csv
import json
import math
import os
import struct
import sys
import threading
import time
from concurrent.futures import Future
from datetime import datetime
from pathlib import Path

from bleak import BleakClient, BleakScanner

HERE = Path(__file__).resolve().parent

# --- Settings ----------------------------------------------------------------
MAX_SENSORS = 4
POSITIONS = ("right_wrist", "right_arm", "left_wrist", "left_arm")
IMU_RATES = (13, 26, 52, 104, 208)
DEFAULT_IMU_RATE = 104
SESSIONS_DIR = HERE / "data" / "sessions"
POSITIONS_FILE = HERE / "sensor_positions.json"
STARTUP_TIMEOUT_S = 90          # max wait for the first samples after Start

# PLUX EMG hub (from EMG_IMU_combo.py)
PLUX_API_DIR = HERE / "plux_sdk" / "M1_310"     # folder with plux.so / plux.pyd
PLUX_ADDRESS = "BTH00:07:80:4B:3C:23"
EMG_RATE_HZ = 1000
EMG_RESOLUTION_BITS = 16
EMG_CHANNEL_MASK = 0x11                         # CH1 (right) + CH5 (left)

# --- Movesense GATT SensorData Protocol (GSP) ----------------------------------
GSP_WRITE_UUID = "34800001-7185-4d5d-b431-630e7050e8f0"
GSP_NOTIFY_UUID = "34800002-7185-4d5d-b431-630e7050e8f0"
CMD_HELLO, CMD_SUBSCRIBE, CMD_UNSUBSCRIBE = 0, 1, 2
RESP_COMMAND, RESP_DATA, RESP_DATA_PART2 = 1, 2, 3
IMU_REF, CHECK_REF = 43, 45
CHECK_RATE = 13                 # low rate used only for the position check


class RecorderError(Exception):
    """A problem the caller can show to the user. `code` matches the endpoints table."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


# --- Helpers -----------------------------------------------------------------
def fmt_dt(t: float) -> str:
    """Unix time -> local date-time with time zone, ms precision."""
    return datetime.fromtimestamp(t).astimezone().isoformat(timespec="milliseconds")


def safe_name(text: str) -> str:
    return "".join(c for c in (text or "").strip().replace(" ", "_") if c.isalnum() or c in "-_")


def decode_imu9(payload: bytes):
    """[uint32 timestamp ms][N acc xyz][N gyro xyz][N magn xyz] float32."""
    ts = struct.unpack_from("<I", payload, 0)[0]
    n = (len(payload) - 4) // 36
    f = struct.unpack_from(f"<{n * 9}f", payload, 4)
    acc = [f[i * 3:i * 3 + 3] for i in range(n)]
    gyro = [f[(n + i) * 3:(n + i) * 3 + 3] for i in range(n)]
    magn = [f[(2 * n + i) * 3:(2 * n + i) * 3 + 3] for i in range(n)]
    return ts, acc, gyro, magn


# --- One IMU -------------------------------------------------------------------
class _Sensor:
    def __init__(self, name: str, address: str, position: str = ""):
        self.name = name                        # "Movesense 213330002558"
        self.serial = name.split()[-1]
        self.address = address
        self.position = position                # "" = not chosen yet
        self.client = None
        self.has_gsp = False
        self.state = "not connected"
        self.recording = False
        self.checking = False
        self.motion = 0.0
        self.motion_time = 0.0
        self.samples = 0
        self.pending = {}
        self.lock = threading.Lock()

    @property
    def usable(self) -> bool:
        return bool(self.client and self.client.is_connected and self.has_gsp)

    async def connect(self):
        self.state = "connecting..."
        self.client = BleakClient(self.address, disconnected_callback=self._on_disconnect)
        await self.client.connect()
        self.has_gsp = any(c.uuid == GSP_NOTIFY_UUID
                           for s in self.client.services for c in s.characteristics)
        if not self.has_gsp:
            await self.client.disconnect()
            self.state = "needs firmware update (gatt_sensordata_app)"
            return
        await self.client.start_notify(GSP_NOTIFY_UUID, self._on_gsp)
        await self._send(CMD_HELLO, 1)
        self.state = "connected"

    def _on_disconnect(self, _client):
        if self.has_gsp:
            self.state = "DISCONNECTED"
        self.checking = False
        if self.recording:
            self.close_file()

    async def disconnect(self):
        if self.client and self.client.is_connected:
            await self.client.disconnect()

    async def _send(self, cmd, ref, data=b""):
        await self.client.write_gatt_char(GSP_WRITE_UUID, bytes([cmd, ref]) + data, response=True)

    # Position check: live movement only, nothing saved
    async def start_check(self):
        if self.usable and not self.checking and not self.recording:
            await self._send(CMD_SUBSCRIBE, CHECK_REF, f"/Meas/IMU9/{CHECK_RATE}".encode())
            self.checking = True

    async def stop_check(self):
        if self.checking:
            self.checking = False
            try:
                await self._send(CMD_UNSUBSCRIBE, CHECK_REF)
            except Exception:
                pass
        self.motion = 0.0

    def motion_level(self) -> float:
        return round(self.motion, 1) if time.time() - self.motion_time < 0.6 else 0.0

    # Recording
    async def start(self, path: Path, rate: int, session_start: float, session_wall: float):
        await self.stop_check()
        with self.lock:
            self.file = open(path, "w", newline="")
            self.writer = csv.writer(self.file)
            self.writer.writerow(["session_ms", "datetime",
                                  "acc_x", "acc_y", "acc_z",
                                  "gyro_x", "gyro_y", "gyro_z",
                                  "magn_x", "magn_y", "magn_z"])
            self.rate = rate
            self.samples = 0
            self.session_start, self.session_wall = session_start, session_wall
            self.t0_sensor = None
            self.offset_ms = 0.0
            self.pending.clear()
            self.recording = True
        await self._send(CMD_SUBSCRIBE, IMU_REF, f"/Meas/IMU9/{rate}".encode())
        self.state = "recording"

    async def stop(self):
        if not self.recording:
            return
        try:
            await self._send(CMD_UNSUBSCRIBE, IMU_REF)
        except Exception:
            pass
        await asyncio.sleep(0.3)        # let the last packets arrive
        self.close_file()
        if self.usable:
            self.state = "connected"

    def close_file(self):
        with self.lock:
            if not self.recording:
                return
            for ref in list(self.pending):
                self._handle(ref, *self.pending.pop(ref))
            self.recording = False
            self.file.close()

    # Incoming data
    def _on_gsp(self, _s, data: bytearray):
        received = time.monotonic()
        code, ref = data[0], data[1]
        if code == RESP_COMMAND:
            return
        payload = bytes(data[2:])
        if ref == CHECK_REF:
            if code == RESP_DATA and self.checking:
                self._update_motion(payload)
            return
        with self.lock:
            if not self.recording:
                return
            if code == RESP_DATA:
                prev = self.pending.pop(ref, None)
                if prev is not None:
                    self._handle(ref, *prev)
                self.pending[ref] = (payload, received)
            elif code == RESP_DATA_PART2:
                first = self.pending.pop(ref, None)
                if first is not None:
                    self._handle(ref, first[0] + payload, first[1])

    def _update_motion(self, payload):
        try:
            _, _, gyro, _ = decode_imu9(payload)
        except struct.error:
            return
        if gyro:
            self.motion = max(math.sqrt(x * x + y * y + z * z) for x, y, z in gyro)
            self.motion_time = time.time()

    def _handle(self, ref, payload, received):
        """Caller holds self.lock."""
        if ref != IMU_REF:
            return
        try:
            ts, acc, gyro, magn = decode_imu9(payload)
        except struct.error:
            return
        if self.t0_sensor is None:      # first packet: put the sensor clock on the session timeline
            self.t0_sensor = ts
            self.offset_ms = (received - self.session_start) * 1000
        dt = 1000.0 / self.rate
        for i in range(len(acc)):
            session_ms = self.offset_ms + (ts + i * dt - self.t0_sensor)
            self.writer.writerow([f"{session_ms:.1f}",
                                  fmt_dt(self.session_wall + session_ms / 1000),
                                  *(f"{v:.4f}" for v in acc[i]),
                                  *(f"{v:.4f}" for v in gyro[i]),
                                  *(f"{v:.4f}" for v in magn[i])])
        self.samples += len(acc)


# --- PLUX EMG hub (acquisition code from EMG_IMU_combo.py) ----------------------
class _PluxRecorder:
    """Record CH1 (right) and CH5 (left) from the biosignalsplux hub.

    Acquisition flow adapted from PLUX Biosignals' OneDeviceAcquisitionExample.py
    (Apache License 2.0): https://github.com/pluxbiosignals/python-samples
    """

    def __init__(self, api_dir: Path, address: str):
        self.api_dir = Path(api_dir)
        self.address = address
        self.task = None
        self.samples = 0
        self.first_frame = threading.Event()
        self.stop_requested = threading.Event()

    def start(self, path: Path, session_start: float):
        finished = Future()
        threading.Thread(target=self._record, args=(path, session_start, finished),
                         name="plux-emg", daemon=True).start()
        self.task = asyncio.wrap_future(finished)

    def _record(self, path, session_start, finished):
        try:
            api_path = str(self.api_dir)
            if api_path not in sys.path:
                sys.path.insert(0, api_path)
            import plux

            recorder = self
            first_seq = first_session_ms = previous_seq = frame_error = None

            with open(path, "w", newline="", encoding="utf-8") as output:
                rows = csv.writer(output)
                rows.writerow(["session_ms", "sample_seq", "emg_right_raw", "emg_left_raw"])

                class Device(plux.SignalsDev):
                    def __init__(self, address):
                        plux.MemoryDev.__init__(address)

                    def onRawFrame(self, nSeq, data):
                        nonlocal first_seq, first_session_ms, previous_seq, frame_error
                        if recorder.stop_requested.is_set():
                            return True
                        try:
                            ch1, ch5 = data
                            if previous_seq is not None and nSeq <= previous_seq:
                                raise RuntimeError("PLUX sample sequence reset or rolled over")
                            if first_seq is None:
                                first_seq = nSeq
                                first_session_ms = (time.monotonic() - session_start) * 1000
                            elapsed_ms = (nSeq - first_seq) * 1000 / EMG_RATE_HZ
                            rows.writerow([f"{first_session_ms + elapsed_ms:.3f}", nSeq, ch1, ch5])
                            previous_seq = nSeq
                            recorder.samples += 1
                            recorder.first_frame.set()
                        except Exception as error:
                            frame_error = error
                            return True
                        return False

                device = Device(self.address)
                try:
                    if not self.stop_requested.is_set():
                        device.start(EMG_RATE_HZ, EMG_CHANNEL_MASK, EMG_RESOLUTION_BITS)
                        try:
                            device.loop()
                        finally:
                            device.stop()
                finally:
                    device.close()
                if frame_error is not None:
                    raise frame_error
        except Exception as error:
            finished.set_exception(error)
        else:
            finished.set_result(None)

    async def stop(self):
        self.stop_requested.set()
        if self.task is None:
            return
        try:
            await asyncio.wait_for(asyncio.shield(self.task), timeout=5)
        except asyncio.TimeoutError as error:
            raise RuntimeError("PLUX did not confirm stop. Restart the recorder before retrying.") from error


# --- The recorder ----------------------------------------------------------------
class MovesenseRecorder:
    """Headless recorder: up to 4 Movesense IMUs + optional PLUX EMG."""

    def __init__(self, sessions_dir=SESSIONS_DIR, positions_file=POSITIONS_FILE,
                 max_sensors=MAX_SENSORS, plux_api_dir=PLUX_API_DIR, plux_address=PLUX_ADDRESS):
        self.sessions_dir = Path(sessions_dir)
        self.positions_file = Path(positions_file)
        self.max_sensors = max_sensors
        self.plux_api_dir = Path(plux_api_dir)
        self.plux_address = plux_address
        self.positions = self._load_positions()      # serial -> position
        self.sensors: list[_Sensor] = []
        self.state = "disconnected"
        self.message = "Not connected"
        self.error = None
        self.session_id = None
        self.session_dir = None
        self.last_session_dir = None
        self.start_time = None                        # when data started flowing
        self._emg = None
        self._task = None
        self._busy = threading.Lock()
        self._loop = asyncio.new_event_loop()
        threading.Thread(target=self._loop.run_forever, name="ble-loop", daemon=True).start()

    # ---- public API (blocking) ---------------------------------------------
    def connect(self, scan_seconds: float = 8) -> dict:
        """Scan and connect Movesense IMUs (up to max_sensors). Can be called again
        to add sensors that were not found the first time."""
        self._require_idle()
        self._run(self._connect(scan_seconds), timeout=scan_seconds + 30 * self.max_sensors)
        return self.devices()

    def disconnect(self):
        """Stop anything running and disconnect all sensors."""
        if self.running:
            self.stop()
        self._run(self._disconnect_all(), timeout=20)
        self.sensors = []
        self.state, self.message = "disconnected", "Not connected"

    def close(self):
        """Disconnect and shut down the background thread (call when the program exits)."""
        try:
            self.disconnect()
        finally:
            self._loop.call_soon_threadsafe(self._loop.stop)

    def devices(self) -> dict:
        """IMUs with serial, position, state, movement + the EMG hub."""
        return {
            "imus": [{"serial": s.serial,
                      "position": s.position or None,
                      "state": s.state,
                      "usable": s.usable,
                      "movement": s.motion_level() if s.checking else None}
                     for s in self.sensors],
            "emg": {"sdk_found": self._plux_sdk_found(), "address": self.plux_address,
                    "channels": {"right": "CH1", "left": "CH5"}},
        }

    def set_position(self, serial: str, position) -> dict:
        """Give a sensor a position ('right_wrist', 'right_arm', 'left_wrist', 'left_arm'
        or None to clear). A sensor that had that position before loses it."""
        position = position or ""
        if position and position not in POSITIONS:
            raise RecorderError("invalid_position", f"Position must be one of {', '.join(POSITIONS)}")
        if self.running:
            raise RecorderError("already_recording", "Positions cannot change while recording")
        sensor = self._sensor(serial)
        if position:
            for other in self.sensors:
                if other is not sensor and other.position == position:
                    other.position = ""
                    self.positions.pop(other.serial, None)
        sensor.position = position
        if position:
            self.positions[serial] = position
        else:
            self.positions.pop(serial, None)
        self._save_positions()
        return {"serial": serial, "position": position or None, "state": sensor.state}

    def check_positions(self, on: bool):
        """Stream slow movement data so devices()['imus'][i]['movement'] shows which
        sensor is being shaken. Turned off automatically by start()."""
        self._require_idle()
        self._run(self._set_check(on), timeout=15)

    def start(self, participant: str = "", exercise: str = "", imu_rate: int = DEFAULT_IMU_RATE,
              emg: bool = False, require_all: bool = False, name: str = "") -> str:
        """Start a session in a new folder. Returns the session_id right away;
        poll status() until state == 'recording' ('Ready to lift')."""
        if self.running:
            raise RecorderError("already_recording", "A session is already running")
        if imu_rate not in IMU_RATES:
            raise RecorderError("invalid_rate", f"IMU rate must be one of {IMU_RATES}")
        usable = [s for s in self.sensors if s.usable]
        if not usable:
            raise RecorderError("not_connected", "No IMU connected")
        if require_all and len(usable) < self.max_sensors:
            raise RecorderError("not_connected",
                                f"Only {len(usable)} of {self.max_sensors} IMUs are connected")
        missing = [s.serial for s in usable if not s.position]
        if missing:
            raise RecorderError("positions_missing", "Choose a position for sensor " + ", ".join(missing))
        if len({s.position for s in usable}) != len(usable):
            raise RecorderError("positions_missing", "Two sensors have the same position")
        if emg and not self._plux_sdk_found():
            raise RecorderError("emg_failed", f"PLUX SDK not found in {self.plux_api_dir} "
                                              "(the bundled SDK only works on macOS)")

        label = "_".join(p for p in (safe_name(participant), safe_name(exercise), safe_name(name)) if p)
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        self.session_id = f"{stamp}_{label}" if label else stamp
        self.session_dir = self.sessions_dir / self.session_id
        self.session_dir.mkdir(parents=True, exist_ok=False)
        self.error = None
        self.start_time = None
        self.state, self.message = "starting", "Starting..."
        info = {"session_id": self.session_id, "dir": self.session_dir, "participant": participant,
                "exercise": exercise, "imu_rate": imu_rate, "emg": emg, "sensors": usable}
        ready = threading.Event()
        self._task = self._run(self._session(info, ready), wait=False)
        ready.wait(timeout=5)       # task registered and files being opened
        return self.session_id

    def stop(self) -> Path:
        """Stop the running session. Returns the session folder (files closed)."""
        task = self._task
        if not self.running:
            raise RecorderError("not_recording", "No session is running")
        self.state, self.message = "stopping", "Stopping..."
        self._loop.call_soon_threadsafe(self._session_task.cancel)
        try:
            task.result(timeout=20)
        except Exception:
            pass
        return self.last_session_dir

    def status(self) -> dict:
        """Live state for the screen."""
        running = self.running
        return {
            "state": self.state,
            "message": self.message,
            "error": self.error,
            "session_id": self.session_id if running else None,
            "last_session_id": self.last_session_dir.name if self.last_session_dir else None,
            "elapsed_s": int(time.time() - self.start_time) if running and self.start_time else 0,
            "imu_samples": {s.position: s.samples for s in self.sensors if s.recording},
            "emg_samples": self._emg.samples if running and self._emg else None,
            "connected": sum(s.usable for s in self.sensors),
            "max_sensors": self.max_sensors,
        }

    # ---- internals ---------------------------------------------------------
    def _run(self, coro, timeout=None, wait=True):
        future = asyncio.run_coroutine_threadsafe(coro, self._loop)
        return future.result(timeout) if wait else future

    @property
    def running(self) -> bool:
        """True while a session is starting, recording or stopping."""
        return self._task is not None and not self._task.done()

    def _require_idle(self):
        if self.running:
            raise RecorderError("already_recording", "Not available while recording")

    def _sensor(self, serial) -> _Sensor:
        for s in self.sensors:
            if s.serial == serial:
                return s
        raise RecorderError("sensor_not_found", f"No sensor with serial {serial}")

    def _plux_sdk_found(self) -> bool:
        return any((self.plux_api_dir / f).is_file() for f in ("plux.so", "plux.pyd"))

    def _load_positions(self) -> dict:
        try:
            return json.loads(self.positions_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save_positions(self):
        try:
            self.positions_file.write_text(json.dumps(self.positions, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _update_connection_state(self):
        n = sum(s.usable for s in self.sensors)
        bad = [s.serial for s in self.sensors if not s.usable]
        self.state = "connected" if n else "disconnected"
        self.message = f"{n} of {self.max_sensors} IMUs connected"
        if bad:
            self.message += " - problem with " + ", ".join(bad)

    async def _connect(self, scan_seconds):
        self.state, self.message = "connecting", "Scanning... (wake the sensors)"
        devices = await BleakScanner.discover(timeout=scan_seconds)
        found = [d for d in devices if d.name and "movesense" in d.name.lower()]
        keep = [s for s in self.sensors if s.usable]
        known = {s.address for s in keep}
        new = [d for d in found if d.address not in known][:self.max_sensors - len(keep)]
        taken = {s.position for s in keep if s.position}
        added = []
        for d in new:
            pos = self.positions.get(d.name.split()[-1], "")
            if pos in taken:
                pos = ""
            taken.add(pos)
            added.append(_Sensor(d.name, d.address, pos))
        self.sensors = keep + added
        for s in added:
            self.message = f"Connecting {s.serial}..."
            try:
                await s.connect()
            except Exception as e:
                s.state = f"failed: {e}"
        if not found:
            self.state = "connected" if keep else "disconnected"
            self.message = "No sensor found - wake them and try again"
        else:
            self._update_connection_state()

    async def _disconnect_all(self):
        for s in self.sensors:
            await s.stop_check()
            await s.stop()
            await s.disconnect()

    async def _set_check(self, on):
        for s in self.sensors:
            if s.usable:
                await (s.start_check() if on else s.stop_check())

    async def _session(self, info, ready):
        self._session_task = asyncio.current_task()
        ready.set()
        sensors = info["sensors"]
        session_dir = info["dir"]
        started_at = time.time()
        session_start, session_wall = time.monotonic(), started_at
        emg = _PluxRecorder(self.plux_api_dir, self.plux_address) if info["emg"] else None
        self._emg = emg
        error = None
        try:
            self._write_session_json(info, started_at)
            if emg:
                emg.start(session_dir / "emg.csv", session_start)
            for s in sensors:
                await asyncio.wait_for(
                    s.start(session_dir / f"{s.position}_imu.csv", info["imu_rate"],
                            session_start, session_wall), timeout=10)
            self.message = "Waiting for IMU data..." + (" and EMG data..." if emg else "")
            while True:
                lost = [s.position for s in sensors if not s.usable]
                if lost:
                    raise RecorderError("sensor_disconnected", "IMU disconnected: " + ", ".join(lost))
                if emg and emg.task.done():
                    emg.task.result()
                    raise RecorderError("emg_failed", "PLUX EMG stream ended")
                if self.start_time is None:
                    waiting = []
                    if not all(s.samples for s in sensors):
                        waiting.append("IMU")
                    if emg and not emg.first_frame.is_set():
                        waiting.append("EMG")
                    if not waiting:
                        self.start_time = time.time()
                        self.state, self.message = "recording", "Ready to lift"
                    elif time.monotonic() - session_start > STARTUP_TIMEOUT_S:
                        raise RecorderError("sensor_disconnected",
                                            f"No {' or '.join(waiting)} data after {STARTUP_TIMEOUT_S} s")
                    else:
                        self.message = f"Waiting for {' and '.join(waiting)} data..."
                await asyncio.sleep(0.1)
        except asyncio.CancelledError:
            pass                                        # normal stop
        except RecorderError as e:
            error = e
        except Exception as e:                          # e.g. PLUX error
            error = RecorderError("emg_failed" if emg else "sensor_disconnected", str(e) or type(e).__name__)
        finally:
            self.state, self.message = "stopping", "Stopping..."
            stops = [s.stop() for s in sensors]
            if emg and emg.task is not None:
                stops.append(emg.stop())
            results = await asyncio.gather(*stops, return_exceptions=True)
            if error is None:
                for r in results:
                    if isinstance(r, Exception):
                        error = RecorderError("emg_failed", str(r) or type(r).__name__)
                        break
            self._write_session_json(info, started_at, stopped_at=time.time(), error=error)
            self.last_session_dir = session_dir
            self._emg = None
            self.start_time = None
            if error:
                self.error = {"error": error.code, "message": error.message}
                self.state, self.message = "error", f"Stopped: {error.message}"
            else:
                self._update_connection_state()
                self.message = f"Saved in {session_dir.name}"

    def _write_session_json(self, info, started_at, stopped_at=None, error=None):
        sensors = info["sensors"]
        data = {
            "session_id": info["session_id"],
            "participant": info["participant"],
            "exercise": info["exercise"],
            "started_at": fmt_dt(started_at),
            "stopped_at": fmt_dt(stopped_at) if stopped_at else None,
            "imu_rate_hz": info["imu_rate"],
            "sensors": {s.position: s.serial for s in sensors},
            "imu_samples": {s.position: s.samples for s in sensors},
            "emg": info["emg"],
            "emg_rate_hz": EMG_RATE_HZ if info["emg"] else None,
            "emg_channels": {"right": "CH1", "left": "CH5"} if info["emg"] else None,
            "emg_samples": self._emg.samples if self._emg else None,
            "time_column": "session_ms = milliseconds since Start (laptop clock), in every file",
            "error": {"error": error.code, "message": error.message} if error else None,
        }
        (info["dir"] / "session.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
