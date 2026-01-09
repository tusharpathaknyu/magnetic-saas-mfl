# State Labels - Define Your Test Conditions

## Test Target

**Device:** ___________________________________ (e.g., MacBook Pro 96W USB-C charger)

**Cable Type:** ________________________________ (e.g., USB-C to USB-C, 2m)

**Sensor Position:** ___________________________ (e.g., 5mm from brick, flat face toward cable)

---

## Load States

Fill in the table below for your specific test setup:

| state_id | state_name | how_to_trigger | expected_duration | notes |
|----------|------------|----------------|-------------------|-------|
| idle | Idle | Screen on, no apps running | 2 min | Baseline state |
| medium | Medium | | 2 min | |
| high | High | | 2 min | |
| transition | Transition | | 20 sec | Optional |

### Suggested Triggers by Device Type

**Laptop Charger:**
- **Idle:** Screen on, no apps, battery >80%
- **Medium:** YouTube 1080p video, normal brightness
- **High:** Run `yes > /dev/null` in multiple terminals, or compile a large project

**Phone Charger:**
- **Idle:** Screen off, phone at 100%
- **Medium:** Screen on, video playback
- **High:** Gaming while charging

---

## Sensor Placement Notes

Sketch or describe your sensor placement:

```
┌─────────────────┐
│   Power Brick   │
│                 │
│   [===CABLE===] ← Sensor here (X mm from brick)
│                 │
└─────────────────┘
```

**Distance from cable:** _____ mm

**Orientation:** □ Flat face toward cable  □ 90° rotated  □ Other: _______

**Signal quality observations:**
- Best position found: _______________________
- Peak-to-peak at idle: _____ ADC counts
- Peak-to-peak at high load: _____ ADC counts

---

## Data Collection Log

| Date | State | Duration | Filename | Notes |
|------|-------|----------|----------|-------|
| | | | | |
| | | | | |
| | | | | |
| | | | | |
| | | | | |

