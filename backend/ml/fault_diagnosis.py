"""Fault diagnosis: map sensor signatures to plausible failure modes."""

FAILURE_MODES = {
    "bearing_degradation": {
        "signals": ["vibration_rms", "vibration_band_high", "temperature_de"],
        "conditions": lambda r: r.get("vibration", 0) > 4.0 or r.get("temperature", 0) > 78,
        "inspection": "Inspect DE bearing for spalling/pitting; check lubrication.",
    },
    "cavitation": {
        "signals": ["discharge_pressure", "suction_pressure", "vibration_rms"],
        "conditions": lambda r: r.get("pressure", 0) < 2.0 and r.get("vibration", 0) > 3.0,
        "inspection": "Check suction conditions, NPSH, inlet strainer.",
    },
    "seal_leakage": {
        "signals": ["discharge_pressure", "flow_rate", "seal_leakage"],
        "conditions": lambda r: r.get("pressure", 0) < 3.0,
        "inspection": "Inspect mechanical seal, check leakage flow.",
    },
    "impeller_wear": {
        "signals": ["flow_rate", "energy_kw", "discharge_pressure"],
        "conditions": lambda r: r.get("energy", 0) > 20 and r.get("pressure", 0) < 4.0,
        "inspection": "Inspect impeller for erosion/wear; performance test.",
    },
    "misalignment": {
        "signals": ["vibration_rms", "vibration_2x"],
        "conditions": lambda r: r.get("vibration", 0) > 3.5,
        "inspection": "Check coupling alignment; perform laser alignment.",
    },
}


def diagnose(reading, prediction):
    results = []
    r = {
        "temperature": reading.get("temperature", 0),
        "vibration": reading.get("vibration", 0),
        "pressure": reading.get("pressure", 0),
        "energy": reading.get("energy", 0),
    }
    for name, spec in FAILURE_MODES.items():
        if spec["conditions"](r):
            # confidence heuristic from prediction + signal strength
            conf = 0.5
            if prediction.get("is_anomaly"):
                conf += 0.2
            conf = min(0.95, conf + (r["vibration"] / 10.0) * 0.1)
            results.append({
                "failure_mode": name,
                "confidence": round(conf, 3),
                "supporting_signals": spec["signals"],
                "inspection": spec["inspection"],
            })
    if not results:
        results.append({
            "failure_mode": "none_detected",
            "confidence": 0.9,
            "supporting_signals": [],
            "inspection": "No plausible fault; continue monitoring.",
        })
    results.sort(key=lambda x: x["confidence"], reverse=True)
    return results
