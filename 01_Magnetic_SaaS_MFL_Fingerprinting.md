# Project 1 Roadmap — Magnetic SaaS (MFL Fingerprinting) — Home Build

## Goal (what you’re building)
Build a **non-contact magnetic “stethoscope”** that clips near a power cable / power brick and streams a time-series “magnetic fingerprint” to your laptop. You’ll use it to:
- Establish a **baseline signature** for a device under multiple load states.
- Detect **anomalies / signature drift** (first as “different load state,” later as “possible degradation” once you have controlled changes).

This is a **home-scale prototype** that proves the sensing + data pipeline. You are **not** expected to reproduce 2MHz power-stage physics at home; you *are* building the measurement and modeling workflow that would scale later.

## Safety rules (home first)
- **Do not open** chargers/power bricks. Only clamp/position sensors externally.
- Keep all electronics on your breadboard **far from mains contacts**. Nothing should touch exposed metal.
- Use **USB power** only for the ESP32. Never reference your circuit ground to mains.
- If anything heats, smells, or behaves oddly: **unplug immediately**.

## What you have (assumed from your orders)
- ESP32 DevKit (LAFVIN kit, ESP32‑WROOM‑32 / “ESP‑32S” style)
- SS49E / 49E linear Hall sensors (TO‑92)
- Breadboard + jumper wires + basic resistors
- 100nF capacitors for decoupling

## Minimal output you want by end of Week 1
- A Python script shows **live plots** of Hall sensor readings at ~200–1000 samples/sec.
- You can save streams to a file on your laptop (CSV/Parquet) and label them by “state.”

---

## Phase 0 — Choose a test target + load states (1–2 hours)
Pick **one** of these safe targets:
- **Mac GaN charger / USB‑C PD charger** powering your laptop
- A **phone charger** powering your phone
- A **laptop power brick** (external only)

Define at least **3 load states** (you’ll label data by state):
- **Idle**: screen on, nothing heavy
- **Medium**: video playback (YouTube / local video)
- **High**: CPU/GPU load (e.g., a benchmark, game, or compile)

Deliverable:
- A short table you’ll use for labeling:
  - `state_id`, `state_name`, `how_to_trigger`, `expected_duration`

---

## Phase 1 — Hardware setup (0.5–1 day)

### 1.1 Hall sensor basics
SS49E is an analog Hall sensor. Typical pins (flat face toward you, leads down):
- **Left**: VCC
- **Middle**: GND
- **Right**: OUT

(Always confirm with your specific listing/datasheet, but this mapping is common.)

### 1.2 Wiring (single sensor to start)
- ESP32 **3.3V** → SS49E **VCC**
- ESP32 **GND** → SS49E **GND**
- SS49E **OUT** → ESP32 ADC pin (input-only ADC pins are best, e.g. GPIO34/35/36/39 on many DevKits)
- Add **100nF capacitor** between **VCC and GND** close to the sensor (breadboard is fine).

Optional (often helps):
- Add a second capacitor **1µF–10µF** across 3.3V/GND rails on the breadboard.

### 1.3 Physical placement (the “clamp” part)
At home you can’t clamp a busbar, but you can still do MFL-style placement:
- Position the sensor **1–10 mm** from the charger cable near the brick.
- Try orientations:
  - Flat face toward cable
  - Rotate 90°
  - Move along the cable length

Deliverable:
- A photo/diagram for yourself: “best position that gives largest signal swing between states.”

---

## Phase 2 — Streaming firmware (0.5–1 day)

### 2.1 Sampling strategy (keep it realistic on ESP32)
Targets:
- **200–1000 Hz** sampling (plenty for “fingerprints” and harmonic-ish changes at home)
- Fixed sample interval (use `micros()` timing)

Data packet:
- `timestamp_us`, `adc_raw`, `adc_volts` (optional)

Transport options (choose one):
- **USB Serial (recommended)**: easiest, stable, no Wi‑Fi issues.
- **Wi‑Fi UDP**: lower latency, but more setup.

Deliverable:
- ESP32 streams a single line per sample, e.g. CSV: `t_us,raw`

---

## Phase 3 — PC streaming + live visualization (0.5–1 day)

### 3.1 Python “collector”
Build a small Python tool that:
- Opens serial port
- Parses CSV lines
- Live-plots:
  - Raw signal
  - Rolling mean/std
  - Rolling FFT magnitude (optional)
- Writes to disk on the laptop (device streams; laptop stores)

Recommended format:
- One file per run: `YYYYMMDD_HHMM_state_runN.csv`

Deliverable:
- One command to run: `python collect.py --state idle --duration 120`

---

## Phase 4 — Data collection plan (1–2 days)

### 4.1 What “good data” looks like
You want:
- Stable sensor placement
- Clear differences between states
- Minimal drift during a 2–5 minute capture

### 4.2 Capture matrix (start small)
For each state:
- 5 runs × 2 minutes each
- Short 10–20 second “transition” captures between states (useful for segmentation)

Total: ~30–40 minutes of data for a first model.

### 4.3 Labels
At home, label by:
- Separate run per state (simplest), or
- Keyboard labeling in the collector (advanced)

Deliverable:
- A dataset folder with at least:
  - `idle/`, `medium/`, `high/`
  - 3–5 files each

---

## Phase 5 — Feature extraction (1–2 days)
Start with simple, robust features:
- **Time-domain**: mean, std, RMS, peak-to-peak, crest factor
- **Frequency-domain**: band energies, spectral centroid/rolloff, top‑K peaks

Windowing:
- 1–2 second windows with 50% overlap

Deliverable:
- A `features.csv` where each row is a window with label `state`.

---

## Phase 6 — Modeling (2–4 days)

### 6.1 Baseline model (fast win)
Goal: classify **load state** from magnetic signal.
- Models: Logistic Regression / Random Forest
- Metrics: accuracy, confusion matrix, per-class F1

### 6.2 Anomaly detection (closer to “degradation”)
Train on “normal” data only and detect “weirdness.”
- Models: Isolation Forest, One-Class SVM
- Metric: false positives per hour (home-friendly)

Deliverable:
- Script/notebook that trains + evaluates + saves a model file.

---

## Phase 7 — Synthetic augmentation (home-appropriate)
You won’t simulate true 2MHz vGaN physics at home, but you can improve robustness:
- Placement jitter (shift/scale)
- Noise injection
- Mixed-workload concatenations

---

## Phase 8 — Demo dashboard (1–2 days)
- Live plot + predicted state + anomaly score
- “Calibrate baseline” button

---

## Success criteria (home version)
- **State classification**: ≥80–90% (with stable placement)
- **Anomaly detection**: flags intentional changes (move sensor / different charger) with low false positives

## Notes on “true degradation”
Real “charge trapping” labels need controlled stress + ground truth (lab). Your home goal is:
- Stable sensing
- Repeatable fingerprinting
- Robust anomaly scoring


