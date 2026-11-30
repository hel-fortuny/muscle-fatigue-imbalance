"""
EMG_IMU_combo.py  -  Movesense and biosignalsplux recorder
---------------------------------------------------------------------------
Run:   .venv/bin/python EMG_IMU_combo.py
Needs: Python with Tkinter and bleak (.venv/bin/python -m pip install bleak)
Bundled PLUX SDK: Apple Silicon macOS, Python 3.10
PLUX setup: https://github.com/pluxbiosignals/python-samples#-macos-setup-for-plux-python-api
Sensor firmware: gatt_sensordata_app 2.3.x on every sensor

1. Wake all sensors, close the phone app, turn laptop Bluetooth on
2. Click "Connect" -> connects to every Movesense found (up to MAX_SENSORS)
3. Type a name for the recording (e.g. P01_squats) - optional
4. For EMG, tick Record EMG
5. Click Start, wait for Ready to lift, then click Stop when finished

Files (one pair per sensor) in "data/raw" next to this script:
  <name>_<date_time>_<sensor serial>_imu.csv   and   ..._hr.csv
IMU CSV files include session_ms on the shared laptop timeline.
Optional EMG output: <name>_<date_time>_emg.csv, with estimated session time for each sample.
"""

import asyncio
import csv
import os
import struct
import threading
import time
import tkinter as tk
import sys
from datetime import datetime
from tkinter import ttk
from concurrent.futures import Future
from pathlib import Path

from bleak import BleakClient, BleakScanner

# TEMPORARY: Set to False when the right wrist sensor is ready.
LEFT_IMU_ONLY_TEST = True
MAX_SENSORS = 1 if LEFT_IMU_ONLY_TEST else 2

# --- Distinguishing sensors ------------------------------------------------
IMU_SIDE_BY_SERIAL = {
    "201730001519": "left",
    "213330002558": "right"
}

# --- Bluetooth identifiers -------------------------------------------------
HR_UUID = "00002a37-0000-1000-8000-00805f9b34fb"          # standard Heart Rate (if present)
GSP_WRITE_UUID = "34800001-7185-4d5d-b431-630e7050e8f0"   # Movesense GSP commands
GSP_NOTIFY_UUID = "34800002-7185-4d5d-b431-630e7050e8f0"  # Movesense GSP data
CMD_HELLO, CMD_SUBSCRIBE, CMD_UNSUBSCRIBE = 0, 1, 2
RESP_COMMAND, RESP_DATA, RESP_DATA_PART2 = 1, 2, 3
IMU_REF, HR_REF = 43, 44

IMU_RATES = (13, 26, 52, 104, 208)
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "raw")

# set to folder containing plux.so + PLUX Bluetooth helper <- CHANGES PER COMPUTER
PLUX_API_DIR = Path(__file__).resolve().parent / "plux_sdk" / "M1_310"

# sensor hub address...no touchy touchy
PLUX_ADDRESS = "BTH00:07:80:4B:3C:23"

EMG_RATE_HZ = 1000
EMG_RESOLUTION_BITS = 16
EMG_CHANNEL_MASK = 0x11

PLUX_ADC_MAX = 65536
PLUX_VCC = 3.0
PLUX_EMG_GAIN = 1007.0

def adc_to_mv(value):
    return ((value / PLUX_ADC_MAX - 0.5) * PLUX_VCC
            / PLUX_EMG_GAIN) * 1000

STARTUP_TIMEOUT_S = 90

def fmt_dt(t: float) -> str:
    """Unix time -> local date-time with time zone, ms precision,
    e.g. 2026-11-19T09:30:12.345+01:00"""
    return datetime.fromtimestamp(t).astimezone().isoformat(timespec="milliseconds")


# --- Decoders --------------------------------------------------------------
def decode_imu9(payload: bytes):
    """[uint32 timestamp ms][N acc xyz][N gyro xyz][N magn xyz] float32."""
    ts = struct.unpack_from("<I", payload, 0)[0]
    n = (len(payload) - 4) // 36
    f = struct.unpack_from(f"<{n * 9}f", payload, 4)
    acc = [f[i * 3:i * 3 + 3] for i in range(n)]
    gyro = [f[(n + i) * 3:(n + i) * 3 + 3] for i in range(n)]
    magn = [f[(2 * n + i) * 3:(2 * n + i) * 3 + 3] for i in range(n)]
    return ts, acc, gyro, magn


