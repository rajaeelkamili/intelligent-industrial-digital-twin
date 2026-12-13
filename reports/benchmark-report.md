# NEXUS Benchmark Report

Generated: 2026-12-13 13:01 UTC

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
    "skew",
    "spec_centroid",
    "spec_dom",
    "band1",
    "band2",
    "band3",
    "band4",
    "band5",
    "band6"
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
    "recall": 1.0,
    "f1": 1.0,
    "false_alarm_rate": 0.0
  },
  "provenance": "CWRU bearing CSV; standardised logistic-regression baseline fit on the training window, scored on the held-out tail"
}
```

Metrics: precision=1.0000, recall=1.0000, f1=1.0000, false_alarm_rate=0.0000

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
    "skew",
    "spec_centroid",
    "spec_dom",
    "band1",
    "band2",
    "band3",
    "band4",
    "band5",
    "band6"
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
    "rmse": 330.9671864008891,
    "mae": 289.42612060130955,
    "target_range": [
      0.0,
      980.0
    ],
    "naive_mean_baseline_rmse": 550.6447,
    "skill_score": 0.3989,
    "validation_rmse": 305.0826
  },
  "raw_feature_baseline": {
    "rmse": 940.7927585903255,
    "mae": 811.4016533438396,
    "skill_score": -0.7085
  },
  "early_warning": {
    "evaluated": true,
    "threshold": 1.2245,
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

Metrics: rmse=330.9672, mae=289.4261, target_range=[0.0, 980.0], naive_mean_baseline_rmse=550.6447, skill_score=0.3989, validation_rmse=305.0826

## Provenance

```json
{
  "generated_at_utc": "2026-12-13T12:59:57.363061+00:00",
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
      "skew",
      "spec_centroid",
      "spec_dom",
      "band1",
      "band2",
      "band3",
      "band4",
      "band5",
      "band6"
    ],
    "extraction": "mean of per-4096-sample segment features on the DE channel (time domain plus normalised FFT band energies)",
    "file": "cwru_features.csv",
    "sha256": "5b503ac258534c46065e7c83d4269db32b37d9e8393ef5ec0b16c5239019c0b1"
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
      "std",
      "skew",
      "spec_centroid",
      "spec_dom",
      "band1",
      "band2",
      "band3",
      "band4",
      "band5",
      "band6"
    ],
    "extraction": "full 1-second recording per bearing channel (20,480 points), time domain plus normalised FFT band energies",
    "rul_unit": "original recording intervals (approximate, sampling step 14)",
    "file": "ims_features.csv",
    "sha256": "2f1f3ec90061fa5acb81fb00aca93c8d4265970569d72e742372df40d8954112"
  },
  "note": "Derived features only. Raw data remains outside version control."
}
```

## Interpretation

- CWRU baseline F1=1.000. With only four normal recordings, the normal class is under-represented; precision/recall are reported per split rather than hidden in an aggregate. A perfect score on 40 recordings with a single normal test sample is a small-sample result, not evidence of field performance.
- IMS health-index model skill score=0.399 versus the naive training-mean predictor. The raw-feature linear baseline scores -0.709 on the same split, so the causal health index is doing real work.
- IMS early warning: the documented failed unit first crossed the alarm threshold (1.2245) at step 48, giving 2.14 days of lead time before the end of the run (threshold = 99th percentile of the training health index).

## Method

- CWRU: standardised logistic regression on time-domain features (RMS,
  kurtosis, crest factor, std, skew) plus a spectral centroid, dominant
  frequency and six normalised FFT band energies; temporal 60/20/20
  split by recording, stratified fallback if the training prefix is
  single-class.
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
