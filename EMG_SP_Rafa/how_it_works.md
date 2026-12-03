# How the EMG pipeline works

This document explains what `emg_pipeline.py` and `emg_figures.py` do, step by step: the physiology behind
each measure, the maths, the numbers we chose, and what can go wrong. Numbers in the examples come from
Lucas's baseline session (5 kg biceps curls, both arms together).

**Contents**

1. [The big picture](#1-the-big-picture)
2. [Background: what surface EMG measures](#2-background-what-surface-emg-measures)
3. [Step 1: Finding and loading the recordings](#3-step-1-finding-and-loading-the-recordings)
4. [Step 2: Filtering](#4-step-2-filtering)
5. [Step 3: Amplitude: RMS, envelope and MVC](#5-step-3-amplitude-rms-envelope-and-mvc)
6. [Step 4: Finding the reps](#6-step-4-finding-the-reps)
7. [Step 5: Features of one rep](#7-step-5-features-of-one-rep)
8. [Step 6: Fatigue over a set](#8-step-6-fatigue-over-a-set)
9. [Step 7: Left–right imbalance](#9-step-7-leftright-imbalance)
10. [Step 8: Signal quality checks](#10-step-8-signal-quality-checks)
11. [Step 9: Session summary, takeaways and the app block](#11-step-9-session-summary-takeaways-and-the-app-block)
12. [The figures](#12-the-figures)
13. [All thresholds in one place](#13-all-thresholds-in-one-place)
14. [Limitations](#14-limitations)
15. [Where to find things in the code](#15-where-to-find-things-in-the-code)
16. [References](#16-references)

---

## 1. The big picture

```
session folder
  │
  ├─ find_recordings()   every EMG file + a label from its name
  ├─ classify()          label → rest | mvc (left/right) | failure | set
  ├─ load_recording()    raw ADC → millivolts, count clipped samples
  │
  ├─ MVC per arm         highest 500 ms RMS over the 3 trials of that arm
  ├─ quality             noise at rest, signal-to-noise ratio, 50 Hz share, clipping
  │
  ├─ for every set:
  │     preprocess()     band-pass 20–450 Hz + 50 Hz notch
  │     detect_reps()    start / peak / end of each rep
  │     analyse_rep()    per rep and per arm: RMS (%MVC), median frequency, FInsm5
  │                      + symmetry index between the arms
  │     analyse_set()    fatigue (start vs end of the set), asymmetry, tempo
  │
  ├─ _summarise()        headline numbers for the session
  ├─ build_takeaways()   plain-language sentences for the user
  ├─ app_summary()       the keys the backend / app expects
  └─ make_all()          4 PNG figures
        │
        ▼
  results.json + fig_*.png
```

The pipeline answers three questions:

| Question | Measure | Where |
|---|---|---|
| How hard does each arm work? | RMS amplitude as % of that arm's MVC | §5, §7 |
| Is the muscle getting tired? | Median frequency falls and amplitude rises over the reps | §8 |
| Is one arm working harder than the other? | Symmetry index between the two arms' %MVC | §9 |

---

## 2. Background: what surface EMG measures

**Muscles and motor units.** A muscle is controlled in *motor units*: one nerve cell plus all the muscle
fibres it drives. To make more force, the nervous system (a) switches on more motor units (*recruitment*)
and (b) makes the active ones fire faster (*rate coding*).

**The signal.** Each time a motor unit fires, an electrical wave (the *action potential*) travels along its
fibres. Electrodes on the skin pick up the sum of all these waves from the muscle underneath. That sum is
surface EMG: a noisy-looking signal, roughly ±1 mV, with almost all its power between ~20 and ~450 Hz.

We use a **bipolar** setup: two electrodes on each biceps, and the sensor records the *difference* between
them. Anything that reaches both electrodes equally (such as mains hum picked up by the whole body) mostly
cancels out. The ground electrode sits on the bony ulna, where there is no muscle.

**Two things we read from the signal:**

- **Amplitude** (how big the signal is) grows with the number of active motor units and their firing
  rate. Bigger means more activation.
- **Frequency content** (how "fast" the wiggles are) depends mostly on how fast the action potentials
  travel along the fibres (*conduction velocity*). Faster waves give more high-frequency power.

**What fatigue does to them.** As a muscle works, metabolic by-products build up (H⁺ ions, potassium
outside the cells, among others). The fibre membranes become less excitable, and the action potentials
travel **more slowly**. Slower waves are longer in time, so the EMG power shifts towards **lower
frequencies**. To keep lifting the same weight, the nervous system also **recruits extra motor units** and
drives them harder, so the **amplitude goes up**. Together:

> **Fatigue = frequency goes down + amplitude goes up, while the load stays the same.**

This combination is the idea behind the "Joint Analysis of EMG Spectrum and Amplitude" (JASA) of
Luttmann et al. If only the amplitude goes up, the person may simply be pushing harder. If both change in
the directions above, fatigue is the most likely explanation.

**Why dynamic exercise is harder than holding still.** Most of the theory comes from *isometric*
contractions (holding a fixed position). In a curl, the force, the joint angle and the muscle's position
under the electrodes all change within each rep. That also changes the spectrum, independently of
fatigue. We deal with this by (1) treating every rep the same way, so the same movement is compared each
time, and (2) only looking at **changes across reps** relative to the start of the set, never at absolute
values.

---

## 3. Step 1: Finding and loading the recordings

### Finding files: `find_recordings()`

The pipeline reads a **session folder** as the recording app writes it (see `RECORDING_CONVENTION.md`), e.g.
`maynard_2026-12-01_1612/EMG/MVC_R1_2026-12-01_162027_EMG.csv`. Each EMG file has the columns `time_ms`,
`right_mV`, `left_mV`. The step name at the start of the file name says what the recording is.

Only the **latest** recording of each step is used, and recordings that `session.json` marks as `redo` or
`failed` are skipped. Files in `EMG/` that do not follow the naming are skipped **with a warning**. Results go
to `<session>/ANALYSIS/`.

**One command:** `.venv/bin/python EMG_SP_Rafa/run_session.py <session folder>`. It goes through
`processing.py`, the same hook the backend calls, so the output is what the app gets.

**Weight:** from `exercise.json`, else from `dumbbell_kg` in `session.json` (where the backend saves it).

### Telling recordings apart: `classify()`

| Step name | Type |
|---|---|
| `REST` | `rest` |
| `MVC_R1`…`MVC_R3`, `MVC_L1`…`MVC_L3` | `mvc` + side + trial number |
| `SET_1`…`SET_3` | `set` (normal set) |
| `FAIL_1`…`FAIL_3` | `failure` (set to failure) |

Anything else is skipped and listed in the warnings.

### From ADC numbers to millivolts

The recorder (`movesense_recorder.py`) already saves the EMG in millivolts. For reference: the sensor stores
each sample as a 16-bit integer (0 to 65 535), and the biosignalsplux EMG transfer function turns it into
millivolts:

$$
\text{EMG}_{\text{mV}} = \left(\frac{\text{ADC}}{2^{16}} - 0.5\right) \cdot \frac{V_{CC}}{G} \cdot 1000,
\qquad V_{CC} = 3\ \text{V},\ G = 1000
$$

- $\text{ADC}/2^{16}$ maps the integer to 0…1.
- Subtracting 0.5 centres it on zero (−0.5…+0.5).
- Multiplying by $V_{CC}=3$ V gives the voltage after the amplifier (−1.5…+1.5 V).
- Dividing by the gain $G = 1000$ gives the voltage at the skin, and ×1000 converts volts to millivolts.

So the measurable range is **±1.5 mV**. `CH1` is the right biceps and `CH5` the left.

### Clipping

If the muscle signal is larger than the range, the sensor saturates and the waveform is cut flat at the
limit. We count samples with $|x| \geq 1.49$ mV as clipped, separately per arm and per recording. Clipping
distorts both amplitude (too low) and spectrum (extra harmonics), so more than 1 % triggers a warning.

---

## 4. Step 2: Filtering

`preprocess()` does three things to every signal:

1. **Remove the offset.** Subtract the mean so the signal is centred on 0.
2. **Band-pass 20–450 Hz.** A 4th-order Butterworth band-pass filter.
   - Below 20 Hz there is mostly *movement artefact* (cables and skin moving) and slow baseline drift, not
     muscle activity. This is the standard recommendation for surface EMG (De Luca et al. 2010).
   - Above 450 Hz there is very little EMG power, and we sample at 1000 Hz, so we cannot see anything
     above 500 Hz anyway (the *Nyquist frequency* is half the sampling rate).
   - A Butterworth filter has a flat response in the pass band, so it does not distort the EMG it keeps.
3. **Notch at 50 Hz.** A narrow notch filter (quality factor $Q = 30$, so a width of about
   $50/30 \approx 1.7$ Hz) removes mains interference from the European power grid.

All filters run with `filtfilt`: forwards once, then backwards once. This cancels the time delay a filter
normally adds (*zero-phase filtering*), so bursts stay exactly where they happened. It also doubles the
effective filter order, so the edges become steeper.

---

## 5. Step 3: Amplitude: RMS, envelope and MVC

### RMS: root mean square

The standard measure of EMG amplitude over a stretch of $N$ samples:

$$
\text{RMS} = \sqrt{\frac{1}{N}\sum_{n=1}^{N} x[n]^2}
$$

Squaring makes negative and positive values count equally. Taking the mean and then the square root brings
the result back to millivolts. RMS reflects the power of the signal, and therefore the overall level of
muscle activation.

### Envelope

To *see* the activation over time (and to find reps), we use a smooth envelope:

1. **Rectify:** take $|x|$, so everything is positive.
2. **Low-pass filter:** a 2nd-order Butterworth low-pass filter keeps only the slow ups and downs.

The cut-off sets how smooth the envelope is: 3 Hz by default, 1.5 Hz for the activity figure, and 0.8 Hz
for rep detection, where one bump per rep is what we want.

For the figure, the envelope is multiplied by $\sqrt{\pi/2} \approx 1.25$. For a noise-like signal with a
normal distribution, the mean of $|x|$ is $\sigma\sqrt{2/\pi}$, while the RMS is $\sigma$. So
$\text{mean}|x| \cdot \sqrt{\pi/2} \approx \text{RMS}$, which puts the envelope on the same scale as the
RMS-based MVC.

### MVC: maximum voluntary contraction

EMG amplitude in millivolts cannot be compared between people, between arms, or even between days. It
depends on skin, fat under the skin, electrode position and electrode contact. The usual fix is to
**normalise** each arm to a reference contraction of that same arm. That is the MVC test: elbow at 90°,
pull up as hard as possible for ~5 s (Besomi et al. 2020 review the options).

For each MVC trial, on the arm being tested:

1. filter the signal (§4)
2. compute a **moving RMS** over 500 ms windows, sliding one sample at a time
3. take the **highest** value

The 500 ms window is long enough to smooth out single spikes, but short enough to catch the best moment of
a 5 s effort. Each arm's MVC is the **highest of its three trials**, because the best trial is the closest
to a true maximum.

Lucas: left MVC = 0.544 mV (trial L2), right MVC = 0.560 mV (trial R3).

### %MVC

Any later amplitude is expressed as a percentage of that arm's own MVC:

$$
\%\text{MVC} = 100 \cdot \frac{\text{RMS}}{\text{RMS}_{\text{MVC}}}
$$

A rep at 75 %MVC means that arm worked at three quarters of the activation it reached in its MVC test.
Because each arm is divided by its *own* MVC, the two arms become comparable. This is what makes the
imbalance measure (§9) possible.

---

## 6. Step 4: Finding the reps

`detect_reps()` uses the fact that **both arms curl together**: each rep is a burst in both channels at the
same time.

**1. One combined activity curve.** For each arm, take a very smooth envelope (0.8 Hz). Divide it by that
arm's 95th percentile, so both arms have a similar scale and neither one dominates. Then add the two arms:

$$
e(t) = \frac{\text{env}_R(t)}{P_{95}(\text{env}_R)} + \frac{\text{env}_L(t)}{P_{95}(\text{env}_L)}
$$

**2. Activity range.** $lo = P_5(e)$ (quiet level) and $hi = P_{95}(e)$ (busy level). Percentiles are used
instead of min and max so one spike cannot shift the scale.

**3. Peaks = reps.** `scipy.signal.find_peaks` looks for local maxima that are:

| Condition | Value | Why |
|---|---|---|
| at least this far apart | 2.0 s | a curl takes ~3–4 s; stops the lowering phase of the same rep counting as a new rep |
| *prominence* (how much a peak sticks out above its surroundings) | ≥ 0.25 · (hi − lo) | ignores small wobbles |
| height | ≥ lo + 0.30 · (hi − lo) | ignores bumps near rest level |

Then every peak lower than **half the median peak height** is dropped. This removes the smaller bumps that
the lowering phase can produce near failure.

**4. Rep boundaries.**
- Between two neighbouring peaks, the boundary is the **lowest point** of $e$ between them (the moment the
  dumbbell is at the bottom).
- Before the first peak: go back up to half a typical rep period and take the last moment when $e$ was
  below a quiet level, $lo + 0.15\,(hi - lo)$.
- After the last peak: the same, going forward.

The result is a list of (start, peak, end) times, one per rep. For Lucas, the three normal sets give exactly
8 reps each, which matches the protocol. The sets to failure give 36, 20 and 16.

**Check it visually** in `fig_signal.png`: every shaded band should cover one rep.

### Reps from the IMU (preferred, when IMU data exists)

The pipeline order is recording → IMU SP → EMG SP: the IMU says **where** each rep is, the EMG says how
hard and how tired the muscle is **inside** it. The shared file is `ANALYSIS/imu_reps.csv`, one row per rep
per arm, with times on the shared `time_ms` clock (columns are listed in `imu_reps.py`).

- **Who writes it.** Until `IMU_SP_Lucas` writes this file itself, `imu_reps.py` makes it by running Lucas's
  own rep detection (`preprocess_recording` + `detect_repetitions`) on the **wrist** sensors. Lucas's file is
  imported, not changed. Rows already in the file (e.g. from Lucas) are kept.
- **Lucas's method.** The gyroscope's main rotation axis is the elbow's curl axis. On it, lifting gives a
  positive peak and lowering a negative one; one rep = one positive + one negative peak, with its start and
  end where the rotation crosses zero. The crossing between the two peaks is the **top of the curl** (end of
  the lifting phase).
- **Two additions in `imu_reps.py`.**
  1. *Setup movements.* Picking up or putting down the dumbbell is also detected as a rep. A full curl turns
     the forearm about 110–165° up and the same down; those movements mostly turn less than 60°. Reps whose
     total rotation is below half the recording's median are dropped (DEMO). Partial reps near failure
     (70–100° up) are kept.
  2. *Lifting direction (gravity check).* Lucas's code takes the direction of the first movement in the
     file as "lifting". If the file starts with another movement, lifting and lowering are swapped. The arm
     hangs down at the start of the recording and at the start of every real rep, so rep starts must be
     closer to that orientation (accelerometer) than the tops of the curl; if not, the direction is reversed.
- **Matching the EMG.** Each arm has its own IMU, so each arm gets its own rep window. Left and right reps are
  paired by time overlap (both arms curl together). A rep without a partner on the other arm is left out.
- **Fallback.** No IMU file, no `time_ms` column, or fewer than 3 paired reps → the EMG rep detection above.
  `rep_source` in each set says which one was used.

**What the IMU adds per arm and per set** (`sets[i].imu`), first vs last reps, like the EMG measures:

| Measure | What it is | Meaning |
|---|---|---|
| `velocity_loss_pct` | drop in mean wrist rotation speed while lifting | fatigue (Sánchez-Medina & González-Badillo 2011) |
| `rom_loss_pct` | drop in forearm rotation while lifting = range of motion | fatigue: shorter reps near failure |
| `lift_duration_change_pct` | change in lifting time | fatigue: slower reps |

In the summary, `movement.faster_slowing_side` is the arm that lost more lifting speed: at least 5
percentage points more on average (DEMO) and in most sets to failure. The takeaways say when the muscle
signal and the lifting speed agree on which arm tired faster.

For the maynard session, the IMU reps give exactly 8 / 8 / 8 in the normal sets and 22 and 16 in the sets
to failure, on both arms.

---

## 7. Step 5: Features of one rep

`analyse_rep()` gets the filtered signal of **one rep** for both arms, plus the MVC values. It does not need
the rest of the recording, so the same function can later run **live**, one rep at a time.

For each arm it computes the following.

### RMS and %MVC

The RMS over the whole rep (start to end), and that value as %MVC (§5). It includes both lifting and
lowering, so it is the average activation of the rep, not its peak.

### Power spectrum (Welch's method)

To get the frequency content, we estimate the **power spectral density** $P(f)$: how much signal power
there is at each frequency. Welch's method:

1. cuts the rep into windows of 256 samples (0.256 s), overlapping by half
2. multiplies each window by a Hann window (a smooth taper, so the cut edges do not create fake
   frequencies)
3. takes the Fourier transform of each window and squares its magnitude
4. averages over all windows

Averaging makes the estimate much less noisy than one Fourier transform of the whole rep. The price is
frequency resolution: $\Delta f = f_s / 256 = 1000/256 \approx 3.9$ Hz between spectrum points. Only
20–450 Hz is kept.

### Median frequency (MDF)

The frequency that splits the spectrum into two halves of equal power:

$$
\int_{20}^{f_{\text{med}}} P(f)\,df \;=\; \int_{f_{\text{med}}}^{450} P(f)\,df \;=\; \tfrac{1}{2}\int_{20}^{450} P(f)\,df
$$

In the code: add up the power from low to high frequency (cumulative sum), then find where it reaches half
the total. Because the spectrum points are 3.9 Hz apart, we **linearly interpolate** between them. Without
this, the MDF could only take values in 3.9 Hz steps and small changes would be invisible.

The median frequency is used rather than the mean frequency because it is less affected by noise in the
high frequencies. Lucas's MDF at the start of a set is about 60–70 Hz, which is typical for biceps.

### FInsm5: Dimitrov's spectral fatigue index

$$
\text{FI}_{nsm5} = \frac{\int f^{-1}\,P(f)\,df}{\int f^{5}\,P(f)\,df}
$$

The numerator weights low frequencies (via $1/f$) and the denominator weights high frequencies very
strongly (via $f^5$). When the spectrum shifts down with fatigue, the numerator grows and the denominator
shrinks, so the index **rises** much faster than the MDF falls. Dimitrov et al. (2006) and González-Izal
et al. (2012) found it more sensitive than MDF in dynamic exercise. It is noisier too, so we store it in
`results.json` but do not use it for any message to the user.

### Symmetry index (per rep, both arms)

See §9.

---

## 8. Step 6: Fatigue over a set

`analyse_set()` runs `analyse_rep()` on every rep. It then compares the **start** of the set with the
**end**.

### Start vs end

"Start" is the mean of the first $n$ reps and "end" the mean of the last $n$ reps, with
$n = \min(3, \lfloor N_{reps}/3 \rfloor)$. Averaging 3 reps evens out the rep-to-rep noise. The $N/3$ limit
stops start and end from overlapping in short sets.

$$
\Delta\% = 100 \cdot \frac{\text{end} - \text{start}}{\text{start}}
$$

This is computed for:

| Measure | Fatigue shows as | Lucas, set to failure 1 (left / right) |
|---|---|---|
| MDF change (`mdf_change_pct`) | negative | −15.9 % / −23.8 % |
| RMS %MVC change (`rms_change_pct`) | positive | +8.7 % / +33.9 % |
| FInsm5 change (`finsm5_change_pct`) | positive | stored only |

### Slope

A straight line fitted (least squares) through MDF per rep, expressed as % of the start value, against rep
number. The slope is in **% per rep**. It uses every rep, not just the first and last three, so it is a
second, more stable view of the trend.

### Fatigue onset

"From which rep did the signal clearly slow down?"

1. Express MDF per rep as % of the start (first 3 reps).
2. Smooth it with a 3-rep moving average. The ends are padded with the edge value, so the last rep is not
   pulled towards zero.
3. Mark reps where the smoothed value is **below 90 %** (a 10 % drop).
4. The onset is the first rep (after the first 3) that is marked **and** from which at least **80 %** of
   the remaining reps are also marked. The 80 % rule stops one bad rep from counting as the onset.

This needs at least 8 reps. Lucas, set to failure 1: right arm from rep 5, left arm only from rep 35.

### Fatigue level per arm

| MDF drop | Level |
|---|---|
| ≥ 10 % | `clear` |
| 5–10 % | `mild` |
| < 5 % | `none` |

`confirmed_by_amplitude` is true when there is a level **and** the RMS rose by at least 10 %, which is the
"frequency down + amplitude up" pattern from §2.

Sets with fewer than **10 reps** get `not_assessed`. With 8 reps, "start" and "end" are averages of only 2
reps each, which is too noisy for a verdict. The numbers are still stored.

### Tempo

- **Time under tension**: total duration of all reps
- **Mean rep duration**
- **Rep duration change**: same start-vs-end formula. Reps usually get slower near failure (Lucas, set 1:
  3.2 s per rep on average; set 3: 4.5 s).

### Why the headline uses the first set to failure

Sets to failure 2 and 3 start only 2 minutes after the previous one, so the muscle is already tired at rep
1. Their "start" is not a fresh baseline, and their drop looks smaller. You can see this in Lucas's data:
the left MDF drop is 16 %, then 12 %, then 1 %. The first set is the only clean fresh-to-failure
comparison, so the summary and the app use that one.

---

## 9. Step 7: Left–right imbalance

### Symmetry index (SI)

Per rep, with $R$ and $L$ the RMS of each arm as %MVC:

$$
\text{SI} = 100 \cdot \frac{R - L}{(R + L)/2}
$$

- **SI = 0**: both arms work equally hard relative to their own maximum.
- **SI > 0**: the right arm works harder. **SI < 0**: the left arm works harder.
- Dividing by the mean of the two makes it a relative difference, so it means the same at low and high
  effort.

**Example**, Lucas, rep 1 of set to failure 1: left 82 %MVC, right 51 %MVC.
$\text{SI} = 100 \cdot (51 - 82) / 66.5 \approx -47\,\%$, so the left arm worked much harder in that rep.

### Why "works harder" may mean "weaker"

Both arms lift the same 5 kg. If one arm needs a larger share of *its own* maximum to do that, it has less
reserve: it is likely the weaker arm. This is why `weaker_side` in the app block is the arm that works
harder. It is an indication, not proof. A strength test (dynamometer) would be needed to be sure, and
electrode placement can also play a role (§14).

### Per set and per session

- Per set: mean SI over all reps, plus SI at the start and the end (first and last $n$ reps, as in §8).
- Per session: mean SI over **all reps of all sets**.

| |SI| | Level |
|---|---|
| < 10 % | `balanced` |
| 10–20 % | `watch` |
| ≥ 20 % | `notable` |

Lucas: mean SI = −22 %, so `notable` on the left. This holds in all 6 sets (−17 % to −36 %).

### Does the gap grow with fatigue?

For each set to failure: $|\text{SI}_{\text{end}}| - |\text{SI}_{\text{start}}|$, then averaged. If it is
at least 5 percentage points, the takeaway says the difference grew as the person got tired. For Lucas it is
−5, so it did not grow.

### Which arm tires faster?

For each set to failure, compare the MDF drop of the two arms. An arm is named only when **both** of these
are true:

1. the mean difference over all sets to failure is at least **3 percentage points**
2. the **same arm** dropped more in most of the sets

For Lucas, the right arm dropped more in set 1 but the left arm in sets 2 and 3. The second condition fails,
so no arm is named. One set on its own is not enough evidence.

---

## 10. Step 8: Signal quality checks

Using the rest recording and the MVCs:

| Check | How | Warning when | Lucas (left / right) |
|---|---|---|---|
| Noise at rest | RMS of the filtered rest signal | — | 2.4 µV / 2.0 µV |
| Signal-to-noise ratio | $\text{SNR}_{dB} = 20 \log_{10}(\text{RMS}_{\text{MVC}} / \text{RMS}_{\text{rest}})$ | < 20 dB | 47 dB / 49 dB |
| Mains interference | power at 48–52 Hz ÷ power at 20–450 Hz, on the *unfiltered* rest signal | stored only | 1.3 % / 2.1 % |
| Clipping | % of samples at ±1.49 mV | > 1 % in a set | set to failure 2, left: 1.1 % |
| MVC exceeded | highest rep RMS above 100 %MVC | any | 103 % |

**SNR in decibels:** 20 dB means the MVC signal is 10× the noise (in amplitude). 40 dB means 100×, and
47 dB means about 220×. Lucas's signal is very clean.

**MVC exceeded:** in a dynamic curl, an arm should not normally activate more than in a maximal effort. If
a rep goes above 100 %, the MVC test was most likely **not a true maximum**. Most people hold back a little
in an isometric pull. All %MVC values are then "relative to that MVC test", and the warning says so.

---

## 11. Step 9: Session summary, takeaways and the app block

### `summary`

The session-level numbers: MVC per arm, reps per set, overall asymmetry, fatigue headline (from the first
set to failure), per-set MDF drops, faster-fatiguing arm, asymmetry growth and quality.

### `takeaways`: plain language for the user

`build_takeaways()` turns the summary into sentences, one per topic, only when there is something to say:

1. Reps per set to failure, plus a recovery note if the last set reached less than 80 % of the reps of the
   first.
2. Fatigue in the first set: how much the signal slowed, per arm.
3. Which rep fatigue started from.
4. Whether one arm tired faster (§9).
5. Balance: "worked evenly", or "your X arm worked N % harder… often means it is the weaker one".
6. Whether the difference grew as the person got tired.

"Median frequency" is written as "the muscle signal slowed down", which is the same idea in everyday words.

### `app`: the backend contract

Same keys as the placeholder in `processing.py`, so the backend and app can switch to real data without
changes:

| Key | Value |
|---|---|
| `session_id` | the session folder name |
| `main_set`, `duration_s` | the set the values below come from (the first set to failure) and its length |
| `reps.left`, `reps.right` | reps in that set: per arm from the IMU, else the EMG count for both |
| `fatigue.<side>.emg_median_freq_change_percent` | MDF change in that set |
| `fatigue.<side>.fatigue_index` | $\min(100, \max(0,\ -5 \cdot \text{MDF change}))$, so 0 = no drop, 100 = a drop of 20 % or more (our own scale) |
| `fatigue.<side>.velocity_loss_percent` | IMU lifting-speed loss in that set (`null` without IMU) |
| `imbalance.emg_rms_percent` | $\lvert$mean SI$\rvert$ over the session |
| `imbalance.weaker_side` | the arm that works harder (only if $\lvert$SI$\rvert$ ≥ 10 %) |
| `imbalance.range_of_motion_percent` | $\lvert$left–right difference$\rvert$ in IMU range of motion, in that set (`null` without IMU) |

The backend returns the whole `results.json` on `POST /api/analyse` and `GET /api/results/<session_id>`;
this block is `results.app`, and the figures are linked as `/api/files/<session_id>/ANALYSIS/<figure>`.

---

## 12. The figures

Left arm is **blue** and right arm is **orange** in every figure.

| File | Shows | How to read it |
|---|---|---|
| `fig_signal.png` | Muscle activity (%MVC) of both arms during set to failure 1, with each detected rep shaded and numbered | Check that each band covers one rep. Peaks above 100 % are the "MVC exceeded" issue (§10). |
| `fig_fatigue.png` | Top: MDF per rep as % of the first 3 reps. Bottom: effort per rep (%MVC). One column per set to failure. | Fatigue = top line going down while bottom line goes up. ▼ marks the onset. Dotted line = 10 % drop. |
| `fig_asymmetry.png` | SI per rep, one panel per set | Bar down (blue) = left worked harder; up (orange) = right. Grey band = ±10 % (balanced). |
| `fig_sets.png` | Reps per set, and average effort per arm per set | Falling reps across the sets to failure = incomplete recovery. Blue taller than orange = left works harder. |

---

## 13. All thresholds in one place

Values marked **DEMO** are our own choices, not values from the literature. They are constants at the top of
`emg_pipeline.py` and can be changed there.

| Constant | Value | Used for | Source |
|---|---|---|---|
| `BAND_HZ` | 20–450 Hz | band-pass | standard for surface EMG |
| notch | 50 Hz, Q = 30 | mains | EU grid |
| `MVC_WINDOW_S` | 0.5 s | moving RMS for MVC | common practice |
| `N_REF_REPS` | 3 | reps averaged for start / end | DEMO |
| rep spacing | ≥ 2.0 s | rep detection | DEMO, from ~3 s per rep |
| `FATIGUE_CLEAR_PCT` / `MILD` | 10 % / 5 % | fatigue level | DEMO |
| `ONSET_DROP_PCT` | 10 % | fatigue onset | DEMO |
| `AMPLITUDE_RISE_PCT` | 10 % | amplitude confirms fatigue | DEMO |
| `MIN_REPS_FOR_FATIGUE` | 10 | minimum reps for a verdict | DEMO |
| `ASYM_WATCH_PCT` / `NOTABLE` | 10 % / 20 % | imbalance level | DEMO; papers use ~5–15 % |
| `FATIGUE_ASYM_PP` | 3 points | which arm tires faster | DEMO |
| `CLIP_MV` | 1.49 mV | clipping | sensor range ±1.5 mV |
| SNR warning | 20 dB | quality | DEMO |

---

## 14. Limitations

- **MVC probably not maximal.** Lucas's reps reached 103 % of it. %MVC is relative to his test, not to his
  true maximum. Better MVC instructions (strong verbal encouragement, a fixed strap to pull against) would
  help.
- **Dynamic contractions.** Changes in force and joint angle within a rep also change the spectrum. We
  compare like with like (whole reps, same movement), but rep-to-rep noise in the MDF is large (see the dots
  in `fig_fatigue.png`).
- **Rep counts come from EMG.** They are good for these recordings, but the IMU (Lucas's part) should become
  the reference for counting reps and splitting lifting from lowering.
- **Whole reps, not phases.** Lifting (concentric) and lowering (eccentric) have different EMG. Splitting
  them needs the IMU and would make the fatigue measures cleaner.
- **Imbalance vs electrodes.** If the electrodes sit differently on the two arms, the arms record different
  amplitudes. Normalising to each arm's MVC removes most of this, because the same electrodes record the MVC
  and the reps, but not all of it.
- **"Works harder" ≠ proven "weaker".** That would need a force measurement.
- **One participant.** All thresholds were set while looking at Lucas's data. They need checking on more
  people, or on a public dataset (Cerqueira et al. 2024).

---

## 15. Where to find things in the code

| What | Function in `emg_pipeline.py` |
|---|---|
| find files, read labels | `find_recordings()`, `classify()` |
| load, clipping | `load_recording()` |
| filters | `preprocess()` |
| envelope, RMS, moving RMS | `envelope()`, `rms()`, `moving_rms()` |
| MDF, FInsm5 | `spectrum_features()` |
| 50 Hz share | `line_noise_share()` |
| reps | `detect_reps()` |
| one rep | `analyse_rep()` |
| one set | `analyse_set()`, `_pct_change()`, `_onset_rep()`, `_fatigue_level()` |
| session | `analyse_baseline()`, `_summarise()` |
| text and app block | `build_takeaways()`, `app_summary()` |
| figures | `emg_figures.py` → `make_all()` |

---

## 16. References

- Cifrek M., Medved V., Tonković S., Ostojić S. (2009). Surface EMG based muscle fatigue evaluation in
  biomechanics. *Clinical Biomechanics* 24(4), 327–340.
- Besomi M. et al. (2020). Consensus for experimental design in electromyography (CEDE) project: Amplitude
  normalization matrix. *J Electromyogr Kinesiol* 53, 102438.
- De Luca C.J., Gilmore L.D., Kuznetsov M., Roy S.H. (2010). Filtering the surface EMG signal: Movement
  artifact and baseline noise contamination. *J Biomechanics* 43(8), 1573–1579.
- Dimitrov G.V. et al. (2006). Muscle fatigue during dynamic contractions assessed by new spectral indices.
  *Med Sci Sports Exerc* 38(11), 1971–1979.
- González-Izal M. et al. (2012). Electromyographic models to assess muscle fatigue. *J Electromyogr
  Kinesiol* 22(4), 501–512.
- Potvin J.R. (1997). Effects of muscle kinematics on surface EMG amplitude and frequency during fatiguing
  dynamic contractions. *J Appl Physiol* 82(1), 144–151.
- Luttmann A., Jäger M., Laurig W. (2000). Electromyographical indication of muscular fatigue in
  occupational field studies. *Int J Industrial Ergonomics* 25(6), 645–660. (JASA method)
- Konrad P. (Noraxon). *The ABC of EMG*: a practical introduction to kinesiological electromyography.
- Cerqueira et al. (2024). A comprehensive dataset of surface electromyography and self-perceived
  fatigue levels for muscle fatigue analysis. *Sensors* 24(24), 8081.
- Thomas J., Wahlström J. (2025). Estimation of resistance training RPE using inertial sensors and
  electromyography. arXiv:2510.03197.
