# NEXUS — Data Strategy

## 1. Primary Data: Simulator
- Configurable pump telemetry simulator.
- Operating states, degradation scenarios, injected faults, sensor noise, missing data, duplicates.
- All records labeled `simulated: true`.

## 2. Validation Datasets
- CWRU Bearing Data Center — bearing fault classification.
- IMS Bearing (University of Cincinnati) — run-to-failure.
- PRONOSTIA (FEMTO-ST) — RUL of bearings.
- Pump datasets (where available) — performance degradation.

Each documented with provenance, sampling frequency, labels, licensing.

## 3. Not used: NASA C-MAPSS
The data is not in the repository, so no C-MAPSS result is given.

## 4. Data Separation Policy
- Simulated and real data never mixed in the same model training without explicit labeling.
- Provenance tracked in model registry.
- No fabrication of real-world performance results.

## 5. Benchmark pipeline

- `backend/datasets/cwru.py`: fault detection, leaving one fault type and one motor load
  out each time, with exact confidence intervals.
- `backend/datasets/ims.py`: hours of warning before the documented failure, for twelve
  settings of the alarm.

`python scripts/run_benchmarks.py` writes `reports/benchmark-report.md`.

### Real derived features

- `scripts/fetch_real_datasets.py` downloads 40 CWRU 12k drive-end recordings
  (10 conditions, 4 files each) and 71 sampled IMS Set 2 recordings.
- `scripts/prepare_real_datasets.py` extracts time-domain features plus six
  normalised FFT band energies and a spectral centroid/dominant frequency, and
  writes `data/real/cwru_features.csv`, `data/real/ims_features.csv` and
  `data/real/provenance.json` (sources, citations, extraction, SHA-256).
- Raw signals remain in `data/raw/` and are not committed.
- Results and how to read them: `reports/benchmark-report.md`.
- Remaining limitation: only 71 of the 984 IMS recordings are sampled (every
  14th), and the hours of warning are known to about 2 hours. Scoring all 984
  recordings is a clear next step if finer resolution is needed.

## 6. Open items before any real deployment

- Written approval to access an industrial asset (pump) and its historian.
- Data-sharing agreement and labelling of failure events by plant engineers.
- Sensor calibration records and sampling-rate audit.
- Independent validation of the model on a held-out time period.
- Cybersecurity review (network segmentation, broker authentication, API keys).