def decode_std_hr(data: bytearray):
    flags = data[0]
    bpm, i = (int.from_bytes(data[1:3], "little"), 3) if flags & 0x01 else (data[1], 2)
    if flags & 0x08:
        i += 2
    rr = []
    if flags & 0x10:
        while i + 1 < len(data):
            rr.append(round(int.from_bytes(data[i:i + 2], "little") * 1000 / 1024))
            i += 2
    return bpm, rr


def decode_gsp_hr(payload: bytes):
    """/Meas/HR via GSP: [float32 average bpm][uint16 RR ms ...]."""
    bpm = struct.unpack_from("<f", payload, 0)[0]
    rr = [struct.unpack_from("<H", payload, o)[0] for o in range(4, len(payload) - 1, 2)]
    return bpm, [r for r in rr if 250 <= r <= 2500]


# --- One sensor --------------------------------------------------------------
class Sensor:
    def __init__(self, name: str, address: str):
        self.name = name                          # e.g. "Movesense 213330002558"
        self.serial = name.split()[-1]            # e.g. "213330002558"
        self.side = IMU_SIDE_BY_SERIAL.get(self.serial, "unassigned")
        self.address = address
        self.client = None
        self.std_hr = False
        self.recording = False
        self.pending = {}
        self.lock = threading.Lock()
        self.samples = 0
        self.last_hr = None
        self.files = []
        self.state = "not connected"

    @property
    def connected(self):
        return bool(self.client and self.client.is_connected)

    async def connect(self):
        self.state = "connecting..."
        self.client = BleakClient(self.address, disconnected_callback=self._on_disconnect)
        await self.client.connect()
        await self.client.start_notify(GSP_NOTIFY_UUID, self._on_gsp)
        await self._send(CMD_HELLO, 1)
        self.std_hr = any(c.uuid == HR_UUID
                          for s in self.client.services for c in s.characteristics)
        self.state = "connected"

    def _on_disconnect(self, _client):
        self.state = "DISCONNECTED!"
        if self.recording:
            self._close_files()

    async def disconnect(self):
        if self.connected:
            await self.client.disconnect()

    async def _send(self, cmd, ref, data=b""):
        await self.client.write_gatt_char(GSP_WRITE_UUID, bytes([cmd, ref]) + data, response=True)

    # Recording
    async def start(self, base: str, rate: int, with_hr: bool, session_start: float, session_wall: float):
        if not self.connected:
            return
        imu_path = os.path.join(OUT_DIR, f"{base}_{self.serial}_imu.csv")
        hr_path = os.path.join(OUT_DIR, f"{base}_{self.serial}_hr.csv")
        with self.lock:
            self.imu_f = open(imu_path, "w", newline="")
            self.imu_w = csv.writer(self.imu_f)
            self.imu_w.writerow(["datetime", "time_ms",
                                 "acc_x", "acc_y", "acc_z",
                                 "gyro_x", "gyro_y", "gyro_z",
                                 "magn_x", "magn_y", "magn_z", "session_ms"])
            self.hr_f = open(hr_path, "w", newline="") if with_hr else None
            self.hr_w = csv.writer(self.hr_f) if with_hr else None
            if with_hr:
                self.hr_w.writerow(["datetime", "time_ms", "hr_bpm", "rr_ms"])
            self.files = [imu_path] + ([hr_path] if with_hr else [])
            self.rate, self.samples, self.last_hr = rate, 0, None
            self.with_hr = with_hr
            self.t0_pc = time.time()     # clock anchor, refined at first IMU packet
            self.session_start, self.session_wall = session_start, session_wall
            self.t0_sensor = None
            self.pending.clear()
            self.recording = True

        await self._send(CMD_SUBSCRIBE, IMU_REF, f"/Meas/IMU9/{rate}".encode())
        if with_hr:
            await asyncio.sleep(0.3)
            if self.std_hr:
                await self.client.start_notify(HR_UUID, self._on_std_hr)
            else:
                await self._send(CMD_SUBSCRIBE, HR_REF, b"/Meas/HR")
        self.state = "recording"

    async def stop(self):
        if not self.recording:
            return
        try:
            await self._send(CMD_UNSUBSCRIBE, IMU_REF)
            if self.with_hr:
                if self.std_hr:
                    await self.client.stop_notify(HR_UUID)
                else:
                    await self._send(CMD_UNSUBSCRIBE, HR_REF)
        except Exception:
            pass
        await asyncio.sleep(0.3)  # let the last packets arrive
        self._close_files()
        if self.connected:
            self.state = "connected"

    def _close_files(self):
        with self.lock:
            if not self.recording:
                return
            for ref in list(self.pending):
                self._handle(ref, *self.pending.pop(ref))
            self.recording = False
            self.imu_f.close()
            if self.hr_f:
                self.hr_f.close()

    # Incoming data
    def _on_std_hr(self, _s, data):
        bpm, rr = decode_std_hr(data)
        with self.lock:
            self._write_hr(bpm, rr)

    def _on_gsp(self, _s, data: bytearray):
        received = time.monotonic()
        code, ref = data[0], data[1]
        if code == RESP_COMMAND:
            return
        payload = bytes(data[2:])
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

    def _handle(self, ref, payload, received):
        try:
            if ref == IMU_REF:
                ts, acc, gyro, magn = decode_imu9(payload)
                if self.t0_sensor is None:          # first packet: anchor the clocks
                    self.t0_sensor = ts
                    self.imu_offset_ms = (received - self.session_start) * 1000
                    self.t0_pc = self.session_wall + self.imu_offset_ms / 1000
                dt = 1000.0 / self.rate
                for i in range(len(acc)):
                    t_ms = ts + i * dt - self.t0_sensor   # ms since start (sensor clock)
                    self.imu_w.writerow([fmt_dt(self.t0_pc + t_ms / 1000), f"{t_ms:.1f}",
                                         *(f"{v:.4f}" for v in acc[i]),
                                         *(f"{v:.4f}" for v in gyro[i]),
                                         *(f"{v:.4f}" for v in magn[i]),
                                         f"{self.imu_offset_ms + t_ms:.1f}"])
                self.samples += len(acc)
            elif ref == HR_REF and len(payload) >= 4:
                bpm, rr = decode_gsp_hr(payload)
                if 20 < bpm < 250:
                    self._write_hr(round(bpm, 1), rr)
        except struct.error:
            pass

    def _write_hr(self, bpm, rr):
        """Caller must hold self.lock."""
        if self.recording and self.hr_w:
            now = time.time()
            t_ms = (now - self.t0_pc) * 1000
            for r in rr or [""]:
                self.hr_w.writerow([fmt_dt(now), f"{t_ms:.0f}", bpm, r])
            self.last_hr = bpm

