"""Telemetry data-quality assessment.

Detects gaps, duplicates, missing fields, out-of-range values and stale
readings. The result is a 0..1 score plus explicit counts, so the UI can show
*why* quality dropped instead of a single opaque number.
"""

import math
import time

PLAUSIBLE_RANGES = {
    "temperature": (-20.0, 200.0),
    "vibration": (0.0, 60.0),
    "pressure": (0.0, 40.0),
    "energy": (0.0, 500.0),
}

SENSOR_FIELDS = tuple(PLAUSIBLE_RANGES)


def _is_missing(value):
    return value is None or (isinstance(value, float) and math.isnan(value))


def assess_series(readings, expected_interval=1.0, now=None, stale_after=10.0):
    readings = list(readings)
    n = len(readings)
    if n == 0:
        return {
            "samples": 0,
            "missing": 0,
            "duplicates": 0,
            "gaps": 0,
            "out_of_range": 0,
            "stale_seconds": None,
            "score": 0.0,
            "issues": ["no data"],
        }

    now = time.time() if now is None else now
    missing = duplicates = gaps = out_of_range = affected = 0
    seen_ts = set()
    prev_ts = None

    for reading in readings:
        reading_affected = False
        for field in SENSOR_FIELDS:
            value = reading.get(field)
            if _is_missing(value):
                missing += 1
                reading_affected = True
            else:
                low, high = PLAUSIBLE_RANGES[field]
                value = float(value)
                if value < low or value > high:
                    out_of_range += 1
                    reading_affected = True

        ts = reading.get("timestamp")
        if ts is not None:
            if ts in seen_ts:
                duplicates += 1
                reading_affected = True
            seen_ts.add(ts)
            if prev_ts is not None and (ts - prev_ts) > expected_interval * 2.5:
                gaps += 1
                reading_affected = True
            prev_ts = ts
        if reading_affected:
            affected += 1

    timestamps = [r.get("timestamp") for r in readings if r.get("timestamp") is not None]
    stale_seconds = round(now - max(timestamps), 2) if timestamps else None

    checks = n * len(SENSOR_FIELDS)
    missing_ratio = missing / checks if checks else 0.0
    affected_ratio = affected / n
    gap_ratio = gaps / max(1, n - 1)
    range_ratio = out_of_range / checks if checks else 0.0
    stale = 1.0 if (stale_seconds is not None and stale_seconds > stale_after) else 0.0

    # A reading with any defect counts as affected, so a sensor that drops
    # every other sample cannot hide behind a huge clean window.
    score = 1.0 - (
        0.65 * affected_ratio
        + 0.15 * gap_ratio
        + 0.10 * range_ratio
        + 0.05 * missing_ratio
        + 0.05 * stale
    )
    score = max(0.0, min(1.0, score))

    issues = []
    if missing:
        issues.append(f"{missing} missing sensor values")
    if duplicates:
        issues.append(f"{duplicates} duplicate timestamps")
    if gaps:
        issues.append(f"{gaps} gaps in the sampling interval")
    if out_of_range:
        issues.append(f"{out_of_range} out-of-range values")
    if stale:
        issues.append(f"last reading is {stale_seconds}s old")

    return {
        "samples": n,
        "missing": missing,
        "duplicates": duplicates,
        "gaps": gaps,
        "out_of_range": out_of_range,
        "affected_readings": affected,
        "affected_ratio": round(affected_ratio, 4),
        "stale_seconds": stale_seconds,
        "score": round(score, 4),
        "issues": issues,
    }


def assess_history(history, expected_interval=1.0, now=None):
    now = time.time() if now is None else now
    per_equipment = {}
    scores = []
    for equipment_id, readings in history.items():
        result = assess_series(readings, expected_interval=expected_interval, now=now)
        per_equipment[equipment_id] = result
        scores.append(result["score"])
    overall = round(sum(scores) / len(scores), 4) if scores else 0.0
    status = "ok" if overall >= 0.95 else ("degraded" if overall >= 0.75 else "poor")
    return {"overall_score": overall, "status": status, "equipment": per_equipment}
