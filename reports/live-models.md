# Live models: results on unseen simulated lives

Written by `scripts/evaluate_live_models.py`. Everything here is simulated: it
shows that the models recover what the simulator hides, not that they would
work on a real machine.

## Sudden anomalies

One detector per machine. False alarms are counted on readings no transient disturbs.

| Machine | False alarms | Injected anomalies seen |
| --- | --- | --- |
| Pump-A | 0.75% | 100.0% of 65 |
| Turbine-B | 2.63% | 100.0% of 61 |
| Compressor-C | 1.19% | 100.0% of 70 |
| Generator-D | 0.20% | 100.0% of 73 |

## Remaining useful life

Mean absolute error, against always answering the median remaining life.

| Machine | Typical life | Error | Constant answer | Margin shown | Points inside the margin |
| --- | --- | --- | --- | --- | --- |
| Pump-A | 1506 h | 80 h | 378 h | ± 200 h | 96.1% |
| Turbine-B | 435 h | 68 h | 113 h | ± 209 h | 96.0% |
| Compressor-C | 941 h | 68 h | 236 h | ± 189 h | 96.3% |
| Generator-D | 1366 h | 92 h | 341 h | ± 235 h | 94.4% |

## Failure within 72 hours

Brier score (lower is better), against always answering the average rate.

| Machine | Share of failures | ROC AUC | Average precision | Brier | Constant answer |
| --- | --- | --- | --- | --- | --- |
| Pump-A | 4.8% | 0.971 | 0.497 | 0.031 | 0.046 |
| Turbine-B | 16.7% | 0.880 | 0.463 | 0.113 | 0.139 |
| Compressor-C | 7.8% | 0.957 | 0.518 | 0.049 | 0.072 |
| Generator-D | 5.4% | 0.961 | 0.527 | 0.033 | 0.051 |

## What limits these results

- All simulated lives of a machine wear at nearly the same pace, so its age alone
  would predict its end better than the sensors do. The models do not use the age:
  a real machine is loaded, repaired and restarted, and its age says much less.
- One reading stands for one hour of wear. A plant that sends readings at another
  pace needs a model trained at that pace.
- Wear is the only failure mode simulated. Sudden breakage is not predicted.
