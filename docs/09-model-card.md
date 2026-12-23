# NEXUS — Model Card

## 1. Scope

NEXUS models operate on a **simulated** centrifugal-pump telemetry stream and,
separately, on two public bearing datasets used only for methodology
benchmarks. They are decision-support components, not certified safety systems.

## 2. Components

| Model | Type | Input | Output | Status |
| --- | --- | --- | --- | --- |
| Anomaly detector | IsolationForest (normal data only) | temperature, vibration, pressure, energy | anomaly flag + score | trained at startup on synthetic normal data |
| Autoencoder | PyTorch MLP (4→8→2→8→4) | same 4 signals | reconstruction error | trained at startup, if torch present |
| Failure classifier | RandomForest + XGBoost ensemble | same 4 signals | failure probability | trained on synthetic labels (`t > 78 or v > 4.0`) |
| RUL (live) | Linear regression per asset | degradation index | RUL hours + error margin | trained at startup on simulated run-to-failure lives |
| Drift (live) | PSI per asset and signal, 240-reading window | 4 signals | ok / warning / drift | baseline and thresholds from healthy simulated telemetry |
| Fault diagnosis | Rule-based | 4 signals + anomaly score | ranked fault hypotheses | deterministic |
| Health index (live) | Causal rolling median + slope | vibration | 0..∞ normalised index + status | heuristic thresholds |
| CWRU benchmark | Standardised logistic regression | time-domain + FFT band features | fault / normal | real CWRU recordings |
| IMS benchmark | Linear regression on causal health index + slope, log target | derived features | RUL | real IMS Set 2 recordings |

## 3. Training data

- **Live models**: simulator only. Every reading carries `simulated: true`.
  Labels are rule-generated, so failure probabilities measure consistency with
  the simulator's rules, not real failure physics.
- **CWRU**: 40 recordings, 4 normal and 36 faulty (inner race, ball, outer race
  at 0.007/0.014/0.021 in). One row per recording. Source and extraction are in
  `data/real/provenance.json`.
- **NASA/IMS Set 2**: 71 of 984 recordings sampled every 14th, four bearings
  each, RUL approximated in recording intervals. Source and extraction are in
  `data/real/provenance.json`.
- No dataset is used to train the live pump model.

## 4. Evaluation

Protocol: temporal split, metrics computed on the held-out tail. Full details in
`reports/benchmark-report.md`.

| Benchmark | Model | Result |
| --- | --- | --- |
| CWRU fault detection | standardised logistic regression, class-balanced | precision 1.000, recall 1.000, F1 1.000, false-alarm rate 0.000 |
| IMS RUL | causal health index + slope, log target | RMSE 331.0, MAE 289.4, skill 0.399 vs naive mean |
| IMS RUL | raw-feature linear (comparison) | RMSE 940.8, MAE 811.4, skill -0.709 |
| IMS early warning | first causal health-index crossing, 99th percentile of train | alarm 2.14 days before end of run (bearing 1, documented failure) |

The CWRU split falls back to stratified sampling because recordings are grouped
by condition; this is reported, not hidden. The perfect small-sample score is
not a field claim. The IMS result uses a 70/10/20 chronological split and
predictions clipped to the training RUL range.

## 5. Known limitations

- Live failure probabilities are only as meaningful as the simulator's rules.
- Only 4 normal CWRU recordings are used; the normal class is under-represented.
- IMS RUL resolution is coarse (every 14th recording) and sampled files may
  miss short precursor events.
- IMS lead time is evaluated only for bearing 1, the documented failure in Set
  2; the other bearings have no ground-truth failure time, so no lead-time or
  false-alarm claim is made for them.
- Health-index thresholds (1.15, 1.50) are heuristics to calibrate per asset.
- No vibration spectral features (FFT, envelope) are used yet.
- No domain adaptation, no concept-drift retraining loop, no certified
  uncertainty calibration for the live failure classifier.
- Live RUL covers wear only and is learned from the simulator, where one tick
  stands for one hour of wear. End of life is the crossing of the same limits
  that label a failure (78 °C or 4.0 mm/s). When a reading is past a limit, RUL
  is reported as 0, so a transient spike lowers it to 0 until the signal recovers.
- The live RUL margin covered 93 to 97 % of points, depending on the asset, on
  200 simulated lives not used for fitting or calibration. This says nothing
  about real equipment.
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
