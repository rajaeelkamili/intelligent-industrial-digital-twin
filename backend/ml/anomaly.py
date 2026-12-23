"""Anomaly detection: one detector per machine.

A reading is compared with the recent level of the same machine, not with a
global idea of "normal": 71 °C is an ordinary turbine and an overheated
compressor. Slow wear moves the recent level along with it, so it is left to
the remaining-life model, and this detector answers one question only: did
something change suddenly?
"""

import numpy as np

from backend.data.lives import SIGNALS, simulate

REFERENCE_WINDOW = 150  # readings that define the recent level
MIN_REFERENCE = 30  # below that, the healthy level of the machine is used
FALSE_ALARM_RATE = 0.002  # share of healthy readings allowed above the threshold


def usual_level(rows):
    """Middle of the tightest half of the readings, signal by signal.

    After a disturbance, up to half of the recent readings are shifted. A mean or
    a median would move with them, and the return to normal would look abnormal.
    """
    ordered = np.sort(rows, axis=0)
    half = len(rows) // 2 + 1
    start = np.argmin(ordered[half - 1 :] - ordered[: len(rows) - half + 1], axis=0)
    return np.array([ordered[s : s + half, i].mean() for i, s in enumerate(start)])


def _calm_deviations(run, lives):
    """Deviations of the readings that no transient anomaly disturbs."""
    calm = np.abs(run.disturbance / run.disturbance.std(axis=(0, 1)).clip(1e-9)).max(axis=2) < 0.05
    return np.array([
        run.readings[t, i] - usual_level(run.readings[t - REFERENCE_WINDOW : t, i])
        for i in lives
        for t in range(REFERENCE_WINDOW, len(run.readings))
        if calm[t, i]
    ])


class AnomalyDetector:
    def fit(self, equipment_id, seed=0):
        # healthy machine, with its usual passing disturbances
        run = simulate(equipment_id, 40, 600, seed, wear_rate=0.0)
        self.level = np.median(run.readings - run.disturbance, axis=(0, 1))
        fit = _calm_deviations(run, range(20))
        self.precision = np.linalg.inv(np.cov(fit.T))
        self.spread = fit.std(axis=0)
        self.threshold = float(
            np.quantile(self._distance(_calm_deviations(run, range(20, 40))), 1 - FALSE_ALARM_RATE)
        )
        return self

    def _distance(self, deviation):
        return np.sqrt(np.einsum("...i,ij,...j->...", deviation, self.precision, deviation))

    def score(self, reading, previous):
        """(score, signal that moved the most). A score above 1 is an anomaly."""
        previous = np.asarray(previous, dtype=float)[-REFERENCE_WINDOW:]
        level = usual_level(previous) if len(previous) >= MIN_REFERENCE else self.level
        deviation = np.asarray(reading, dtype=float) - level
        driver = SIGNALS[int(np.argmax(np.abs(deviation) / self.spread))]
        return float(self._distance(deviation) / self.threshold), driver
