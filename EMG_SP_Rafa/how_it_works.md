# How the IMU + EMG pipeline works

This document explains how a recorded baseline session becomes the results the app shows: what each sensor
measures, how every number is calculated, how the two sensors are combined, and which file and function
does each step. Examples use the default session, `data/sessions/maynard_2026-12-01_1612/` (Marissa's
recording: biceps curls with 4 kg per hand, both arms together, 4 IMUs, sets to failure of 61, 22 and 16 reps).

**Contents**

1. [The big picture](#1-the-big-picture)
2. [Cheat sheet: every measure, its sensor and its function](#2-cheat-sheet-every-measure-its-sensor-and-its-function)
3. [Running it and where the results go](#3-running-it-and-where-the-results-go)
4. [Background: what the EMG measures](#4-background-what-the-emg-measures)
5. [Background: what the IMU measures](#5-background-what-the-imu-measures)
6. [Step 1: Finding and loading the recordings](#6-step-1-finding-and-loading-the-recordings)
7. [Step 2: Cleaning the EMG (filtering)](#7-step-2-cleaning-the-emg-filtering)
8. [Step 3: Each arm's maximum (MVC) and %MVC](#8-step-3-each-arms-maximum-mvc-and-mvc)
9. [Step 4: Signal quality checks](#9-step-4-signal-quality-checks)
10. [Step 5: Finding the reps with the IMU](#10-step-5-finding-the-reps-with-the-imu)
11. [Step 6: Cutting the EMG into the IMU's reps](#11-step-6-cutting-the-emg-into-the-imus-reps)
12. [Step 7: Measuring one rep](#12-step-7-measuring-one-rep)
13. [Step 8: Fatigue over a set](#13-step-8-fatigue-over-a-set)
14. [Step 9: Left–right imbalance](#14-step-9-leftright-imbalance)
15. [Step 10: Session summary, takeaways and the app block](#15-step-10-session-summary-takeaways-and-the-app-block)
16. [The figures](#16-the-figures)
17. [All thresholds in one place](#17-all-thresholds-in-one-place)
18. [Limitations](#18-limitations)
19. [Where to find things in the code](#19-where-to-find-things-in-the-code)
20. [Workout sessions: one set compared with the baseline](#20-workout-sessions-one-set-compared-with-the-baseline)
21. [References](#21-references)

---

## 1. The big picture

Two sensors, two jobs:

- **IMU on each wrist = the eyes.** It sees the arm move, so it knows **when** each rep starts, reaches the
  top and ends, and **how fast** and **how far** the arm moved.
- **EMG on each biceps = the ears.** It hears the muscle, so it knows **how hard** the muscle works and **how
  tired** it is getting.

The IMU says *where* each rep is; the EMG is measured *inside* those reps. Comparing the start and the end of a
set gives **fatigue**; comparing the left and right arm gives **imbalance**.

```
session folder (written by the recording app)
  EMG/*.csv   IMU/*.csv   session.json   (exercise.json)
        │
        ▼
run_session.py  ─►  processing.py  ─►  emg_pipeline.py: analyse_baseline()
                                          │
  Step 1  find + load       find_recordings(), classify(), load_recording()          [EMG]
  Step 2  clean EMG         preprocess()                                              [EMG]
  Step 3  MVC per arm       moving_rms()                                              [EMG]
  Step 4  quality           rms(), line_noise_share(), clipping                       [EMG]
  Step 5  IMU pipeline      imu_reps.py: run_imu_pipeline() runs Lucas's              [IMU]
                              IMU_SP_Lucas/imu_pipeline.py: run_pipeline()
                              → ANALYSIS/imu_repetitions.csv, imu_results.json, his figures
  Step 6  EMG per rep       imu_rep_windows()   (fallback: detect_reps())             [IMU → EMG]
  Step 7  measure a rep     analyse_rep(), spectrum_features()                        [EMG + IMU]
  Step 8  fatigue per set   analyse_set(), _imu_set_metrics(), _onset_rep()           [EMG + IMU]
  Step 9  imbalance         symmetry index in analyse_rep(), _summarise()             [EMG + IMU]
  Step 10 summary + text    _summarise(), build_takeaways(), app_summary()            [both]
          figures           emg_figures.py: make_all()
        │
        ▼
ANALYSIS/results.json + fig_*.png (+ the IMU pipeline's files)  ─►  backend  ─►  Nora's app
```

The pipeline answers three questions:

| Question | EMG answer | IMU answer |
|---|---|---|
| How hard does each arm work? | RMS amplitude as % of that arm's maximum (%MVC) | – |
| Is the muscle getting tired? | median frequency falls, amplitude rises over the reps | lifting speed falls, range of motion shrinks, reps get slower |
| Is one arm different from the other? | one arm works at a higher %MVC (symmetry index) | one arm moves less far or slows down more |

---

## 2. Cheat sheet: every measure, its sensor and its function

**Per rep** (one row per rep in `results.json → sets[i].reps`):

| Measure | Sensor | What it is | How it is calculated | Unit | Function (file) |
|---|---|---|---|---|---|
| rep start / end | IMU (wrist gyroscope) | when the forearm starts lifting / is back down | zero crossings of the rotation around the curl axis (§10) | ms on the shared clock | `detect_repetitions()`, `detect_curl_reps()` (`IMU_SP_Lucas/imu_pipeline.py`) |
| top of the curl (`lift_end`) | IMU | end of lifting, start of lowering | where the rotation turns from lifting to lowering (§10) | ms | `_curl_reps()` (Lucas) |
| `lift_s`, `duration_s` | IMU | time of the lifting phase, of the whole rep | end − start | s | `analyse_one()` (Lucas) |
| `lift_angle_deg` (range of motion) | IMU | how far the forearm turned while lifting | rotation speed around the curl axis, added up over the lifting phase | ° | `_curl_reps()` (Lucas) |
| `mean_lift_speed_dps` | IMU | how fast the arm lifted | mean rotation speed (all 3 axes) over the lifting phase | °/s | `analyse_one()` (Lucas) |
| `peak_speed_dps` | IMU | fastest moment of the lift | highest rotation speed in the lifting phase | °/s | `analyse_one()` (Lucas) |
| `rms_mV`, `rms_pct_mvc` (effort) | EMG | how hard the muscle worked in the rep | RMS of the filtered EMG over the rep; ÷ that arm's MVC × 100 | mV, % | `analyse_rep()`, `rms()` |
| `mdf_hz` (median frequency) | EMG | the "pitch" of the muscle signal; drops with fatigue | frequency that splits the rep's power spectrum in two equal halves | Hz | `spectrum_features()` |
| `finsm5` | EMG | Dimitrov's fatigue index (stored only) | low- ÷ high-frequency weighted power | – | `spectrum_features()` |
| `symmetry_index_pct` | EMG | which arm worked harder in this rep | 100 · (R − L) / mean(R, L), on %MVC | % | `analyse_rep()` |

**Per set** (`sets[i]`), always the **first 3 reps vs the last 3 reps**:

| Measure | Sensor | Fatigue shows as | Function |
|---|---|---|---|
| `fatigue.<side>.mdf_change_pct` | EMG | negative (signal slows) | `analyse_set()`, `_pct_change()` |
| `fatigue.<side>.rms_change_pct` | EMG | positive (more effort for the same weight) | `analyse_set()` |
| `fatigue.<side>.onset_rep`, `level` | EMG | rep where the slow-down starts; clear / mild / none | `_onset_rep()`, `_fatigue_level()` |
| `imu.<side>.velocity_loss_pct` | IMU | positive (lifting slower) | `_imu_set_metrics()` |
| `imu.<side>.rom_loss_pct` | IMU | positive (shorter reps) | `_imu_set_metrics()` |
| `imu.<side>.lift_duration_change_pct` | IMU | positive (lifting takes longer) | `_imu_set_metrics()` |
| `effort_pct_mvc`, `asymmetry.mean_si_pct` | EMG | – (effort level, which arm works harder) | `analyse_set()` |

**Per session** (`summary`, `takeaways`, `app`): built from the sets in `_summarise()`, `build_takeaways()` and
`app_summary()` (§15).

---

## 3. Running it and where the results go

From the repo folder:

```
.venv/bin/python EMG_SP_Rafa/run_session.py data/sessions/maynard_2026-12-01_1612
```

(Windows: `.venv\Scripts\python EMG_SP_Rafa\run_session.py data\sessions\maynard_2026-12-01_1612`. Packages
needed: numpy, scipy, pandas, matplotlib.) Add `--no-figures` for a faster run without images.

`run_session.py` goes through `processing.py`, the same hook the backend calls on `POST /api/analyse`, so the
output is exactly what the app gets. Everything is written to `<session>/ANALYSIS/`:

| File | Contents |
|---|---|
| `results.json` | everything: per rep, per set, `summary`, `takeaways`, `app`, and `imu_analysis` (the list of the IMU pipeline's figures and warnings) |
| `fig_signal.png`, `fig_fatigue.png`, `fig_asymmetry.png`, `fig_sets.png` | our figures (§16); the app's list (`results.figures`) has these 4 + 3 of Lucas's |
| `imu_repetitions.csv` | IMU pipeline: one row per rep per wrist (times, speeds, range of motion); the EMG uses it |
| `imu_results.json` | IMU pipeline: per recording and wrist: reps, speeds, fatigue, left–right asymmetry |
| `fig_imu_left_right_comparison.png`, `fig_<Set>_<side>_<recording>.png` | IMU pipeline: Lucas's 25 figures (§16), listed in `results.imu_analysis.figures` |

Nothing is pushed to the app. The app asks for the results through the backend: `POST /api/analyse` (runs the
pipeline and returns the results) or `GET /api/results/<session_id>` (returns the last results). The figures
are served at `/api/files/<session_id>/ANALYSIS/<figure>`.

**Re-running:** everything in `ANALYSIS/` is recomputed and overwritten every run (about 8 s for maynard,
mostly Lucas's figures). `--no-figures` skips only our 4 figures; the IMU pipeline always draws its own.

---

## 4. Background: what the EMG measures

**Muscles and motor units.** A muscle is controlled in *motor units*: one nerve cell plus all the muscle
fibres it drives. To make more force, the nervous system (a) switches on more motor units (*recruitment*)
and (b) makes the active ones fire faster (*rate coding*).

**The signal.** Each time a motor unit fires, an electrical wave (the *action potential*) travels along its
fibres at about 4 m/s. Electrodes on the skin pick up the sum of all these waves from the muscle underneath.
That sum is surface EMG: a noisy-looking signal around zero, up to about ±1 mV, with almost all its power
between ~20 and ~450 Hz.

We use a **bipolar** setup: two electrodes on each biceps (placed following SENIAM, Hermens et al. 2000), and
the sensor records the *difference* between them. Anything that reaches both electrodes equally (such as
mains hum picked up by the whole body) mostly cancels out. A reference electrode sits on a bony spot.

**The biosignalsplux sensor** samples at 1000 Hz with 16 bits; channel `CH1` is the right biceps and `CH5`
the left. The recorder (`movesense_recorder.py`) converts the raw numbers to millivolts
($\text{mV} = (\text{ADC}/2^{16} - 0.5) \cdot 3\,\text{V} / 1000 \cdot 1000$), so the range is **±1.5 mV**,
and saves `time_ms, right_mV, left_mV`.

**Two things we read from the signal:**

- **Amplitude** (how big the signal is, measured as RMS) grows with the number of active motor units and
  their firing rate. Bigger means the muscle works harder.
- **Frequency content** (how "fast" the wiggles are, measured as the median frequency) depends mostly on how
  fast the action potentials travel along the fibres (*conduction velocity*).

**What fatigue does to them.** As a muscle works, metabolic by-products build up (H⁺ ions, potassium outside
the cells). The action potentials travel **more slowly**, and motor units fire more in sync, so the EMG power
shifts towards **lower frequencies**. To keep lifting the same weight, the nervous system also **recruits
extra motor units**, so the **amplitude goes up**:

> **EMG fatigue = frequency goes down + amplitude goes up, while the weight stays the same.**

This is the idea behind the "Joint Analysis of EMG Spectrum and Amplitude" (JASA) of Luttmann et al. (2000).
If only the amplitude goes up, the person may simply be pushing harder; if both change, fatigue is the most
likely explanation (Enoka & Duchateau 2008; Cifrek et al. 2009).

**Why curls are harder than holding still.** Most of the theory comes from *isometric* contractions (holding
a fixed position). In a curl, the force, the joint angle and the muscle's position under the electrodes all
change within each rep, which also changes the spectrum. We deal with this by measuring **whole reps cut by
the IMU**, so the same movement is compared each time, and by only looking at **changes across reps** relative
to the start of the set, never at absolute values (Bonato et al. 2001).

---

## 5. Background: what the IMU measures

**The sensor.** Each Movesense IMU contains three sensors, each measuring along 3 axes (x, y, z):

| Sensor | Measures | Unit | Used for |
|---|---|---|---|
| **Gyroscope** | rotation speed (how fast the sensor turns) | °/s | **reps, phases, speed, range of motion** |
| **Accelerometer** | acceleration, including gravity (≈ 9.81 m/s² pointing down) | m/s² | **which way is "down"**: the gravity check (§10) |
| Magnetometer | the Earth's magnetic field | µT | not used |

The recorder saves `time_ms, acc_x..z, gyro_x..z, magn_x..z` at about **104 Hz**, one file per sensor.
Maynard's session has four sensors: `left-wrist`, `right-wrist`, `left-arm`, `right-arm` (upper arms). **The
pipeline uses the two wrist sensors.** The upper-arm sensors are not used yet (§18).

**What a curl looks like to a wrist IMU.** In a curl, the forearm rotates around the elbow, like a door on a
hinge. The wrist sensor is fixed to the forearm, so it rotates with it:

- **Lifting:** the gyroscope shows rotation in one direction around the hinge axis, rising to a peak and
  back to zero at the top.
- **Lowering:** rotation in the opposite direction.
- One rep = one "positive" bump followed by one "negative" bump.

**Range of motion from rotation speed.** Rotation speed × time = angle. Adding up the rotation speed over the
lifting phase gives how many degrees the forearm turned: about **110–165°** for a full curl in maynard's
data. This works however the sensor is turned on the wrist, because the pipeline finds the hinge axis itself.

**What fatigue does to the movement.** Near failure the person **lifts more slowly** (velocity loss; Sánchez-
Medina & González-Badillo 2011), the **reps take longer**, and they **stop lifting all the way up** (smaller
range of motion). The IMU sees these later than the EMG sees fatigue inside the muscle, but they are what the
user actually feels and sees.

**The shared clock.** The recorder gives every EMG and IMU file of one recording the same starting moment
(T0 = when Start was pressed) and writes each sample's time since T0 in `time_ms`, on the laptop clock. So EMG
and IMU rows with the same `time_ms` happened together, within the Bluetooth delay of a few tens of
milliseconds. In maynard's data the EMG's first sample arrives about 2–5 s after Start and the IMUs' about
0.5 s after the EMG; the `time_ms` values account for that. This is what lets the IMU's rep times be used to
cut the EMG (§11).

---

## 6. Step 1: Finding and loading the recordings

**File:** `emg_pipeline.py` · **Functions:** `find_recordings()`, `classify()`, `load_recording()`, `_load_csv()`

### The session folder

```
maynard_2026-12-01_1612/
  session.json                                   written by the app: steps, status, weight, sensor serials
  exercise.json                                  optional: exercise and weight per step
  EMG/<STEP>_<YYYY-MM-DD>_<HHMMSS>_EMG.csv       time_ms, right_mV, left_mV          (1000 Hz)
  IMU/<STEP>_<YYYY-MM-DD>_<HHMMSS>_IMU_<position>.csv   time_ms, acc_*, gyro_*, magn_*   (~104 Hz)
  ANALYSIS/                                      written by the pipeline
```

The part `<STEP>_<YYYY-MM-DD>_<HHMMSS>` is the same for the EMG file and the 4 IMU files of one recording,
which is how the pipeline knows which IMU files belong to which EMG file.

### Which recordings are used: `find_recordings()`

- Only the **latest** recording of each step is used.
- Recordings that `session.json` marks as `redo` or `failed` are **skipped**.
- Files in `EMG/` that do not follow the naming are skipped with a warning.

(Maynard's first set to failure was wrongly marked `redo` by the app and was skipped until `session.json` was
corrected; check this file when a set seems to be missing.)

### What each recording is: `classify()`

| Step name | Type |
|---|---|
| `REST` | `rest` |
| `MVC_R1`…`MVC_R3`, `MVC_L1`…`MVC_L3` | `mvc` + side + trial number |
| `SET_1`…`SET_3` | `set` (normal set, 8 reps) |
| `FAIL_1`…`FAIL_3` | `failure` (set to failure) |

The order the steps were recorded in does not matter. Sets are always analysed normal sets first, then sets
to failure. Anything else is skipped and listed in the warnings.

### Loading: `load_recording()`

Reads `time_ms`, `right_mV`, `left_mV` and counts **clipped** samples: samples at the sensor's limit
($|x| \geq 1.49$ mV), separately per arm. Clipped waveforms are cut flat, which makes the amplitude too low and
adds false frequencies, so more than 1 % in a set gives a warning.

**Weight:** from `exercise.json`, else from `dumbbell_kg` in `session.json` (where the backend saves it); it is
stored per set as `weight_kg`.

---

## 7. Step 2: Cleaning the EMG (filtering)

**File:** `emg_pipeline.py` · **Function:** `preprocess()` · **Sensor:** EMG

Every EMG signal is cleaned the same way before anything is measured:

1. **Remove the offset.** Subtract the mean so the signal is centred on 0.
2. **Band-pass 20–450 Hz** (4th-order Butterworth).
   - Below 20 Hz there is mostly *movement artefact* (cables and skin moving) and slow drift, not muscle
     activity. This is the standard recommendation for surface EMG (De Luca et al. 2010).
   - Above 450 Hz there is very little EMG power, and at 1000 Hz sampling nothing above 500 Hz can be seen
     anyway (the *Nyquist frequency* is half the sampling rate).
3. **Notch at 50 Hz** (quality factor $Q = 30$, about 1.7 Hz wide) removes mains hum from the power grid.

All filters run with `filtfilt` (forwards, then backwards), which cancels the time delay a filter normally
adds (*zero-phase filtering*), so bursts stay exactly where they happened in time. That matters because the
EMG is cut at the IMU's rep times.

---

## 8. Step 3: Each arm's maximum (MVC) and %MVC

**File:** `emg_pipeline.py` · **Functions:** `moving_rms()`, `rms()`, in `analyse_baseline()` · **Sensor:** EMG

### RMS: root mean square

The standard measure of EMG amplitude over $N$ samples:

$$
\text{RMS} = \sqrt{\frac{1}{N}\sum_{n=1}^{N} x[n]^2}
$$

The raw EMG goes up and down around zero, so a plain average is ≈ 0. Squaring makes all values positive, and
the square root brings the result back to millivolts. RMS is the "typical size" of the signal: bigger RMS =
the muscle works harder.

### MVC: maximum voluntary contraction

EMG amplitude in millivolts cannot be compared between people, between arms, or between days: it depends on
skin, fat, electrode position and contact. The fix is to express every value as a share of a **maximum
effort of that same arm** (Burden 2010; Besomi et al. 2020). In the MVC steps the user pulls up as hard as
possible for ~5 s with the elbow at 90°.

For each MVC trial, on the arm being tested:

1. filter the signal (§7)
2. compute the RMS in a **500 ms window**, sliding along one sample at a time (`moving_rms()`)
3. take the **highest** window

Each arm's MVC is the **highest of its three trials**. Maynard: left 0.656 mV (trial `MVC_L1`), right 0.735 mV
(trial `MVC_R1`).

### %MVC

$$
\%\text{MVC} = 100 \cdot \frac{\text{RMS}}{\text{RMS}_{\text{MVC}}}
$$

A rep at 70 %MVC means that arm worked at 70 % of the activation it reached in its maximum test. Because each
arm is divided by its *own* maximum, the two arms become comparable, which is what makes the imbalance measure
(§14) possible.

---

## 9. Step 4: Signal quality checks

**File:** `emg_pipeline.py` · **Functions:** `rms()`, `line_noise_share()`, in `analyse_baseline()` · **Sensor:** EMG

The `REST` recording (arms still) shows what the EMG looks like when the muscle is not working, so anything
in it is noise:

| Check | How | Warning when | Maynard (left / right) |
|---|---|---|---|
| Noise at rest | RMS of the filtered rest signal | – | 2.3 µV / 3.9 µV |
| Signal-to-noise ratio | $\text{SNR}_{dB} = 20 \log_{10}(\text{RMS}_{\text{MVC}} / \text{RMS}_{\text{rest}})$ | < 20 dB | 49 dB / 46 dB |
| Mains hum | power at 48–52 Hz ÷ power at 20–450 Hz, on the *unfiltered* rest signal | stored only | 1.2 % / 13.5 % |
| Clipping | % of samples at ±1.49 mV | > 1 % in a set | FAIL_2, right: 1.0 % |
| MVC exceeded | highest rep RMS above 100 %MVC | any | no |

**SNR in decibels:** 20 dB means the MVC signal is 10× the noise; 40 dB means 100×. Maynard's signal is very
clean. (The 13.5 % mains share on the right arm is removed by the 50 Hz notch, but suggests checking that
electrode's contact.)

**MVC exceeded:** in a curl, an arm should not activate more than in a maximal effort. If a rep goes above
100 %MVC, the MVC test was probably not a true maximum, and all %MVC values are "relative to that test".

---

## 10. Step 5: Finding the reps with the IMU

**Files:** `IMU_SP_Lucas/imu_pipeline.py` (Lucas's IMU pipeline), run from our side by `imu_reps.py` ·
**Functions:** `run_imu_pipeline()` (ours) → Lucas's `run_pipeline()` → `find_recordings()`, `load_imu_csv()`,
`analyse_one()` → `preprocess_recording()`, `detect_curl_reps()` (`_curl_reps()`, `detect_repetitions()`,
`_dominant_curl_axis()`, `_lifting_is_flipped()`) · **Sensor:** IMU (wrist gyroscope and accelerometer)

`run_imu_pipeline()` runs Lucas's whole IMU pipeline on the session (output into `ANALYSIS/`, see §3) and reads
its `imu_repetitions.csv`. His pipeline finds the session's IMU files itself (the same "latest recording,
skip redo/failed" rule as ours), loads all 4 IMUs, and analyses the two **wrist** IMUs
(`ANALYSIS_LOCATION = "wrist"`). For every normal set and set to failure, and for each wrist:

**1. Even time steps** (`load_imu_csv()`). The IMU samples arrive over Bluetooth at about 104 Hz but not
perfectly evenly (7.7–11.7 ms apart in maynard's data). The filters, peak distances and angle sums assume one
sample every $1/f_s$, so the gyroscope and accelerometer are re-sampled onto an even time grid (`np.interp`).
Without this, the range of motion was about 1–2° too high on one wrist and too low on the other.

**2. Clean the gyroscope** (`preprocess_recording()`):
- **Bias removal:** a gyroscope reads a small non-zero value even when still. The median of the first second
  (when the arm is still) is subtracted.
- **Low-pass at 5 Hz** (2nd-order Butterworth, zero-phase): a curl is slow, so faster wiggles are noise.

**3. Find the hinge axis** (`_dominant_curl_axis()`). The 3 gyroscope axes are combined into the one
direction that carries most of the rotation, using **principal component analysis** (SVD): in a curl almost
all rotation is around the elbow's hinge axis. Projecting the gyroscope onto that axis gives one signal, the
**curl rotation** $\omega(t)$ in °/s: positive while lifting, negative while lowering. It is smoothed at 3 Hz.

**4. Find the reps** (`detect_repetitions()`):
- Find **positive peaks** (fastest moment of lifting) and **negative peaks** (fastest moment of lowering) of
  $\omega(t)$. A peak must be at least 20 % as high as the typical big movement (95th percentile of
  $|\omega|$), stick out by at least 25 % of it, and be at least 0.65 s from the previous peak.
- **One rep = a positive peak followed by the strongest negative peak before the next positive peak.**
- **Rep start:** go back from the positive peak until $\omega$ crosses zero (the arm was still at the bottom).
  **Rep end:** go forward from the negative peak until $\omega$ crosses zero (back at the bottom).
- Keep reps lasting 0.6–8 s.

**5. Top of the curl** (`_curl_reps()`): the first moment after the lifting peak where $\omega$ drops to zero
or below, i.e. the arm stops going up and starts coming down. Start → top is the **lifting phase**; top → end
is the **lowering phase**.

**6. Measure each rep** (`_curl_reps()`, `analyse_one()`), with $f_s$ the IMU sample rate. Column names are
those in `imu_repetitions.csv`; `imu_reps.py` renames the last two for the EMG pipeline (in brackets):

| Measure | Formula | Maynard, FAIL_1 rep 1 (right) |
|---|---|---|
| `duration_s` | end − start | 3.8 s |
| `lift_s` | top − start | 1.6 s |
| `lift_angle_deg` (range of motion) | $\displaystyle\int_{\text{start}}^{\text{top}} \max(\omega, 0)\,dt \approx \frac{1}{f_s}\sum \max(\omega, 0)$ | 149° |
| `mean_lift_angular_speed` (`mean_lift_speed_dps`) | mean of the 3-axis rotation speed $\lVert\vec\omega\rVert$ over the lifting phase | 117 °/s |
| `peak_lift_angular_speed` (`peak_speed_dps`) | highest $\lVert\vec\omega\rVert$ in the lifting phase | 168 °/s |

**Why only the lifting phase for speed.** Near failure the weight is often lowered faster (dropped). In
maynard's FAIL_1 (left wrist), the lifting peak speed fell from 160 to 128 °/s (fatigue), while the lowering
peak more than doubled (93 → 227 °/s), and in about half the reps the fastest moment was the lowering. A
whole-rep peak would therefore *hide* the fatigue (it gave −41 % "velocity loss", i.e. faster). Velocity loss is
also defined on the lifting (concentric) phase in the literature (Sánchez-Medina & González-Badillo 2011).

His per-rep table also keeps `peak_angular_speed`, `mean_angular_speed` (whole rep) and
`integrated_angular_activity` (total rotation, used for his asymmetry numbers).

**7. Drop movements that are not curls.** Picking up or putting down the dumbbell is also detected as a "rep".
A full curl turns the forearm about 110–165° up and the same down; those movements mostly turn less than 60°.
Reps whose **total rotation** ($\int|\omega|\,dt$, up + down) is below **half the recording's median rep** are
dropped (`MIN_ROTATION_FRACTION`, DEMO). Partial reps near failure (70–100° up) are kept, because a smaller
range of motion is itself a sign of fatigue.

**8. Gravity check of the lifting direction** (`_lifting_is_flipped()`). `_dominant_curl_axis()` decides
which rotation direction is "lifting" from the *first* movement in the file. If the file starts with another
movement (e.g. picking up the dumbbell), lifting and lowering come out swapped: in maynard's data this
happened in SET_1 (left) and SET_3 (right); `imu_results.json` marks these as
`"lifting_direction_reversed": true`. The check uses the **accelerometer**, which always feels gravity:
- At the start of the recording the arm hangs down. That gravity direction is the "hanging" orientation.
- At the start of every real rep the arm also hangs down (about 20–60° from the hanging orientation in
  maynard's data); at the top of the curl the forearm points up (about 115–170° away).
- So the rep starts must be **closer** to the hanging orientation than the tops. If they are not, the
  detection is run again with the direction reversed.

**9. Shared clock.** Each rep's times are also written on the session clock: `start_ms`, `lift_end_ms`,
`end_ms` = the IMU file's first `time_ms` + the time within the file. This is the same clock as the EMG file of
that recording, which is what lets the EMG be cut at these moments (§11).

**Output:** `ANALYSIS/imu_repetitions.csv`, one row per rep per wrist. The columns the EMG pipeline uses:

```
recording_id, side, rep, start_ms, lift_end_ms, end_ms, duration_s, lift_s,
lift_angle_deg, peak_lift_angular_speed, mean_lift_angular_speed
```

This file is the hand-over between the IMU part and the EMG part (`read_imu_reps()` in `imu_reps.py`). If it is
missing or unusable, the EMG pipeline finds the reps itself (§11). Lucas's pipeline also writes
`imu_results.json` (per recording and wrist: rep counts, speeds, fatigue, left–right asymmetry, MVC stability)
and his figures (§16).

Maynard result: **8 / 8 / 8** reps in the normal sets (the protocol says 8) and **61, 22, 16** in the sets to
failure, the same on both arms.

---

## 11. Step 6: Cutting the EMG into the IMU's reps

**File:** `emg_pipeline.py` · **Functions:** `imu_rep_windows()`, in `analyse_set()` · **Sensors:** IMU → EMG

**1. IMU times → EMG samples.** Both files use the same `time_ms` clock, so for each IMU time the pipeline
finds the EMG sample with that time (`np.searchsorted` on the EMG's `time_ms`). Example: FAIL_1 rep 1 on the
right arm starts at `time_ms` = 8205.5; the EMG file starts at 2241 ms, so that is EMG sample ≈ 5964
(5.96 s into the EMG recording).

**2. One window per arm.** Each wrist has its own IMU, so each arm gets its own rep window (the arms are
almost, but not exactly, in step).

**3. Pair left and right reps.** Both arms curl together, so each right rep is paired with the left rep it
overlaps most in time. A rep without a partner on the other arm (e.g. an extra movement of one arm) is left
out of the EMG analysis.

**4. Fallback: reps from the EMG alone** (`detect_reps()`). Used when a recording has no IMU files, no
`time_ms`, or fewer than 3 paired reps. The two arms' smoothed EMG envelopes (rectified, low-pass 0.8 Hz,
scaled by their 95th percentile) are added; each burst is a rep (peaks at least 2 s apart, prominence ≥ 25 %
and height ≥ 30 % of the activity range, then peaks under half the median height dropped); the boundary
between two reps is the quietest point between them.

`rep_source` in each set says which one was used (`"imu"` or `"emg"`); all maynard sets use `"imu"`.

---

## 12. Step 7: Measuring one rep

**File:** `emg_pipeline.py` · **Functions:** `analyse_rep()`, `spectrum_features()`, `rms()` · **Sensors:** EMG
(+ the IMU values of §10 attached to the same rep)

`analyse_rep()` gets the filtered EMG of **one rep** for both arms (each arm cut at its own IMU window, start to
end, lifting + lowering) and the MVC values. It does not need the rest of the recording, so the same function
can later run **live**, one rep at a time. For each arm:

### Effort: RMS and %MVC

The RMS over the whole rep (§8), and that value as %MVC. It is the average activation of the rep, not its peak.

### Power spectrum (Welch's method)

The **power spectral density** $P(f)$ shows how much signal power there is at each frequency. Welch's method:
cut the rep into windows of 256 samples (0.256 s) overlapping by half, taper each with a Hann window, take the
Fourier transform, square it, and average over the windows. Averaging makes the estimate much less noisy.
Spectrum points are $1000/256 \approx 3.9$ Hz apart; only 20–450 Hz is kept.

### Median frequency (MDF): the "pitch"

The frequency that splits the spectrum into two halves of equal power:

$$
\int_{20}^{f_{\text{med}}} P(f)\,df \;=\; \tfrac{1}{2}\int_{20}^{450} P(f)\,df
$$

In the code: add up the power from low to high frequency, and find where it reaches half the total, with
**linear interpolation** between the 3.9 Hz-spaced points (otherwise small changes would be invisible). The
median is used rather than the mean frequency because it is less affected by high-frequency noise. Maynard's
MDF at the start of a set is about 63–72 Hz, typical for biceps.

### FInsm5: Dimitrov's spectral fatigue index

$$
\text{FI}_{nsm5} = \frac{\int f^{-1}\,P(f)\,df}{\int f^{5}\,P(f)\,df}
$$

Low frequencies count in the numerator, high frequencies (very strongly) in the denominator, so the index
**rises** quickly when the spectrum shifts down (Dimitrov et al. 2006). It is noisier than the MDF, so it is
stored but not used in any message.

### Symmetry index (both arms)

$$
\text{SI} = 100 \cdot \frac{R - L}{(R + L)/2}
$$

with $R$ and $L$ the %MVC of each arm in this rep. SI > 0: the right arm worked harder; SI < 0: the left.

**Example, maynard FAIL_1 rep 1:**

| | Left | Right |
|---|---|---|
| IMU: lifting time, range, lifting speed | 1.61 s, 149°, 112 °/s | 1.58 s, 149°, 117 °/s |
| EMG: effort | 42 %MVC | 49 %MVC |
| EMG: median frequency | 69 Hz | 73 Hz |
| Symmetry index | +15 % (right worked harder) | |

---

## 13. Step 8: Fatigue over a set

**File:** `emg_pipeline.py` · **Functions:** `analyse_set()`, `_pct_change()`, `_onset_rep()`,
`_fatigue_level()`, `_imu_set_metrics()` · **Sensors:** EMG and IMU

### Start vs end (used for every measure)

"Start" is the mean of the first $n$ reps and "end" the mean of the last $n$ reps, with
$n = \min(3, \lfloor N_{reps}/3 \rfloor)$. Averaging 3 reps evens out rep-to-rep noise; the $N/3$ limit stops
start and end overlapping in short sets.

$$
\Delta\% = 100 \cdot \frac{\text{end} - \text{start}}{\text{start}}
$$

### EMG fatigue (`fatigue.<side>`)

| Measure | Fatigue shows as | Maynard FAIL_1 (left / right) |
|---|---|---|
| MDF change (`mdf_change_pct`) | negative | −33 % / −21 % |
| RMS %MVC change (`rms_change_pct`) | positive | +67 % / +43 % |
| FInsm5 change (`finsm5_change_pct`) | positive | stored only |

Both arms show the full pattern: the signal slowed down **and** grew, while the weight stayed 4 kg.

- **Slope** (`mdf_slope_pct_per_rep`): a straight line through MDF per rep (as % of the start) against rep
  number. It uses every rep, so it is a second, steadier view of the trend.
- **Onset** (`_onset_rep()`): "from which rep did the signal clearly slow down?" MDF per rep as % of the
  start, smoothed over 3 reps; the onset is the first rep (after the first 3) that is **below 90 %** and from
  which at least **80 %** of the remaining reps are also below 90 %. One bad rep cannot count as the onset.
  Needs at least 8 reps. Maynard FAIL_1: left rep 9, right rep 10.
- **Level** (`_fatigue_level()`): MDF drop ≥ 10 % → `clear`, 5–10 % → `mild`, < 5 % → `none`.
  `confirmed_by_amplitude` is true when there is a level **and** the RMS rose by ≥ 10 % (frequency down +
  amplitude up). Sets with fewer than **10 reps** get `not_assessed` (start and end would be averages of only
  2 reps); their numbers are still stored. So the normal sets (8 reps) get no fatigue verdict.

### IMU fatigue (`imu.<side>`, `_imu_set_metrics()`)

Calculated over all IMU reps of that arm, with the same start-vs-end rule. Written so that **positive =
fatigue**:

| Measure | Calculation | Maynard FAIL_1 (left / right) |
|---|---|---|
| `velocity_loss_pct` | −Δ% of `mean_lift_speed_dps` | 28 % / 23 % |
| `peak_velocity_loss_pct` | −Δ% of `peak_speed_dps` (peak lifting speed) | stored (FAIL_1: 20 % / 13 %) |
| `rom_loss_pct` | −Δ% of `lift_angle_deg` | 13 % / 8 % |
| `lift_duration_change_pct` | Δ% of `lift_s` | +34 % / +33 % |
| `mean_lift_speed_dps`, `mean_rom_deg` | mean over the set | 107 / 119 °/s, 139 / 148° |

Velocity loss grows over the three sets to failure (left 28 → 53 → 65 %), because each set starts already
tired. In the normal sets it is negative (−10 to −28 %): the user got *faster* during those 8 reps, i.e. no
fatigue, as expected.

### Tempo

`time_under_tension_s` (total rep time), `mean_rep_s`, and `rep_duration_change_pct`. Maynard FAIL_1: 3.2 s per
rep on average, and the last reps took 43 % longer than the first.

### Why the headline uses the first set to failure

Sets to failure 2 and 3 start only 2 minutes after the previous one, so the muscle is already tired at rep 1.
Their "start" is not a fresh baseline. The first set is the only clean fresh-to-failure comparison, so the
summary and the app use that one (maynard: FAIL_1, 61 reps).

---

## 14. Step 9: Left–right imbalance

**File:** `emg_pipeline.py` · **Functions:** `analyse_rep()` (SI per rep), `analyse_set()`, `_summarise()`,
`_asym_level()`, `app_summary()` · **Sensors:** EMG (effort) and IMU (movement)

### Effort imbalance (EMG): symmetry index

- Per rep: SI on %MVC (§12).
- Per set: mean SI, plus SI at the start and end of the set (`asymmetry`).
- Per session: mean SI over **all reps of all sets** (`summary.asymmetry`).

| \|SI\| | Level |
|---|---|
| < 10 % | `balanced` |
| 10–20 % | `watch` |
| ≥ 20 % | `notable` |

Maynard: mean SI = +8.7 % → `balanced` (the right arm worked slightly harder: +25, +14, +17 % in the normal
sets, +8, +3, +6 % in the sets to failure).

**Why "works harder" may mean "weaker".** Both arms lift the same weight. If one arm needs a larger share of
*its own* maximum to do that, it has less reserve: it is likely the weaker arm. That is why `weaker_side` in
the app is the arm that works harder (only when the imbalance is at least `watch`). It is an indication, not
proof (Vigotsky et al. 2018).

### Movement imbalance (IMU)

`range_of_motion_percent` in the app: the left–right difference in mean range of motion in the main set,
$|100 \cdot (R - L) / \text{mean}(R, L)|$. Maynard FAIL_1: right 148°, left 139° → 6 %.

### Which arm tires faster? (both sensors)

Checked separately for each sensor, over the sets to failure. An arm is named only when **both** are true:

1. the mean difference over the sets is large enough: **≥ 3 percentage points** of MDF drop (EMG,
   `fatigue.faster_fatiguing_side`) or **≥ 5 points** of velocity loss (IMU, `movement.faster_slowing_side`);
2. the **same arm** came out worse in most of the sets.

Maynard: MDF drop left 33 / 15 / 19 % vs right 21 / 10 / 9 % → **left** (EMG). Velocity loss left 28 / 53 / 65 %
vs right 23 / 49 / 63 % → difference too small, no arm (IMU).

The takeaway combines them:

| EMG says | IMU says | Message |
|---|---|---|
| arm X | arm X | "your X arm tired faster: both its muscle signal and its lifting speed show this" |
| arm X | arm Y | "…X arm's muscle signal showed more fatigue, but your Y arm slowed down more, so neither arm clearly tired faster" |
| arm X | – | "your X arm tired faster (seen in its muscle signal)" ← maynard |
| – | arm X | "your X arm tired faster (seen in its lifting speed)" |
| – | – | "neither arm consistently tired faster" |

**Does the gap grow with fatigue?** For each set to failure, $|\text{SI}_{\text{end}}| - |\text{SI}_{\text{start}}|$,
averaged; ≥ 5 points → "the difference between your arms grew as you got tired". Maynard: −3.7, so no.

---

## 15. Step 10: Session summary, takeaways and the app block

**File:** `emg_pipeline.py` · **Functions:** `_summarise()`, `build_takeaways()`, `app_summary()`

### `summary`

- `mvc_mV`, `reps_per_failure_set` (61, 22, 16), `reps_per_set` (8, 8, 8)
- `asymmetry`: session SI, level, harder-working arm (EMG)
- `fatigue`: from the first set to failure: MDF drop and RMS rise per arm, level, onset, MDF drop per set,
  faster-fatiguing arm, asymmetry growth (EMG)
- `movement`: from the first set to failure: velocity loss and range-of-motion loss per arm, velocity loss per
  set, faster-slowing arm (IMU)
- `quality`: rest noise, SNR, mains share, warnings

### `takeaways`: plain language for the user

`build_takeaways()` writes one sentence per topic, only when there is something to say. Maynard:

1. "You did 61 → 22 → 16 reps in your sets to failure. Your last set reached 26 % of the reps of your first,
   so you had not fully recovered in the 2-minute breaks." *(reps: IMU)*
2. "Your biceps showed signs of fatigue in your first set: the muscle signal slowed down by 33 % (left) and
   21 % (right) from the first to the last reps." *(EMG)*
3. "Fatigue started to show from about rep 9 of that set." *(EMG)*
4. "You also slowed down: your lifting speed dropped 28 % (left) and 23 % (right) from the first to the last
   reps of that set." *(IMU)*
5. "Across your sets to failure, your left arm tired faster than your other arm (seen in its muscle
   signal)." *(EMG + IMU, §14)*
6. "Your arms worked evenly: the difference in effort was only 9 %." *(EMG)*

"Median frequency" is written as "the muscle signal slowed down", the same idea in everyday words.

### `app`: what Nora's app reads (`results.app`)

| Key | Sensor | Value |
|---|---|---|
| `session_id` | – | the session folder name |
| `main_set`, `duration_s` | – | the set the values come from (first set to failure) and its length |
| `reps.left`, `reps.right` | IMU (else EMG) | reps in that set, per arm |
| `fatigue.<side>.emg_median_freq_change_percent` | EMG | MDF change in that set (negative = fatigue) |
| `fatigue.<side>.fatigue_index` | EMG | $\min(100, \max(0,\ -5 \cdot \text{MDF change}))$: 0 = no drop, 100 = a drop of 20 % or more (our own scale) |
| `fatigue.<side>.velocity_loss_percent` | IMU | lifting-speed loss in that set (positive = slowed down); `null` without IMU |
| `imbalance.emg_rms_percent` | EMG | \|mean SI\| over the session |
| `imbalance.range_of_motion_percent` | IMU | \|left–right difference\| in range of motion in that set; `null` without IMU |
| `imbalance.weaker_side` | EMG | the arm that works harder, only if \|SI\| ≥ 10 %; else `null` |

Maynard:

```json
{"session_id": "maynard_2026-12-01_1612", "main_set": "FAIL_1", "duration_s": 253,
 "reps": {"left": 61, "right": 61},
 "fatigue": {"left":  {"fatigue_index": 100, "emg_median_freq_change_percent": -33.3, "velocity_loss_percent": 28.3},
             "right": {"fatigue_index": 100, "emg_median_freq_change_percent": -20.6, "velocity_loss_percent": 23.1}},
 "imbalance": {"emg_rms_percent": 8.7, "range_of_motion_percent": 6.0, "weaker_side": null}}
```

The backend returns the whole `results.json` on `POST /api/analyse` and `GET /api/results/<session_id>`, as
`{session_id, results, figures}`; this block is `results.app`, the sentences are `results.takeaways`, and
`figures` links each PNG.

---

## 16. The figures

### Our figures (EMG + IMU reps)

**File:** `emg_figures.py` · **Functions:** `make_all()` → `fig_signal()`, `fig_fatigue()`, `fig_asymmetry()`,
`fig_sets()` · listed in `results.figures`

Left arm is **blue** and right arm is **orange** in every figure.

| File | Shows | How to read it |
|---|---|---|
| `fig_signal.png` | EMG activity (%MVC) of both arms during the first set to failure, with each IMU rep shaded and numbered | Each band should cover one muscle burst. The number marks the top of the curl. |
| `fig_fatigue.png` | Top: MDF per rep as % of the first 3 reps. Bottom: effort per rep (%MVC). One column per set to failure. | Fatigue = top line going down while bottom line goes up. ▼ marks the onset; dotted line = 10 % drop. |
| `fig_asymmetry.png` | SI per rep, one panel per set | Bar down (blue) = left worked harder; up (orange) = right. Grey band = ±10 % (balanced). |
| `fig_sets.png` | Reps per set, and average effort per arm per set | Falling reps across the sets to failure = incomplete recovery. |

### Lucas's figures (IMU only)

**File:** `IMU_SP_Lucas/imu_figures.py` · **Functions:** `make_all()` → `_plot_detection()`,
`_plot_side_comparison()` · drawn by his `run_pipeline()`, all listed in `results.imu_analysis.figures` (25 for
maynard). Three of them are also added to the app's figure list (`results.figures`, after our 4): the
left–right comparison and the left and right detection plots of the first set to failure. The others are in
`ANALYSIS/` and can still be fetched through `/api/files/...`.

| File | Shows | How to read it |
|---|---|---|
| `fig_imu_left_right_comparison.png` | Rotation speed (smoothed 3-axis magnitude) of both wrists over time, for the first set to failure | The two lines should move together; one arm lagging or moving less shows up as a difference. |
| `fig_<Set>_<side>_<recording>.png` (one per recording per wrist, including the MVCs) | Top: the 3 gyroscope axes over time. Bottom: rotation speed, with the detected reps shaded and their lifting / lowering peaks marked (×) | Check the rep detection: each shaded band should cover one curl. For an MVC the arm should barely move. |

---

## 17. All thresholds in one place

Values marked **DEMO** are our own choices, not values from the literature, chosen for the demo.

**EMG** (constants at the top of `emg_pipeline.py`):

| Constant | Value | Used for | Source |
|---|---|---|---|
| `BAND_HZ` | 20–450 Hz | band-pass | De Luca et al. 2010 |
| notch | 50 Hz, Q = 30 | mains hum | EU grid |
| `MVC_WINDOW_S` | 0.5 s | moving RMS for MVC | common practice |
| `N_REF_REPS` | 3 | reps averaged for start / end (EMG and IMU) | DEMO |
| `FATIGUE_CLEAR_PCT` / `FATIGUE_MILD_PCT` | 10 % / 5 % | fatigue level | DEMO |
| `ONSET_DROP_PCT` | 10 % | fatigue onset | DEMO |
| `AMPLITUDE_RISE_PCT` | 10 % | amplitude confirms fatigue | DEMO |
| `MIN_REPS_FOR_FATIGUE` | 10 | minimum reps for a verdict | DEMO |
| `ASYM_WATCH_PCT` / `ASYM_NOTABLE_PCT` | 10 % / 20 % | imbalance level | DEMO |
| `FATIGUE_ASYM_PP` | 3 points | which arm tires faster (EMG) | DEMO |
| `VELOCITY_ASYM_PP` | 5 points | which arm slows down faster (IMU) | DEMO |
| `CLIP_MV` | 1.49 mV | clipping | sensor range ±1.5 mV |
| SNR warning | 20 dB | quality | DEMO |
| EMG rep fallback | peaks ≥ 2 s apart | `detect_reps()` | DEMO |

**IMU** (Lucas's `IMU_SP_Lucas/imu_pipeline.py`):

| Setting | Value | Used for | Where |
|---|---|---|---|
| `MIN_ROTATION_FRACTION` | 0.5 × median rep | drop non-curl movements | DEMO |
| `ANALYSIS_LOCATION` | `"wrist"` | which IMUs are analysed | – |
| gyroscope low-pass | 5 Hz | cleaning | Lucas `LOWPASS_HZ` |
| curl-axis smoothing | 3 Hz | rep detection | Lucas `detect_repetitions()` |
| bias window | first 1 s | gyroscope offset | Lucas `preprocess_recording()` |
| peak height / prominence | 20 % / 25 % of the 95th percentile | rep detection | Lucas `detect_repetitions()` |
| peak spacing | ≥ 0.65 s | rep detection | Lucas `MIN_PHASE_DISTANCE_S` |
| rep duration | 0.6–8 s | rep detection | Lucas `MIN/MAX_REP_DURATION_S` |

---

## 18. Limitations

- **Wrist IMUs only.** The range of motion is how far the *forearm* turned, which includes any swing of the
  upper arm (e.g. cheating near failure). The upper-arm IMUs could give the true elbow angle (forearm minus
  upper arm) and detect swinging; they are recorded but not used yet.
- **The IMU detection assumes the arm is still at the start** of each recording (for the gyroscope bias and
  the gravity check). A recording that starts mid-movement can give wrong reps.
- **Whole reps, not phases.** The EMG is measured over the whole rep. The IMU already gives the lifting and
  lowering phases; measuring the EMG in the lifting phase only would make the fatigue measures cleaner.
- **Dynamic contractions.** Changes in force and joint angle within a rep also change the EMG spectrum, so the
  MDF is noisy from rep to rep (see the dots in `fig_fatigue.png`).
- **MVC may not be maximal.** If a rep goes above 100 %MVC the pipeline warns; %MVC is then relative to the
  test, not to true maximum strength.
- **Imbalance vs electrodes.** Electrodes sitting differently on the two arms change the amplitudes.
  Normalising to each arm's MVC removes most of this, but not all.
- **"Works harder" ≠ proven "weaker".** That would need a force measurement.
- **No per-session MVC in normal sessions.** Fatigue within a set still works (it compares the set with
  itself), but EMG imbalance across sessions becomes rougher; rely more on the IMU there.
- **One participant.** The DEMO thresholds were set while looking at one or two people's data and need
  checking on more people.

---

## 19. Where to find things in the code

| Step | What | File → function |
|---|---|---|
| run | one command | `run_session.py` → `run()` → `processing.py` → `emg_pipeline.process_session()` → `analyse_session()` (old name `analyse_baseline()` still works) |
| 1 | find files, read step names, load | `emg_pipeline.py` → `find_recordings()`, `classify()`, `load_recording()`, `_load_csv()` |
| 2 | filters | `emg_pipeline.py` → `preprocess()` |
| 3 | RMS, MVC | `emg_pipeline.py` → `rms()`, `moving_rms()` |
| 4 | quality | `emg_pipeline.py` → `line_noise_share()`, in `analyse_session()` |
| 5 | IMU pipeline | `imu_reps.py` → `run_imu_pipeline()`, `read_imu_reps()`; `IMU_SP_Lucas/imu_pipeline.py` → `run_pipeline()`, `find_recordings()`, `load_imu_csv()`, `analyse_one()`, `preprocess_recording()`, `detect_curl_reps()`, `_curl_reps()`, `detect_repetitions()`, `_dominant_curl_axis()`, `_lifting_is_flipped()`, `_compute_fatigue_metrics()`; figures `IMU_SP_Lucas/imu_figures.py` → `make_all()` |
| 6 | IMU reps → EMG windows | `emg_pipeline.py` → `imu_rep_windows()`; fallback `detect_reps()`, `envelope()` |
| 7 | one rep | `emg_pipeline.py` → `analyse_rep()`, `spectrum_features()` |
| 8 | one set | `emg_pipeline.py` → `analyse_set()`, `_pct_change()`, `_onset_rep()`, `_fatigue_level()`, `_imu_set_metrics()` |
| 9 | imbalance | `emg_pipeline.py` → `analyse_rep()`, `_asym_level()`, `_summarise()` |
| 10 | summary, text, app | `emg_pipeline.py` → `_summarise()`, `build_takeaways()`, `app_summary()` |
| – | workout vs baseline | `emg_pipeline.py` → `session_type()`, `find_baseline()`, `load_baseline()`, `compare_to_baseline()`, `build_workout_takeaways()`, `workout_app_summary()` |
| – | figures | `emg_figures.py` → `make_all()`, `fig_compare()` (workout) |

---

## 20. Workout sessions: one set compared with the baseline

**File:** `emg_pipeline.py` · **Functions:** `session_type()`, `find_baseline()`, `load_baseline()`,
`compare_to_baseline()`, `build_workout_takeaways()`, `workout_app_summary()`; figure `emg_figures.py` →
`fig_compare()`

**What a workout is.** One set of 8 biceps curls, recorded live: the app creates a session, records one step
(`SET_1`, EMG + 4 IMUs) and calls `POST /api/analyse` after Stop. There is no REST and no MVC test. The same
command and endpoint handle both session types; analysing one set takes about 3 s.

**1. Which type is it?** (`session_type()`) `session.json` may say `"session_type": "baseline"` or
`"workout"`. If it does not, a session with MVC recordings is a baseline and one without is a workout.

**2. Find the baseline** (`find_baseline()`). In the same sessions folder: the latest **baseline** of the
**same user** (same `user_id` when both sessions have one, otherwise the same username), recorded **before**
the workout. Its `ANALYSIS/results.json` is used; if it was never analysed, it is analysed first. No baseline
→ error "No baseline session found for this user: record a baseline session first".

**3. Analyse the set** exactly like a baseline set (§6–§13), with one difference: the **MVC comes from the
baseline**. The electrodes were placed again, so %MVC values are estimates (a warning says so). Everything that
compares the set with itself (velocity loss, median-frequency change) and everything from the IMU (speed, range
of motion) is not affected.

**4. Compare** (`compare_to_baseline()`) with the baseline's **normal sets** (SET_1–3: same exercise, same
8 reps), per arm:

| Measure | Workout vs baseline | Reliable between sessions? |
|---|---|---|
| reps | count vs average | yes |
| lifting speed (IMU, mean while lifting) | % change | yes, if the weight is the same |
| range of motion (IMU) | % change | yes |
| velocity loss within the set (IMU) | this set vs baseline average | yes |
| median-frequency change within the set (EMG) | this set vs baseline average | yes (compares the set with itself) |
| effort (%MVC, EMG) | % change | **estimate** (baseline MVC, electrodes moved) |
| left–right range of motion (IMU) | difference vs baseline | yes |
| left–right effort (EMG symmetry index) | vs baseline | **estimate** |

If the weight differs from the baseline's, the takeaways say to compare speed and effort with care. Changes
smaller than **5 %** (`SIMILAR_PCT`, DEMO) count as "about the same".

**5. Takeaways** (`build_workout_takeaways()`), e.g. for a stand-in workout made from maynard's SET_2:

1. "You did 8 reps with 4 kg."
2. "You lifted about as fast as in your baseline sets." *(IMU)*
3. "Your curls were as full as in your baseline sets." *(IMU)*
4. "You kept your lifting speed until the last rep, so this set did not tire you much." *(IMU)*
5. "Your arms moved evenly: their range of motion differed by less than 1 %." *(IMU)*
6. "Your biceps worked at about 55 % of their maximum (in your baseline sets: 56 %). This is an estimate,
   based on the maximum test of your baseline." *(EMG)*

**6. App block** (`workout_app_summary()`): the same keys as a baseline (`reps`, `fatigue`, `imbalance`, for
this set), plus `"session_type": "workout"`, `baseline_session_id` and a `comparison` block:

```json
"comparison": {
  "lifting_speed_change_percent":   {"left": 0.1,  "right": -4.5},
  "range_of_motion_change_percent": {"left": -2.4, "right": -2.8},
  "effort_change_percent":          {"left": 0.2,  "right": -5.1},
  "baseline_velocity_loss_percent": {"left": -20.0, "right": -16.6},
  "baseline_range_of_motion_percent": 1.4
}
```

`imbalance.weaker_side` is stricter than in a baseline: without a new MVC test the EMG effort difference is only
an estimate, so an arm is named only when the IMU agrees (that arm also moves at least 10 % less far).

**7. Figures:** `fig_compare.png` first (lifting speed, range of motion and effort per arm: baseline sets in a
light shade, this set in full colour, labelled with the % change), then `fig_signal.png` and
`fig_asymmetry.png` for the set, and Lucas's left–right comparison and detection plots of the set.
`fig_fatigue.png` (sets to failure only) and `fig_sets.png` (one set) are not made.

---

## 21. References

Links and citation counts are in `Research.md`.

- Hermens H.J. et al. (2000). Development of recommendations for SEMG sensors and sensor placement procedures
  (SENIAM). *J Electromyogr Kinesiol* 10(5), 361–374.
- De Luca C.J. (1997). The use of surface electromyography in biomechanics. *J Appl Biomech* 13(2), 135–163.
- De Luca C.J., Gilmore L.D., Kuznetsov M., Roy S.H. (2010). Filtering the surface EMG signal: Movement
  artifact and baseline noise contamination. *J Biomech* 43(8), 1573–1579.
- Burden A. (2010). How should we normalize electromyograms obtained from healthy participants? *J
  Electromyogr Kinesiol* 20(6), 1023–1035.
- Besomi M. et al. (2020). Consensus for experimental design in electromyography (CEDE) project: Amplitude
  normalization matrix. *J Electromyogr Kinesiol* 53, 102438.
- Enoka R.M., Duchateau J. (2008). Muscle fatigue: what, why and how it influences muscle function. *J Physiol*
  586(1), 11–23.
- Cifrek M., Medved V., Tonković S., Ostojić S. (2009). Surface EMG based muscle fatigue evaluation in
  biomechanics. *Clin Biomech* 24(4), 327–340.
- Dimitrov G.V. et al. (2006). Muscle fatigue during dynamic contractions assessed by new spectral indices.
  *Med Sci Sports Exerc* 38(11), 1971–1979.
- Bonato P. et al. (2001). Time-frequency parameters of the surface myoelectric signal for assessing muscle
  fatigue during cyclic dynamic contractions. *IEEE Trans Biomed Eng* 48(7), 745–753.
- Luttmann A., Jäger M., Laurig W. (2000). Electromyographical indication of muscular fatigue in occupational
  field studies. *Int J Ind Ergon* 25(6), 645–660. (JASA method)
- Robinson R.O., Herzog W., Nigg B.M. (1987). Use of force platform variables to quantify the effects of
  chiropractic manipulation on gait symmetry. *J Manipulative Physiol Ther* 10(4), 172–176. (symmetry index)
- Vigotsky A.D. et al. (2018). Interpreting signal amplitudes in surface electromyography studies in sport and
  rehabilitation sciences. *Front Physiol* 8, 985.
- Sánchez-Medina L., González-Badillo J.J. (2011). Velocity loss as an indicator of neuromuscular fatigue
  during resistance training. *Med Sci Sports Exerc* 43(9), 1725–1734.
- Morris D. et al. (2014). RecoFit: using a wearable sensor to find, recognize, and count repetitive
  exercises. *Proc. CHI 2014*, 3225–3234.
- Konrad P. (2005). *The ABC of EMG*. Noraxon. (introduction, not peer-reviewed)
