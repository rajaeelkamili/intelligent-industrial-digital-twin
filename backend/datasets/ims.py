"""NASA/IMS bearing run to failure: how early does the vibration give a warning?

Four bearings ran on one shaft for a week. Bearing 1 failed at the end. The
alarm only uses the past: each bearing is compared with its own first
recordings, and the threshold comes from their natural variation.

One failure cannot train or validate a remaining-life model, so none is scored.
"""

import numpy as np
import pandas as pd

FAILED_BEARING = 1  # from the documentation of Set 2
REFERENCE = 20  # first recordings, taken as healthy
SMOOTHING = 5  # recordings in the rolling median
SENSITIVITY = 6  # threshold, in standard deviations of the healthy index
HOURS_PER_STEP = 14 * 10 / 60  # one recording every 10 minutes, 1 in 14 kept


def _warnings(level, reference, sensitivity):
    """(threshold, {bearing: hours between the first alarm and the end, or None})."""
    index = level.rolling(SMOOTHING, min_periods=1).median() / level.iloc[:reference].median()
    healthy = index.iloc[SMOOTHING - 1 : reference]
    threshold = 1 + sensitivity * float((healthy - healthy.mean()).to_numpy().std())
    warnings = {}
    for bearing in index:
        above = np.flatnonzero(index[bearing].to_numpy()[reference:] > threshold)
        first = reference + above[0] if len(above) else None
        warnings[int(bearing)] = None if first is None else round((len(index) - 1 - first) * HOURS_PER_STEP, 1)
    return threshold, warnings


def evaluate(path):
    df = pd.read_csv(path)
    level = df.pivot(index="file", columns="bearing", values="rms")
    threshold, warnings = _warnings(level, REFERENCE, SENSITIVITY)
    tried = [
        {
            "reference": reference,
            "sensitivity": sensitivity,
            "warning_hours": _warnings(level, reference, sensitivity)[1][FAILED_BEARING],
        }
        for reference in (15, 20, 25)
        for sensitivity in (4, 6, 8, 10)
    ]
    return {
        "recordings": len(level),
        "duration_hours": round((len(level) - 1) * HOURS_PER_STEP, 1),
        "failed_bearing": FAILED_BEARING,
        "threshold": round(threshold, 4),
        "warning_hours": warnings,
        "settings_tried": tried,
    }
