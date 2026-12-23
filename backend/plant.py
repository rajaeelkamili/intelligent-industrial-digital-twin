"""The live state of the plant, and the single path every reading goes through.

Simulated or received over MQTT, a reading is stored, cleaned, assessed and
turned into alerts the same way. As soon as a machine sends real readings, the
simulator leaves it alone.
"""

import time
from collections import deque

from backend.alerting import AlertGate
from backend.data.generator import EQUIPMENT, GROUND_TRUTH, TelemetryGenerator, healthy_readings
from backend.data.lives import SIGNALS
from backend.drift import DriftMonitor
from backend.imputation import Imputer
from backend.ml.fault_diagnosis import diagnose
from backend.ml.models import ModelManager, as_rows
from backend.planning import RESERVE_HOURS, suggest
from backend.sensor_health import SensorHealthMonitor
from backend.services.recommender import priority, recommend

HISTORY = 300  # readings kept per machine, the window of the life model
REAL_TIMEOUT = 60.0  # seconds without a real reading before the simulator takes over
HIGH_RISK = 0.5


class Plant:
    def __init__(self, store, fault_rate=0.0):
        self.store = store
        self.simulator = TelemetryGenerator(fault_rate=fault_rate)
        self.models = ModelManager()
        self.imputer = Imputer()
        self.sensors = SensorHealthMonitor()
        self.drift = DriftMonitor()
        self.gate = AlertGate(cooldown_seconds=120.0)
        self.alerts = deque(maxlen=100)
        self.history = {e: deque(maxlen=HISTORY) for e in EQUIPMENT}
        self.raw_history = {e: deque(maxlen=HISTORY) for e in EQUIPMENT}
        self.trace = {e: deque(maxlen=HISTORY) for e in EQUIPMENT}
        self.hours = dict.fromkeys(EQUIPMENT, 0)  # one reading stands for one hour
        self.stops = {}  # machine -> hour of its planned stop
        self.state = {}
        self.last_real = {}

    def train(self):
        self.models.train()
        self.drift.fit(healthy_readings(seed=1, ticks=6000), healthy_readings(seed=2, ticks=12000))

    # ---------- readings ----------
    def tick(self):
        """One step of the simulator, for the machines that send nothing real."""
        self._run_due_stops()
        now = time.time()
        for e, reading in self.simulator.tick().items():
            if now - self.last_real.get(e, 0.0) < REAL_TIMEOUT:
                continue
            if e in self.last_real:  # the real feed stopped: do not mix the two histories
                del self.last_real[e]
                self._forget(e)
            self._ingest({k: v for k, v in reading.items() if k not in GROUND_TRUTH})

    def receive(self, reading):
        """A reading that comes from outside."""
        e = reading["equipment_id"]
        if e not in self.last_real:
            self._forget(e)
        self.last_real[e] = time.time()
        self._ingest(reading)

    def _ingest(self, reading):
        e = reading["equipment_id"]
        self.hours[e] += 1
        self.raw_history[e].append(dict(reading))
        self.store.write(reading)
        if any(reading[s] is None for s in SIGNALS) and not self.history[e]:
            return  # nothing to fill the gap with yet
        reading = self.imputer.impute(reading)
        self.history[e].append(reading)
        self.drift.update(e, reading)
        signals = {s: reading[s] for s in SIGNALS}
        self.sensors.update(e, signals)
        prediction = self.models.assess(e, self.history[e])
        diagnosis = self._diagnose(e, self.history[e])
        self.trace[e].append([
            *signals.values(), prediction["remaining_useful_life_hours"], prediction["failure_probability"]
        ])
        self.state[e] = {
            "recent_hours": len(self.trace[e]),
            "reading": reading,
            "prediction": prediction,
            "diagnosis": diagnosis,
            "recommendations": recommend(prediction, diagnosis),
            "sensor_health": self.sensors.assess(e, signals),
        }
        self._alert(e, prediction)

    def _diagnose(self, e, readings, shift=None):
        detector = self.models.anomaly[e]
        rows = as_rows(readings) + [(shift or {}).get(s, 0.0) for s in SIGNALS]
        return diagnose(e, rows, detector.level, detector.spread)

    def _alert(self, e, prediction):
        now = time.time()
        risk = prediction["failure_probability"] or 0
        messages = {
            "LIMIT": prediction["limit_exceeded"] and "operating limit exceeded",
            "HIGH_RISK": risk > HIGH_RISK
            and f"{risk:.0%} risk of reaching a limit within {prediction['risk_horizon_hours']} h",
            "ANOMALY": prediction["is_anomaly"]
            and f"sudden change in {prediction['anomaly_signal']} ({prediction['anomaly_score']} x the alert level)",
        }
        for kind, message in messages.items():
            # one alert per machine and kind per cooldown, not one per second
            if message and self.gate.allow(e, kind, now=now):
                self.alerts.appendleft({"ts": now, "equipment_id": e, "type": kind, "message": f"{e}: {message}"})

    def _forget(self, e):
        self.history[e].clear()
        self.raw_history[e].clear()
        self.trace[e].clear()
        self.drift.forget(e)
        self.state.pop(e, None)
        self.gate.forget(e)

    def reset(self):
        self.simulator.reset()
        for e in EQUIPMENT:
            self._forget(e)
        self.last_real.clear()
        self.stops.clear()
        self.imputer.clear()
        self.sensors.history.clear()
        self.drift.reset()
        self.store.clear()
        self.alerts.clear()
        self.gate.clear()

    # ---------- stops ----------
    def plan_stop(self, e, in_hours):
        self.stops[e] = self.hours[e] + in_hours

    def cancel_stop(self, e):
        self.stops.pop(e, None)

    def planned_stops(self):
        """Hours left before each planned stop."""
        return {e: max(at - self.hours[e], 0) for e, at in self.stops.items()}

    def suggested_stops(self):
        """One stop per machine whose life is known, ahead of the low end of its interval."""
        intervals = {e: s["prediction"]["rul_interval"] for e, s in self.state.items()}
        return suggest({e: max(interval[0] - RESERVE_HOURS, 0) for e, interval in intervals.items() if interval})

    def _run_due_stops(self):
        for e in [e for e, at in self.stops.items() if self.hours[e] >= at]:
            del self.stops[e]
            if self.source(e) == "mqtt":  # only people can repair a real machine
                kind, message = "STOP_DUE", "the planned stop is due"
            else:
                self.simulator.repair(e)
                self._forget(e)
                kind, message = "REPAIRED", "maintenance done, a new life starts"
            self.alerts.appendleft({"ts": time.time(), "equipment_id": e, "type": kind, "message": f"{e}: {message}"})

    # ---------- questions ----------
    def snapshot(self):
        return {e: self.state.get(e) for e in EQUIPMENT}

    def source(self, e):
        return "mqtt" if e in self.last_real else "simulator"

    def recommendations(self, e):
        return (self.state.get(e) or {}).get("recommendations", [])

    def what_if(self, e, shift):
        """The machine as it would be if every signal had moved for good. Nothing is changed."""
        if not self.history[e]:
            return None
        latest = self.history[e][-1]
        prediction = self.models.assess(e, self.history[e], shift)
        diagnosis = self._diagnose(e, self.history[e], shift)
        return {
            "reading": {**latest, **{s: round(latest[s] + shift.get(s, 0.0), 3) for s in SIGNALS}},
            "prediction": prediction,
            "diagnosis": diagnosis,
            "recommendations": recommend(prediction, diagnosis),
        }

    def maintenance(self):
        rows = [
            {
                "equipment_id": e,
                "failure_probability": s["prediction"]["failure_probability"],
                "remaining_useful_life_hours": s["prediction"]["remaining_useful_life_hours"],
                "is_anomaly": s["prediction"]["is_anomaly"],
                "priority": priority(s["prediction"]),
            }
            for e, s in self.state.items()
        ]
        return sorted(rows, key=lambda r: r["failure_probability"] or 0, reverse=True)

    def energy(self):
        """Recent consumption against the healthy level of the same machine."""
        out = {}
        for e in EQUIPMENT:
            values = [r["energy"] for r in self.history[e]]
            if not values:
                out[e] = None
                continue
            mean = sum(values) / len(values)
            healthy = float(self.models.anomaly[e].level[SIGNALS.index("energy")])
            out[e] = {
                "mean": round(mean, 2),
                "peak": round(max(values), 2),
                "latest": values[-1],
                "healthy_level": round(healthy, 2),
                "change_percent": round(100 * (mean / healthy - 1), 1),
            }
        return out
