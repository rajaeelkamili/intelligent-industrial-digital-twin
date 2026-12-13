"""Tests for early-warning lead-time computation."""

from backend.evaluation import early_warning_lead_times


def test_lead_time_uses_first_alarm_not_last():
    # Failure at t=10, alarms at 2, 5 and 9. The warning that matters starts
    # at t=2, so the lead time must be 8, not 1.
    assert early_warning_lead_times([2, 5, 9], [10]) == 8.0


def test_alarms_after_failure_are_ignored():
    assert early_warning_lead_times([12, 15], [10]) == 0.0


def test_lead_time_is_measured_in_units():
    assert early_warning_lead_times([1, 3], [10]) == 9.0
