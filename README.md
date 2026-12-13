# NEXUS — Intelligent Industrial Digital Twin Platform

> **Status: work in progress.** Telemetry is simulated, and the models are trained on generated or public benchmark data (C-MAPSS loader included). It is a platform skeleton, not a deployed system. `backend/data/generator.py` must be present for the backend to start.

Industrial AI · IoT · Applied Machine Learning

An intelligent digital twin platform that creates a virtual representation of an industrial environment by combining real-time IoT data, machine learning models, and predictive analytics.

The system continuously collects information from industrial equipment, monitors operational conditions, detects abnormal behavior, predicts potential failures, and provides intelligent recommendations to improve industrial performance.

The platform connects the physical and digital environments to enable data-driven industrial decision-making.

## Core functionalities

1. Digital Twin Visualization: virtual representation of industrial equipment and its operational state.
2. Real-Time IoT Monitoring: collect and visualize sensor measurements (temperature, vibration, pressure, energy).
3. Predictive Maintenance: predict potential equipment failures from historical and real-time data.
4. Anomaly Detection: identify abnormal operating conditions via ML and statistics.
5. Remaining Useful Life Estimation: estimate RUL of critical equipment when degradation data is available.
6. Energy Optimization: analyze consumption patterns and reduce energy waste.
7. Intelligent Recommendations: actionable recommendations from equipment conditions and analytics.
8. Scenario Simulation: simulate operating conditions and evaluate impact on performance.

## Proposed technology stack

- Data Processing: Python, Pandas
- Machine Learning: Scikit-learn, XGBoost, PyTorch
- IoT Communication: MQTT
- Streaming: Apache Kafka
- Time-Series Database: InfluxDB
- Backend: FastAPI
- Digital Twin Visualization: Three.js
- Frontend: React, TypeScript
- Infrastructure: Docker

## Expected outcome

A smart industrial monitoring and decision-support platform combining Digital Twin technology, IoT, predictive maintenance, and machine learning to improve equipment reliability and operational efficiency.

## Engineering Documentation

See `docs/` for feasibility study, architecture blueprint, telemetry schema, modeling/evaluation plan, phased implementation plan, and data strategy.

## Setup

```bash
python -m pip install -r requirements.txt
cp .env.example .env
```

## Run (backend)

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

## Run (frontend)

```bash
cd frontend
npm install
npm run dev
```

## Docker

```bash
docker compose up --build
```
