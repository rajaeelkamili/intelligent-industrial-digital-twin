"""Energy optimization helpers (stub)."""

import pandas as pd


def analyze_consumption(df: pd.DataFrame):
    if "energy" not in df.columns:
        return {"mean": None, "peak": None, "suggestions": []}
    return {
        "mean": float(df["energy"].mean()),
        "peak": float(df["energy"].max()),
        "suggestions": ["Shift non-critical loads to off-peak hours."],
    }
