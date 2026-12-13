"""Event bus with optional Kafka publishing and in-memory counters.

The simulator loop always calls ``publish``. With Kafka disabled (default) the
call is a cheap no-op that increments counters, so the app runs anywhere.
"""

import json
import threading
import time


class EventBus:
    def __init__(self, producer=None, topic="industrial-events"):
        self._producer = producer
        self._topic = topic
        self._backend = "kafka" if producer else "memory"
        self._lock = threading.Lock()
        self._published = 0
        self._errors = 0
        self._last_error = None
        self._last_publish_ts = None

    def publish(self, event):
        with self._lock:
            self._published += 1
            self._last_publish_ts = time.time()
        if not self._producer:
            return True
        try:
            self._producer.send(self._topic, json.dumps(event).encode("utf-8"))
            return True
        except Exception as exc:
            with self._lock:
                self._errors += 1
                self._last_error = str(exc)
            return False

    def status(self):
        return {
            "backend": self._backend,
            "topic": self._topic,
            "published": self._published,
            "errors": self._errors,
            "last_error": self._last_error,
            "last_publish_ts": self._last_publish_ts,
        }

    def close(self):
        if self._producer:
            try:
                self._producer.close()
            except Exception:
                pass


def create_bus(backend="memory", bootstrap_servers="localhost:9092", topic="industrial-events"):
    if backend == "kafka":
        try:
            from kafka import KafkaProducer

            producer = KafkaProducer(
                bootstrap_servers=bootstrap_servers.split(","),
                retries=1,
                request_timeout_ms=3000,
                max_block_ms=3000,
            )
            return EventBus(producer=producer, topic=topic)
        except Exception:
            pass
    return EventBus(topic=topic)
