"""What to do about a machine, in order of urgency."""

SOON = 7 * 24  # hours


def priority(prediction):
    risk = prediction.get("failure_probability") or 0
    if prediction.get("limit_exceeded") or risk > 0.5:
        return "CRITICAL"
    if risk > 0.2 or prediction.get("is_anomaly"):
        return "HIGH"
    return "NORMAL"


def recommend(prediction, diagnosis):
    actions = []
    hours = prediction.get("remaining_useful_life_hours")
    risk = prediction.get("failure_probability") or 0
    if prediction.get("limit_exceeded"):
        actions.append("Operating limit exceeded: reduce the load or stop the machine, then inspect it.")
    if risk > 0.5:
        horizon = prediction["risk_horizon_hours"]
        actions.append(f"Plan the intervention now: {risk:.0%} risk of reaching a limit within {horizon} h.")
    elif hours is not None and hours < SOON:
        actions.append(f"Schedule maintenance this week: about {hours:.0f} h of life left.")
    if prediction.get("is_anomaly"):
        actions.append(f"Sudden change in {prediction['anomaly_signal']}: check the sensor first, then the machine.")
    actions += [found["inspection"] for found in diagnosis[:1]]
    return actions or ["No action needed."]
