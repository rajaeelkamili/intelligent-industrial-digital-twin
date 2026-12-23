# NEXUS — Model Card

## 1. Scope

NEXUS models follow four **simulated** rotating machines. The methods are also
tested, separately, on two public bearing datasets used only for methodology
benchmarks. They are decision-support components, not certified safety systems.

## 2. Components

| Model | Type | Input | Output | Status |
| --- | --- | --- | --- | --- |
| Anomaly detector, one per machine | Mahalanobis distance to the machine's own recent level | 4 signals, last 150 readings | score, 1 = alert; signal that moved | calibrated at startup |
| Remaining life, one per machine | Gradient boosting, forced to fall when a signal rises | low quantiles of temperature and vibration, last 300 readings | hours + margin | trained at startup on simulated lives |
| 72 h failure risk, one per machine | Logistic calibration of the remaining life | estimated hours | probability | fitted on separate simulated lives |
| Drift (live) | PSI per asset and signal, 240-reading window | 4 signals | ok / warning / drift | baseline and thresholds from healthy simulated telemetry |
| Fault diagnosis | Rules, in deviations from the healthy level of each machine | 4 signals | plausible failure modes | deterministic |
| Health index (live) | Causal rolling median + slope | vibration | 0..∞ normalised index + status | heuristic thresholds |
| CWRU benchmark | Standardised logistic regression | time-domain + FFT band features | fault / normal | real recordings |
| IMS benchmark | Alarm on the causal vibration index | RMS | hours of warning | real recordings |

## 3. Training data

- **Live models**: simulator only. Every reading carries `simulated: true`.
  End of life is the moment wear alone pushes a signal past its limit (78 °C or
  4.0 mm/s). The wear itself is hidden from the models and from the API.
- **CWRU**: 40 recordings, 4 normal and 36 faulty (inner race, ball, outer race
  at 0.007/0.014/0.021 in). One row per recording. Source and extraction are in
  `data/real/provenance.json`.
- **NASA/IMS Set 2**: 71 of 984 recordings sampled every 14th, four bearings
  each, RUL approximated in recording intervals. Source and extraction are in
  `data/real/provenance.json`.
- No dataset is used to train the live pump model.

## 4. Evaluation

Live models, on simulated lives used neither for training nor for calibration:
`reports/live-models.md`. Real recordings: `reports/benchmark-report.md`. Both
files are written by the scripts named in their first lines, and every result is
given next to a trivial alternative.

### What was removed, and why

- **Global anomaly model** (one IsolationForest for four machines): it flagged 95 % of
  the turbine's normal readings.
- **Failure classifier** (RandomForest + XGBoost): it was trained on the rule
  "above 78 °C or 4 mm/s" and agreed with that rule more than 99 % of the time. It
  predicted nothing in advance.
- **Autoencoder**: its error was computed and never used.
- **Remaining life from the wear index**: the index only exists inside the simulator. A
  real machine, which cannot send it, always looked new.
- **IMS remaining-life score**: worse than repeating the last value seen in training
  (RMSE 331 against 209).

## 5. Known limitations

- Live estimates are only as meaningful as the simulator's wear. Nothing here is
  validated on real equipment.
- Only 4 normal CWRU recordings are used; the normal class is under-represented.
- IMS recordings are sampled (every 14th), so short precursor events may be missed.
- IMS has one documented failure. The other three bearings also raise an alarm later,
  and nothing tells whether those are false.
- Health-index thresholds (1.15, 1.50) are heuristics to calibrate per asset.
- No domain adaptation and no scheduled retraining.
- Live RUL covers wear only. One reading stands for one hour: a plant that sends
  readings at another pace needs a model trained at that pace.
- A passing spike above a limit raises an alert but does not shorten the remaining
  life. A signal that stays above its limit for 100 readings ends it.
- The drift thresholds are tuned on the simulator. Wear itself is reported as
  drift, because the reference is a healthy plant.

## 6. Intended use

- Demonstration and engineering evaluation of a digital-twin architecture.
- Benchmarking of reproducible pipelines on public data.
- Decision support with a human in the loop.

## 7. Prohibited use

- Safety-critical shutdown decisions without independent validation.
- Presentation of synthetic metrics as field performance.
- Deployment on a real asset without an approved pilot, sensor calibration and
  a cybersecurity review.

## 8. Versioning and traceability

Models are registered in `backend/model_registry.py` (SQLite or PostgreSQL) with
name, version, stage, metrics and timestamp. Dataset provenance is stored in
`data/real/provenance.json` with SHA-256 of the derived features. Audit actions
are recorded in `backend/audit.py`.
