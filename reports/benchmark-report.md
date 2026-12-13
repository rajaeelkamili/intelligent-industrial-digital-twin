# NEXUS Benchmark Report

Generated: 2026-12-13 12:39 UTC

> Real datasets: CWRU 12k drive-end recordings and NASA/IMS Set 2.
> Raw signals are not committed; derived features and provenance are.

## CWRU (fault detection)

File: `data\real\cwru_features.csv`

```json
{
  "rows": 40,
  "features": [
    "rms",
    "kurtosis",
    "crest",
    "std",
    "skew"
  ],
  "label_distribution": {
    "normal": 4,
    "fault": 36
  },
  "test_distribution": {
    "normal": 1,
    "fault": 9
  },
  "split": {
    "strategy": "stratified_fallback (temporal prefix was single-class)",
    "train": 30,
    "validation": 0,
    "test": 10
  },
  "metrics": {
    "precision": 1.0,
    "recall": 0.7777777777777778,
    "f1": 0.875,
    "false_alarm_rate": 0.0
  },
  "provenance": "CWRU bearing CSV; logistic-regression baseline fit on the training window, scored on the held-out tail"
}
```

Metrics: precision=1.0000, recall=0.7778, f1=0.8750, false_alarm_rate=0.0000

## NASA IMS (RUL regression)

File: `data\real\ims_features.csv`

```json
{
  "rows": 284,
  "features": [
    "rms",
    "kurtosis",
    "crest",
    "std",
    "skew"
  ],
  "split": {
    "train": 170,
    "validation": 57,
    "test": 57
  },
  "metrics": {
    "rmse": 653.9068104973121,
    "mae": 642.2669286973385,
    "target_range": [
      0.0,
      980.0
    ],
    "naive_mean_baseline_rmse": 599.3919,
    "skill_score": -0.091
  },
  "provenance": "NASA IMS bearing run-to-failure CSV; baseline linear regression fit on the training window, scored on the held-out tail"
}
```

Metrics: rmse=653.9068, mae=642.2669, target_range=[0.0, 980.0], naive_mean_baseline_rmse=599.3919, skill_score=-0.0910

## Provenance

```json
{
  "generated_at_utc": "2026-12-13T12:24:09.423146+00:00",
  "cwru": {
    "source": "CWRU Bearing Data Center, 12k drive-end recordings",
    "rows": 40,
    "recordings": 40,
    "classes": {
      "B007": 4,
      "B014": 4,
      "B021": 4,
      "IR007": 4,
      "IR014": 4,
      "IR021": 4,
      "OR007": 4,
      "OR014": 4,
      "OR021": 4,
      "normal": 4
    },
    "features": [
      "rms",
      "kurtosis",
      "crest",
      "std",
      "skew"
    ],
    "extraction": "mean of per-4096-sample segment features on the DE channel",
    "file": "cwru_features.csv",
    "sha256": "6ef62091b308a8fbf3d2ff807a911625b74374d3befec24ba1ff665de9d3dd95"
  },
  "ims": {
    "source": "NASA Prognostics Data Repository / IMS Set 2 (University of Cincinnati)",
    "rows": 284,
    "recordings_sampled": 71,
    "sample_every": 14,
    "features": [
      "rms",
      "kurtosis",
      "crest",
      "std"
    ],
    "extraction": "full 1-second recording per bearing channel (20,480 points)",
    "rul_unit": "original recording intervals (approximate, sampling step 14)",
    "file": "ims_features.csv",
    "sha256": "60a13012c9f9c2c86d0e91aa3a3cbe522a5f5659127fa3a34ed77a34c43d3045"
  },
  "note": "Derived features only. Raw data remains outside version control."
}
```

## Interpretation

- CWRU baseline F1=0.875. With only four normal recordings, the normal class is under-represented; precision/recall are reported per split rather than hidden in an aggregate.
- IMS baseline skill score=-0.091: the feature-only linear model does not beat predicting the training mean. Raw time-domain features do not extrapolate RUL on this run; the next step is a health index (trend/slope features) and a capped RUL target.

## Method

- CWRU: logistic regression on time-domain features (RMS, kurtosis,
  crest factor, std, skew), temporal 60/20/20 split by recording,
  stratified fallback if the training prefix is single-class.
- IMS: linear regression predicting RUL from condition features;
  identifier/time columns are excluded to avoid target leakage.
- Metrics: precision/recall/F1/false-alarm-rate and RMSE/MAE.

## Limitations

- Baselines are intentionally simple; they are not tuned.
- CWRU recordings are ordered by condition, which limits a pure
  temporal split; the stratified fallback is reported when used.
- IMS RUL is approximated from sampled recording order.
- No claim is made about performance on the user's pump.
- Real-world validation requires an approved pilot with labelled failures.
