"""Recommendation engine (stub)."""


def generate_recommendations(equipment_id: str, context: dict):
    recs = []
    if context.get("temperature", 0) > 80:
        recs.append("High temperature detected: schedule cooling system inspection.")
    if context.get("vibration", 0) > 5:
        recs.append("Elevated vibration: check bearing alignment.")
    if not recs:
        recs.append("Equipment operating within normal parameters.")
    return recs
