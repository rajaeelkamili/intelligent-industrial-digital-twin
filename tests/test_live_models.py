import numpy as np
import pytest

from backend.data.generator import BASELINES, EQUIPMENT, GROUND_TRUTH, TelemetryGenerator
from backend.data.lives import SIGNALS, simulate
from backend.main import plant
from backend.ml.fault_diagnosis import diagnose
from backend.ml.rul import examples
from scripts.evaluate_live_models import anomaly_scores


def _readings(rows):
    return [dict(zip(SIGNALS, row, strict=True)) for row in rows]


@pytest.mark.parametrize("equipment_id", EQUIPMENT)
def test_every_machine_has_few_false_alarms_and_sees_the_anomalies(models, equipment_id):
    false_alarms, detected, _ = anomaly_scores(models.anomaly[equipment_id], equipment_id, seed=700, lives=3)
    assert false_alarms < 0.05
    assert detected > 0.95


@pytest.mark.parametrize("equipment_id", EQUIPMENT)
def test_remaining_life_beats_a_constant_and_keeps_its_margin(models, equipment_id):
    model = models.life[equipment_id]
    x, over, left, _ = examples(equipment_id, 40, seed=800)
    error = np.abs(model.hours(x, over) - left)
    assert error.mean() < 0.75 * np.abs(left - np.median(left)).mean()
    assert (error <= model.margin).mean() >= 0.9


@pytest.mark.parametrize("equipment_id", EQUIPMENT)
def test_remaining_life_reads_the_sensors_only(models, equipment_id):
    run = simulate(equipment_id, 1, 3000, seed=900)
    end = int(run.end[0])
    young = models.assess(equipment_id, _readings(run.readings[: end // 4, 0]))
    old = models.assess(equipment_id, _readings(run.readings[: end - 5, 0]))
    assert young["remaining_useful_life_hours"] > old["remaining_useful_life_hours"]
    assert young["failure_probability"] < old["failure_probability"]


def test_a_passing_spike_does_not_shorten_a_life_but_a_lasting_one_does(models):
    rows = np.tile([BASELINES["Pump-A"][s] for s in SIGNALS], (200, 1))
    rows += np.random.default_rng(0).normal(0, 0.05, rows.shape)
    spike = rows.copy()
    spike[-1, 0] = 90
    result = models.assess("Pump-A", _readings(spike))
    assert result["limit_exceeded"] and result["is_anomaly"]
    assert result["anomaly_signal"] == "temperature"
    assert result["remaining_useful_life_hours"] > 500
    spike[-150:, 0] = 90
    result = models.assess("Pump-A", _readings(spike))
    assert result["remaining_useful_life_hours"] == 0
    assert result["failure_probability"] == 1


def test_no_estimate_before_enough_history(models):
    rows = [[BASELINES["Pump-A"][s] for s in SIGNALS]] * 5
    result = models.assess("Pump-A", _readings(rows))
    assert result["remaining_useful_life_hours"] is None
    assert result["is_anomaly"] is False


def test_the_simulator_secrets_never_reach_the_api(client, running):
    text = client.get("/api/snapshot").text + client.get("/api/history/Pump-A").text
    assert "Pump-A" in text
    assert not any(f'"{secret}"' in text for secret in GROUND_TRUTH)


@pytest.mark.parametrize("equipment_id", EQUIPMENT)
def test_a_healthy_machine_has_no_diagnosis(models, equipment_id):
    detector = models.anomaly[equipment_id]
    rows = [[BASELINES[equipment_id][s] for s in SIGNALS]] * 10
    assert diagnose(equipment_id, rows, detector.level, detector.spread) == []


@pytest.mark.parametrize("equipment_id", EQUIPMENT)
def test_a_passing_disturbance_is_rarely_diagnosed_as_a_fault(models, equipment_id):
    detector = models.anomaly[equipment_id]
    run = simulate(equipment_id, 10, 600, seed=950, wear_rate=0.0)
    found = [
        bool(diagnose(equipment_id, run.readings[t - 150 : t, i], detector.level, detector.spread))
        for i in range(10) for t in range(150, 600, 10)
    ]
    assert np.mean(found) < 0.08


def test_diagnosis_depends_on_the_signals_and_the_type_of_machine(models):
    def modes(e, **moves):
        d = models.anomaly[e]
        row = [BASELINES[e][s] + moves.get(s, 0) * d.spread[i] for i, s in enumerate(SIGNALS)]
        return [f["failure_mode"] for f in diagnose(e, [row] * 10, d.level, d.spread)]

    assert modes("Turbine-B", vibration=9, temperature=9) == ["bearing_degradation"]
    assert modes("Turbine-B", vibration=9) == ["misalignment"]
    assert modes("Pump-A", pressure=-9, vibration=9) == ["cavitation", "misalignment"]
    assert modes("Generator-D", pressure=-9) == []


def test_fast_and_live_simulators_share_the_same_physics():
    for anomaly_rate, tolerance in ((0.0, 0.02), (0.05, 0.05)):
        gen = TelemetryGenerator(seed=3, anomaly_rate=anomaly_rate)
        live = {e: [] for e in EQUIPMENT}
        for _ in range(4000):
            for e, r in gen.tick().items():
                live[e].append([r[s] for s in SIGNALS])
        for i, e in enumerate(EQUIPMENT):
            fast = simulate(e, 20, 4000, seed=i, anomaly_rate=anomaly_rate).readings.mean(axis=(0, 1))
            assert np.mean(live[e], axis=0) == pytest.approx(fast, rel=tolerance)


def test_what_if_changes_nothing_and_every_scenario_answers(client, running):
    before = list(plant.history["Pump-A"])
    for scenario in client.get("/api/scenarios").json():
        results = client.post(f"/api/scenarios/{scenario['name']}/run").json()
        assert set(results) == set(EQUIPMENT)
    assert list(plant.history["Pump-A"])[: len(before)] == before
    overheat = client.post("/api/scenarios/overheat/run").json()
    assert all(r["prediction"]["limit_exceeded"] and r["prediction"]["failure_probability"] == 1 for r in overheat.values())
    spike = client.post("/api/scenarios/energy_spike/run").json()
    assert "overload" in [d["failure_mode"] for d in spike["Pump-A"]["diagnosis"]]


def test_more_wear_never_means_more_life(client, running):
    lives = [
        client.post("/api/simulate", json={"equipment_id": "Pump-A", "degradation_delta": w}).json()["Pump-A"][
            "prediction"]["remaining_useful_life_hours"]
        for w in (0, 0.05, 0.1, 0.3)
    ]
    assert lives[0] > 5 * lives[-1]
    assert all(a + 60 >= b for a, b in zip(lives, lives[1:], strict=False))  # the plant ticks between calls


def test_a_plant_that_just_started_says_it_does_not_know(client):
    plant.reset()
    plant.tick()
    result = client.post("/api/scenarios/energy_spike/run").json()["Pump-A"]["prediction"]
    assert result["failure_probability"] is None
    assert result["remaining_useful_life_hours"] is None