# --- EMG Sensors -----------------------------------------------------------
class PluxRecorder: 
    """Record CH1 and CH5 directly from the biosignalsplux hub.

    Acquisition flow adapted from PLUX Biosignals' 
    OneDeviceAcquisitionExample.py (Apache License 2.0).
    https://github.com/pluxbiosignals/python-samples

    Changes: select CH1 and CH5, save session-timed CSV rows, 
    and stop acquisition from the recorder window.
    """

    def __init__(self):
        self.task = None
        self.first_frame = threading.Event()
        self.stop_requested = threading.Event()

    def start(self, path, session_start):
        finished = Future()
        worker = threading.Thread(
            target = self._record,
            args = (path, session_start, finished),
            name = "plux-emg",
            daemon = True,
        ) 
        worker.start()
        self.task = asyncio.wrap_future(finished)

    def _record(self, path, session_start, finished):
        try:
            if not (PLUX_API_DIR / "plux.so").is_file():
                raise RuntimeError(f"PLUX SDK not found in {PLUX_API_DIR}")

            api_path = str(PLUX_API_DIR)
            if api_path not in sys.path:
                sys.path.insert(0, api_path)
            import plux

            recorder = self
            first_seq = None
            first_session_ms = None
            previous_seq = None
            frame_error = None

            with open(path, "w", newline="", encoding="utf-8") as output:
                rows = csv.writer(output)
                rows.writerow([ "session_ms", "sample_seq", "emg_right_raw",
                    "emg_left_raw", "emg_right_mV", "emg_left_mV"
                ])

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
                                first_session_ms = (
                                    time.monotonic() - session_start
                                ) * 1000

                            elapsed_ms = (nSeq - first_seq) * 1000 / EMG_RATE_HZ
                            rows.writerow([
                                f"{first_session_ms + elapsed_ms:.3f}",
                                nSeq,
                                ch1,
                                ch5,
                                f"{adc_to_mv(ch1):.6f}",
                                f"{adc_to_mv(ch5):.6f}",
                            ])
                            previous_seq = nSeq
                            recorder.first_frame.set()
                        except Exception as error:
                            frame_error = error
                            return True

                        return False

                device = Device(PLUX_ADDRESS)
                try:
                    if not self.stop_requested.is_set():
                        device.start(
                            EMG_RATE_HZ, EMG_CHANNEL_MASK, EMG_RESOLUTION_BITS
                        )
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
        try:
            await asyncio.wait_for(asyncio.shield(self.task),timeout = 5)
        except asyncio.TimeoutError as error:
            raise RuntimeError(
                "PLUX did not confirm stop. Close the recorder before retrying."
            ) from error

