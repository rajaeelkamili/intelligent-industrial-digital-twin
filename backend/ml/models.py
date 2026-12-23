"""The live models: one anomaly detector and one life model per machine."""

import numpy as np

from backend.data.generator import EQUIPMENT, TEMPERATURE_LIMIT, VIBRATION_LIMIT
from backend.data.lives import SIGNALS
from backend.ml.anomaly import AnomalyDetector
from backend.ml.rul import LASTING, MIN_HISTORY, RISK_HORIZON, LifeModel


def as_rows(readings):
    return np.array([[r[s] for s in SIGNALS] for r in readings], dtype=float).reshape(-1, len(SIGNALS))


class ModelManager:
    def __init__(self):
        self.anomaly = {}
        self.life = {}

    def train(self):
        for i, e in enumerate(EQUIPMENT):
            self.anomaly[e] = AnomalyDetector().fit(e, seed=100 * i)
            self.life[e] = LifeModel().fit(e, seed=100 * i)
        return self

    def assess(self, equipment_id, readings, shift=None):
        """State of a machine after its latest reading (the last of ``readings``).

        ``limit_exceeded`` is a fact about the latest reading, and a passing spike is
        enough to set it. The remaining life is an estimate of wear, which such a
        spike does not change; only a limit exceeded without a break ends the life.

        ``shift`` answers a what-if question: the same recent history, with a
        lasting change added to every signal ({"temperature": 5.0, ...}).
        """
        rows = as_rows(readings)
        moved = rows + np.array([(shift or {}).get(s, 0.0) for s in SIGNALS])
        score, driver = self.anomaly[equipment_id].score(moved[-1], rows[:-1])
        temperature, vibration = moved[-1, :2]
        result = {
            "equipment_id": equipment_id,
            "is_anomaly": score > 1,
            "anomaly_score": round(score, 2),
            "anomaly_signal": driver if score > 1 else None,
            "limit_exceeded": bool(temperature > TEMPERATURE_LIMIT or vibration > VIBRATION_LIMIT),
            "risk_horizon_hours": RISK_HORIZON,
            "failure_probability": None,
            "remaining_useful_life_hours": None,
            "rul_interval": None,
        }
        if len(moved) < MIN_HISTORY:
            return result  # too early to tell wear from noise

        life = self.life[equipment_id]
        # a what-if change is lasting by definition, however short the history is
        hours, risk = life.assess(moved[:, :2], LASTING if shift is None else MIN_HISTORY)
        low, high = max(hours - life.margin, 0.0), hours + life.margin
        result.update(
            failure_probability=round(risk, 4),
            remaining_useful_life_hours=round(hours, 1),
            rul_interval=[round(low, 1), round(high, 1)],
        )
        return result
