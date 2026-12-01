# Recording convention: baseline session

How a baseline session is recorded, named and saved, so that the app (Nora), the sensors (Helena: IMU,
Marissa: EMG) and the processing (Rafa: EMG, Lucas: IMU) all work on the same files without renaming
anything by hand.

**In one sentence:** the app guides the user through a fixed list of steps. Every **Start** starts both
sensors, and every **Stop** saves one EMG file and one IMU file per sensor, named after the step and the
moment Start was pressed, inside the user's session folder.

---

## 1. Who does what

| Part | Owner | Responsibility |
|---|---|---|
| App | Nora | Shows the steps **in order** (§4), the instructions, rest timers, the Start / Stop buttons and the quality message. Sends the step name with every Start. |
| IMU recorder | Helena | Starts / stops the Movesense sensors, writes the IMU files (§3). |
| EMG recorder | Marissa | Starts / stops the PLUX hub, writes the EMG file (§3), runs the quality check after Stop. |
| Backend | Helena + Marissa | Creates the session folder, starts both recorders on Start, stops both on Stop, updates `session.json` and writes `exercise.json` (§7). |
| Processing | Rafa + Lucas | Reads the finished session folder, writes `ANALYSIS/` (§8). |

---

## 2. Folder structure

One folder per session. Inside it, one subfolder per sensor type.

```
data/sessions/
└── Lucas_2026-12-03_1405/                      ← session folder: <Username>_<YYYY-MM-DD>_<HHMM>
    ├── session.json                            ← user, profile, sensors, status of every recording (§6)
    ├── exercise.json                           ← exercise type + weight used in every step (§7)
    ├── EMG/
    │   ├── REST_2026-12-03_140712_EMG.csv
    │   ├── MVC_R1_2026-12-03_140845_EMG.csv
    │   ├── MVC_R2_2026-12-03_141003_EMG.csv
    │   ├── …
    │   └── FAIL_3_2026-12-03_145530_EMG.csv
    ├── IMU/                                    ← 4 files per recording, one per sensor
    │   ├── REST_2026-12-03_140712_IMU_left-wrist.csv
    │   ├── REST_2026-12-03_140712_IMU_left-arm.csv
    │   ├── REST_2026-12-03_140712_IMU_right-wrist.csv
    │   ├── REST_2026-12-03_140712_IMU_right-arm.csv
    │   ├── MVC_R1_2026-12-03_140845_IMU_left-wrist.csv
    │   ├── MVC_R1_2026-12-03_140845_IMU_left-arm.csv
    │   ├── MVC_R1_2026-12-03_140845_IMU_right-wrist.csv
    │   ├── MVC_R1_2026-12-03_140845_IMU_right-arm.csv
    │   ├── …
    └── ANALYSIS/                               ← written by processing, never by the recorders
        ├── results.json
        └── fig_*.png
```

### Session folder: `<Username>_<YYYY-MM-DD>_<HHMM>`

| Part | Rule | Example |
|---|---|---|
| `Username` | Letters, digits and `-` only. **No spaces, no `_`**: `_` separates the parts. | `Lucas`, `U01`, `anna-k` |
| `YYYY-MM-DD` | Date the session was created (when the user starts the baseline in the app) | `2026-12-03` |
| `HHMM` | Time the session was created, 24 h, laptop clock | `1405` |

Created once, by the backend, when the user starts the baseline in the app. Every recording of that baseline
goes into this folder, including redos.

> The folders hold participant data. They stay out of Git (`data/` is in `.gitignore`). A user ID or
> nickname as `Username` is better than a full name.

### Recording files: `<STEP>_<YYYY-MM-DD>_<HHMMSS>_<SENSOR>.csv`

| Part | Rule | Example |
|---|---|---|
| `STEP` | Step name from the list in §4, upper case | `MVC_R1`, `FAIL_2` |
| `YYYY-MM-DD_HHMMSS` | The moment **Start** was pressed, laptop clock, 24 h | `2026-12-03_140845` |
| `SENSOR` | `EMG`, or `IMU_<position>` for each IMU | `EMG`, `IMU_left-wrist` |

**The EMG file and the IMU files of one recording share the same `STEP` and timestamp.** That is how they
are matched: same prefix = same recording.

