# NEXUS — Modeling & Evaluation Plan

> Planning document. What was actually built, and why some of these options were
> dropped, is in `09-model-card.md`.

## 1. Baselines (transparent)
- Statistical control limits (3-sigma per signal)
- Exponentially weighted moving average (EWMA)
- Persistence model (last-value)
- Linear trend extrapolation for RUL

## 2. Anomaly Detection
- Unsupervised: IsolationForest, One-Class SVM, Autoencoder (PyTorch)
- Supervised (when labels exist): RandomForest, XGBoost
- Physics-informed: residuals from pump-curve model

## 3. Fault Diagnosis
- Multi-class classification of failure modes from sensor signatures
- Output: ranked failure modes with confidence and supporting signals
- Explainability: SHAP/feature importance, rule-based evidence

## 4. Predictive Maintenance / RUL
- RUL regression (C-MAPSS benchmark): XGBoost, LSTM/GRU (PyTorch)
- Pump: risk scoring (probability of failure within horizon) since labels are simulated
- Uncertainty: conformal prediction intervals, MC dropout

## 5. Energy Analytics
- Efficiency tracking, load profiling, peak detection, optimization suggestions

## 6. Evaluation
- Temporal splits (train/val/test by time, no leakage)
- Metrics: precision, recall, F1, FAR, lead time, RMSE, MAE, NASA score, calibration (ECE, Brier)
- Early-warning: useful prediction lead time distribution
- Compare all models against baselines

## 7. Drift Monitoring
- Feature drift (PSI, KL), prediction drift, performance decay
- Retraining triggers documented
```