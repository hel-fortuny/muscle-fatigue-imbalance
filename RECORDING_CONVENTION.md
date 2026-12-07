# Recording convention: baseline and workout sessions

How a session is recorded, named and saved, so that the app (Nora), the sensors (Helena: IMU,
Marissa: EMG) and the processing (Rafa: EMG, Lucas: IMU) all work on the same files without renaming
anything by hand.

There are two session types. Both use the same folder and file names (§2, §3):

- **Baseline** (§4): the full protocol (rest, MVC, normal sets, sets to failure). Recorded once; it is the
  user's personal reference.
- **Workout** (§8): **one normal set of 8 reps** (`SET_1`), compared with the user's latest baseline.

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
| Backend | Helena + Marissa | Creates the session folder, starts both recorders on Start, stops both on Stop, updates `session.json`. |
| Processing | Rafa + Lucas | Reads the finished session folder, writes `ANALYSIS/` (§6). |

---

## 2. Folder structure

One folder per session. Inside it, one subfolder per sensor type.

```
data/sessions/
└── Lucas_2026-12-03_1405/                      ← session folder: <Username>_<YYYY-MM-DD>_<HHMM>
    ├── session.json                            ← user, weight, step list, status of every recording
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

Nora's app runs these steps **in this order** (Marissa's testing protocol, with the normal sets **before** the sets to failure, as decided by the team on 3 Dec 2026, so there is no 20 min rest). Each row with a step name is one
Start → Stop and produces one EMG file plus the IMU files. Rows without a step name are timers only: nothing
is recorded.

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
| 9 | — | "Choose your weight" (suggestion for beginners: 3 kg women / 6 kg men). Saved in `session.json`. | — | — |
| 10 | `SET_1` | "Both arms together, 8 reps, one curl every ~3 seconds." | ~30 s | 2 min rest |
| 11 | `SET_2` | same | ~30 s | 2 min rest |
| 12 | `SET_3` | same | ~30 s | 2 min rest |
| 13 | `FAIL_1` | "Same weight, both arms together, one curl every ~3 seconds, until you cannot do another rep." | until failure | 2 min rest |
| 14 | `FAIL_2` | same | until failure | 2 min rest |
| 15 | `FAIL_3` | same | until failure | done |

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
  "session_type": "baseline",
  "profile": {"age": 23, "height_cm": 181, "weight_kg": 76, "fitness_level": "intermediate"},
  "exercise": "biceps_curl",
  "dumbbell_kg": 5,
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

`session_type` is `baseline` or `workout` (§8). Sessions recorded before 6 Dec have no `session_type`:
a session with MVC files counts as a baseline, one without as a workout.

---

## 7. Processing output: `ANALYSIS/`

`process_session(<session folder>)` reads `session.json`, `EMG/` and `IMU/`, and writes **only** into
`ANALYSIS/`:

| File | Content |
|---|---|
| `results.json` | all values, plain-language takeaways, and the summary the app shows |
| `fig_signal.png`, `fig_fatigue.png`, `fig_asymmetry.png`, `fig_sets.png` | figures for the analysis page |

The app reads `ANALYSIS/results.json` and shows the figures listed in it. See
`EMG_SP_Rafa/how_it_works.md` for what the EMG values mean.

---

## 8. Workout session: one normal set, compared with the baseline

A workout is what the user does after their baseline: **one normal set of 8 reps**, with the same exercise
and (by default) the same weight as the baseline's normal sets. The analysis compares it with those sets.

### Naming and storing

**Same rules as a baseline.** A workout is its own session folder, named `<Username>_<YYYY-MM-DD>_<HHMM>`
(§2), with the same `EMG/`, `IMU/`, `ANALYSIS/` and `session.json`. Only `session.json` says it is a workout:

```
data/sessions/
├── Lucas_2026-12-03_1405/                       ← baseline   ("session_type": "baseline")
└── Lucas_2026-12-06_1030/                       ← workout    ("session_type": "workout")
    ├── session.json                             ← + "baseline_session_id": "Lucas_2026-12-03_1405"
    ├── EMG/SET_1_2026-12-06_103215_EMG.csv
    ├── IMU/SET_1_2026-12-06_103215_IMU_left-wrist.csv    (+ left-arm, right-wrist, right-arm)
    └── ANALYSIS/results.json, fig_*.png
