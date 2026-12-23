# Results on real public recordings

Written by `scripts/run_benchmarks.py` from `data/real/`. Sources, extraction
and checksums are in `data/real/provenance.json`. These recordings test the
methods. They train none of the live models.

## CWRU: detecting a bearing fault

36 faulty and 4 healthy recordings. Each one is judged by a model that saw
neither its fault type nor its motor load.

- Faults detected: 36 of 36 (95 % interval: 90% to 100%)
- False alarms: 0 of 4 (95 % interval: 0% to 60%)

**How to read it.** With four healthy recordings, zero false alarms is compatible
with a true rate as high as 60%. The task is also easy: the vibration level alone
separates every recording (healthy up to 0.073, faulty from 0.093). These
faults were machined on purpose, and are cleaner than natural wear.

## NASA/IMS Set 2: warning before a failure

Four bearings on one shaft, 163 hours. Bearing 1 failed at the end.

| Bearing | First alarm before the end |
| --- | --- |
| 1 (failed) | 70 h |
| 2 | 21 h |
| 3 | 14 h |
| 4 | 44 h |

Over 12 settings of the alarm, the warning for bearing 1 stays between 68 and 70 hours.

**How to read it.** The failed bearing raises the first alarm, but 3 of the other 3 also
raise one later. They share the shaft, so they may feel the same vibration. The
alarm tells that something is wrong on the line sooner than it tells which bearing.
One failure is one example, not a success rate.

**No remaining-life score.** Earlier versions reported one. On this data the model
did worse (RMSE 331) than repeating the last value seen in training (RMSE 209),
so it was removed.