class Manager:
    def __init__(self):
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.sensors: list[Sensor] = []
        self.status = "Not connected"
        self.busy = False
        self.start_time = None
        self.session = None

    def run(self, coro):
        return asyncio.run_coroutine_threadsafe(coro, self.loop)

    @property
    def recording(self):
        return any(s.recording for s in self.sensors)

    @property
    def connected(self):
        return [s for s in self.sensors if s.connected]

    async def connect_all(self):
        self.busy = True
        try:
            self.status = "Scanning... (wake the sensors)"
            devices = await BleakScanner.discover(timeout=8)
            found = [d for d in devices if d.name and "movesense" in d.name.lower()]
            if LEFT_IMU_ONLY_TEST:
                found = [d for d in found if IMU_SIDE_BY_SERIAL.get(d.name.split()[-1]) == "left"]
            known = {s.address for s in self.connected}
            new = [d for d in found if d.address not in known][:MAX_SENSORS - len(known)]
            if not found:
                self.status = ("Left IMU not found - wake it and try again" if LEFT_IMU_ONLY_TEST
                               else "No sensor found - wake them and try again")
                return
            self.sensors = self.connected + [Sensor(d.name, d.address) for d in new]
            for s in self.sensors:
                if not s.connected:
                    try:
                        await s.connect()
                    except Exception as e:
                        s.state = f"failed: {e}"
            n = len(self.connected)
            self.status = f"{n} sensor{'s' if n != 1 else ''} connected"
        finally:
            self.busy = False

    async def start_all(self, name, rate, with_hr, with_emg):
        if self.busy or self.session:
            return
        sensors = self.connected
        if not sensors or (with_emg and len(sensors) != MAX_SENSORS):
            self.status = ("Connect the left wrist sensor for EMG + IMU recording"
                           if LEFT_IMU_ONLY_TEST
                           else "Connect both wrist sensors for EMG + IMU recording")
            return

        self.session = asyncio.current_task()
        emg = PluxRecorder() if with_emg else None
        error = None
        self.start_time = None
        try:
            os.makedirs(OUT_DIR, exist_ok=True)
            stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")
            base = f"{name}_{stamp}" if name else stamp
            session_start, session_wall = time.monotonic(), time.time()
            emg_path = os.path.join(OUT_DIR, f"{base}_emg.csv")
            self.status = "Starting IMUs and PLUX hub..." if emg else "Starting IMUs..."
            if emg:
                emg.start(emg_path, session_start)
            for sensor in sensors:
                await asyncio.wait_for(
                    sensor.start(base, rate, with_hr, session_start, session_wall), timeout=10
                )

            while True:
                if any(not sensor.connected for sensor in sensors):
                    raise ConnectionError("A wrist sensor disconnected")
                if emg and emg.task.done():
                    emg.task.result()
                    raise ConnectionError("PLUX EMG stream ended")
                if self.start_time is None:
                    missing = []
                    if not all(sensor.samples for sensor in sensors):
                        missing.append("IMU samples")
                    if emg and not emg.first_frame.is_set():
                        missing.append("EMG samples")
                    if not missing:
                        self.start_time = time.time()
                        self.status = "Ready to lift • Recording"
                    elif time.monotonic() - session_start >= STARTUP_TIMEOUT_S:
                        raise TimeoutError(f"No {' or '.join(missing)} after startup")
                    else:
                        self.status = f"Waiting for {' and '.join(missing)}..."
                await asyncio.sleep(0.1)
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            error = str(exc) or type(exc).__name__
        finally:
            self.status = "Stopping..."
            stops = [sensor.stop() for sensor in sensors]
            if emg and emg.task is not None:
                stops.append(emg.stop())
            results = await asyncio.gather(*stops, return_exceptions=True)
            if error is None:
                for result in results:
                    if isinstance(result, Exception):
                        error = str(result) or type(result).__name__
                        break
            self.start_time = None
            self.session = None
            self.status = f"Stopped • {error}" if error else "Stopped • Files saved in data/raw"

    async def stop_all(self):
        if self.session is not None:
            session = self.session
            if self.status != "Stopping...":
                self.status = "Stopping..."
                session.cancel()
            await session

    async def disconnect_all(self):
        await self.stop_all()
        for s in self.sensors:
            await s.disconnect()


