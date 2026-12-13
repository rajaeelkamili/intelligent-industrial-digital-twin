"""Tests for the live health index."""

import math

from backend.health_index import compute_health_index


def _readings(values):
    return [{"timestamp": float(i), "vibration": v} for i, v in enumerate(values)]


def test_flat_signal_is_healthy():
    result = compute_health_index(_readings([2.0] * 40))
    assert result["status"] == "healthy"
    assert abs(result["health_index"] - 1.0) < 1e-6
    assert len(result["series"]) == 40


def test_rising_signal_degrades():
    values = [2.0] * 30 + [2.0 + 0.15 * i for i in range(1, 30)]
    result = compute_health_index(_readings(values), window=5)
    assert result["status"] in ("watch", "degrading")
    assert result["health_index"] > 1.15
    assert result["slope"] > 0


def test_insufficient_data_is_explicit():
    result = compute_health_index(_readings([2.0, 2.1]))
    assert result["status"] == "insufficient_data"
    assert result["health_index"] is None
    assert "note" in result


def test_missing_values_are_ignored():
    readings = _readings([2.0] * 10)
    readings[3]["vibration"] = None
    readings[4]["vibration"] = math.nan
    result = compute_health_index(readings)
    assert result["samples"] == 8
    assert result["health_index"] is not None
