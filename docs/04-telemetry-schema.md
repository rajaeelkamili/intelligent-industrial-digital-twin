# NEXUS — Telemetry & Equipment Schema

> Target schema for a real pilot. The message accepted today is simpler: see
> "Real readings over MQTT" in `08-operations.md`.

## 1. Telemetry Record (JSON)
```json
{
  "asset_id": "PUMP-001",
  "timestamp": "2026-01-01T00:00:00.000Z",
  "signals": {
    "temperature_de": 62.3,
    "temperature_nde": 58.1,
    "vibration_rms": 2.4,
    "vibration_band_high": 0.31,
    "discharge_pressure": 4.2,
    "suction_pressure": 1.1,
    "motor_current": 12.5,
    "speed_rpm": 2980,
    "flow_rate": 45.2,
    "energy_kw": 12.8,
    "oil_temp": 48.0,
    "seal_leakage": 0.02
  },
  "quality": "good",
  "source": "mqtt",
  "simulated": true
}
```

## 2. Quality States
`good`, `suspect`, `missing`, `stale`, `out_of_range`, `sensor_fault`.

## 3. Data Quality Rules
- Timestamp monotonicity per asset (reject duplicates unless newer quality).
- Range checks per signal (physical limits).
- Missing data: forward-fill up to 3 windows, then mark missing.
- Late events: accept within 5s, else route to replay buffer.
- Sensor health: stuck value, flatline, spike detection.

## 4. Equipment Ontology (YAML example)
```yaml
asset:
  id: PUMP-001
  type: centrifugal_pump
  rated:
    flow_m3h: 50
    head_m: 30
    speed_rpm: 3000
    power_kw: 15
  limits:
    temp_max_c: 85
    vibration_max_mms: 6.0
    pressure_max_bar: 8.0
  components:
    - motor
    - coupling
    - bearing_de
    - bearing_nde
    - impeller
    - mechanical_seal
    - casing
```

## 5. Derived Features
- Rolling mean/std (1m, 5m, 15m, 1h)
- Rate of change
- Cross-signal ratios (vibration/temperature, energy/flow)
- Deviation from baseline (z-score)
- Efficiency = flow*head / power
- NPSH margin
```