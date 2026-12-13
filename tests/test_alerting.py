"""Tests for alert de-duplication."""

import pytest

from backend.alerting import AlertGate


def test_same_condition_within_cooldown_is_suppressed():
    gate = AlertGate(cooldown_seconds=120)
    assert gate.allow("Pump-A", "ANOMALY", now=1000.0)
    assert not gate.allow("Pump-A", "ANOMALY", now=1001.0)
    assert not gate.allow("Pump-A", "ANOMALY", now=1119.0)


def test_condition_is_reemitted_after_cooldown():
    gate = AlertGate(cooldown_seconds=120)
    assert gate.allow("Pump-A", "ANOMALY", now=1000.0)
    assert gate.allow("Pump-A", "ANOMALY", now=1120.0)


def test_assets_and_kinds_are_independent():
    gate = AlertGate(cooldown_seconds=120)
    assert gate.allow("Pump-A", "ANOMALY", now=1000.0)
    assert gate.allow("Pump-A", "HIGH_RISK", now=1000.0)
    assert gate.allow("Turbine-B", "ANOMALY", now=1000.0)


def test_negative_cooldown_rejected():
    with pytest.raises(ValueError):
        AlertGate(cooldown_seconds=-1)