# --- Window ----------------------------------------------------------------
class App:
    def __init__(self, root):
        self.root = root
        self.m = Manager()
        root.title("Movesense Recorder")
        root.geometry("520x460")
        root.resizable(False, False)
        pad = {"padx": 12, "pady": 6}

        self.status = tk.Label(root, text="Not connected", font=("Segoe UI", 12, "bold"),
                               wraplength=480, height=2)
        self.status.pack(**pad)
        self.btn_connect = ttk.Button(root, text="Connect sensors", command=self.connect)
        self.btn_connect.pack(**pad)

        form = tk.Frame(root)
        form.pack(**pad)
        tk.Label(form, text="Recording name:").grid(row=0, column=0, sticky="e")
        self.name = ttk.Entry(form, width=22)
        self.name.grid(row=0, column=1, padx=6)
        tk.Label(form, text="IMU rate (Hz):").grid(row=1, column=0, sticky="e", pady=4)
        self.rate = ttk.Combobox(form, values=IMU_RATES, width=8, state="readonly")
        self.rate.set(104)
        self.rate.grid(row=1, column=1, sticky="w", padx=6)
        self.hr_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(form, text="Record heart rate (wet electrodes)",
                        variable=self.hr_var).grid(row=2, column=0, columnspan=2, pady=4)

        self.emg_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(form, text="Record EMG via PLUX hub",
                        variable=self.emg_var).grid(row=3, column=1, sticky="w")

        btns = tk.Frame(root)
        btns.pack(pady=10)
        self.btn_start = tk.Button(btns, text="▶  Start", width=10, font=("Segoe UI", 14, "bold"),
                                   bg="#2e7d32", fg="white", command=self.start, state="disabled")
        self.btn_start.grid(row=0, column=0, padx=8)
        self.btn_stop = tk.Button(btns, text="■  Stop", width=10, font=("Segoe UI", 14, "bold"),
                                  bg="#c62828", fg="white", command=self.stop, state="disabled")
        self.btn_stop.grid(row=0, column=1, padx=8)

        self.timer = tk.Label(root, text="", font=("Consolas", 12, "bold"))
        self.timer.pack()
        self.info = tk.Label(root, text="", font=("Consolas", 10), justify="left")
        self.info.pack(**pad)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()

    def connect(self):
        self.m.run(self.m.connect_all())

    def start(self):
        name = "".join(c for c in self.name.get().strip() if c.isalnum() or c in "-_")
        self.btn_start.config(state="disabled")
        self.btn_connect.config(state="disabled")
        self.status.config(text="Starting…")
        self.m.run(self.m.start_all(name, int(self.rate.get()), self.hr_var.get(), self.emg_var.get()))

    def stop(self):
        self.btn_stop.config(state="disabled")
        self.status.config(text="Stopping…")
        self.m.run(self.m.stop_all())

    def refresh(self):
        m = self.m
        rec = m.session is not None
        n = len(m.connected)
        self.status.config(text=m.status,
                           foreground="#c62828" if rec else ("#2e7d32" if n else "black"))
        can_connect = not m.busy and not rec and n < MAX_SENSORS
        can_start = n and not rec and not m.busy
        can_stop = rec and m.status != "Stopping..."
        self.btn_connect.config(state="normal" if can_connect else "disabled")
        self.btn_start.config(state="normal" if can_start else "disabled")
        self.btn_stop.config(state="normal" if can_stop else "disabled")

        if rec and m.start_time:
            secs = int(time.time() - m.start_time)
            self.timer.config(text=f"Time {secs // 60:02d}:{secs % 60:02d}")
        else:
            self.timer.config(text="")
        lines = []
        for s in m.sensors:
            line = f"{s.side} ({s.serial}): {s.state}"
            if s.recording:
                hr = f"{s.last_hr} bpm" if s.last_hr else "-"
                line += f" | IMU {s.samples} | HR {hr}"
            lines.append(line)
            if not s.recording and s.files:
                lines += [f"   saved {os.path.basename(f)}" for f in s.files]
        self.info.config(text="\n".join(lines))
        self.root.after(300, self.refresh)

    def close(self):
        try:
            self.m.run(self.m.disconnect_all()).result(timeout=5)
        except Exception:
            pass
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
