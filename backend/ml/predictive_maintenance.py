"""Predictive maintenance model (stub)."""

import numpy as np
from sklearn.ensemble import RandomForestClassifier


def train_predict(X, y):
    model = RandomForestClassifier(n_estimators=50, random_state=42)
    model.fit(X, y)
    return model


def predict_failure_probability(model, X):
    proba = model.predict_proba(X)
    return [float(p[1]) if len(p) > 1 else 0.0 for p in proba]
