# NEXUS Benchmark Report

Generated: 2026-12-13 11:31 UTC

> **SYNTHETIC FIXTURES — NOT REAL BENCHMARK RESULTS.**
> These files only exercise the pipelines end-to-end. See
> `data/samples/README.md` for how to score the real CWRU/NASA IMS data.

## CWRU (fault detection)

File: `C:\Users\ilima\Desktop\Engineering\NEXUS\data\samples\cwru_synthetic.csv`

```json
{
  "rows": 1200,
  "features": [
    "vibration_rms",
    "kurtosis",
    "temperature_c"
  ],
  "label_distribution": {
    "normal": 806,
    "fault": 394
  },
  "split": {
    "strategy": "temporal",
    "train": 720,
    "validation": 240,
    "test": 240
  },
  "metrics": {
    "precision": 1.0,
    "recall": 1.0,
    "f1": 1.0,
    "false_alarm_rate": 0.0
  },
  "provenance": "CWRU bearing CSV; logistic-regression baseline fit on the training window, scored on the held-out tail"
}
```

## NASA IMS (RUL regression)

File: `C:\Users\ilima\Desktop\Engineering\NEXUS\data\samples\ims_synthetic.csv`

```json
{
  "rows": 900,
  "features": [
    "vibration_rms",
    "kurtosis"
  ],
  "split": {
    "train": 540,
    "validation": 180,
    "test": 180
  },
  "metrics": {
    "rmse": 156.0838141420937,
    "mae": 147.5046119835493
  },
  "provenance": "NASA IMS bearing run-to-failure CSV; baseline linear regression fit on the training window, scored on the held-out tail"
}
```

## Method

- CWRU: logistic regression on numeric features, temporal 60/20/20 split,
  stratified fallback if the training prefix is single-class.
- IMS: linear regression predicting RUL from condition features; cycle/time
  columns are excluded to avoid target leakage.
- Metrics: precision/recall/F1/false-alarm-rate and RMSE/MAE.

## Limitations

- Baselines are intentionally simple; they are not tuned.
- No claim is made about performance on the user's pump.
- Real-world validation requires an approved pilot with labelled failures.
