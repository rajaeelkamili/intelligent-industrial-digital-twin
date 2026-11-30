"""Uncertainty estimation helpers."""


def conformal_interval(point, residuals, alpha=0.1):
    """Simple conformal prediction interval from calibration residuals."""
    import numpy as np
    if not residuals:
        return (point, point)
    q = np.quantile(np.abs(residuals), 1 - alpha)
    return (float(point - q), float(point + q))


def calibrate_confidence(probabilities, labels):
    """Expected Calibration Error (ECE)."""
    import numpy as np
    probs = np.asarray(probabilities)
    labs = np.asarray(labels)
    bins = np.linspace(0, 1, 11)
    ece = 0.0
    for i in range(len(bins) - 1):
        mask = (probs >= bins[i]) & (probs < bins[i + 1])
        if mask.sum() == 0:
            continue
        acc = labs[mask].mean()
        conf = probs[mask].mean()
        ece += (mask.sum() / len(probs)) * abs(acc - conf)
    return float(ece)
