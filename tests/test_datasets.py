"""Dataset evaluator tests run on the clearly-labelled synthetic fixtures."""

import os

from backend.datasets.cwru import evaluate as evaluate_cwru
from backend.datasets.ims import evaluate_rul

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "data", "samples")


def test_cwru_fixture_returns_metrics():
    result = evaluate_cwru(os.path.join(SAMPLES, "cwru_synthetic.csv"))
    assert result["rows"] > 0
    assert "metrics" in result
    for key in ("precision", "recall", "f1", "false_alarm_rate"):
        assert 0.0 <= result["metrics"][key] <= 1.0


def test_ims_fixture_returns_metrics():
    result = evaluate_rul(os.path.join(SAMPLES, "ims_synthetic.csv"))
    assert result["rows"] > 0
    assert "metrics" in result
    assert result["metrics"]["rmse"] >= 0.0
    assert result["metrics"]["mae"] >= 0.0
    # time/cycle columns must not be used as features (target leakage)
    assert "cycle" not in result["features"]


def test_missing_file_is_reported():
    import pytest

    with pytest.raises(FileNotFoundError):
        evaluate_cwru(os.path.join(SAMPLES, "does-not-exist.csv"))
