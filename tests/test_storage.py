"""Tests for the storage fallback, event bus and data-quality monitor."""

import time

from backend.db.store import TelemetryStore, create_store
from backend.streaming.event_bus import EventBus, create_bus
from backend.quality import assess_history, assess_series


def _reading(**overrides):
    base = {
        "equipment_id": "Pump-A",
        "temperature": 62.0,
        "vibration": 2.1,
        "pressure": 4.2,
        "energy": 12.5,
        "timestamp": time.time(),
    }
    base.update(overrides)
    return base


def test_store_falls_back_to_memory_and_round_trips():
    store = create_store(backend="influx", influx_config={"url": "http://127.0.0.1:1"})
    assert store.status()["backend"] == "memory"
    store.write(_reading(timestamp=1.0))
    store.write(_reading(timestamp=2.0))
    rows = store.query("Pump-A", limit=10)
    assert len(rows) == 2
    assert rows[-1]["timestamp"] == 2.0
    status = store.status()
    assert status["written"] == 2
    assert status["query_backend"] == "memory"


def test_store_clear_and_limit():
    store = TelemetryStore(maxlen=5)
    for i in range(10):
        store.write(_reading(timestamp=float(i)))
    rows = store.query("Pump-A", limit=100)
    assert len(rows) == 5
    assert rows[-1]["timestamp"] == 9.0
    store.clear()
    assert store.query("Pump-A") == []


def test_event_bus_memory_mode_publishes_without_broker():
    bus = create_bus(backend="kafka", bootstrap_servers="127.0.0.1:1")
    assert bus.status()["backend"] == "memory"
    assert bus.publish({"type": "tick"}) is True
    assert bus.status()["published"] == 1
    assert bus.status()["errors"] == 0


def test_event_bus_counts_producer_errors():
    class BrokenProducer:
        def send(self, *args, **kwargs):
            raise RuntimeError("broker down")

    bus = EventBus(producer=BrokenProducer())
    assert bus.publish({"type": "tick"}) is False
    assert bus.status()["errors"] == 1
    assert "broker down" in bus.status()["last_error"]


def test_quality_flags_missing_duplicates_gaps_and_range():
    now = 100.0
    rows = [
        _reading(timestamp=now - 10, temperature=None),
        _reading(timestamp=now - 9, vibration=999.0),
        _reading(timestamp=now - 9),
        _reading(timestamp=now - 1),
    ]
    result = assess_series(rows, now=now)
    assert result["missing"] == 1
    assert result["duplicates"] == 1
    assert result["gaps"] == 1
    assert result["out_of_range"] == 1
    assert 0.0 <= result["score"] < 1.0
    assert result["issues"]


def test_quality_history_ok_for_clean_data():
    now = 1000.0
    history = {
        "Pump-A": [_reading(timestamp=now - i) for i in range(5, -1, -1)],
    }
    result = assess_history(history, now=now)
    assert result["status"] == "ok"
    assert result["overall_score"] == 1.0
    assert result["equipment"]["Pump-A"]["issues"] == []


def test_quality_empty_history_is_poor():
    result = assess_history({}, now=1000.0)
    assert result["overall_score"] == 0.0
    assert result["status"] == "poor"
