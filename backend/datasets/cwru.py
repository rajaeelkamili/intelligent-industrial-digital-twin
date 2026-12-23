"""CWRU bearing recordings: can a fault type never seen in training be detected?

The 40 recordings cover 9 fault types and a healthy bearing, each at 4 motor
loads. A random split puts the same fault, at a neighbouring load, on both
sides and always looks perfect. Here each test recording comes from a fault type and a
load that are both absent from the training set.
"""

import pandas as pd
from scipy.stats import beta
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

METADATA = {"file", "label", "fault", "fault_type", "severity", "load"}


def interval(hits, total, confidence=0.95):
    """Exact (Clopper-Pearson) interval of a proportion."""
    tail = (1 - confidence) / 2
    low = beta.ppf(tail, hits, total - hits + 1) if hits else 0.0
    high = beta.ppf(1 - tail, hits + 1, total - hits) if hits < total else 1.0
    return [round(float(low), 3), round(float(high), 3)]


def _rate(hits, total):
    return {"count": int(hits), "of": int(total), "rate": round(hits / total, 3), "interval_95": interval(hits, total)}


def evaluate(path):
    df = pd.read_csv(path)
    # files of one label are listed by increasing motor load
    df["load"] = df.groupby("label").cumcount()
    columns = [c for c in df.columns if c not in METADATA]
    faults = [label for label in df["label"].unique() if (df.loc[df["label"] == label, "fault"] == 1).all()]

    detected = 0
    false_alarm = {load: False for load in df["load"].unique()}
    for label in faults:
        for load in false_alarm:
            train = df[(df["label"] != label) & (df["load"] != load)]
            test = df[(df["load"] == load) & ((df["label"] == label) | (df["fault"] == 0))]
            model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, class_weight="balanced"))
            predicted = model.fit(train[columns], train["fault"]).predict(test[columns])
            detected += int(predicted[(test["fault"] == 1).to_numpy()].sum())
            # one healthy recording per load: it counts once, whatever the number of models
            false_alarm[load] |= bool(predicted[(test["fault"] == 0).to_numpy()].any())

    healthy, faulty = df[df["fault"] == 0], df[df["fault"] == 1]
    return {
        "recordings": {"healthy": len(healthy), "faulty": len(faulty)},
        "protocol": "leave one fault type and one motor load out",
        "features": columns,
        "faults_detected": _rate(detected, len(faulty)),
        "false_alarms": _rate(sum(false_alarm.values()), len(healthy)),
        "vibration_level_alone": {
            "highest_healthy_rms": float(healthy["rms"].max()),
            "lowest_faulty_rms": float(faulty["rms"].min()),
            "separates_every_recording": bool(healthy["rms"].max() < faulty["rms"].min()),
        },
    }
