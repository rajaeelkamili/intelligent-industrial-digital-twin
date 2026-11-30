"""Remaining Useful Life estimation (stub)."""

import numpy as np
from sklearn.linear_model import LinearRegression


def estimate_rul(features):
    # Placeholder: returns a simple linear estimate
    X = np.asarray(features).reshape(-1, 1) if np.ndim(features) == 1 else np.asarray(features)
    y = np.arange(len(X), dtype=float)
    model = LinearRegression().fit(X, y)
    return float(model.predict(X[-1:].reshape(1, -1))[0]) if len(X) else None
