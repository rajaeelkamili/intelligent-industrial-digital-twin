"""Many simulated lives at once, for training and for held-out evaluation.

Same physics as ``TelemetryGenerator``, written with arrays so that hundreds of
lives take a second instead of minutes. The transient anomalies are tracked
apart from the rest, which gives an exact ground truth for both questions:
when does wear reach a limit, and which readings are disturbed.
"""

from dataclasses import dataclass

import numpy as np

from backend.data.generator import (
    ANOMALY_RATE,
    BASELINES,
    NOISE,
    PULL,
    TEMPERATURE_LIMIT,
    TRANSIENT,
    VIBRATION_LIMIT,
    WEAR_EFFECT,
    WEAR_RATE,
)

SIGNALS = ("temperature", "vibration", "pressure", "energy")
END_OF_LIFE_WINDOW = 10  # readings averaged before comparing with the limits


@dataclass
class Lives:
    readings: np.ndarray  # (ticks, lives, signals): what the sensors report
    disturbance: np.ndarray  # same shape: the part due to transient anomalies
    injected: np.ndarray  # (ticks, lives): an anomaly starts at this tick
    end: np.ndarray  # (lives,): first tick past a limit because of wear, or -1


def simulate(equipment_id, lives, ticks, seed, anomaly_rate=ANOMALY_RATE, wear_rate=WEAR_RATE):
    rng = np.random.default_rng(seed)
    base = np.array([BASELINES[equipment_id][s] for s in SIGNALS])
    noise = np.array([NOISE[s] for s in SIGNALS])
    effect = np.array([WEAR_EFFECT.get(s, 0.0) for s in SIGNALS])
    low = np.array([TRANSIENT.get(s, (0.0, 0.0))[0] for s in SIGNALS])
    high = np.array([TRANSIENT.get(s, (0.0, 0.0))[1] for s in SIGNALS])

    calm = np.tile(base, (lives, 1))
    extra = np.zeros_like(calm)
    wear = np.zeros((lives, 1))
    calm_history = np.empty((ticks, lives, len(SIGNALS)))
    extra_history = np.empty_like(calm_history)
    injected = np.empty((ticks, lives), dtype=bool)
    for t in range(ticks):
        wear = np.minimum(1.0, wear + rng.uniform(0.0, wear_rate, wear.shape))
        calm += (base - calm) * PULL + rng.uniform(-noise, noise, calm.shape) + wear * effect
        injected[t] = rng.random(lives) < anomaly_rate
        extra += -extra * PULL + injected[t][:, None] * rng.uniform(low, high, extra.shape)
        calm_history[t] = calm
        extra_history[t] = extra

    return Lives(calm_history + extra_history, extra_history, injected, _end_of_life(calm_history))


def _end_of_life(calm):
    total = np.cumsum(calm[:, :, :2], axis=0)
    total[END_OF_LIFE_WINDOW:] -= total[:-END_OF_LIFE_WINDOW].copy()
    mean = total / np.minimum(np.arange(1, len(calm) + 1), END_OF_LIFE_WINDOW)[:, None, None]
    over = (mean > np.array([TEMPERATURE_LIMIT, VIBRATION_LIMIT])).any(axis=2)
    return np.where(over.any(axis=0), over.argmax(axis=0), -1)
