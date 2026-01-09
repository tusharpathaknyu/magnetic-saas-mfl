# 🧲 Magnetic SaaS - MFL Fingerprinting

A non-contact magnetic "stethoscope" that clips near a power cable and streams magnetic fingerprints to detect load states and anomalies.

## 📁 Project Structure

```
P1/
├── firmware/                    # ESP32 Arduino code
│   └── hall_sensor_streamer/
│       └── hall_sensor_streamer.ino
├── collector/                   # Python data collection
│   ├── collect.py              # Live visualization & recording
│   └── requirements.txt
├── analysis/                    # ML pipeline
│   ├── extract_features.py     # Feature extraction
│   ├── train_models.py         # Model training
│   └── models/                 # Saved models
├── dashboard/                   # Real-time monitoring
│   └── app.py                  # Streamlit dashboard
├── data/                        # Collected data (by state)
│   ├── idle/
│   ├── medium/
│   └── high/
└── docs/
    └── state_labels.md         # Your state definitions
```

## 🚀 Quick Start

### 1. Hardware Setup

**Components:**
- ESP32 DevKit (ESP32-WROOM-32)
- SS49E Hall sensor
- 100nF capacitor
- Breadboard + jumper wires

**Wiring (SS49E - flat face toward you):**
```
Left pin (VCC)   → ESP32 3.3V
Middle pin (GND) → ESP32 GND
Right pin (OUT)  → ESP32 GPIO34
```

Add 100nF capacitor between VCC and GND near the sensor.

### 2. Flash Firmware

1. Open `firmware/hall_sensor_streamer/hall_sensor_streamer.ino` in Arduino IDE
2. Select Board: "ESP32 Dev Module"
3. Select correct COM port
4. Upload

### 3. Install Python Dependencies

```bash
cd collector
pip install -r requirements.txt
```

### 4. Collect Data

```bash
# Record 2 minutes of "idle" state
python collect.py --state idle --duration 120

# Record with FFT visualization
python collect.py --state high --duration 60 --fft
```

### 5. Extract Features

```bash
cd ../analysis
python extract_features.py --input ../data --output features.csv
```

### 6. Train Models

```bash
python train_models.py --features features.csv
```

### 7. Run Dashboard

```bash
cd ../dashboard
pip install streamlit plotly
streamlit run app.py
```

## 📊 Load States (Define Your Own)

| state_id | state_name | how_to_trigger | expected_duration |
|----------|------------|----------------|-------------------|
| idle     | Idle       | Screen on, no activity | 2 min |
| medium   | Medium     | YouTube video playback | 2 min |
| high     | High       | CPU benchmark / compile | 2 min |

## 🎯 Success Criteria

- **State Classification:** ≥80-90% accuracy
- **Anomaly Detection:** Low false positives, flags sensor movement/different charger

## ⚠️ Safety Rules

- **DO NOT** open chargers or power bricks
- Keep electronics **away from mains contacts**
- Use **USB power only** for ESP32
- **Unplug immediately** if anything heats or smells odd

## 📈 Workflow

```
Phase 0: Choose test target (charger)
    ↓
Phase 1: Wire up Hall sensor + ESP32
    ↓
Phase 2: Flash streaming firmware
    ↓
Phase 3: Run Python collector
    ↓
Phase 4: Collect labeled data (3-5 runs per state)
    ↓
Phase 5: Extract features
    ↓
Phase 6: Train classifier + anomaly detector
    ↓
Phase 7: Augment data (optional)
    ↓
Phase 8: Deploy dashboard
```

## 🔧 Troubleshooting

**No serial port detected:**
- Check USB cable (data, not charge-only)
- Install CP2102/CH340 drivers

**Low signal variation:**
- Move sensor closer to cable (1-10mm)
- Try different orientations
- Position near the power brick, not mid-cable

**Noisy readings:**
- Add larger capacitor (10µF) to power rails
- Shield sensor from nearby electronics
- Use shorter wires

