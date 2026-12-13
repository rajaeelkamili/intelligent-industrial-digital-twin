"""Synthetic industrial telemetry generator."""

import random
import math
import time


EQUIPMENT = ["Pump-A", "Turbine-B", "Compressor-C", "Generator-D"]

BASELINES = {
    "Pump-A": {"temperature": 62.0, "vibration": 2.1, "pressure": 4.2, "energy": 12.5},
    "Turbine-B": {"temperature": 71.0, "vibration": 3.4, "pressure": 6.8, "energy": 28.0},
    "Compressor-C": {"temperature": 58.0, "vibration": 2.8, "pressure": 5.5, "energy": 18.0},
    "Generator-D": {"temperature": 66.0, "vibration": 1.9, "pressure": 3.9, "energy": 35.0},
}


class TelemetryGenerator:
    def __init__(self):
        self.state = {e: dict(BASELINES[e]) for e in EQUIPMENT}
        self.degradation = {e: 0.0 for e in EQUIPMENT}
        self.anomaly_flags = {e: False for e in EQUIPMENT}
        self.rng = random.Random(42)

    def tick(self):
        out = {}
        for e in EQUIPMENT:
            b = BASELINES[e]
            s = self.state[e]
            # drift + noise
            s["temperature"] += (b["temperature"] - s["temperature"]) * 0.05 + self.rng.uniform(-0.6, 0.6)
            s["vibration"] += (b["vibration"] - s["vibration"]) * 0.05 + self.rng.uniform(-0.05, 0.05)
            s["pressure"] += (b["pressure"] - s["pressure"]) * 0.05 + self.rng.uniform(-0.05, 0.05)
            s["energy"] += (b["energy"] - s["energy"]) * 0.05 + self.rng.uniform(-0.3, 0.3)

            # slow degradation
            self.degradation[e] = min(1.0, self.degradation[e] + self.rng.uniform(0.0, 0.002))
            s["temperature"] += self.degradation[e] * 4.0
            s["vibration"] += self.degradation[e] * 0.6

            # random anomaly injection
            if self.rng.random() < 0.015:
                self.anomaly_flags[e] = True
                s["temperature"] += self.rng.uniform(8, 15)
                s["vibration"] += self.rng.uniform(1.5, 3.0)
            else:
                if self.anomaly_flags[e] and self.rng.random() < 0.3:
                    self.anomaly_flags[e] = False

            out[e] = {
                "equipment_id": e,
                "temperature": round(s["temperature"], 2),
                "vibration": round(s["vibration"], 3),
                "pressure": round(s["pressure"], 3),
                "energy": round(s["energy"], 2),
                "timestamp": time.time(),
                "anomaly_injected": self.anomaly_flags[e],
                "degradation": round(self.degradation[e], 4),
            }
        return out

    def reset(self):
        self.state = {e: dict(BASELINES[e]) for e in EQUIPMENT}
        self.degradation = {e: 0.0 for e in EQUIPMENT}
        self.anomaly_flags = {e: False for e in EQUIPMENT}
