"""
movesense_app.py  -  window for testing the recorder in the lab
---------------------------------------------------------------
Install Bleak with your Python interpreter (-m pip install bleak).
Run with python3 movesense_app.py on macOS or py movesense_app.py on Windows.
All sensor and recording logic lives in movesense_recorder.py; this file is
only the window (buttons, position check, status).

EMG requires a PLUX SDK build that matches the running Python.

1. Wake all sensors, close the phone app, turn laptop Bluetooth on
2. Click "Connect sensors" to connect the IMUs and the PLUX hub
3. To verify the saved positions, tick "Check positions" and shake each IMU
   in turn. The movement bar identifies the matching row.
4. Fill in participant and exercise, and choose the IMU rate
5. ▶ Start -> wait for "Ready to lift"      ■ Stop -> files saved

The first Start creates data/sessions/<Username>_<YYYY-MM-DD>_<HHMM>/; every
step after that goes into the same session until the Username changes or
"New session" is clicked. (The demo app uses backend.py instead.)
"""

import threading
import time
import tkinter as tk
from tkinter import ttk

from convention import STEPS, Session, check_username
from movesense_recorder import DEFAULT_IMU_RATE, IMU_RATES, MovesenseRecorder, RecorderError
from step_recording import start_step, stop_step

LABELS = {"right-wrist": "Right wrist", "right-arm": "Right arm",
          "left-wrist": "Left wrist", "left-arm": "Left arm"}


def battery_text(level):
    if level is None:
        return "—"
    if level == -1:
        return "Charging"
    return f"{level:.0f}%"


