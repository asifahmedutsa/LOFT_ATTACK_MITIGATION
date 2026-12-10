# Communication-efficient secure aggregation

fl/fever_secagg.py, runs by fl/run_fevsa.sh. Not preregistered: an implementation check with measured costs. T1B test rows, seeds 4176-4178; threshold flags 0.1 % of C3's benign T1A validation rows.

## Traffic and time per training

Controller columns: the controller that sent or received most. Top aggregator: everything it received or sent. Payload bytes counted by the scripts.

| Run | Setting | Trees | Controller sent (MB) | Controller received (MB) | Top aggregator in (MB) | Top aggregator out (MB) | Rounds | Masking (s) | Time (s) |
|---|---|---|---|---|---|---|---|---|---|
| secagg_masked | current secure trainer (results/secagg) | 300 | 1053.3 | 1053.25 | 3159.8 | 3159.76 | 1802 | 6.99 | 796 |
| n3_none | 3 controllers, split-only replies | 300 | 1053.3 | 0.34 | 3160.0 | 1.03 | 1804 | 7.10 | 898 |
| n3_sub | + histogram subtraction | 300 | 537.4 | 0.34 | 1612.3 | 1.03 | 1804 | 3.39 | 376 |
| n3_all | + used bins only (all exact changes) | 300 | 277.7 | 0.34 | 833.0 | 1.03 | 1804 | 1.92 | 390 |
| n3_q8 | all exact changes + 8-bit gradients | 300 | 138.7 | 0.34 | 416.1 | 1.02 | 1804 | 1.37 | 412 |
| n3_q3 | all exact changes + 3-bit gradients | 300 | 151.7 | 0.37 | 455.1 | 1.12 | 1804 | 1.33 | 426 |
| n24_all | 24 controllers, sparse graph (degree 10) | 300 | 277.7 | 0.34 | 6663.7 | 8.25 | 1804 | 66.72 | 433 |
| n24_full | 24 controllers, all pairs | 300 | 277.7 | 0.35 | 6663.7 | 8.30 | 1804 | 150.59 | 538 |
| n24_reg4 | 24 controllers, sparse graph, 4 regional aggregators | 300 | 277.7 | 0.34 | 1110.7 | 1.46 | 1804 | 67.71 | 469 |
| n12_drop | 12 controllers, C2.1 leaves at message 900 | 300 | 279.3 | 0.34 | 3216.3 | 3.98 | 1810 | 27.54 | 404 |
| n3_inc20 | 20 trees added to n3_all | 320 | 17.8 | 0.03 | 53.5 | 0.08 | 124 | 0.16 | 108 |

## Detection

| Run | Largest score difference from the current trainer | F1 | Recall | Mimic recall | Aware recall | False alarms % |
|---|---|---|---|---|---|---|
| secagg_masked | 0.00e+00 | 86.76 | 76.77 | 60.4 | 25.9 | 0.778 |
| n3_none | 0.00e+00 | 86.76 | 76.77 | 60.4 | 25.9 | 0.778 |
| n3_sub | 3.53e+00 | 86.63 | 76.56 | 60.6 | 24.7 | 0.757 |
| n3_all | 3.53e+00 | 86.63 | 76.56 | 60.6 | 24.7 | 0.757 |
| n3_q8 | 4.21e+00 | 86.84 | 76.89 | 60.2 | 27.1 | 0.768 |
| n3_q3 | 5.14e+00 | 87.02 | 77.17 | 61.9 | 27.6 | 0.794 |
| n24_all | 7.53e-01 | 86.75 | 76.75 | 60.4 | 25.8 | 0.778 |
| n24_full | 7.53e-01 | 86.75 | 76.75 | 60.4 | 25.8 | 0.778 |
| n24_reg4 | 7.53e-01 | 86.75 | 76.75 | 60.4 | 25.8 | 0.778 |
| n12_drop | 3.26e+00 | 86.63 | 76.57 | 60.5 | 24.1 | 0.794 |
| n3_inc20 | – | 86.70 | 76.67 | 60.7 | 25.4 | 0.797 |

## Summary

- Exact changes, 3 controllers: each controller moves 278 MB against 2107 MB (86.8 % less); the top aggregator sends 1.03 MB against 3160 MB; largest score difference 3.5e+00; F1 86.63 against 86.76.
- n3_q8: each controller moves 139 MB (93.4 % less than now); F1 86.84, Mimic recall 60.2 against 86.76 and 60.4.
- n3_q3: each controller moves 152 MB (92.8 % less than now); F1 87.02, Mimic recall 61.9 against 86.76 and 60.4.
- 24 controllers: masking 66.72 s with 10 neighbours against 150.59 s with all 23.
- Regional aggregators: the top aggregator receives 1111 MB with 4 regions against 6664 MB without.
- Dropout: [{'controllers': [4], 'message': 900}]; recovery check (spread of feature totals in the rebuilt sum, 0 = a real histogram): [{'message': 900, 'relative_spread': 8.281615716349533e-14}]; trees finished: 300.
- Adding 20 trees: each controller sends 18 MB in 108 s.
