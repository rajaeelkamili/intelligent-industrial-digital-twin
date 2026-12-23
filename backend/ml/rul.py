"""Remaining useful life (RUL) and failure risk, from the sensors only.

End of life is the moment wear alone pushes the temperature or the vibration
past its operating limit. The model never sees the wear itself: it only gets
what a real plant would send, a window of temperature and vibration readings,
transient anomalies included. One tick of the simulator stands for one hour.

Three separate sets of simulated lives are used: one to learn, one to measure
the error margins and calibrate the risk, one (in ``scripts/evaluate_live_models.py``)
to report the results.
"""

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression

from backend.data.generator import BASELINES, TEMPERATURE_LIMIT, VIBRATION_LIMIT, WEAR_EFFECT, PULL, WEAR_RATE
from backend.data.lives import simulate

WINDOW = 300  # hours of history used for one estimate
QUANTILES = ((300, (0.1, 0.25)), (150, (0.1, 0.25, 0.5)), (40, (0.1, 0.25)))
MIN_HISTORY = 30
STEP = 8  # one training example every 8 hours of a life
RISK_HORIZON = 72  # hours
COVERAGE = 0.9
LASTING = 100  # readings in a row past a limit before the life is considered over


def features(window, equipment_id):
    """Low quantiles of the window, which transient spikes barely move.

    ``window`` ends at the current hour and has the shape (hours, ..., 2) with
    temperature and vibration last.
    """
    window = np.asarray(window, dtype=float)[-WINDOW:]
    base = [BASELINES[equipment_id]["temperature"], BASELINES[equipment_id]["vibration"]]
    levels = [np.quantile(window[-hours:], q, axis=0) for hours, q in QUANTILES]
    return np.concatenate([row - base for level in levels for row in level], axis=-1)


def past_limit(window, needed=LASTING):
    """True when one signal stayed past its limit for the last ``needed`` readings.

    Transient spikes overlap, so a shorter run would often end a healthy life. This
    also covers what the model never learned: a signal stuck past its limit alone.
    """
    window = np.asarray(window, dtype=float)[-LASTING:]
    if len(window) < needed:
        return np.zeros(window.shape[1:-1], dtype=bool)
    return (window > [TEMPERATURE_LIMIT, VIBRATION_LIMIT]).all(axis=0).any(axis=-1)


def longest_life(equipment_id):
    """Ticks to simulate so that every life reaches its limit, with some room."""
    base = BASELINES[equipment_id]
    wear = min(
        (limit - base[signal]) * PULL / WEAR_EFFECT[signal]
        for signal, limit in (("temperature", TEMPERATURE_LIMIT), ("vibration", VIBRATION_LIMIT))
    )
    return int(1.3 * wear / (WEAR_RATE / 2))


def examples(equipment_id, lives, seed):
    """(features, past a limit, hours left, life number) along lives, until each one ends."""
    run = simulate(equipment_id, lives, longest_life(equipment_id), seed)
    if (run.end < 0).any():
        raise RuntimeError(f"{equipment_id}: a simulated life never reached its limit")
    hours = np.arange(MIN_HISTORY, len(run.readings), STEP)
    x = np.stack([features(run.readings[: t + 1, :, :2], equipment_id) for t in hours])
    over = np.stack([past_limit(run.readings[: t + 1, :, :2]) for t in hours])
    left = run.end[None, :] - hours[:, None]
    alive = left >= 0
    number = np.broadcast_to(np.arange(lives), left.shape)
    return x[alive], over[alive], left[alive].astype(float), number[alive]


class LifeModel:
    """Remaining life and 72-hour failure risk of one machine."""

    def fit(self, equipment_id, seed=0, train_lives=100, calibration_lives=100):
        self.equipment_id = equipment_id
        x, _, left, _ = examples(equipment_id, train_lives, seed + 1)
        # hotter or shakier can never mean a longer life
        self.model = HistGradientBoostingRegressor(
            max_depth=4, max_iter=150, monotonic_cst=[-1] * x.shape[1], random_state=0
        ).fit(x, left)

        x, over, left, number = examples(equipment_id, calibration_lives, seed + 2)
        estimate = self.hours(x, over)
        # Errors within one life are correlated: take each life's own 90th
        # percentile, then the 90th percentile of those over all lives.
        per_life = [np.quantile(np.abs(estimate - left)[number == i], COVERAGE) for i in np.unique(number)]
        self.margin = float(np.quantile(per_life, COVERAGE))
        self.risk_model = LogisticRegression().fit(estimate[~over, None] / 100, left[~over] <= RISK_HORIZON)
        return self

    def hours(self, x, over):
        return np.where(over, 0.0, np.maximum(self.model.predict(x), 0.0))

    def risk(self, hours, over):
        """Probability that wear reaches a limit within the next 72 hours."""
        return np.where(over, 1.0, self.risk_model.predict_proba(np.reshape(hours, (-1, 1)) / 100)[:, 1])

    def assess(self, window, needed=LASTING):
        """(hours left, risk) for one history of (temperature, vibration) rows."""
        over = past_limit(window, needed)
        hours = self.hours(features(window, self.equipment_id)[None, :], over)
        return float(hours[0]), float(self.risk(hours, over)[0])