- One EMG file per recording, with both arms in it (`EMG/`).
- **Four IMU files per recording**, one per sensor (`IMU/`). The positions are fixed:

  | Position | Sensor on |
  |---|---|
  | `left-wrist` | left dorsal wrist |
  | `left-arm` | left upper arm |
  | `right-wrist` | right dorsal wrist |
  | `right-arm` | right upper arm |

  So every recording produces **5 files**: 1 EMG + 4 IMU. If a sensor drops out, its file is missing
  and `session.json` marks the recording `failed` (see §6).
- The timestamp has seconds, so a redo started within the same minute still gets its own name.

---

## 3. What is inside the files

Every file is a CSV with a header row. **Every file starts with the same time column**:

| Column | Meaning |
|---|---|
| `time_ms` | milliseconds since **Start** was pressed, on the **laptop clock** |

Both recorders take the same Start moment as their zero, so a row at `time_ms = 5000` in the EMG file and a
row at `time_ms = 5000` in an IMU file happened at the same time. No tap or manual alignment is needed. We
use the laptop clock because the device clocks cannot be trusted: the OpenSignals clock in Lucas's session
was days off.

**EMG file** (1000 Hz):

| Column | Meaning |
|---|---|
| `time_ms` | as above |
| `right_mV` | right biceps (PLUX `CH1`), in mV |
| `left_mV` | left biceps (PLUX `CH5`), in mV |

mV = `((ADC / 2**16) - 0.5) * 3`, the biosignalsplux EMG transfer function (VCC 3 V, gain 1000).

**IMU file** (one per sensor, four per recording):

| Column | Meaning |
|---|---|
| `time_ms` | as above |
| `acc_x`, `acc_y`, `acc_z` | m/s² |
| `gyro_x`, `gyro_y`, `gyro_z` | deg/s |
| `magn_x`, `magn_y`, `magn_z` | µT (optional) |

---

## 4. Step order: what the app shows

Nora's app runs these steps **in this order**: **rest → MVC → normal sets → sets to failure**. Each row with
a step name is one Start → Stop and produces one EMG file plus the 4 IMU files. Rows without a step name are
timers only: nothing is recorded.

| # | Step name | App instruction | Recording | Then |
|---|---|---|---|---|
| 0 | — | "Sensors on: electrodes on both biceps, IMUs on both wrists and both upper arms." App checks that the EMG hub and all 4 IMUs are connected. | — | — |
| 1 | — | "Sit down and relax for 5 minutes." | — | 5 min timer |
| 2 | `REST` | "Sit still, arms relaxed on your legs." | 30 s | — |
| 3 | `MVC_R1` | "Right arm. Elbow at 90°, palm up. On *Go*, pull up as hard as you can for 5 seconds." | ~8 s | 1 min rest |
| 4 | `MVC_R2` | same | ~8 s | 1 min rest |
| 5 | `MVC_R3` | same | ~8 s | 1 min rest |
| 6 | `MVC_L1` | Same for the **left** arm | ~8 s | 1 min rest |
| 7 | `MVC_L2` | same | ~8 s | 1 min rest |
| 8 | `MVC_L3` | same | ~8 s | 2 min rest |
| 9 | — | "Choose your weight" (suggestion for beginners: 3 kg women / 6 kg men). Saved in `exercise.json` (§7). Same weight for all sets below. | — | — |
| 10 | `SET_1` | "Both arms together, one curl every ~3 seconds, 8 reps." | ~30 s | 2 min rest |
| 11 | `SET_2` | same | ~30 s | 2 min rest |
| 12 | `SET_3` | same | ~30 s | 2 min rest |
| 13 | `FAIL_1` | "Same weight, both arms together, one curl every ~3 seconds, until you cannot do another rep." | until failure | 2 min rest |
| 14 | `FAIL_2` | same | until failure | 2 min rest |
| 15 | `FAIL_3` | same | until failure | done → Analyse |

The normal sets come **before** the sets to failure, so they are recorded on fresh muscles. This makes them
the cleanest measure of left–right balance. The sets to failure come last because they leave the muscle
fatigued.

