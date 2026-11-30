"""Anomaly detection utilities (stub)."""

import numpy as np
from sklearn.ensemble import IsolationForest


def detect_anomalies(data, contamination=0.05):
    if len(data) == 0:
        return []
    model = IsolationForest(contamination=contamination, random_state=42)
    X = np.asarray(data).reshape(-1, 1) if np.ndim(data) == 1 else np.asarray(data)
    preds = model.fit_predict(X)
    return [bool(p == -1) for p in preds]
