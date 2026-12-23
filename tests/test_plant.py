"""Real readings: accepted, assessed like the others, and never overwritten."""

import json

import pytest

from backend.data.generator import BASELINES
from backend.iot.mqtt_ingestion import parse
from backend.main import plant


@pytest.fixture
def reset(client):
    plant.reset()
    yield
    plant.reset()


def message(**changes):
    return json.dumps({"asset_id": "Pump-A", **BASELINES["Pump-A"], "timestamp": 1000.0, **changes})


def real(**changes):
    return parse(message(**changes))


def test_real_readings_replace_the_simulator_for_their_machine_only(reset):
    for _ in range(5):
        plant.tick()
    plant.receive(real(temperature=61.5))
    plant.tick()
    assert [r["temperature"] for r in plant.history["Pump-A"]] == [61.5]
    assert plant.history["Pump-A"][0]["simulated"] is False
    assert plant.source("Pump-A") == "mqtt"
    assert len(plant.history["Turbine-B"]) == 6


def test_the_simulator_takes_over_when_the_real_feed_stops(reset, monkeypatch):
    plant.receive(real())
    monkeypatch.setattr("backend.plant.REAL_TIMEOUT", 0)
    plant.tick()
    assert plant.source("Pump-A") == "simulator"
    assert [r["simulated"] for r in plant.history["Pump-A"]] == [True]


def test_real_readings_raise_alerts(reset):
    for _ in range(40):
        plant.receive(real())
    assert not plant.alerts
    plant.receive(real(temperature=95))
    assert {a["type"] for a in plant.alerts} == {"LIMIT", "ANOMALY"}
    assert plant.state["Pump-A"]["prediction"]["anomaly_signal"] == "temperature"


def test_a_simulated_alert_does_not_hide_a_real_one(reset):
    for _ in range(31):
        plant.tick()
    plant.gate.allow("Pump-A", "LIMIT")
    plant.receive(real(temperature=95))
    assert "LIMIT" in {a["type"] for a in plant.alerts if a["equipment_id"] == "Pump-A"}


def test_a_missing_value_is_filled_but_never_invented(reset):
    plant.receive(real(vibration=None))
    assert not plant.history["Pump-A"]  # nothing known yet
    plant.receive(real())
    plant.receive(real(vibration=None))
    last = plant.history["Pump-A"][-1]
    assert last["vibration"] == BASELINES["Pump-A"]["vibration"]
    assert last["imputed_fields"] == ["vibration"]


@pytest.mark.parametrize("payload", [
    "not json", b"\xff\xfe", "[]", message(asset_id="Pump-Z"), message(asset_id=["Pump-A"]), message(temperature="hot"),
    message(temperature=True), message(temperature=float("nan")), '{"asset_id": "Pump-A"}',
])
def test_bad_messages_are_refused_with_a_reason(payload):
    with pytest.raises(ValueError):
        parse(payload)
