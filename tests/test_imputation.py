"""Tests for imputation and controlled sensor-fault injection."""

from backend.data.generator import TelemetryGenerator
from backend.imputation import Imputer
from backend.quality import assess_series


def test_imputer_replaces_missing_with_last_good_value():
    imputer = Imputer()
    first = imputer.impute(
        {"equipment_id": "Pump-A", "temperature": 62.0, "vibration": 2.0, "pressure": 4.0, "energy": 12.0}
    )
    assert first["imputed"] is False

    second = imputer.impute(
        {"equipment_id": "Pump-A", "temperature": None, "vibration": 2.1, "pressure": 4.1, "energy": 12.1}
    )
    assert second["temperature"] == 62.0
    assert second["imputed_fields"] == ["temperature"]
    assert second["imputed"] is True
    assert imputer.status()["total_imputed"] == 1
    assert imputer.status()["by_field"]["temperature"] == 1


def test_imputer_uses_zero_when_no_history():
    imputer = Imputer()
    cleaned = imputer.impute(
        {"equipment_id": "Turbine-B", "temperature": None, "vibration": 1.0, "pressure": 2.0, "energy": 3.0}
    )
    assert cleaned["temperature"] == 0.0
    assert cleaned["imputed"] is True


def test_generator_injects_faults_when_rate_is_one():
    gen = TelemetryGenerator(fault_rate=1.0)
    kinds = set()
    for _ in range(60):
        tick = gen.tick()
        for reading in tick.values():
            assert "quality_fault" in reading
            kinds.add(reading["quality_fault"].split(":")[0])
    assert {"missing", "out_of_range", "duplicate_timestamp"} <= kinds


def test_generator_clean_when_rate_is_zero():
    gen = TelemetryGenerator(fault_rate=0.0)
    for _ in range(10):
        for reading in gen.tick().values():
            assert "quality_fault" not in reading
            assert reading["simulated"] is True


def test_quality_detects_injected_faults():
    gen = TelemetryGenerator(fault_rate=1.0)
    readings = []
    for _ in range(40):
        readings.extend(gen.tick().values())
    result = assess_series(readings, now=max(r["timestamp"] for r in readings))
    assert result["missing"] > 0
    assert result["out_of_range"] > 0
    assert result["duplicates"] > 0
    assert result["score"] < 0.9
