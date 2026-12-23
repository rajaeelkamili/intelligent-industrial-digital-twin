"""The conclusions written in reports/benchmark-report.md, on the committed real data."""

import os

import pytest

from backend.datasets import cwru, ims

REAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "real")


def test_cwru_is_scored_on_unseen_faults_with_its_uncertainty():
    result = cwru.evaluate(os.path.join(REAL, "cwru_features.csv"))
    assert result["faults_detected"]["count"] >= 34
    # four healthy recordings cannot prove a low false-alarm rate
    assert result["false_alarms"]["of"] == 4
    assert result["false_alarms"]["interval_95"][1] > 0.5
    assert not {"severity", "fault", "load"} & set(result["features"])


def test_ims_failed_bearing_warns_first_and_whatever_the_settings():
    result = ims.evaluate(os.path.join(REAL, "ims_features.csv"))
    warnings = result["warning_hours"]
    assert warnings[1] == max(h for h in warnings.values() if h is not None)
    assert all(s["warning_hours"] > 48 for s in result["settings_tried"])


def test_ims_alarm_ignores_the_future(tmp_path):
    import pandas as pd

    df = pd.read_csv(os.path.join(REAL, "ims_features.csv"))
    files = sorted(df["file"].unique())
    cut = tmp_path / "cut.csv"
    df[df["file"].isin(files[:60])].to_csv(cut, index=False)
    full = ims.evaluate(os.path.join(REAL, "ims_features.csv"))
    part = ims.evaluate(cut)
    assert part["threshold"] == full["threshold"]
    removed = (len(files) - 60) * ims.HOURS_PER_STEP
    assert part["warning_hours"][1] == pytest.approx(full["warning_hours"][1] - removed, abs=0.2)


@pytest.mark.parametrize("hits,total,expected", [(0, 4, [0.0, 0.602]), (36, 36, [0.903, 1.0])])
def test_exact_interval(hits, total, expected):
    assert cwru.interval(hits, total) == expected
