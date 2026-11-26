"""
movesense_app.py  -  Play / Stop recorder for one or more Movesense sensors
---------------------------------------------------------------------------
Run:   py movesense_app.py
Needs: py -m pip install bleak   (tkinter comes with Python)
Sensor firmware: gatt_sensordata_app 2.3.x on every sensor

1. Wake all sensors, close the phone app, turn laptop Bluetooth on
2. Click "Connect" -> connects to every Movesense found (up to MAX_SENSORS)
3. Type a name for the recording (e.g. P01_squats) - optional
4. ▶ Start -> all sensors start saving     ■ Stop -> all files closed

Files (one pair per sensor) in "data/raw" next to this script:
  <name>_<date_time>_<sensor serial>_imu.csv   and   ..._hr.csv
Columns: datetime (with time zone), time_ms (since start), then data.
"""

import asyncio
import csv
import os
import struct
import threading
import time
import tkinter as tk
from datetime import datetime
from tkinter import ttk

from bleak import BleakClient, BleakScanner

MAX_SENSORS = 2

# --- Bluetooth identifiers -------------------------------------------------
HR_UUID = "00002a37-0000-1000-8000-00805f9b34fb"          # standard Heart Rate (if present)
GSP_WRITE_UUID = "34800001-7185-4d5d-b431-630e7050e8f0"   # Movesense GSP commands
GSP_NOTIFY_UUID = "34800002-7185-4d5d-b431-630e7050e8f0"  # Movesense GSP data
CMD_HELLO, CMD_SUBSCRIBE, CMD_UNSUBSCRIBE = 0, 1, 2
RESP_COMMAND, RESP_DATA, RESP_DATA_PART2 = 1, 2, 3
IMU_REF, HR_REF = 43, 44

IMU_RATES = (13, 26, 52, 104, 208)
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "raw")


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
    async def start(self, base: str, rate: int, with_hr: bool):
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
                                 "magn_x", "magn_y", "magn_z"])
            self.hr_f = open(hr_path, "w", newline="") if with_hr else None
            self.hr_w = csv.writer(self.hr_f) if with_hr else None
            if with_hr:
                self.hr_w.writerow(["datetime", "time_ms", "hr_bpm", "rr_ms"])
            self.files = [imu_path] + ([hr_path] if with_hr else [])
            self.rate, self.samples, self.last_hr = rate, 0, None
            self.with_hr = with_hr
            self.t0_pc = time.time()     # clock anchor, refined at first IMU packet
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
                self._handle(ref, self.pending.pop(ref))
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
                    self._handle(ref, prev)
                self.pending[ref] = payload
            elif code == RESP_DATA_PART2:
                first = self.pending.pop(ref, None)
                if first is not None:
                    self._handle(ref, first + payload)

    def _handle(self, ref, payload):
        try:
            if ref == IMU_REF:
                ts, acc, gyro, magn = decode_imu9(payload)
                if self.t0_sensor is None:          # first packet: anchor the clocks
                    self.t0_sensor = ts
                    self.t0_pc = time.time()
                dt = 1000.0 / self.rate
                for i in range(len(acc)):
                    t_ms = ts + i * dt - self.t0_sensor   # ms since start (sensor clock)
                    self.imu_w.writerow([fmt_dt(self.t0_pc + t_ms / 1000), f"{t_ms:.1f}",
                                         *(f"{v:.4f}" for v in acc[i]),
                                         *(f"{v:.4f}" for v in gyro[i]),
                                         *(f"{v:.4f}" for v in magn[i])])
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


# --- All sensors (Bluetooth runs in a background thread) ---------------------
class Manager:
    def __init__(self):
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.sensors: list[Sensor] = []
        self.status = "Not connected"
        self.busy = False
        self.start_time = None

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
            known = {s.address for s in self.connected}
            new = [d for d in found if d.address not in known][:MAX_SENSORS - len(known)]
            if not found:
                self.status = "No sensor found - wake them and try again"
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

    async def start_all(self, name, rate, with_hr):
        os.makedirs(OUT_DIR, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base = f"{name}_{stamp}" if name else stamp
        for s in self.connected:
            await s.start(base, rate, with_hr)
        self.start_time = time.time()
        self.status = "● RECORDING"

    async def stop_all(self):
        for s in self.sensors:
            await s.stop()
        self.status = "Stopped - saved. Ready for next recording"

    async def disconnect_all(self):
        for s in self.sensors:
            await s.stop()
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

        self.status = tk.Label(root, text="Not connected", font=("Segoe UI", 12, "bold"))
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
        self.m.run(self.m.start_all(name, int(self.rate.get()), self.hr_var.get()))

    def stop(self):
        self.m.run(self.m.stop_all())

    def refresh(self):
        m = self.m
        rec = m.recording
        n = len(m.connected)
        self.status.config(text=m.status,
                           fg="#c62828" if rec else ("#2e7d32" if n else "black"))
        can_connect = not m.busy and not rec and n < MAX_SENSORS
        self.btn_connect.config(state="normal" if can_connect else "disabled")
        self.btn_start.config(state="normal" if n and not rec and not m.busy else "disabled")
        self.btn_stop.config(state="normal" if rec else "disabled")

        if rec and m.start_time:
            secs = int(time.time() - m.start_time)
            self.timer.config(text=f"Time {secs // 60:02d}:{secs % 60:02d}")
        lines = []
        for s in m.sensors:
            line = f"{s.serial}: {s.state}"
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
