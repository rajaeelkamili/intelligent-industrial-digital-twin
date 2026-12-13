"""Regression tests against the derived real datasets, when present.

The real feature CSVs and provenance are committed, so these tests run on a
fresh clone. They are skipped only if the files were removed.
"""

import os

import pytest

from backend.datasets.cwru import evaluate as evaluate_cwru
from backend.datasets.ims import evaluate_rul

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REAL = os.path.join(ROOT, "data", "real")
CW = os.path.join(REAL, "cwru_features.csv")
IM = os.path.join(REAL, "ims_features.csv")


@pytest.mark.skipif(not os.path.exists(CW), reason="real CWRU features not prepared")
def test_real_cwru_scores_and_excludes_metadata():
    result = evaluate_cwru(CW)
    assert result["rows"] > 20
    assert result["metrics"]["f1"] >= 0.5
    assert "severity" not in result["features"]
    assert "fault" not in result["features"]
    assert "spec_centroid" in result["features"]
    assert "band1" in result["features"]


@pytest.mark.skipif(not os.path.exists(IM), reason="real IMS features not prepared")
def test_real_ims_scores_and_excludes_identifiers():
    result = evaluate_rul(IM)
    assert result["rows"] > 20
    assert result["metrics"]["rmse"] >= 0.0
    assert result["metrics"]["skill_score"] >= 0.0
    assert "bearing" not in result["features"]
    assert "rul" not in result["features"]
    assert result["health_index"]["feature"] == "rms"
    warning = result["early_warning"]
    assert warning["evaluated"] is True
    assert warning["detected"] is True
    assert warning["lead_days"] > 0
    assert warning["threshold"] > 1.0
