"""Fault diagnosis: which failure modes fit what the four sensors show?

Rules, not a trained model. Each signal is compared with the healthy level of
its own machine, in healthy standard deviations, and only the failure modes
that exist on that type of machine are considered. With temperature, vibration,
pressure and energy alone, a rule points to an inspection, not to a certainty.
"""

import numpy as np

from backend.data.lives import SIGNALS
from backend.ml.anomaly import usual_level

RECENT = 150  # readings: a fault lasts, a disturbance passes
UNUSUAL = 5.0  # healthy standard deviations; about 3 % false diagnoses on a healthy machine

ROTATING = {"Pump-A", "Turbine-B", "Compressor-C", "Generator-D"}
# (name, machines, {signal: direction}, signals that must stay normal, inspection)
FAILURE_MODES = [
    ("bearing_degradation", ROTATING, {"vibration": 1, "temperature": 1}, (),
     "Inspect the bearings for pitting and check the lubrication."),
    ("misalignment", ROTATING, {"vibration": 1}, ("temperature",),
     "Check the coupling alignment and the balance of the rotor."),
    ("cooling_fault", ROTATING, {"temperature": 1}, ("vibration",),
     "Check the cooling circuit and the ambient temperature."),
    ("cavitation", {"Pump-A"}, {"pressure": -1, "vibration": 1}, (),
     "Check the suction conditions and the inlet strainer."),
    ("seal_leakage", {"Pump-A", "Compressor-C"}, {"pressure": -1}, ("vibration",),
     "Inspect the seals and look for a leak."),
    ("overload", ROTATING, {"energy": 1}, (),
     "Compare the load with the rated power."),
]


def diagnose(equipment_id, rows, level, spread):
    """Failure modes that fit the latest readings, strongest evidence first."""
    recent = usual_level(np.asarray(rows, dtype=float)[-RECENT:])
    z = dict(zip(SIGNALS, (recent - level) / spread))
    found = []
    for name, machines, signs, normal, inspection in FAILURE_MODES:
        if equipment_id not in machines:
            continue
        if all(z[s] * sign > UNUSUAL for s, sign in signs.items()) and all(abs(z[s]) <= UNUSUAL for s in normal):
            found.append({
                "failure_mode": name,
                "evidence": round(float(min(abs(z[s]) for s in signs)), 1),
                "supporting_signals": list(signs),
                "inspection": inspection,
            })
    # a mode explained by more signals is more specific
    return sorted(found, key=lambda f: (len(f["supporting_signals"]), f["evidence"]), reverse=True)
