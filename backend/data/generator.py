"""Synthetic industrial telemetry generator.

Telemetry is simulated and every reading carries ``simulated: true``. An
optional fault rate injects controlled data-quality defects (missing values,
duplicated timestamps, out-of-range spikes) so the quality and imputation
pipelines can be exercised without pretending the data is real.
"""

import random
import time


EQUIPMENT = ["Pump-A", "Turbine-B", "Compressor-C", "Generator-D"]

BASELINES = {
    "Pump-A": {"temperature": 62.0, "vibration": 2.1, "pressure": 4.2, "energy": 12.5},
    "Turbine-B": {"temperature": 71.0, "vibration": 3.4, "pressure": 6.8, "energy": 28.0},
    "Compressor-C": {"temperature": 58.0, "vibration": 2.8, "pressure": 5.5, "energy": 18.0},
    "Generator-D": {"temperature": 66.0, "vibration": 1.9, "pressure": 3.9, "energy": 35.0},
}

# Operating limits: beyond them, an asset is considered failed.
TEMPERATURE_LIMIT = 78.0
VIBRATION_LIMIT = 4.0

# Simulator physics, shared with the vectorised version in ``backend/data/lives.py``.
PULL = 0.05  # share of the gap to the baseline closed at each tick
NOISE = {"temperature": 0.6, "vibration": 0.05, "pressure": 0.05, "energy": 0.3}
WEAR_EFFECT = {"temperature": 4.0, "vibration": 0.6}  # added at each tick, times the wear
TRANSIENT = {"temperature": (8.0, 15.0), "vibration": (1.5, 3.0)}
ANOMALY_RATE = 0.015
WEAR_RATE = 0.0002

# Known only to the simulator. A real plant never sends these, so no model may read them.
GROUND_TRUTH = ("degradation", "anomaly_injected")


class TelemetryGenerator:
    def __init__(self, fault_rate=0.0, seed=42, anomaly_rate=ANOMALY_RATE, wear_rate=WEAR_RATE):
        """``wear_rate`` is the largest degradation step per tick; 0 keeps assets healthy."""
        self.anomaly_rate = anomaly_rate
        self.wear_rate = wear_rate
        self.fault_rate = max(0.0, min(1.0, float(fault_rate)))
        self.state = {e: dict(BASELINES[e]) for e in EQUIPMENT}
        self.degradation = {e: 0.0 for e in EQUIPMENT}
        self.anomaly_flags = {e: False for e in EQUIPMENT}
        self.last_ts = {e: None for e in EQUIPMENT}
        self.rng = random.Random(seed)

    def set_fault_rate(self, rate):
        self.fault_rate = max(0.0, min(1.0, float(rate)))
        return self.fault_rate

    def tick(self):
        out = {}
        for e in EQUIPMENT:
            b = BASELINES[e]
            s = self.state[e]
            # drift + noise
            for signal, noise in NOISE.items():
                s[signal] += (b[signal] - s[signal]) * PULL + self.rng.uniform(-noise, noise)

            # slow degradation
            self.degradation[e] = min(1.0, self.degradation[e] + self.rng.uniform(0.0, self.wear_rate))
            for signal, effect in WEAR_EFFECT.items():
                s[signal] += self.degradation[e] * effect

            # random anomaly injection
            if self.rng.random() < self.anomaly_rate:
                self.anomaly_flags[e] = True
                for signal, (low, high) in TRANSIENT.items():
                    s[signal] += self.rng.uniform(low, high)
            else:
                if self.anomaly_flags[e] and self.rng.random() < 0.3:
                    self.anomaly_flags[e] = False

            ts = time.time()
            reading = {
                "equipment_id": e,
                "temperature": round(s["temperature"], 2),
                "vibration": round(s["vibration"], 3),
                "pressure": round(s["pressure"], 3),
                "energy": round(s["energy"], 2),
                "timestamp": ts,
                "anomaly_injected": self.anomaly_flags[e],
                "degradation": round(self.degradation[e], 4),
                "simulated": True,
            }

            if self.fault_rate > 0 and self.rng.random() < self.fault_rate:
                reading = self._inject_quality_fault(reading, e)
            self.last_ts[e] = reading["timestamp"]
            out[e] = reading
        return out

    def _inject_quality_fault(self, reading, equipment_id):
        kind = self.rng.choice(["missing", "duplicate_ts", "out_of_range"])
        if kind == "missing":
            field = self.rng.choice(["temperature", "vibration", "pressure", "energy"])
            reading[field] = None
            reading["quality_fault"] = f"missing:{field}"
        elif kind == "duplicate_ts" and self.last_ts.get(equipment_id) is not None:
            reading["timestamp"] = self.last_ts[equipment_id]
            reading["quality_fault"] = "duplicate_timestamp"
        else:
            field = self.rng.choice(["temperature", "vibration"])
            reading[field] = round(reading[field] * 8 + 50, 3)
            reading["quality_fault"] = f"out_of_range:{field}"
        return reading

    def repair(self, equipment_id):
        """Maintenance: the machine starts a new life."""
        self.state[equipment_id] = dict(BASELINES[equipment_id])
        self.degradation[equipment_id] = 0.0
        self.anomaly_flags[equipment_id] = False

    def reset(self):
        self.state = {e: dict(BASELINES[e]) for e in EQUIPMENT}
        self.degradation = {e: 0.0 for e in EQUIPMENT}
        self.anomaly_flags = {e: False for e in EQUIPMENT}
        self.last_ts = {e: None for e in EQUIPMENT}


def healthy_readings(seed, ticks):
    """Wear-free telemetry, including the usual transient anomalies, for each asset."""
    gen = TelemetryGenerator(seed=seed, wear_rate=0.0)
    out = {e: [] for e in EQUIPMENT}
    for _ in range(ticks):
        for e, reading in gen.tick().items():
            out[e].append(reading)
    return out
