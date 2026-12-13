"""IMS (NASA) bearing run-to-failure dataset loader/evaluator.

The baseline builds a causal **health index** from a condition feature (RMS by
default) and predicts RUL with a linear model on the health index and its
recent slope. A raw-feature linear model is also scored for comparison, so the
report shows whether the health index actually helps.

Causality: the health index uses a rolling median and a baseline taken from the
first recordings of each unit; the slope uses only past rows. No future
information is used at prediction time.

Expected CSV: numeric condition features, a ``rul`` column (or time-ordered
rows), and optionally an identifier column (``bearing``/``asset_id``/...).
"""

import os

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from backend.evaluation import regression_metrics, temporal_split

ID_LIKE = {"cycle", "time", "timestamp", "index", "step", "sample", "bearing", "file", "id"}
GROUP_CANDIDATES = ("bearing", "asset_id", "equipment_id", "unit", "machine")
HI_WINDOW = 5
BASELINE_POINTS = 10
SLOPE_WINDOW = 20


def load(path):
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    return pd.read_csv(path)


def _feature_cols(df, rul_col, feature_col):
    if feature_col and feature_col in df.columns:
        return [feature_col]
    # Never use time/index columns as features: they leak the target.
    return [
        c
        for c in df.select_dtypes(include=[np.number]).columns
        if c != rul_col and c.lower() not in ID_LIKE
    ]


def _health_features(df, feature, group_col):
    """Causal health index and slope, one value per row."""
    hi = pd.Series(0.0, index=df.index)
    slope = pd.Series(0.0, index=df.index)

    groups = df.groupby(group_col, sort=False) if group_col else [("all", df)]
    for _, group in groups:
        group = group.sort_index()
        values = group[feature].astype(float)
        rolling = values.rolling(HI_WINDOW, min_periods=1).median()
        baseline = float(values.iloc[:BASELINE_POINTS].median())
        index = rolling / (abs(baseline) + 1e-9)
        hi.loc[group.index] = index.to_numpy()

        arr = index.to_numpy()
        slopes = np.zeros(len(arr))
        for i in range(len(arr)):
            window = arr[max(0, i - SLOPE_WINDOW + 1) : i + 1]
            if len(window) >= 5:
                slopes[i] = float(np.polyfit(np.arange(len(window)), window, 1)[0])
        slope.loc[group.index] = slopes
    return hi.to_numpy(), slope.to_numpy()


def _raw_baseline(df, feats, rul_col, train, test, y):
    try:
        model = LinearRegression().fit(df.iloc[train][feats].astype(float), y[train])
        pred = model.predict(df.iloc[test][feats].astype(float))
        return regression_metrics(y[test], pred)
    except Exception:
        return None


def evaluate_rul(path, feature_col=None, rul_col="rul", group_col=None):
    df = load(path).reset_index(drop=True)
    if df.empty:
        return {"error": "empty dataset", "rows": 0}
    if rul_col not in df.columns:
        df[rul_col] = (len(df) - 1 - df.index).astype(float)

    feats = _feature_cols(df, rul_col, feature_col)
    if not feats:
        return {"error": "no numeric feature columns", "rows": len(df)}

    if group_col is None:
        group_col = next((c for c in GROUP_CANDIDATES if c in df.columns), None)

    hi_feature = feature_col if feature_col in df.columns else ("rms" if "rms" in df.columns else feats[0])
    hi, slope = _health_features(df, hi_feature, group_col)

    y = df[rul_col].astype(float).to_numpy()
    train, val, test = temporal_split(list(range(len(df))), train_frac=0.7, val_frac=0.1)
    if len(train) < 10 or len(test) < 5 or len(set(y[train])) < 2:
        return {
            "error": "not enough data for a temporal split",
            "rows": len(df),
            "split": {"train": len(train), "validation": len(val), "test": len(test)},
        }

    X = np.column_stack([hi, slope])
    cap = float(np.max(y[train]))
    log_model = LinearRegression().fit(X[train], np.log1p(y[train]))

    def _predict(rows):
        return np.clip(np.expm1(log_model.predict(X[rows])), 0.0, cap)

    pred = _predict(test)
    val_pred = _predict(val) if len(val) else np.array([])

    naive = float(np.mean(y[train]))
    baseline_rmse = float(np.sqrt(np.mean((y[test] - naive) ** 2)))
    metrics = regression_metrics(y[test], pred)
    metrics["target_range"] = [float(np.min(y)), float(np.max(y))]
    metrics["naive_mean_baseline_rmse"] = round(baseline_rmse, 4)
    metrics["skill_score"] = round(
        1.0 - (metrics["rmse"] / baseline_rmse) if baseline_rmse > 0 else 0.0, 4
    )
    if len(val):
        metrics["validation_rmse"] = round(float(np.sqrt(np.mean((y[val] - val_pred) ** 2))), 4)

    raw_metrics = _raw_baseline(df, feats, rul_col, train, test, y)
    if raw_metrics is not None:
        raw_metrics["skill_score"] = round(
            1.0 - (raw_metrics["rmse"] / baseline_rmse) if baseline_rmse > 0 else 0.0, 4
        )

    return {
        "rows": len(df),
        "features": feats,
        "group_column": group_col,
        "health_index": {
            "feature": hi_feature,
            "window": HI_WINDOW,
            "baseline_points": BASELINE_POINTS,
            "slope_window": SLOPE_WINDOW,
            "target_transform": "log1p, predictions clipped to [0, train max RUL]",
        },
        "split": {"train": len(train), "validation": len(val), "test": len(test)},
        "metrics": metrics,
        "raw_feature_baseline": raw_metrics,
        "provenance": (
            "NASA IMS bearing run-to-failure CSV; causal health index "
            "(rolling median / initial baseline) plus recent slope, log-target "
            "linear RUL model scored on the held-out tail"
        ),
    }
