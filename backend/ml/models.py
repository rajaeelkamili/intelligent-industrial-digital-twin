"""ML model training and inference for the digital twin."""

import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LinearRegression
from backend.data.generator import EQUIPMENT, BASELINES


class ModelManager:
    def __init__(self):
        self.anomaly_model = IsolationForest(contamination=0.08, random_state=42)
        self.failure_model = RandomForestClassifier(n_estimators=80, random_state=42)
        self.rul_models = {e: LinearRegression() for e in EQUIPMENT}
        self.trained = False

    def train(self):
        # Build synthetic training set
        X_norm = []
        X_fail = []
        y_fail = []
        rng = np.random.default_rng(7)
        for _ in range(2000):
            t = rng.normal(65, 6)
            v = rng.normal(2.5, 0.6)
            p = rng.normal(5.0, 0.8)
            e = rng.normal(22, 6)
            X_norm.append([t, v, p, e])
            label = 1 if (t > 78 or v > 4.0) else 0
            X_fail.append([t, v, p, e])
            y_fail.append(label)
        # anomaly model on normal-ish (exclude injected anomalies)
        Xn = np.array([r for r in X_norm if not (r[0] > 78 or r[1] > 4.0)])
        self.anomaly_model.fit(Xn)
        self.failure_model.fit(np.array(X_fail), np.array(y_fail))

        # RUL regression: degradation 0..1 -> remaining hours 1000..0
        for eq in EQUIPMENT:
            deg = np.linspace(0, 1, 50).reshape(-1, 1)
            rul = 1000 - deg.flatten() * 1000
            self.rul_models[eq].fit(deg, rul)
        self.trained = True

    def anomaly_score(self, reading):
        x = np.array([[reading["temperature"], reading["vibration"], reading["pressure"], reading["energy"]]])
        pred = self.anomaly_model.predict(x)[0]
        score = -self.anomaly_model.decision_function(x)[0]
        return bool(pred == -1), float(round(score, 4))

    def failure_probability(self, reading):
        x = np.array([[reading["temperature"], reading["vibration"], reading["pressure"], reading["energy"]]])
        proba = self.failure_model.predict_proba(x)[0]
        # class 1 probability
        idx = list(self.failure_model.classes_).index(1) if 1 in self.failure_model.classes_ else -1
        return float(proba[idx]) if idx >= 0 else 0.0

    def rul(self, degradation):
        d = np.array([[degradation]])
        return float(self.rul_models["Pump-A"].predict(d)[0])  # generic
