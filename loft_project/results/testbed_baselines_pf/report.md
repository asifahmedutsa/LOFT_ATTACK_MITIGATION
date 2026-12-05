# Closing the gaps in the baseline reimplementations: testbed results

docs/baselines_pf_prereg.md. Means over seeds. Percent unless stated.

## Part C: reproduction in DMS-BTT's setting

Dumbbell, bigFlows at 300 packets/s per benign host, tables of 3,500, 600 s runs, G2, seeds 4440-4442. Pa: the attack entries' share of the monitored switch's table, averaged over the run (attack_share_avg_pct_s11).

| Method | Runs | Pa (ours) | Pa (DMS-BTT, Table 6) | Within | R1 |
|---|---|---|---|---|---|
| none | 3 | 80.90 | 60.43 | 15 points | not reproduced |
| ftop-pf | 3 | 33.77 | 19.82 | 10 points | not reproduced |
| dms-btt-pf | 3 | 32.01 | 5.25 | 5 points | not reproduced |

## FEVER check

- G2, seed 4160: occupancy 5.21 % now, 5.19 % in the final campaign: within 1 point.
- Mimic, seed 4160: occupancy 4.95 % now, 4.95 % in the final campaign: within 1 point.

## Part D: FEVER against the paper-faithful baselines (P1-P3)

| Hypothesis | Comparator | Pairs | Wins | FEVER mean | Comparator mean | p (Holm) | Contradicting attacks | Supported |
|---|---|---|---|---|---|---|---|---|
| P1 | ftmaster-pf | 15 | 11 | 0.007 | 2.146 | 0.1185 | - | no |
| P1 | ftop-pf | 15 | 15 | 0.007 | 3.843 | 0.0005 | - | yes |
| P1 | ftodefender-pf | 15 | 15 | 0.007 | 14.743 | 0.0005 | - | yes |
| P1 | flora-pf | 15 | 12 | 0.007 | 3.527 | 0.0527 | - | no |
| P1 | dms-btt-pf | 15 | 14 | 0.007 | 2.137 | 0.0020 | - | yes |
| P1 | rdefender-pf | 15 | 15 | 0.007 | 4.669 | 0.0005 | - | yes |
| P2 | ftmaster-pf | 15 | 15 | 6.091 | 31.252 | 0.0005 | - | yes |
| P2 | ftop-pf | 15 | 15 | 6.091 | 34.186 | 0.0005 | - | yes |
| P2 | ftodefender-pf | 15 | 9 | 6.091 | 16.348 | 0.3036 | G2 | no |
| P2 | flora-pf | 15 | 15 | 6.091 | 32.858 | 0.0005 | - | yes |
| P2 | dms-btt-pf | 15 | 15 | 6.091 | 33.038 | 0.0005 | - | yes |
| P2 | rdefender-pf | 15 | 15 | 6.091 | 34.481 | 0.0005 | - | yes |
| P3 | ftmaster-pf | 15 | 15 | 87.798 | 30.843 | 0.0005 | - | yes |
| P3 | ftop-pf | 15 | 15 | 87.798 | 22.481 | 0.0005 | - | yes |
| P3 | ftodefender-pf | 15 | 15 | 87.798 | 0.000 | 0.0005 | - | yes |
| P3 | flora-pf | 15 | 15 | 87.798 | 31.781 | 0.0005 | - | yes |
| P3 | dms-btt-pf | 15 | 15 | 87.798 | 23.146 | 0.0005 | - | yes |
| P3 | rdefender-pf | 15 | 15 | 87.798 | 23.789 | 0.0005 | - | yes |

## Per attack: each -pf version beside its campaign version and FEVER (reported, not tested)