**Step names are fixed.** The processing reads the step name from the file name to know what a recording
is:

| Step name | Processing treats it as |
|---|---|
| `REST` | rest: noise level and signal quality |
| `MVC_R<n>` / `MVC_L<n>` | MVC trial of the right / left arm |
| `FAIL_<n>` | set to failure: fatigue + imbalance |
| `SET_<n>` | normal set: imbalance |

New steps (for example a light warm-up set) need a new name in this table **and** in the processing first.

---

## 5. Start → Stop: what happens

```
 App (Nora)                    Backend                         EMG (Marissa)   IMU (Helena)
 ──────────                    ───────                         ─────────────   ────────────
 user starts baseline ───────▶ create Lucas_2026-12-03_1405/
                               with EMG/, IMU/, session.json

 shows step + instruction
 user presses START ─────────▶ T0 = laptop time now
  (sends step = "MVC_R1")      name = MVC_R1_2026-12-03_140845
                               start EMG ──────────────────▶   recording…
                               start IMU ─────────────────────────────────▶    recording…
                               both write time_ms from T0

 user presses STOP ──────────▶ stop EMG + IMU, close files ─▶  EMG/MVC_R1_…_EMG.csv
                                                               IMU/MVC_R1_…_IMU_<pos>.csv  × 4
                               quality check (≤ 2 s)
                               add recording to session.json
 shows "OK" or "Redo" ◀─────── {files, duration, quality}

 rest timer, next step …

 after FAIL_3: user presses
 ANALYSE ────────────────────▶ process_session(session folder) → ANALYSIS/results.json + figures
 analysis page ◀────────────── results.json
```

Rules:

1. **Start always sends the step name.** The backend builds the file name from that and from T0. The
   recorders never choose names themselves.
2. **One T0 for both sensors.** Both recorders get the same T0 and measure `time_ms` from it.
3. **Files are written while recording** and only count as finished after Stop. If the app or a sensor
   crashes, the half-written files stay, but `session.json` does not list them as `ok`.
4. **MVC and REST can stop automatically** after their fixed time. The sets stop when the user presses Stop
   (or when the person supervising presses it at failure).
5. **Nothing is ever renamed or deleted** after Stop.

### Redo

If the quality check says "Redo" (or the user wants to repeat a step), the app runs the **same step name**
again. The new recording gets a new timestamp, so both versions are kept:

```
EMG/MVC_R2_2026-12-03_141003_EMG.csv      ← first try, marked "redo" in session.json
EMG/MVC_R2_2026-12-03_141130_EMG.csv      ← used
```

**Processing uses the latest recording of each step**, unless `session.json` marks it as `redo`.

---

## 6. `session.json`

Written by the backend at the session root, updated after every Stop.

```json
{
  "session_id": "Lucas_2026-12-03_1405",
  "username": "Lucas",
  "created": "2026-12-03T14:05:12",
  "profile": {"age": 23, "height_cm": 181, "weight_kg": 76, "fitness_level": "intermediate"},
  "emg_rate_hz": 1000,
  "imu_rate_hz": 104,
  "imu_positions": {"201730001519": "left-wrist",  "233830000619": "left-arm",
                    "233830000584": "right-wrist", "213330002558": "right-arm"},
  "recordings": [
    {"step": "REST",   "start": "2026-12-03T14:07:12", "duration_s": 30.2, "status": "ok",
     "files": ["EMG/REST_2026-12-03_140712_EMG.csv",
               "IMU/REST_2026-12-03_140712_IMU_left-wrist.csv",
               "IMU/REST_2026-12-03_140712_IMU_left-arm.csv",
               "IMU/REST_2026-12-03_140712_IMU_right-wrist.csv",
               "IMU/REST_2026-12-03_140712_IMU_right-arm.csv"],
     "quality": "OK"},
    {"step": "MVC_R1", "start": "2026-12-03T14:08:45", "duration_s": 8.1, "status": "redo",
     "files": ["…"], "quality": "redo: check electrodes"}
  ],
  "answers": {"FAIL_1": {"reps_in_reserve": 0}}
}
```

`status` is `ok`, `redo` (replaced by a later recording of the same step) or `failed` (a sensor dropped
out).

