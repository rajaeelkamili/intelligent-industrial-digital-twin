"""Alert de-duplication.

A condition that persists for minutes must not create one alert per tick. The
gate emits at most one alert per (asset, kind) per cooldown window, while
letting a different kind (anomaly vs high risk) through immediately.
"""

import time


class AlertGate:
    def __init__(self, cooldown_seconds=120.0):
        if cooldown_seconds < 0:
            raise ValueError("cooldown_seconds must be non-negative")
        self.cooldown_seconds = float(cooldown_seconds)
        self._last = {}

    def allow(self, equipment_id, kind, now=None):
        now = time.time() if now is None else now
        key = (equipment_id, kind)
        last = self._last.get(key)
        if last is not None and (now - last) < self.cooldown_seconds:
            return False
        self._last[key] = now
        return True

    def forget(self, equipment_id):
        """Let the next alert of this asset through."""
        self._last = {key: ts for key, ts in self._last.items() if key[0] != equipment_id}

    def clear(self):
        self._last.clear()

    def state(self):
        return {f"{equipment}:{kind}": ts for (equipment, kind), ts in self._last.items()}
