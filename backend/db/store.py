"""Bounded telemetry store with optional InfluxDB archival.

The in-memory ring buffer is always authoritative for the REST API, so the
application works on a laptop with no infrastructure. When InfluxDB is enabled
and reachable, every reading is also mirrored there for long-term retention.
Write failures never break the live loop: they are counted and surfaced in
``status()``. If the mirror keeps failing it is disabled until restart.
"""

import threading
import time
from collections import defaultdict, deque


class TelemetryStore:
    def __init__(self, maxlen=20000, influx=None):
        self._maxlen = maxlen
        self._influx = influx
        self._backend = "influx" if influx else "memory"
        self._lock = threading.Lock()
        self._buffers = defaultdict(lambda: deque(maxlen=maxlen))
        self._written = 0
        self._mirrored = 0
        self._errors = 0
        self._consecutive_errors = 0
        self._last_error = None
        self._last_write_ts = None

    def write(self, reading):
        equipment_id = reading.get("equipment_id", "unknown")
        with self._lock:
            self._buffers[equipment_id].append(dict(reading))
            self._written += 1
            self._last_write_ts = time.time()

        if self._influx:
            try:
                self._influx.write(reading)
                self._mirrored += 1
                self._consecutive_errors = 0
            except Exception as exc:  # never break the live loop
                self._errors += 1
                self._consecutive_errors += 1
                self._last_error = str(exc)
                if self._consecutive_errors >= 3:
                    self._influx = None
                    self._backend = "memory (influx disabled after errors)"

    def query(self, equipment_id, limit=120):
        limit = max(1, min(int(limit), self._maxlen))
        with self._lock:
            return list(self._buffers.get(equipment_id, ()))[-limit:]

    def clear(self):
        with self._lock:
            self._buffers.clear()

    def status(self):
        with self._lock:
            return {
                "backend": self._backend,
                "query_backend": "memory",
                "equipment": list(self._buffers),
                "buffered": {e: len(b) for e, b in self._buffers.items()},
                "written": self._written,
                "mirrored": self._mirrored,
                "errors": self._errors,
                "last_error": self._last_error,
                "last_write_ts": self._last_write_ts,
                "maxlen": self._maxlen,
            }


class InfluxMirror:
    """Thin wrapper around influxdb-client; constructed only when enabled."""

    def __init__(self, url, token, org, bucket, timeout_ms=3000):
        from influxdb_client import InfluxDBClient
        from influxdb_client.client.write_api import SYNCHRONOUS

        self._bucket = bucket
        self._client = InfluxDBClient(url=url, token=token, org=org, timeout=timeout_ms)
        self._write_api = self._client.write_api(write_options=SYNCHRONOUS)

    def ping(self):
        return bool(self._client.ping())

    def write(self, reading):
        from influxdb_client import Point

        point = (
            Point("telemetry")
            .tag("equipment_id", str(reading.get("equipment_id", "unknown")))
            .field("temperature", float(reading.get("temperature") or 0.0))
            .field("vibration", float(reading.get("vibration") or 0.0))
            .field("pressure", float(reading.get("pressure") or 0.0))
            .field("energy", float(reading.get("energy") or 0.0))
            .field("degradation", float(reading.get("degradation") or 0.0))
            .time(int(float(reading.get("timestamp", time.time())) * 1e9), write_precision="NS")
        )
        self._write_api.write(bucket=self._bucket, record=point)


def create_store(backend="memory", maxlen=20000, influx_config=None):
    """Build a store, falling back to memory if InfluxDB cannot be reached."""
    if backend == "influx" and influx_config:
        try:
            mirror = InfluxMirror(**influx_config)
            if mirror.ping():
                return TelemetryStore(maxlen=maxlen, influx=mirror)
        except Exception:
            pass
    return TelemetryStore(maxlen=maxlen)
