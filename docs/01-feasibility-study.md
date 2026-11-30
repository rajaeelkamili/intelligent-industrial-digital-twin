# NEXUS — Feasibility Study & Use-Case Justification

## 1. Selected Use Case
**Primary use case:** Industrial centrifugal pump (rotating machinery) operating in a continuous process loop (e.g., cooling-water or process-fluid circulation).

Rationale:
- Pumps are ubiquitous, high-value assets with well-understood physics.
- Failure modes (bearing degradation, seal leakage, cavitation, impeller wear, misalignment) are well documented.
- Measurable variables map directly to standard industrial sensors (temperature, vibration, pressure, motor current, flow, speed, energy).
- Public datasets (CWRU bearing, IMS, PRONOSTIA, Pump datasets) support method validation.
- A defensible simulator can be built from first-principles pump curves and bearing degradation models.

**Secondary benchmark (methodology only):** NASA C-MAPSS turbofan degradation dataset, used to validate RUL estimation methodology and temporal evaluation. It is never mixed into pump telemetry or presented as pump data.

## 2. Physical Equipment Definition
- **Asset:** Single-stage centrifugal pump with electric motor, coupling, bearings (DE/NDE), mechanical seal, impeller, casing, and baseplate.
- **Operating states:** Idle, Running (nominal), Running (high load), Transient (start/stop), Maintenance, Fault.
- **Dependencies:** Pump depends on motor, cooling, lubrication, and upstream/downstream valves.

## 3. Measurable Variables
| Signal | Unit | Sensor | Notes |
|---|---|---|---|
| Bearing temperature (DE/NDE) | °C | RTD/thermocouple | Thermal degradation indicator |
| Vibration (overall + bands) | mm/s, g | Accelerometer | Imbalance, misalignment, bearing faults |
| Discharge pressure | bar | Pressure transducer | Pump curve / cavitation |
| Suction pressure | bar | Pressure transducer | NPSH / cavitation risk |
| Motor current | A | CT | Load, torque |
| Rotational speed | RPM | Tachometer | Slip, control |
| Flow rate | m³/h | Flow meter | Performance degradation |
| Energy consumption | kW | Power meter | Efficiency |
| Lubrication oil temp/level | °C / % | Sensor | Bearing health |
| Seal leakage | L/min | Flow sensor | Seal wear |

## 4. Failure Modes
1. Bearing outer/inner race degradation (vibration bands, temperature rise)
2. Mechanical seal leakage (flow, pressure drop)
3. Cavitation (high-frequency vibration, pressure fluctuations, noise)
4. Impeller wear/erosion (flow drop, efficiency loss, energy rise)
5. Misalignment (vibration 2x, coupling wear)
6. Motor winding degradation (current, temperature)
7. Lubrication loss (temperature rise, vibration)

## 5. Maintenance Decisions
- Continue monitoring (low risk)
- Schedule inspection within next planned window
- Schedule maintenance (medium risk)
- Immediate intervention (high risk / safety)
- Replace component (critical)

## 6. Objectives & Success Metrics
- **Anomaly detection:** Precision ≥ 0.8, Recall ≥ 0.85, False Alarm Rate ≤ 5%
- **Fault diagnosis:** Top-1 accuracy ≥ 0.75 on labeled fault scenarios; confidence calibration (ECE ≤ 0.1)
- **RUL estimation (where labels exist):** RMSE, MAE, NASA scoring (from C-MAPSS benchmark)
- **Early warning lead time:** median ≥ 24h before failure for critical faults
- **Energy:** identify ≥ 5% optimization potential in at least one scenario

## 7. Data Strategy
- **Simulator:** Configurable pump telemetry simulator with realistic operating states, degradation curves, sensor noise, injected faults, missing data, and duplicates. Clearly labeled as simulated.
- **Real data:** CWRU/IMS/PRONOSTIA for bearing fault validation; documented provenance, sampling, labels, licensing.
- **C-MAPSS:** Separate RUL benchmark module, not mixed with pump data.

## 8. Feasibility Conclusion
Feasible with a simulator-first approach. Real-hardware integration requires procurement and safety review (ask before purchasing). The architecture supports both simulated and real ingestion through a common schema and ingestion API. All simulated outputs are explicitly labeled.
