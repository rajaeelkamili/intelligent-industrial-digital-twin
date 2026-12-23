"""Remaining useful life (RUL), learned from simulated run-to-failure histories.

An asset reaches end of life when its smoothed temperature or vibration crosses
the operating limits that also define a failure for the classifier. One tick of
the simulator stands for one hour of wear. Random transient anomalies are left
out: they raise the failure risk of the moment, not the wear.
"""

from collections import deque

import numpy as np
from sklearn.linear_model import LinearRegression

from backend.data.generator import EQUIPMENT, TEMPERATURE_LIMIT, VIBRATION_LIMIT, TelemetryGenerator


def run_to_failure(seed, smoothing=10, max_ticks=20000):
    """Return {asset: degradation at each hour until failure} for one simulated life."""
    gen = TelemetryGenerator(seed=seed, anomaly_rate=0.0)
    recent = {e: deque(maxlen=smoothing) for e in EQUIPMENT}
    lives = {e: [] for e in EQUIPMENT}
    running = set(EQUIPMENT)
    for _ in range(max_ticks):
        tick = gen.tick()
        for e in list(running):
            r = tick[e]
            lives[e].append(r["degradation"])
            recent[e].append((r["temperature"], r["vibration"]))
            temperature = sum(t for t, _ in recent[e]) / len(recent[e])
            vibration = sum(v for _, v in recent[e]) / len(recent[e])
            if temperature > TEMPERATURE_LIMIT or vibration > VIBRATION_LIMIT:
                running.remove(e)
        if not running:
            return lives
    raise RuntimeError(f"no failure within {max_ticks} ticks for {sorted(running)}")


def _xy(life):
    x = np.array(life, dtype=float).reshape(-1, 1)
    return x, np.arange(len(life) - 1, -1, -1, dtype=float)


class RulEstimator:
    """One linear model per asset, with error margins measured on separate lives.

    Errors within one life are correlated, so the margin is the 90th percentile,
    over calibration lives, of each life's own 90th percentile error.
    """

    def __init__(self):
        self.models = {}
        self.margins = {}

    def fit(self, train_seeds=range(100, 140), calibration_seeds=range(200, 300)):
        train = [run_to_failure(s) for s in train_seeds]
        calibration = [run_to_failure(s) for s in calibration_seeds]
        for e in EQUIPMENT:
            xs, ys = zip(*(_xy(life[e]) for life in train))
            self.models[e] = LinearRegression().fit(np.concatenate(xs), np.concatenate(ys))
            errors = [np.quantile(self.errors(e, life[e]), 0.9) for life in calibration]
            self.margins[e] = float(np.quantile(errors, 0.9))
        return self

    def errors(self, equipment_id, life):
        x, y = _xy(life)
        return np.abs(self._predict(equipment_id, x) - y)

    def _predict(self, equipment_id, x):
        return np.maximum(self.models[equipment_id].predict(x), 0.0)

    def predict(self, equipment_id, degradation):
        return float(self._predict(equipment_id, np.array([[degradation]]))[0])
