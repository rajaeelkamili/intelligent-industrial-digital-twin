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

## 3. Benchmark: NASA C-MAPSS
- Used only for RUL methodology validation.
- Separate module, clearly labeled, not mixed with pump telemetry.

## 4. Data Separation Policy
- Simulated and real data never mixed in the same model training without explicit labeling.
- Provenance tracked in model registry.
- No fabrication of real-world performance results.
```