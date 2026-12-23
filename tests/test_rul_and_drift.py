import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.data.generator import EQUIPMENT, TelemetryGenerator, healthy_readings
from backend.drift import DriftMonitor
from backend.main import app
from backend.ml.rul import RulEstimator, run_to_failure


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def rul():
    return RulEstimator().fit()


@pytest.fixture(scope="module")
def monitor():
    m = DriftMonitor()
    m.fit(healthy_readings(1, 6000), healthy_readings(2, 12000))
    return m


def test_rul_falls_with_wear_and_never_goes_negative(rul):
    for e in EQUIPMENT:
        assert rul.predict(e, 0.0) > rul.predict(e, 0.02) > 0
        assert rul.predict(e, 1.0) == 0


def test_rul_margin_covers_unseen_lives(rul):
    lives = [run_to_failure(s) for s in range(1000, 1030)]
    for e in EQUIPMENT:
        errors = np.concatenate([rul.errors(e, life[e]) for life in lives])
        assert (errors <= rul.margins[e]).mean() >= 0.9


def test_crossing_a_limit_leaves_no_remaining_life(client):
    for result in client.post("/api/scenarios/overheat/run").json().values():
        prediction = result["prediction"]
        assert prediction["failure_probability"] > 0.5
        assert prediction["limit_exceeded"] is True
        assert prediction["remaining_useful_life_hours"] == 0


def _statuses(monitor, ticks):
    monitor.reset()
    out = []
    for i, tick in enumerate(ticks):
        for e, reading in tick.items():
            monitor.update(e, reading)
        if i % 10 == 0:
            out.append(monitor.check()["status"])
    return out


def test_healthy_plant_is_rarely_flagged(monitor):
    gen = TelemetryGenerator(seed=9, wear_rate=0.0)
    statuses = _statuses(monitor, (gen.tick() for _ in range(6000)))
    assert statuses[0] == "collecting"
    judged = [s for s in statuses if s != "collecting"]
    assert judged.count("ok") / len(judged) > 0.9
    assert judged.count("drift") / len(judged) < 0.02


@pytest.mark.parametrize("seed", [5, 6, 7, 42])
def test_wear_is_reported_as_drift(monitor, seed):
    gen = TelemetryGenerator(seed=seed)
    assert "drift" in _statuses(monitor, (gen.tick() for _ in range(1000)))


def test_reset_restarts_drift_collection(client):
    client.post("/api/reset")
    assert client.get("/api/drift").json()["status"] == "collecting"
