import pytest

from backend.data.generator import BASELINES
from backend.iot.mqtt_ingestion import parse
from backend.main import plant
from backend.planning import STOP_HOURS, suggest


def _no_overlap(starts):
    ordered = sorted(starts.values())
    return all(b - a >= STOP_HOURS for a, b in zip(ordered, ordered[1:], strict=False))


def test_stops_are_as_late_as_possible_without_overlap():
    assert suggest({"a": 1000, "b": 300}) == {"a": 1000, "b": 300}
    starts = suggest({"a": 500, "b": 490, "c": 495})
    assert _no_overlap(starts)
    assert max(starts.values()) == 500
    assert all(starts[e] <= deadline for e, deadline in {"a": 500, "b": 490, "c": 495}.items())


def test_when_time_is_short_the_most_urgent_goes_first():
    starts = suggest({"a": 30, "b": 0, "c": 10})
    assert _no_overlap(starts)
    assert starts["b"] == 0 < starts["c"] < starts["a"]
    assert suggest({}) == {}


def test_a_planned_stop_comes_closer_then_repairs_the_simulated_machine(client, running):
    plant.simulator.degradation["Turbine-B"] = 0.04
    assert client.put("/api/stops/Turbine-B", json={"in_hours": 3}).json()["stops"] == {"Turbine-B": 3}
    plant.tick()
    assert client.get("/api/stops").json()["stops"]["Turbine-B"] <= 2
    for _ in range(4):
        plant.tick()
    assert "Turbine-B" not in plant.planned_stops()
    assert plant.simulator.degradation["Turbine-B"] < 0.01
    assert len(plant.history["Turbine-B"]) < 10  # the old life is not mixed with the new one
    assert "REPAIRED" in {a["type"] for a in plant.alerts if a["equipment_id"] == "Turbine-B"}


def test_a_real_machine_is_only_reminded(client, running):
    reading = parse(f'{{"asset_id": "Pump-A", "temperature": {BASELINES["Pump-A"]["temperature"]}, "vibration": 2.1, "pressure": 4.2, "energy": 12.5}}')
    for _ in range(5):
        plant.receive(dict(reading))
    plant.plan_stop("Pump-A", 0)
    plant.tick()
    assert plant.alerts[0]["type"] == "STOP_DUE"
    assert len(plant.history["Pump-A"]) >= 5
    plant.reset()


def test_all_stops_fit_before_the_worst_case(client, running):
    deadlines = {e: s["prediction"]["rul_interval"][0] for e, s in plant.state.items()}
    planned = client.post("/api/stops/suggest").json()["stops"]
    assert set(planned) == set(deadlines)
    assert _no_overlap(planned)
    assert all(planned[e] <= deadlines[e] for e in planned)
    assert client.delete("/api/stops/Pump-A").json()["stops"].keys() == planned.keys() - {"Pump-A"}
    client.post("/api/reset")
    assert client.get("/api/stops").json()["stops"] == {}


@pytest.mark.parametrize("body", [{"in_hours": -1}, {"in_hours": 1e9}, {}])
def test_impossible_stops_are_refused(client, body):
    assert client.put("/api/stops/Pump-A", json=body).status_code == 422
    assert client.put("/api/stops/Pump-Z", json={"in_hours": 5}).status_code == 404


def test_trace_follows_the_state(client, running):
    trace = client.get("/api/trace").json()["Pump-A"]
    assert len(trace) >= 40
    assert trace[0][4] is None  # too early for an estimate
    assert trace[-1][4] is not None
    assert client.get("/api/machines").json()["machines"]["Pump-A"]["margin_hours"] > 0
