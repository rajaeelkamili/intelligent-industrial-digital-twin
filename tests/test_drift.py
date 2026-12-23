import pytest

from backend.data.generator import TelemetryGenerator, healthy_readings
from backend.drift import DriftMonitor


@pytest.fixture(scope="module")
def monitor():
    m = DriftMonitor()
    m.fit(healthy_readings(1, 6000), healthy_readings(2, 12000))
    return m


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
