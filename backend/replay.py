"""Historical replay controller."""

import time


class ReplayController:
    def __init__(self, history):
        self.history = history  # dict asset_id -> list of readings
        self.cursor = 0
        self.playing = False
        self.speed = 1.0

    def load(self, asset_id):
        self.asset_id = asset_id
        self.series = list(self.history.get(asset_id, []))
        self.cursor = 0

    def step(self):
        if self.cursor >= len(self.series):
            return None
        r = self.series[self.cursor]
        self.cursor += 1
        return r

    def reset(self):
        self.cursor = 0

    def progress(self):
        total = len(getattr(self, "series", []))
        return {"cursor": self.cursor, "total": total, "done": self.cursor >= total}
