"""NASA C-MAPSS dataset parser (RUL benchmark). Expects local files."""

import os
import pandas as pd


CMAPSS_COLUMNS = ["unit", "cycle", "op1", "op2", "op3"] + [f"s{i}" for i in range(1, 22)]


def load_cmapss(path):
    """Load a C-MAPSS train/test file. Returns DataFrame with RUL for train."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"C-MAPSS file not found: {path}")
    df = pd.read_csv(path, sep=r"\s+", header=None, names=CMAPSS_COLUMNS)
    # compute RUL for training data (max cycle per unit)
    max_cycles = df.groupby("unit")["cycle"].max()
    df["rul"] = df.apply(lambda row: max_cycles[row["unit"]] - row["cycle"], axis=1)
    return df


def evaluate_rul(y_true, y_pred):
    import numpy as np
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    mae = float(np.mean(np.abs(y_true - y_pred)))
    # NASA scoring
    d = y_pred - y_true
    score = float(np.sum(np.where(d < 0, np.exp(-d / 13) - 1, np.exp(d / 10) - 1)))
    return {"rmse": rmse, "mae": mae, "nasa_score": score}