The exercise and the weight are **not** in `session.json`. They have their own file (§7).

---

## 7. `exercise.json`

Says **which exercise** was done and **with which weight**, for every step. Written at the session root by
the backend, with the values the user enters in the app.

```json
{
  "exercise": "biceps_curl",
  "equipment": "dumbbell",
  "arms": "both",
  "weight_kg": 5,
  "weight_is_per_hand": true,
  "steps": {
    "SET_1":  {"weight_kg": 5},
    "SET_2":  {"weight_kg": 5},
    "SET_3":  {"weight_kg": 5},
    "FAIL_1": {"weight_kg": 5},
    "FAIL_2": {"weight_kg": 5},
    "FAIL_3": {"weight_kg": 5}
  }
}
```

| Field | Meaning | Allowed values |
|---|---|---|
| `exercise` | the movement | `biceps_curl` (later: `shoulder_press`) |
| `equipment` | what is lifted | `dumbbell` |
| `arms` | which arms move | `both` (both arms together, same rhythm) |
| `weight_kg` | the weight chosen in step 9 of §4 | number, kg |
| `weight_is_per_hand` | `true`: one dumbbell of `weight_kg` in **each** hand | `true` / `false` |
| `steps.<STEP>.weight_kg` | the weight actually used in that step | number, kg |

Rules:

1. **Created** when the user chooses the weight (step 9 of §4). Every set step gets that weight.
2. **Updated** if the user changes the weight before a set: only that step's `weight_kg` changes. The
   protocol uses the same weight for all sets, so normally all entries are equal.
3. `REST` and `MVC_*` have no entry: no weight is lifted.
4. The processing reads the weight from here, never from the file names.

---

## 8. Processing output: `ANALYSIS/`

`process_session(<session folder>)` reads `session.json`, `exercise.json`, `EMG/` and `IMU/`, and writes
**only** into `ANALYSIS/`:

| File | Content |
|---|---|
| `results.json` | all values, plain-language takeaways, and the summary the app shows |
| `fig_signal.png`, `fig_fatigue.png`, `fig_asymmetry.png`, `fig_sets.png` | figures for the analysis page |

The app reads `ANALYSIS/results.json` and shows the figures listed in it. See
`EMG_SP_Rafa/how_it_works.md` for what the EMG values mean.

---

## 9. Checklist for each part

- [ ] **App (Nora):** steps in the order of §4, exact step names, sends the step with every Start, Redo
      repeats the same step name, Analyse after `FAIL_3`. Weight screen (step 9) with an option to change
      the weight before each set.
- [ ] **Backend (Helena + Marissa):** session folder + `EMG/` + `IMU/` + `session.json` on session start;
      one T0 per Start; file names from §2; `session.json` updated after every Stop; `exercise.json`
      written when the weight is chosen and updated if it changes (§7).
- [ ] **EMG recorder (Marissa):** columns `time_ms, right_mV, left_mV`.
- [ ] **IMU recorder (Helena):** 4 files per recording (`IMU_left-wrist`, `IMU_left-arm`, `IMU_right-wrist`,
      `IMU_right-arm`), first column `time_ms`.
- [ ] **Processing (Rafa + Lucas):** reads this structure and `exercise.json`, latest `ok` recording per
      step, writes `ANALYSIS/`.

## 10. Open questions

- **Which serial goes where?** `sensor_positions.json` says `…002558` = right **arm**, but Marissa's protocol
  says `…002558` = right **wrist**. The example in §6 follows `sensor_positions.json`. One of the two must be
  corrected before recording.
- **Upper-arm IMU placement** is not in Marissa's protocol yet (only the wrists are). Where exactly, and in
  which orientation?
- **Old recordings** (Lucas, 20 Nov) use OpenSignals names. Mapping: `Lucas_resting` → `REST`,
  `Lucas_MVC_R1` → `MVC_R1`, `Lucas_Reps2Fail_1` → `FAIL_1`, `Lucas_Reps_1` → `SET_1`. They can be converted
  into this structure for testing. Note: Lucas's session used the **old order** (sets to failure first, then
  20 min rest, then normal sets), so his normal sets were recorded on muscles that had already been fatigued.
