"""ML model training and inference for the digital twin."""

import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LinearRegression
from backend.data.generator import EQUIPMENT

try:
    import xgboost as xgb
    HAS_XGB = True
except Exception:
    HAS_XGB = False

try:
    import torch
    import torch.nn as nn
    HAS_TORCH = True
except Exception:
    HAS_TORCH = False


class Autoencoder(nn.Module if HAS_TORCH else object):
    def __init__(self, dim=4, h=8):
        if not HAS_TORCH:
            return
        super().__init__()
        self.enc = nn.Sequential(nn.Linear(dim, h), nn.ReLU(), nn.Linear(h, 2))
        self.dec = nn.Sequential(nn.Linear(2, h), nn.ReLU(), nn.Linear(h, dim))

    def forward(self, x):
        return self.dec(self.enc(x))


class ModelManager:
    def __init__(self):
        self.anomaly_model = IsolationForest(contamination=0.08, random_state=42)
        self.failure_model = RandomForestClassifier(n_estimators=80, random_state=42)
        self.xgb_model = None
        self.autoencoder = None
        self.rul_models = {e: LinearRegression() for e in EQUIPMENT}
        self.rul_residuals = []
        self.trained = False

    def train(self):
        rng = np.random.default_rng(7)
        X = []
        y = []
        for _ in range(3000):
            t = rng.normal(65, 6)
            v = rng.normal(2.5, 0.6)
            p = rng.normal(5.0, 0.8)
            e = rng.normal(22, 6)
            X.append([t, v, p, e])
            y.append(1 if (t > 78 or v > 4.0) else 0)
        X = np.array(X); y = np.array(y)
        normal = X[(y == 0)]
        self.anomaly_model.fit(normal)
        self.failure_model.fit(X, y)
        if HAS_XGB:
            self.xgb_model = xgb.XGBClassifier(n_estimators=100, max_depth=4, random_state=42, eval_metric="logloss")
            self.xgb_model.fit(X, y)
        if HAS_TORCH:
            self.autoencoder = Autoencoder()
            opt = torch.optim.Adam(self.autoencoder.parameters(), lr=1e-3)
            Xt = torch.tensor(X, dtype=torch.float32)
            for _ in range(20):
                opt.zero_grad()
                rec = self.autoencoder(Xt)
                loss = nn.MSELoss()(rec, Xt)
                loss.backward()
                opt.step()
        for eq in EQUIPMENT:
            deg = np.linspace(0, 1, 50).reshape(-1, 1)
            rul = 1000 - deg.flatten() * 1000
            self.rul_models[eq].fit(deg, rul)
        self.rul_residuals = list(np.abs(np.random.default_rng(1).normal(0, 30, 50)))
        self.trained = True

    def _x(self, reading):
        return np.array([[reading["temperature"], reading["vibration"], reading["pressure"], reading["energy"]]])

    def anomaly_score(self, reading):
        x = self._x(reading)
        pred = self.anomaly_model.predict(x)[0]
        score = -self.anomaly_model.decision_function(x)[0]
        ae_err = 0.0
        if HAS_TORCH and self.autoencoder is not None:
            with torch.no_grad():
                rec = self.autoencoder(torch.tensor(x, dtype=torch.float32))
                ae_err = float(torch.mean((rec - torch.tensor(x, dtype=torch.float32)) ** 2).item())
        return bool(pred == -1), float(round(score, 4)), ae_err

    def failure_probability(self, reading):
        x = self._x(reading)
        proba = self.failure_model.predict_proba(x)[0]
        idx = list(self.failure_model.classes_).index(1) if 1 in self.failure_model.classes_ else -1
        rf_p = float(proba[idx]) if idx >= 0 else 0.0
        xgb_p = rf_p
        if HAS_XGB and self.xgb_model is not None:
            xgb_p = float(self.xgb_model.predict_proba(x)[0][1])
        return round((rf_p + xgb_p) / 2.0, 4)

    def rul(self, degradation):
        d = np.array([[degradation]])
        return float(self.rul_models["Pump-A"].predict(d)[0])

    def capabilities(self):
        return {"xgboost": HAS_XGB, "torch": HAS_TORCH}
