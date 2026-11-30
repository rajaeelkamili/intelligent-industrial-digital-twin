"""Drift monitoring: feature drift (PSI) and prediction drift."""

import numpy as np


def psi(expected, actual, bins=10):
    expected = np.asarray(expected, dtype=float)
    actual = np.asarray(actual, dtype=float)
    if len(expected) == 0 or len(actual) == 0:
        return 0.0
    quantiles = np.linspace(0, 100, bins + 1)
    breakpoints = np.percentile(expected, quantiles)
    expected_counts = np.histogram(expected, bins=breakpoints)[0] + 1e-6
    actual_counts = np.histogram(actual, bins=breakpoints)[0] + 1e-6
    expected_pct = expected_counts / expected_counts.sum()
    actual_pct = actual_counts / actual_counts.sum()
    return float(np.sum((actual_pct - expected_pct) * np.log(actual_pct / expected_pct)))


class DriftMonitor:
    def __init__(self):
        self.baseline = None

    def set_baseline(self, features):
        self.baseline = np.asarray(features, dtype=float)

    def check(self, features):
        if self.baseline is None:
            return {"status": "no_baseline", "psi": 0.0}
        p = psi(self.baseline.flatten(), np.asarray(features, dtype=float).flatten())
        status = "ok" if p < 0.1 else ("warning" if p < 0.25 else "drift")
        return {"psi": round(p, 4), "status": status}
