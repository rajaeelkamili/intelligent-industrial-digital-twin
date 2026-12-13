"""CWRU bearing dataset loader/evaluator.

Expected CSV: numeric feature columns plus a ``fault`` label column holding
either 0/1 or a class name ("normal", "healthy", "inner_race", ...). This
evaluator fits a logistic-regression baseline on a temporal split and reports
classification metrics on the held-out tail.
"""

import os

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from backend.evaluation import classification_metrics, temporal_split

NORMAL_LABELS = {"0", "0.0", "normal", "healthy", "baseline", "good", "no_fault"}


def load(path):
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    return pd.read_csv(path)


def _to_binary(label):
    return 0 if str(label).strip().lower() in NORMAL_LABELS else 1


METADATA_COLS = {"file", "label", "severity", "fault_type"}


def evaluate(path, feature_cols=None, label_col="fault"):
    df = load(path).reset_index(drop=True)
    if df.empty:
        return {"error": "empty dataset", "rows": 0}
    if label_col not in df.columns:
        return {
            "error": f"label column '{label_col}' missing",
            "rows": len(df),
            "columns": list(df.columns),
        }

    if feature_cols is None:
        feature_cols = [
            c
            for c in df.select_dtypes(include=[np.number]).columns
            if c != label_col and c not in METADATA_COLS
        ]
    if not feature_cols:
        return {"error": "no numeric feature columns", "rows": len(df)}

    X = df[feature_cols].astype(float).to_numpy()
    y = np.array([_to_binary(v) for v in df[label_col]])
    train, val, test = temporal_split(list(range(len(df))))

    split_strategy = "temporal"
    if len(set(y[train])) < 2:
        # CWRU files are grouped by condition, so a prefix can easily be a
        # single class. Fall back to a seeded stratified split and say so.
        from sklearn.model_selection import train_test_split

        train, test = train_test_split(
            np.arange(len(df)), test_size=0.25, random_state=42, stratify=y
        )
        val = []
        split_strategy = "stratified_fallback (temporal prefix was single-class)"

    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=1000, class_weight="balanced"),
    ).fit(X[train], y[train])
    pred = model.predict(X[test])

    return {
        "rows": len(df),
        "features": feature_cols,
        "label_distribution": {"normal": int((y == 0).sum()), "fault": int((y == 1).sum())},
        "test_distribution": {"normal": int((y[test] == 0).sum()), "fault": int((y[test] == 1).sum())},
        "split": {
            "strategy": split_strategy,
            "train": len(train),
            "validation": len(val),
            "test": len(test),
        },
        "metrics": classification_metrics(y[test], pred),
        "provenance": (
            "CWRU bearing CSV; standardised logistic-regression baseline fit "
            "on the training window, scored on the held-out tail"
        ),
    }
