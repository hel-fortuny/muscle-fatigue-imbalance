"""
movesense_recorder.py  -  headless recorder for the Movesense IMUs + PLUX EMG
-----------------------------------------------------------------------------
No window. The Flask backend (and movesense_app.py / test_recorder.py) create
one MovesenseRecorder and record one step at a time. The caller chooses the
file names (RECORDING_CONVENTION.md rule 1: the recorders never choose names):

    from movesense_recorder import MovesenseRecorder, RecorderError

    rec = MovesenseRecorder()
    rec.connect()                                   # scan + connect up to 4 IMUs
    rec.check_emg()                                 # {"connected": True/False, ...}
    positions = rec.ready_positions()               # e.g. ["left-wrist", "left-arm", ...]
    rec.start({"emg": path_or_None, "imu": {position: path, ...}}, imu_rate=104)
    rec.status()                                    # poll: state, timer, samples
    info = rec.stop()                               # files closed, info about the recording
    rec.close()

File contents (RECORDING_CONVENTION.md §3):
    EMG  time_ms, right_mV, left_mV                     1000 Hz, CH1 = right, CH5 = left
    IMU  time_ms, acc_x..z (m/s2), gyro_x..z (deg/s), magn_x..z (uT)
  time_ms = milliseconds since Start on the laptop clock, the same T0 for every
  file of one recording, so EMG and IMU rows with the same time_ms happened together.

Every method is blocking and safe to call from any thread. Problems are raised
as RecorderError(code, message). Heart rate is not recorded (sensors on arms).

Needs: pip install bleak.  IMU firmware: gatt_sensordata_app 2.3.x.
EMG: The recorder looks under plux_sdk and the adjacent PLUX-API-Python3
directory. Set PLUX_API_DIR to use a specific SDK build directory.
"""

from __future__ import annotations

import asyncio
import csv
import json
import math
import os
import platform
import struct
import sys
import sysconfig
import threading
import time
from contextlib import nullcontext
from concurrent.futures import Future
from datetime import datetime
from importlib.machinery import EXTENSION_SUFFIXES
from pathlib import Path

from bleak import BleakClient, BleakScanner

HERE = Path(__file__).resolve().parent

# --- Settings ----------------------------------------------------------------
from convention import EMG_RATE_HZ, POSITIONS, norm_position   # noqa: E402

MAX_SENSORS = 4
IMU_RATES = (13, 26, 52, 104, 208)
DEFAULT_IMU_RATE = 104
POSITIONS_FILE = HERE / "sensor_positions.json"
STARTUP_TIMEOUT_S = 90          # max wait for the first samples after Start

# PLUX EMG hub (from EMG_IMU_combo.py)
PLUX_SDK_DIR = HERE / "plux_sdk"
PLUX_VENDOR_DIR = HERE.parent / "PLUX-API-Python3"
PLUX_ADDRESS = "BTH00:07:80:4B:3C:23"
EMG_RESOLUTION_BITS = 16
EMG_CHANNEL_MASK = 0x11                         # CH1 (right) + CH5 (left)
EMG_CHANNELS = {"right": "CH1", "left": "CH5"}

# --- Movesense GATT SensorData Protocol (GSP) ----------------------------------
GSP_WRITE_UUID = "34800001-7185-4d5d-b431-630e7050e8f0"
GSP_NOTIFY_UUID = "34800002-7185-4d5d-b431-630e7050e8f0"
CMD_HELLO, CMD_SUBSCRIBE, CMD_UNSUBSCRIBE = 0, 1, 2
RESP_COMMAND, RESP_DATA, RESP_DATA_PART2 = 1, 2, 3
IMU_REF, CHECK_REF = 43, 45
CHECK_RATE = 13                 # low rate used only for the position check


