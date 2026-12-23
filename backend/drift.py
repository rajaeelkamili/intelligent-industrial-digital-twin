"""Drift monitoring with the population stability index (PSI).

Each asset and each signal is compared with its own healthy distribution, over
a window of recent readings. Alert thresholds are calibrated on held-out healthy
windows, because consecutive readings are correlated and the usual 0.1 / 0.25
rules of thumb would raise constant false alarms.
"""

from collections import deque

import numpy as np

SIGNALS = ("temperature", "vibration", "pressure", "energy")


def psi(expected, actual, bins=4):
    """PSI of one signal. Bins are quantiles of ``expected``, open at both ends."""
    expected = np.asarray(expected, dtype=float)
    actual = np.asarray(actual, dtype=float)
    if len(expected) == 0 or len(actual) == 0:
        return 0.0
    edges = np.percentile(expected, np.linspace(0, 100, bins + 1)[1:-1])
    # half a count per bin keeps the logarithm finite when a bin is empty
    expected_counts = np.bincount(np.searchsorted(edges, expected), minlength=bins) + 0.5
    actual_counts = np.bincount(np.searchsorted(edges, actual), minlength=bins) + 0.5
    expected_pct = expected_counts / expected_counts.sum()
    actual_pct = actual_counts / actual_counts.sum()
    return float(np.sum((actual_pct - expected_pct) * np.log(actual_pct / expected_pct)))


def _row(reading):
    return [reading[s] for s in SIGNALS]


class DriftMonitor:
    def __init__(self, window=240):
        self.window = window
        self.baseline = {}
        self.recent = {}
        self.warning_at = None
        self.drift_at = None

    def fit(self, baseline_readings, calibration_readings, step=30):
        """Both arguments map an asset to a list of healthy readings."""
        self.baseline = {e: np.array([_row(r) for r in rs]) for e, rs in baseline_readings.items()}
        self.reset()
        calibration = {e: np.array([_row(r) for r in rs]) for e, rs in calibration_readings.items()}
        length = min(len(rows) for rows in calibration.values())
        scores = [
            self._worst({e: rows[i : i + self.window] for e, rows in calibration.items()})["psi"]
            for i in range(0, length - self.window + 1, step)
        ]
        self.warning_at = float(np.quantile(scores, 0.99))
        self.drift_at = float(max(scores))

    def update(self, equipment_id, reading):
        if equipment_id in self.recent and all(reading.get(s) is not None for s in SIGNALS):
            self.recent[equipment_id].append(_row(reading))

    def forget(self, equipment_id):
        """Start collecting again for one asset, after a repair for instance."""
        if equipment_id in self.recent:
            self.recent[equipment_id].clear()

    def reset(self):
        self.recent = {e: deque(maxlen=self.window) for e in self.baseline}

    def _worst(self, windows):
        worst = {"psi": 0.0, "equipment_id": None, "signal": None}
        for e, rows in windows.items():
            rows = np.asarray(rows, dtype=float)
            for i, signal in enumerate(SIGNALS):
                value = psi(self.baseline[e][:, i], rows[:, i])
                if value > worst["psi"]:
                    worst = {"psi": value, "equipment_id": e, "signal": signal}
        return worst

    def check(self):
        if not self.baseline:
            return {"status": "no_baseline", "psi": 0.0}
        collected = min(len(rows) for rows in self.recent.values())
        if collected < self.window:
            return {"status": "collecting", "psi": 0.0, "collected": collected, "window": self.window}
        worst = self._worst(self.recent)
        if worst["psi"] > self.drift_at:
            status = "drift"
        elif worst["psi"] > self.warning_at:
            status = "warning"
        else:
            status = "ok"
        return {**worst, "psi": round(worst["psi"], 4), "status": status}
