"""Score the live models on simulated lives they never saw, and write the report.

    python scripts/evaluate_live_models.py

Every model is compared with a trivial alternative, because an error in hours
means nothing on its own.
"""

import os
import sys

import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.data.generator import EQUIPMENT
from backend.data.lives import simulate
from backend.ml.anomaly import MIN_REFERENCE
from backend.ml.models import ModelManager
from backend.ml.rul import RISK_HORIZON, examples

UNSEEN = 90_000  # seeds far from the ones used for training and calibration


def anomaly_scores(detector, equipment_id, seed, lives=8, ticks=700):
    """False alarms on undisturbed readings and detections at injected anomalies."""
    run = simulate(equipment_id, lives, ticks, seed)
    # calm: what remains of earlier transients is below the sensor noise
    calm = np.abs(run.disturbance[:, :, 0]) < 0.6
    false_alarms, detected = [], []
    for i in range(lives):
        end = run.end[i] if run.end[i] >= 0 else ticks
        for t in range(MIN_REFERENCE, end):
            if not (calm[t, i] or run.injected[t, i]):
                continue
            score, _ = detector.score(run.readings[t, i], run.readings[:t, i])
            (detected if run.injected[t, i] else false_alarms).append(score > 1)
    return float(np.mean(false_alarms)), float(np.mean(detected)), len(detected)


def life_scores(model, equipment_id, seed, lives=100):
    x, over, left, number = examples(equipment_id, lives, seed)
    hours = model.hours(x, over)
    error = np.abs(hours - left)
    soon = left <= RISK_HORIZON
    risk = model.risk(hours, over)
    rate = soon.mean()
    return {
        "life": float(np.median([left[number == i].max() for i in range(lives)])),
        "mae": float(error.mean()),
        "constant_mae": float(np.abs(left - np.median(left)).mean()),
        "coverage": float((error <= model.margin).mean()),
        "margin": model.margin,
        "auc": float(roc_auc_score(soon, risk)),
        "average_precision": float(average_precision_score(soon, risk)),
        "brier": float(brier_score_loss(soon, risk)),
        "constant_brier": float(rate * (1 - rate)),
        "base_rate": float(rate),
    }


def evaluate(models):
    out = {}
    for i, e in enumerate(EQUIPMENT):
        false_alarms, detected, injected = anomaly_scores(models.anomaly[e], e, UNSEEN + i)
        out[e] = {
            "false_alarms": false_alarms,
            "detected": detected,
            "injected": injected,
            **life_scores(models.life[e], e, UNSEEN + 10 + i),
        }
    return out


def report(results):
    lines = [
        "# Live models: results on unseen simulated lives",
        "",
        "Written by `scripts/evaluate_live_models.py`. Everything here is simulated: it",
        "shows that the models recover what the simulator hides, not that they would",
        "work on a real machine.",
        "",
        "## Sudden anomalies",
        "",
        "One detector per machine. False alarms are counted on readings no transient disturbs.",
        "",
        "| Machine | False alarms | Injected anomalies seen |",
        "| --- | --- | --- |",
    ]
    lines += [
        f"| {e} | {r['false_alarms']:.2%} | {r['detected']:.1%} of {r['injected']} |" for e, r in results.items()
    ]
    lines += [
        "",
        "## Remaining useful life",
        "",
        "Mean absolute error, against always answering the median remaining life.",
        "",
        "| Machine | Typical life | Error | Constant answer | Margin shown | Points inside the margin |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    lines += [
        f"| {e} | {r['life']:.0f} h | {r['mae']:.0f} h | {r['constant_mae']:.0f} h "
        f"| ± {r['margin']:.0f} h | {r['coverage']:.1%} |"
        for e, r in results.items()
    ]
    lines += [
        "",
        f"## Failure within {RISK_HORIZON} hours",
        "",
        "Brier score (lower is better), against always answering the average rate.",
        "",
        "| Machine | Share of failures | ROC AUC | Average precision | Brier | Constant answer |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    lines += [
        f"| {e} | {r['base_rate']:.1%} | {r['auc']:.3f} | {r['average_precision']:.3f} "
        f"| {r['brier']:.3f} | {r['constant_brier']:.3f} |"
        for e, r in results.items()
    ]
    lines += [
        "",
        "## What limits these results",
        "",
        "- All simulated lives of a machine wear at nearly the same pace, so its age alone",
        "  would predict its end better than the sensors do. The models do not use the age:",
        "  a real machine is loaded, repaired and restarted, and its age says much less.",
        "- One reading stands for one hour of wear. A plant that sends readings at another",
        "  pace needs a model trained at that pace.",
        "- Wear is the only failure mode simulated. Sudden breakage is not predicted.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    text = report(evaluate(ModelManager().train()))
    path = os.path.join(ROOT, "reports", "live-models.md")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print(text)