class App:
    def __init__(self, root):
        self.root = root
        self.rec = MovesenseRecorder()
        self.closing = False
        self.busy = False           # a button action is running in the background
        self.connected_sensors = set()
        self.lost_sensors = set()
        self.note = ""              # last error from a button action
        self.session = None         # the session being recorded (convention.Session)
        self.recording = None       # (step, t0, files) of the running recording
        self.last = ""              # result of the last step, shown under the buttons
        root.title("Movesense Recorder")
        root.geometry("760x600")
        root.resizable(False, False)
        pad = {"padx": 12, "pady": 5}

        self.status = tk.Label(root, text="Not connected", font=("Segoe UI", 12, "bold"),
                               wraplength=720)
        self.status.pack(**pad)
        self.btn_connect = ttk.Button(root, text="Connect sensors", command=self.connect)
        self.btn_connect.pack(**pad)

        box = ttk.LabelFrame(root, text="Sensors")
        box.pack(fill="x", padx=12, pady=5)
        self.table = tk.Frame(box)
        self.table.pack(fill="x", padx=6, pady=4)
        self.check_var = tk.BooleanVar(value=False)
        self.chk_check = ttk.Checkbutton(
            box, text="Check positions (shake one sensor and watch which row moves)",
            variable=self.check_var, command=self.toggle_check)
        self.chk_check.pack(anchor="w", padx=6, pady=(0, 6))
        self.build_rows([])

        form = tk.Frame(root)
        form.pack(**pad)
        tk.Label(form, text="Username:").grid(row=0, column=0, sticky="e")
        self.username = ttk.Entry(form, width=20)
        self.username.grid(row=0, column=1, padx=6, pady=2)
        ttk.Button(form, text="New session", command=self.new_session).grid(row=0, column=2, padx=4)
        tk.Label(form, text="Step:").grid(row=1, column=0, sticky="e")
        self.step = ttk.Combobox(form, values=STEPS, width=12, state="readonly")
        self.step.set(STEPS[0])
        self.step.grid(row=1, column=1, sticky="w", padx=6, pady=2)
        tk.Label(form, text="IMU rate (Hz):").grid(row=2, column=0, sticky="e")
        self.rate = ttk.Combobox(form, values=IMU_RATES, width=8, state="readonly")
        self.rate.set(DEFAULT_IMU_RATE)
        self.rate.grid(row=2, column=1, sticky="w", padx=6, pady=2)

        btns = tk.Frame(root)
        btns.pack(pady=8)
        self.btn_start = tk.Button(btns, text="▶  Start", width=10, font=("Segoe UI", 14, "bold"),
                                   bg="#2e7d32", fg="white", command=self.start, state="disabled")
        self.btn_start.grid(row=0, column=0, padx=8)
        self.btn_stop = tk.Button(btns, text="■  Stop", width=10, font=("Segoe UI", 14, "bold"),
                                  bg="#c62828", fg="white", command=self.stop, state="disabled")
        self.btn_stop.grid(row=0, column=1, padx=8)

        self.timer = tk.Label(root, text="", font=("Consolas", 12, "bold"))
        self.timer.pack()
        self.info = tk.Label(root, text="", font=("Consolas", 9), justify="left")
        self.info.pack(**pad)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()

    # Run a recorder call in the background so the window never freezes
    def background(self, fn, *args, **kwargs):
        def work():
            try:
                fn(*args, **kwargs)
                self.note = ""
            except RecorderError as e:
                self.note = e.message
            except Exception as e:
                self.note = f"Error: {e}"
            finally:
                self.busy = False
        if self.busy or self.closing:
            return
        self.busy = True
        self.note = ""
        threading.Thread(target=work, daemon=True).start()

    # Buttons
    def connect(self):
        def run():
            status = self.rec.status()
            if status["connected"] < status["max_sensors"]:
                self.rec.connect()
            self.rec.connect_emg()

        self.background(run)

    def toggle_check(self):
        self.background(self.rec.check_positions, self.check_var.get())

    def new_session(self):
        self.session = None
        self.step.set(STEPS[0])
        self.last = "Next Start creates a new session folder"

    def start(self):
        self.check_var.set(False)
        username, step = self.username.get().strip(), self.step.get()
        rate = int(self.rate.get())
        try:
            check_username(username)
        except ValueError as e:
            self.note = str(e)
            return

        def run():
            if self.session is None or self.session.read()["username"] != username:
                self.session = Session.create(username, imu_rate_hz=rate)
            t0, files = start_step(self.rec, self.session, step, imu_rate=rate, emg=True)
            self.recording = (step, t0, files)
        self.background(run)

    def stop(self):
        def run():
            step, t0, files = self.recording
            result = stop_step(self.rec, self.session, step, t0, files)
            self.recording = None
            self.last = (f"{step}: {result['status']}, {result['duration_s']} s, quality: "
                         f"{result['quality']['message']}")
            if result["status"] == "ok" and result["quality"]["status"] == "OK" and step != STEPS[-1]:
                self.step.set(STEPS[STEPS.index(step) + 1])        # next step
        self.background(run)

    # Sensor table
    def build_rows(self, imus):
        for w in self.table.winfo_children():
            w.destroy()
        self.rows = {}
        for col, head in enumerate(["Sensor", "Position", "Movement", "State", "Battery"]):
            tk.Label(self.table, text=head, font=("Segoe UI", 9, "bold")).grid(
                row=0, column=col, sticky="w", padx=4)
        for r, imu in enumerate(imus, start=1):
            serial = imu["serial"]
            tk.Label(self.table, text=serial, font=("Consolas", 10)).grid(
                row=r, column=0, sticky="w", padx=4)
            position = tk.Label(self.table, width=12, anchor="w")
            position.grid(row=r, column=1, padx=4, pady=2)
            bar = tk.Label(self.table, text="", font=("Consolas", 10), fg="#1565c0",
                           width=16, anchor="w")
            bar.grid(row=r, column=2, sticky="w", padx=4)
            state = tk.Label(self.table, text="", font=("Segoe UI", 9), anchor="w",
                             width=34, wraplength=260, justify="left")
            state.grid(row=r, column=3, sticky="w", padx=4)
            battery = tk.Label(self.table, font=("Segoe UI", 9))
            battery.grid(row=r, column=4, sticky="w", padx=4)
            self.rows[serial] = (position, bar, state, battery)

        row = len(imus) + 1
        tk.Label(self.table, text="PLUX hub", font=("Consolas", 10)).grid(
            row=row, column=0, sticky="w", padx=4)
        self.plux_state = tk.Label(self.table, font=("Segoe UI", 9), width=34, anchor="w")
        self.plux_state.grid(row=row, column=3, sticky="w", padx=4)
        self.plux_battery = tk.Label(self.table, font=("Segoe UI", 9))
        self.plux_battery.grid(row=row, column=4, sticky="w", padx=4)

    def refresh(self):
        if self.closing:
            return
        st = self.rec.status()
        devices = self.rec.devices()
        imus, emg = devices["imus"], devices["emg"]
        running = self.rec.running
        if set(self.rows) != {i["serial"] for i in imus}:
            self.build_rows(imus)

        emg_connected = emg["connected"]
        self.plux_state.config(text=emg["state"], fg="black" if emg_connected else "#c62828")
        self.plux_battery.config(text=battery_text(emg["battery"]))
        connected = {f"IMU {imu['serial']}" for imu in imus if imu["usable"]}
        if emg_connected:
            connected.add("PLUX hub")
        newly_lost = self.connected_sensors - connected
        self.connected_sensors = connected
        self.lost_sensors = (self.lost_sensors | newly_lost) - connected
        if newly_lost:
            self.root.bell()

        text = self.note or st["message"]
        show_summary = st["state"] == "connected" or (emg_connected and st["state"] == "disconnected")
        if show_summary and not self.note and not self.busy:
            sensors = "IMUs + PLUX" if emg_connected else "IMU sensors"
            text = f"{st['connected']} of {st['max_sensors']} {sensors} connected"
        if self.lost_sensors:
            text += "\nDisconnected: " + ", ".join(sorted(self.lost_sensors))
        colour = ("#c62828" if self.lost_sensors or self.note or st["state"] == "error"
                  else "#c62828" if running else "#2e7d32" if st["connected"] else "black")
        self.status.config(text=text, fg=colour)

        if self.recording and not running and not self.busy:
            self.stop()                    # recording ended by itself (sensor dropped): save its status
        idle = not running and not self.busy
        needs_connection = st["connected"] < st["max_sensors"] or not emg_connected
        self.btn_connect.config(state="normal" if idle and needs_connection else "disabled")
        self.chk_check.config(state="normal" if idle and st["connected"] else "disabled")
        self.btn_start.config(state="normal" if idle and st["connected"] and emg_connected else "disabled")
        self.btn_stop.config(state="normal" if running and not self.busy else "disabled")

        for imu in imus:
            position, bar, state, battery = self.rows[imu["serial"]]
            position.config(text=LABELS.get(imu["position"], "Unassigned"))
            battery.config(text=battery_text(imu["battery"]))
            if imu["movement"] is not None:
                level = min(int(imu["movement"] / 25), 16)   # 25 deg/s per block
                bar.config(text="█" * level if level else "·")
            else:
                bar.config(text="")
            samples = st["imu_samples"].get(imu["position"]) if imu["position"] else None
            state.config(text=imu["state"] + (f" | {samples} samples" if samples is not None else ""),
                         fg="black" if imu["usable"] else "#c62828")

        if running and st["elapsed_s"]:
            s = st["elapsed_s"]
            emg = f"   EMG {st['emg_samples']} samples" if st["emg_samples"] is not None else ""
            self.timer.config(text=f"Time {s // 60:02d}:{s % 60:02d}{emg}")
        elif not running:
            self.timer.config(text="")
        folder = f"Session: data/sessions/{self.session.session_id}" if self.session else ""
        self.info.config(text="\n".join(t for t in (folder, "" if running else self.last) if t))
        self.root.after(200, self.refresh)

    def close(self):
        self.closing = True
        self.status.config(text="Closing...")
        if self.busy:
            self.root.after(200, self.close)
            return
        self.root.update_idletasks()
        try:
            self.rec.close()
        except Exception:
            pass
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
