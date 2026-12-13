# NEXUS Benchmark Report

Generated: 2026-12-13 12:52 UTC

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
  "group_column": "bearing",
  "health_index": {
    "feature": "rms",
    "window": 5,
    "baseline_points": 10,
    "slope_window": 20,
    "target_transform": "log1p, predictions clipped to [0, train max RUL]"
  },
  "split": {
    "train": 198,
    "validation": 29,
    "test": 57
  },
  "metrics": {
    "rmse": 332.30628964275706,
    "mae": 293.5635628625697,
    "target_range": [
      0.0,
      980.0
    ],
    "naive_mean_baseline_rmse": 550.6447,
    "skill_score": 0.3965,
    "validation_rmse": 303.3371
  },
  "raw_feature_baseline": {
    "rmse": 504.39000776763527,
    "mae": 499.8779902905127,
    "skill_score": 0.084
  },
  "early_warning": {
    "evaluated": true,
    "threshold": 1.2243,
    "threshold_source": "99th percentile of the training health index",
    "units": [
      {
        "unit": 1,
        "alarm": true,
        "alarm_step": 48,
        "lead_steps": 22,
        "lead_minutes": 3080
      }
    ],
    "detected": true,
    "median_lead_steps": 22.0,
    "lead_days": 2.14,
    "note": "Lead time is measured from the first threshold crossing to the last recording of the run, using only past data. It is reported for the documented failed unit only."
  },
  "provenance": "NASA IMS bearing run-to-failure CSV; causal health index (rolling median / initial baseline) plus recent slope, log-target linear RUL model scored on the held-out tail; early warning uses the first causal threshold crossing"
}
```

Metrics: rmse=332.3063, mae=293.5636, target_range=[0.0, 980.0], naive_mean_baseline_rmse=550.6447, skill_score=0.3965, validation_rmse=303.3371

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
- IMS health-index model skill score=0.397 versus the naive training-mean predictor. The raw-feature linear baseline scores 0.084 on the same split, so the causal health index is doing real work.
- IMS early warning: the documented failed unit first crossed the alarm threshold (1.2243) at step 48, giving 2.14 days of lead time before the end of the run (threshold = 99th percentile of the training health index).

## Method

- CWRU: logistic regression on time-domain features (RMS, kurtosis,
  crest factor, std, skew), temporal 60/20/20 split by recording,
  stratified fallback if the training prefix is single-class.
- IMS: causal health index (rolling median of RMS divided by the first
  ten recordings' median) plus its recent slope, log-target linear RUL
  model, predictions clipped to the training RUL range; 70/10/20
  chronological split. Raw-feature linear regression is scored on the
  same split for comparison.
- Early warning: alarm when the causal health index exceeds the 99th
  percentile of the training window; lead time is measured from the
  first crossing to the end of the run for the documented failed unit.
- Metrics: precision/recall/F1/false-alarm-rate, RMSE/MAE, skill
  score versus the naive training-mean predictor, and lead time in days.

## Limitations

- Baselines are intentionally simple; they are not tuned.
- CWRU recordings are ordered by condition, which limits a pure
  temporal split; the stratified fallback is reported when used.
- IMS RUL is approximated from sampled recording order; the health
  index is causal but its baseline uses the first ten recordings.
- IMS lead time is reported only for bearing 1, the documented failure
  in Set 2. The other bearings have no ground-truth failure time here, so
  no lead time or false-alarm claim is made for them.
- No claim is made about performance on the user's pump.
- Real-world validation requires an approved pilot with labelled failures.
