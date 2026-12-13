"""IMS (NASA) bearing run-to-failure dataset loader/evaluator.

Expected CSV: at least one numeric feature column plus either an explicit
``rul`` column or an implicit time order (row order = time). This evaluator
fits a linear-regression baseline on a temporal split and reports RMSE/MAE on
the held-out tail. It makes no state-of-the-art claim and is only meaningful
when pointed at real IMS data.
"""

import os

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from backend.evaluation import regression_metrics, temporal_split


def load(path):
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    return pd.read_csv(path)


ID_LIKE = {"cycle", "time", "timestamp", "index", "step", "sample"}


def _feature_cols(df, rul_col, feature_col):
    if feature_col and feature_col in df.columns:
        return [feature_col]
    # Never use time/index columns as features: they leak the target.
    return [
        c
        for c in df.select_dtypes(include=[np.number]).columns
        if c != rul_col and c.lower() not in ID_LIKE
    ]


def evaluate_rul(path, feature_col=None, rul_col="rul"):
    df = load(path).reset_index(drop=True)
    if df.empty:
        return {"error": "empty dataset", "rows": 0}
    if rul_col not in df.columns:
        df[rul_col] = (len(df) - 1 - df.index).astype(float)

    feats = _feature_cols(df, rul_col, feature_col)
    if not feats:
        return {"error": "no numeric feature columns", "rows": len(df)}

    X = df[feats].astype(float).to_numpy()
    y = df[rul_col].astype(float).to_numpy()
    train, val, test = temporal_split(list(range(len(df))))

    model = LinearRegression().fit(X[train], y[train])
    pred = model.predict(X[test])

    return {
        "rows": len(df),
        "features": feats,
        "split": {"train": len(train), "validation": len(val), "test": len(test)},
        "metrics": regression_metrics(y[test], pred),
        "provenance": (
            "NASA IMS bearing run-to-failure CSV; baseline linear regression "
            "fit on the training window, scored on the held-out tail"
        ),
    }
