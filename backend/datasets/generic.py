"""Generic CSV dataset loader and evaluator."""

import os
import pandas as pd


def load_csv(path, label_col=None):
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    df = pd.read_csv(path)
    return df


def evaluate_dataset(df, feature_cols, label_col):
    from backend.evaluation import classification_metrics
    if label_col not in df.columns:
        return {"error": "label column missing"}
    med = df[feature_cols[0]].median()
    y_true = df[label_col].astype(int).tolist()
    y_pred = [1 if v > med else 0 for v in df[feature_cols[0]]]
    return classification_metrics(y_true, y_pred)
