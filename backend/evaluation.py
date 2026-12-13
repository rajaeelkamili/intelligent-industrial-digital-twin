"""Evaluation utilities: temporal splits and metrics."""

import numpy as np
from sklearn.metrics import precision_score, recall_score, f1_score, mean_squared_error, mean_absolute_error


def temporal_split(indices, train_frac=0.6, val_frac=0.2):
    n = len(indices)
    t = int(n * train_frac)
    v = int(n * (train_frac + val_frac))
    return indices[:t], indices[t:v], indices[v:]


def classification_metrics(y_true, y_pred):
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    return {
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "false_alarm_rate": float(((y_pred == 1) & (y_true == 0)).sum() / max(1, (y_true == 0).sum())),
    }


def regression_metrics(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    return {
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "mae": float(mean_absolute_error(y_true, y_pred)),
    }


def early_warning_lead_times(alert_times, failure_times):
    """Lead time between the *first* alarm of a run and the failure.

    Using the first alarm is what matters operationally: a later repeat alarm
    must not be allowed to shrink the warning window.
    """
    leads = []
    for f in failure_times:
        prior = [a for a in alert_times if a < f]
        if prior:
            leads.append(f - min(prior))
    return float(np.median(leads)) if leads else 0.0
