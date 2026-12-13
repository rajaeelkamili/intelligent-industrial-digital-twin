"""Live health index for an asset.

A causal, interpretable indicator: rolling median of a condition feature
(vibration by default) divided by the median of the first readings observed.
The slope of the recent index is reported alongside the level. Thresholds are
engineering heuristics, not failure probabilities.
"""

import numpy as np

DEFAULT_WINDOW = 15
DEFAULT_BASELINE_POINTS = 30
DEFAULT_SLOPE_WINDOW = 30

# Heuristic bands on the normalised index. Calibrate per asset before use.
HEALTHY_BELOW = 1.15
WATCH_BELOW = 1.50


def _rolling_median(values, window):
    out = []
    for i in range(len(values)):
        start = max(0, i - window + 1)
        out.append(float(np.median(values[start : i + 1])))
    return out


def compute_health_index(readings, feature="vibration", window=DEFAULT_WINDOW,
                         baseline_points=DEFAULT_BASELINE_POINTS,
                         slope_window=DEFAULT_SLOPE_WINDOW):
    values = []
    timestamps = []
    for reading in readings:
        value = reading.get(feature)
        if isinstance(value, (int, float)) and np.isfinite(value):
            values.append(float(value))
            timestamps.append(reading.get("timestamp"))

    if len(values) < 5:
        return {
            "feature": feature,
            "status": "insufficient_data",
            "samples": len(values),
            "health_index": None,
            "baseline": None,
            "slope": None,
            "series": [],
            "note": "at least 5 valid readings are required",
        }

    baseline = float(np.median(values[: min(baseline_points, len(values))]))
    smoothed = _rolling_median(values, window)
    index = [v / (abs(baseline) + 1e-9) for v in smoothed]

    recent = np.array(index[-slope_window:], dtype=float)
    slope = float(np.polyfit(np.arange(len(recent)), recent, 1)[0]) if len(recent) >= 5 else 0.0
    current = float(index[-1])

    if current < HEALTHY_BELOW:
        status = "healthy"
    elif current < WATCH_BELOW:
        status = "watch"
    else:
        status = "degrading"

    series = [
        {"timestamp": ts, "health_index": round(value, 4)}
        for ts, value in zip(timestamps[-120:], index[-120:])
    ]

    return {
        "feature": feature,
        "status": status,
        "samples": len(values),
        "baseline": round(baseline, 6),
        "health_index": round(current, 4),
        "slope": round(slope, 6),
        "thresholds": {"healthy_below": HEALTHY_BELOW, "watch_below": WATCH_BELOW},
        "series": series,
        "note": "heuristic indicator; calibrate thresholds per asset",
    }