```

| Rule | Workout |
|---|---|
| Step name | `SET_1`: the only step of a workout. The backend refuses any other step. |
| Reps | 8, both arms together, one curl every ~3 seconds |
| Weight | The baseline's `dumbbell_kg` unless the user picks another one (then speed and effort compare less well) |
| Redo | As in §5: `SET_1` again, new timestamp, the old one becomes `redo` |
| Which baseline | The user's **latest** baseline with MVC recordings for both arms. The backend saves it as `baseline_session_id` when the workout is created, and the processing uses that one. |
| No baseline yet | The backend refuses to create the workout (`409 no_baseline`). |

A workout has no `REST` and no MVC: the %MVC values use the baseline's MVC. Because the electrodes were
placed again, those effort values are estimates. The IMU values (speed, range of motion) compare
reliably.

### Steps the app shows

| # | Step name | App instruction | Recording |
|---|---|---|---|
| 0 | — | "Sensors on" + connection check, as in §4 | — |
| 1 | — | "Choose your weight" (pre-filled with the baseline weight) | — |
| 2 | `SET_1` | "Both arms together, 8 reps, one curl every ~3 seconds." | ~30 s |
| 3 | — | Analyse | — |

### Endpoints (backend)

The flow is the same as a baseline. Only `session_type` is new:

| Endpoint | Send | Get back |
|---|---|---|
| `POST /api/session` | `{"user_id": "U01", "session_type": "workout"}` (`dumbbell_kg` optional) | `session_id`, `steps: ["SET_1"]`, `dumbbell_kg`, `baseline_session_id`; or `409 no_baseline` |
| `GET /api/steps?session_type=workout` | — | the steps above, with instructions |
| `POST /api/record/start` / `stop` | `{"session_id": …, "step": "SET_1"}` | as for a baseline |
| `POST /api/analyse` | `{"session_id": …}` | runs the comparison, returns the results (below) |
| `GET /api/results/<session_id>` | — | the same results again, + figure links |
| `GET /api/sessions?user_id=U01&session_type=workout` | — | the user's workouts, newest first |

### What the app gets: `results.app` of a workout

The keys of the baseline (`reps`, `fatigue`, `imbalance`) for this set, plus `comparison` with the
baseline's normal sets. Changes are in %: positive = more than in the baseline.

```json
{"session_id": "Lucas_2026-12-06_1030", "session_type": "workout",
 "baseline_session_id": "Lucas_2026-12-03_1405",
 "main_set": "SET_1", "duration_s": 31, "reps": {"left": 8, "right": 8},
 "fatigue":   {"left": {"fatigue_index": 27, "emg_median_freq_change_percent": -5.5, "velocity_loss_percent": -21.6},
               "right": {"…": "…"}},
 "imbalance": {"emg_rms_percent": 13.9, "range_of_motion_percent": 0.4, "weaker_side": null},
 "comparison": {"lifting_speed_change_percent":   {"left": 0.1,  "right": -4.5},
                "range_of_motion_change_percent": {"left": -2.4, "right": -2.8},
                "effort_change_percent":          {"left": 0.2,  "right": -5.1},
                "baseline_velocity_loss_percent": {"left": -20.0, "right": -16.6},
                "baseline_range_of_motion_percent": 1.4}}
```

`results.takeaways` holds the feedback as plain sentences, e.g. *"You lifted about as fast as in your
baseline sets."*, and `results.summary.quality.warnings` says when to trust it less (e.g. not 8 reps
detected).

---

## 9. Checklist for each part

- [ ] **App (Nora):** steps in the order of §4, exact step names, sends the step with every Start, Redo
      repeats the same step name, Analyse after `FAIL_3`.
- [ ] **Backend (Helena + Marissa):** session folder + `EMG/` + `IMU/` + `session.json` on session start;
      one T0 per Start; file names from §2; `session.json` updated after every Stop.
- [ ] **EMG recorder (Marissa):** columns `time_ms, right_mV, left_mV`.
- [ ] **IMU recorder (Helena):** 4 files per recording (`IMU_left-wrist`, `IMU_left-arm`, `IMU_right-wrist`,
      `IMU_right-arm`), first column `time_ms`.
- [ ] **Processing (Rafa + Lucas):** reads this structure, latest `ok` recording per step, writes
      `ANALYSIS/`.

- [ ] **Workout (§8):** app creates the session with `"session_type": "workout"`, records `SET_1` only,
      then Analyse; backend saves `session_type` and `baseline_session_id`.

## 10. Open questions

- **Which serial goes where?** `sensor_positions.json` says `…002558` = right **arm**, but Marissa's protocol
  says `…002558` = right **wrist**. The example in §6 follows `sensor_positions.json`. One of the two must be
  corrected before recording.
- **Upper-arm IMU placement** is not in Marissa's protocol yet (only the wrists are). Where exactly, and in
  which orientation?
- **Old recordings** (Lucas, 20 Nov) use OpenSignals names. Mapping: `Lucas_resting` → `REST`,
  `Lucas_MVC_R1` → `MVC_R1`, `Lucas_Reps2Fail_1` → `FAIL_1`, `Lucas_Reps_1` → `SET_1`. They can be converted
  into this structure for testing.