| Attack | Baseline | Occupancy: -pf / campaign | Harm: -pf / campaign | New-connection success: -pf / campaign | Benign deleted per min: -pf / campaign |
|---|---|---|---|---|---|
| G2 | FEVER | 4.82 | 0.003 | 98.8 | 0.13 |
| G2 | ftmaster-pf | 25.43 / 24.92 | 0.003 / 0.023 | 38.6 / 41.2 | 0.39 / 1.87 |
| G2 | ftop-pf | 33.23 / 30.83 | 2.493 / 2.113 | 25.7 / 31.3 | 544.14 / 3.50 |
| G2 | ftodefender-pf | 0.21 / 0.29 | 12.870 / 0.260 | 0.0 / 100.0 | 12.04 / 18.59 |
| G2 | flora-pf | 14.12 / 14.00 | 0.000 / 0.200 | 68.0 / 70.0 | 0.00 / 8.72 |
| G2 | dms-btt-pf | 29.90 / 26.83 | 1.527 / 0.603 | 31.1 / 28.6 | 22.40 / 7.04 |
| G2 | rdefender-pf | 33.65 / 34.07 | 5.673 / 4.017 | 31.1 / 31.4 | 1271.76 / 1023.77 |
| Spoof | FEVER | 4.57 | 0.003 | 97.0 | 0.06 |
| Spoof | ftmaster-pf | 28.55 / 28.58 | 0.947 / 0.897 | 29.2 / 29.2 | 7.55 / 4.60 |
| Spoof | ftop-pf | 33.75 / 29.94 | 4.690 / 0.700 | 29.0 / 31.7 | 2493.93 / 9.35 |
| Spoof | ftodefender-pf | 9.77 / 10.86 | 5.863 / 1.110 | 0.0 / 19.3 | 85.95 / 133.81 |
| Spoof | flora-pf | 35.28 / 21.39 | 1.070 / 2.403 | 29.6 / 20.4 | 0.00 / 7.05 |
| Spoof | dms-btt-pf | 29.46 / 25.87 | 0.250 / 0.097 | 28.8 / 28.8 | 3.88 / 7.81 |
| Spoof | rdefender-pf | 33.98 / 33.78 | 5.280 / 4.033 | 31.1 / 31.2 | 1190.97 / 972.23 |
| Pulse | FEVER | 1.88 | 0.010 | 96.9 | 0.32 |
| Pulse | ftmaster-pf | 19.95 / 18.39 | 0.080 / 0.030 | 48.8 / 61.6 | 0.97 / 2.39 |
| Pulse | ftop-pf | 25.11 / 24.10 | 2.427 / 2.023 | 13.4 / 11.6 | 423.05 / 48.29 |
| Pulse | ftodefender-pf | 0.14 / 0.19 | 13.783 / 0.227 | 0.0 / 100.0 | 10.29 / 17.62 |
| Pulse | flora-pf | 29.81 / 29.68 | 6.790 / 3.180 | 18.0 / 12.0 | 0.00 / 26.34 |
| Pulse | dms-btt-pf | 23.81 / 20.12 | 0.777 / 0.017 | 12.1 / 11.2 | 5.16 / 2.65 |
| Pulse | rdefender-pf | 27.58 / 28.75 | 3.693 / 1.637 | 13.1 / 12.1 | 746.27 / 411.80 |
| Mimic | FEVER | 4.89 | 0.017 | 97.0 | 0.90 |
| Mimic | ftmaster-pf | 34.78 / 35.73 | 2.807 / 2.367 | 25.6 / 31.3 | 94.57 / 6.98 |
| Mimic | ftop-pf | 32.95 / 32.42 | 4.053 / 5.077 | 31.3 / 31.4 | 3070.44 / 4154.65 |
| Mimic | ftodefender-pf | 31.64 / 36.11 | 22.267 / 2.460 | 0.0 / 28.1 | 61.42 / 83.96 |
| Mimic | flora-pf | 36.89 / 36.57 | 3.317 / 3.430 | 31.2 / 28.9 | 0.00 / 32.86 |
| Mimic | dms-btt-pf | 35.29 / 33.11 | 4.127 / 1.713 | 31.5 / 27.2 | 1945.24 / 1521.91 |
| Mimic | rdefender-pf | 34.42 / 33.81 | 5.760 / 3.033 | 31.0 / 32.2 | 1188.62 / 533.10 |
| Aware | FEVER | 14.29 | 0.003 | 49.3 | 0.19 |
| Aware | ftmaster-pf | 47.55 / 47.75 | 6.893 / 7.813 | 11.9 / 11.5 | 79.67 / 0.58 |
| Aware | ftop-pf | 45.89 / 43.92 | 5.550 / 1.407 | 13.0 / 12.4 | 2233.23 / 2625.29 |
| Aware | ftodefender-pf | 39.98 / 48.21 | 18.930 / 8.343 | 0.0 / 11.8 | 78.81 / 80.41 |
| Aware | flora-pf | 48.19 / 48.18 | 6.457 / 10.783 | 12.1 / 11.9 | 0.00 / 37.69 |
| Aware | dms-btt-pf | 46.73 / 43.80 | 4.003 / 1.833 | 12.3 / 11.5 | 1640.15 / 1030.09 |
| Aware | rdefender-pf | 42.78 / 43.65 | 2.937 / 2.487 | 12.5 / 12.3 | 660.46 / 574.29 |
