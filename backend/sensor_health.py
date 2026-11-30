"""Sensor health monitoring and missing-data resilience."""

from collections import deque


class SensorHealthMonitor:
    def __init__(self, window=20):
        self.window = window
        self.history = {}

    def update(self, asset_id, signals):
        self.history.setdefault(asset_id, {})
        for k, v in signals.items():
            self.history[asset_id].setdefault(k, deque(maxlen=self.window))
            self.history[asset_id][k].append(v)

    def assess(self, asset_id, signals):
        out = {}
        hist = self.history.get(asset_id, {})
        for k, v in signals.items():
            h = hist.get(k, [])
            status = "good"
            if v is None:
                status = "missing"
            elif len(h) >= 5 and len(set(round(x, 4) for x in h)) == 1:
                status = "stuck"
            elif len(h) >= 3 and abs(v - (sum(h)/len(h))) > 3 * (max(h)-min(h)+1e-6):
                status = "spike"
            # range checks
            limits = {"temperature": (0, 120), "vibration": (0, 20), "pressure": (0, 20), "energy": (0, 200)}
            for key, (lo, hi) in limits.items():
                if key in k.lower() and (v < lo or v > hi):
                    status = "out_of_range"
            out[k] = status
        return out

    def fill_missing(self, signals, last_good):
        out = dict(signals)
        for k, v in list(out.items()):
            if v is None:
                out[k] = last_good.get(k)
        return out