class RecorderError(Exception):
    """A problem the caller can show to the user."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


# --- Helpers -----------------------------------------------------------------
def plux_sdk_found(directory: Path | None) -> bool:
    return directory is not None and any(
        (directory / f"plux{suffix}").is_file() for suffix in EXTENSION_SUFFIXES
    )


def default_plux_api_dir() -> Path | None:
    override = os.environ.get("PLUX_API_DIR")
    if override:
        return Path(override).expanduser().resolve()

    version = f"{sys.version_info.major}{sys.version_info.minor}"
    if sys.platform == "win32":
        windows_bits = {"win32": 32, "win-amd64": 64}.get(sysconfig.get_platform())
        if windows_bits is None:
            return None
        build = Path(f"Win{windows_bits}_{version}")
    elif sys.platform == "darwin":
        machine = platform.machine()
        if machine == "arm64":
            build = Path(f"M1_{version}")
        elif machine == "x86_64":
            build = Path("MacOS") / f"Intel{version}"
        else:
            return None
    else:
        return None

    bundled = PLUX_SDK_DIR / build
    if plux_sdk_found(bundled):
        return bundled
    return PLUX_VENDOR_DIR / build


def fmt_dt(t: float) -> str:
    """Unix time -> local date-time with time zone, ms precision."""
    return datetime.fromtimestamp(t).astimezone().isoformat(timespec="milliseconds")


def safe_name(text: str) -> str:
    return "".join(c for c in (text or "").strip().replace(" ", "_") if c.isalnum() or c in "-_")


def adc_to_mv(value: int) -> float:
    """biosignalsplux EMG sensor: raw ADC value -> mV (from EMG_IMU_combo.py)."""
    return ((value / (2 ** EMG_RESOLUTION_BITS)) - 0.5) * 3.0


def write_json(path: Path, data: dict):
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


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
    async def start(self, path: Path, rate: int, t0_mono: float, t0_wall: float):
        await self.stop_check()
        with self.lock:
            self.file = open(path, "w", newline="")
            self.writer = csv.writer(self.file)
            self.writer.writerow(["time_ms",
                                  "acc_x", "acc_y", "acc_z",
                                  "gyro_x", "gyro_y", "gyro_z",
                                  "magn_x", "magn_y", "magn_z"])
            self.path = path
            self.rate = rate
            self.samples = 0
            self.t0_mono, self.t0_wall = t0_mono, t0_wall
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
        if self.t0_sensor is None:      # first packet: put the sensor clock on the laptop timeline
            self.t0_sensor = ts
            self.offset_ms = (received - self.t0_mono) * 1000
        dt = 1000.0 / self.rate
        for i in range(len(acc)):
            time_ms = self.offset_ms + (ts + i * dt - self.t0_sensor)
            self.writer.writerow([f"{time_ms:.1f}",
                                  *(f"{v:.4f}" for v in acc[i]),
                                  *(f"{v:.4f}" for v in gyro[i]),
                                  *(f"{v:.4f}" for v in magn[i])])
        self.samples += len(acc)


# --- PLUX EMG hub (acquisition code from EMG_IMU_combo.py) ----------------------
def _import_plux(api_dir: Path):
    api_path = str(api_dir)
    if api_path not in sys.path:
        sys.path.insert(0, api_path)
    dll_directory = (os.add_dll_directory(api_path)
                     if sys.platform == "win32" and sys.version_info >= (3, 8)
                     else nullcontext())
    with dll_directory:
        import plux
    return plux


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

    def start(self, path: Path, t0_mono: float, t0_wall: float):
        finished = Future()
        threading.Thread(target=self._record, args=(path, t0_mono, t0_wall, finished),
                         name="plux-emg", daemon=True).start()
        self.task = asyncio.wrap_future(finished)

    def _record(self, path, t0_mono, t0_wall, finished):
        try:
            plux = _import_plux(self.api_dir)
            recorder = self
            first_seq = first_ms = previous_seq = frame_error = None

            with open(path, "w", newline="", encoding="utf-8") as output:
                rows = csv.writer(output)
                rows.writerow(["time_ms", "right_mV", "left_mV"])

                class Device(plux.SignalsDev):
                    def __init__(self, address):
                        plux.MemoryDev.__init__(address)

                    def onRawFrame(self, nSeq, data):
                        nonlocal first_seq, first_ms, previous_seq, frame_error
                        if recorder.stop_requested.is_set():
                            return True
                        try:
                            ch1, ch5 = data                     # CH1 = right, CH5 = left
                            if previous_seq is not None and nSeq <= previous_seq:
                                raise RuntimeError("PLUX sample sequence reset or rolled over")
                            if first_seq is None:
                                first_seq = nSeq
                                first_ms = (time.monotonic() - t0_mono) * 1000
                            time_ms = first_ms + (nSeq - first_seq) * 1000 / EMG_RATE_HZ
                            rows.writerow([f"{time_ms:.3f}",
                                           f"{adc_to_mv(ch1):.6f}", f"{adc_to_mv(ch5):.6f}"])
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
    """Headless recorder: up to 4 Movesense IMUs + optional PLUX EMG, one step at a time."""

    def __init__(self, positions_file=POSITIONS_FILE, max_sensors=MAX_SENSORS,
                 plux_api_dir=None, plux_address=PLUX_ADDRESS):
        self.positions_file = Path(positions_file)
        self.max_sensors = max_sensors
        self.plux_api_dir = (Path(plux_api_dir).resolve() if plux_api_dir is not None
                             else default_plux_api_dir())
        self.plux_address = plux_address
        self.positions = self._load_positions()      # serial -> position
        self.sensors: list[_Sensor] = []
        self.state = "disconnected"
        self.message = "Not connected"
        self.error = None
        self.step = None
        self.folder = None
        self.start_time = None                        # when data started flowing
        self.last_result = None                       # info of the last finished recording
        self._result_collected = True
        self._emg = None
        self._task = None
        self._loop = asyncio.new_event_loop()
        threading.Thread(target=self._loop.run_forever, name="ble-loop", daemon=True).start()

    # ---- public API (blocking) ---------------------------------------------
    def connect(self, scan_seconds: float = 8) -> dict:
        """Scan and connect Movesense IMUs (up to max_sensors). Can be called again
        to add sensors that were not found the first time."""
        self._require_idle()
        self._run(self._connect(scan_seconds), timeout=scan_seconds + 30 * self.max_sensors)
        return self.devices()

    def check_emg(self, timeout: float = 15) -> dict:
        """Try to open the PLUX hub once. Returns {"connected": bool, "message": str}."""
        self._require_idle()
        if not self.plux_sdk_found():
            return {"connected": False,
                    "message": self._plux_sdk_missing_message()}
        result = {}

        def probe():
            try:
                plux = _import_plux(self.plux_api_dir)
                device = plux.SignalsDev(self.plux_address)
                device.close()
                result.update(connected=True, message="PLUX hub connected")
            except Exception as e:
                result.update(connected=False, message=f"PLUX hub not reachable: {e}")

        worker = threading.Thread(target=probe, daemon=True)
        worker.start()
        worker.join(timeout)
        return result or {"connected": False, "message": "PLUX hub did not answer (is it switched on?)"}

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
        """IMUs with serial, position, state, movement + the EMG SDK."""
        return {
            "imus": [{"serial": s.serial,
                      "position": s.position or None,
                      "state": s.state,
                      "usable": s.usable,
                      "movement": s.motion_level() if s.checking else None}
                     for s in self.sensors],
            "emg": {"sdk_found": self.plux_sdk_found(), "address": self.plux_address,
                    "channels": EMG_CHANNELS},
        }

    def set_position(self, serial: str, position) -> dict:
        """Give a sensor a position (or None to clear). A sensor that had that position loses it."""
        position = norm_position(position)
        if position and position not in POSITIONS:
            raise RecorderError("invalid_position", f"Position must be one of {', '.join(POSITIONS)}")
        self._require_idle()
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
        """Stream slow movement data so devices() shows which sensor is being shaken."""
        self._require_idle()
        self._run(self._set_check(on), timeout=15)

    def ready_positions(self, require_all: bool = False) -> list:
        """Positions of the connected IMUs, after checking they can record.
        Use them to build the file names, then call start()."""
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
        if emg and not self.plux_sdk_found():
            raise RecorderError("emg_failed", self._plux_sdk_missing_message())
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        prefix = f"{safe_name(step)}_" if step else ""
        files = {"imu": {s.position: f"{prefix}{s.position}_imu.csv" for s in usable}}
        if emg:
            files["emg"] = f"{prefix}emg.csv"

    def start(self, files: dict, imu_rate: int = DEFAULT_IMU_RATE, step: str = None) -> None:
        """Start recording into the given files:
            {"emg": Path or None, "imu": {position: Path, ...}}   (one entry per connected IMU)
        T0 (time_ms = 0) is this call. Returns right away; poll status() until
        state == 'recording' ('Ready to lift')."""
        if self.running:
            raise RecorderError("already_recording", "A recording is already running")
        if imu_rate not in IMU_RATES:
            raise RecorderError("invalid_rate", f"IMU rate must be one of {IMU_RATES}")
        positions = self.ready_positions()
        imu_files = {norm_position(p): Path(f) for p, f in files["imu"].items()}
        if set(imu_files) != set(positions):
            raise RecorderError("positions_missing",
                                f"Files given for {sorted(imu_files)} but connected IMUs are {sorted(positions)}")
        emg_file = Path(files["emg"]) if files.get("emg") else None
        if emg_file and not self.plux_sdk_found():
            raise RecorderError("emg_failed", self.plux_missing_message())
        for f in [emg_file, *imu_files.values()]:
            if f:
                f.parent.mkdir(parents=True, exist_ok=True)

        self.step = step
        self.error = None
        self.start_time = None
        self.state, self.message = "starting", "Starting..."
        info = {"step": step, "emg_file": emg_file, "imu_files": imu_files, "imu_rate_hz": imu_rate,
                "emg": emg_file is not None, "sensors": [s for s in self.sensors if s.usable]}
        ready = threading.Event()
        self._task = self._run(self._recording(info, ready), wait=False)
        ready.wait(timeout=5)

    def stop(self) -> dict:
        """Stop the running recording (or collect one that ended by an error).
        Returns information about it: files, duration, samples, error."""
        if self.running:
            self.state, self.message = "stopping", "Stopping..."
            self._loop.call_soon_threadsafe(self._recording_task.cancel)
            try:
                self._task.result(timeout=20)
            except Exception:
                pass
        elif self._result_collected:
            raise RecorderError("not_recording", "No recording is running")
        self._result_collected = True
        return self.last_result

    def status(self) -> dict:
        """Live state for the screen."""
        running = self.running
        return {
            "state": self.state,
            "message": self.message,
            "error": self.error,
            "step": self.step if running else None,
            "elapsed_s": int(time.time() - self.start_time) if running and self.start_time else 0,
            "imu_samples": {s.position: s.samples for s in self.sensors if s.recording},
            "emg_samples": self._emg.samples if running and self._emg else None,
            "connected": sum(s.usable for s in self.sensors),
            "max_sensors": self.max_sensors,
        }

    @property
    def running(self) -> bool:
        """True while a recording is starting, running or stopping."""
        return self._task is not None and not self._task.done()

    def plux_sdk_found(self) -> bool:
        return plux_sdk_found(self.plux_api_dir)

    def _plux_sdk_missing_message(self) -> str:
        location = f" in {self.plux_api_dir}" if self.plux_api_dir else ""
        return (f"Compatible PLUX SDK not found{location}. Install the PLUX build for "
                f"{sysconfig.get_platform()} and Python {platform.python_version()}, "
                "or set PLUX_API_DIR to its folder.")

    def plux_missing_message(self) -> str:
        python = f"{sys.version_info.major}.{sys.version_info.minor}"
        return (f"PLUX SDK for this computer not found ({self.plux_api_dir.name}, Python {python}). "
                "PLUX has builds for Windows + Python 3.10 or 3.13 (Win64_310, Win64_313) "
                "and Mac + Python 3.10 (M1_310) in plux_sdk/.")

    # ---- internals ---------------------------------------------------------
    def _run(self, coro, timeout=None, wait=True):
        future = asyncio.run_coroutine_threadsafe(coro, self._loop)
        return future.result(timeout) if wait else future

    def _require_idle(self):
        if self.running:
            raise RecorderError("already_recording", "Not available while recording")

    def _sensor(self, serial) -> _Sensor:
        for s in self.sensors:
            if s.serial == serial:
                return s
        raise RecorderError("sensor_not_found", f"No sensor with serial {serial}")

    def _load_positions(self) -> dict:
        try:
            data = json.loads(self.positions_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return {serial: norm_position(p) for serial, p in data.items()}   # old files used right_wrist

    def _save_positions(self):
        try:
            write_json(self.positions_file, self.positions)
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

    async def _recording(self, info, ready):
        self._recording_task = asyncio.current_task()
        self._result_collected = False
        ready.set()
        sensors = info["sensors"]
        t0_wall, t0_mono = time.time(), time.monotonic()
        emg = _PluxRecorder(self.plux_api_dir, self.plux_address) if info["emg"] else None
        self._emg = emg
        error = None
        data_from = None
        try:
            if emg:
                emg.start(info["emg_file"], t0_mono, t0_wall)
            for s in sensors:
                await asyncio.wait_for(s.start(info["imu_files"][s.position], info["imu_rate_hz"],
                                               t0_mono, t0_wall), timeout=10)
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
                        self.start_time = data_from = time.time()
                        self.state, self.message = "recording", "Ready to lift"
                    elif time.monotonic() - t0_mono > STARTUP_TIMEOUT_S:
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
            stopped = time.time()
            self.last_result = {
                "step": info["step"],
                "files": {"emg": str(info["emg_file"]) if info["emg_file"] else None,
                          "imu": {p: str(f) for p, f in info["imu_files"].items()}},
                "started_at": fmt_dt(t0_wall),
                "stopped_at": fmt_dt(stopped),
                "duration_s": round(stopped - t0_wall, 1),
                "imu_rate_hz": info["imu_rate_hz"],
                "sensors": {s.position: s.serial for s in sensors},
                "imu_samples": {s.position: s.samples for s in sensors},
                "emg": info["emg"],
                "emg_rate_hz": EMG_RATE_HZ if info["emg"] else None,
                "emg_channels": EMG_CHANNELS if info["emg"] else None,
                "emg_samples": emg.samples if emg else None,
                "error": {"error": error.code, "message": error.message} if error else None,
            }
            self._emg = None
            self.start_time = None
            if error:
                self.error = self.last_result["error"]
                self.state, self.message = "error", f"Stopped: {error.message}"
            else:
                self._update_connection_state()
                self.message = f"Saved {info['step'] or 'recording'}"
