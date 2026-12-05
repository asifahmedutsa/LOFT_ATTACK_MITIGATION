# Which features FEVER's detector needs: testbed results (Part B)

docs/features_prereg.md, section 5. 300 s runs, T1B at benign scale 0.5, tree3, two attackers, tables of 3,500 entries, seeds 4420-4422. FEVER's response with three detectors. Means over seeds; blocks are totals.

| Attack | Detector | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker block (s) | Attacker blocks | Benign hosts blocked | Entries deleted/min | Benign entries deleted/min |
|---|---|---|---|---|---|---|---|---|---|---|
| G2 | FEVER (all 17) | 3 | 4.13 | 0.013 | 98.4 | 73 | 6 | 0 | 315.1 | 0.58 |
| G2 | No source features | 3 | 4.38 | 0.017 | 97.1 | 75 | 6 | 0 | 320.6 | 0.65 |
| G2 | DDoS flow features | 3 | 4.01 | 0.007 | 99.9 | 72 | 6 | 0 | 317.9 | 0.26 |
| Mimic | FEVER (all 17) | 3 | 5.35 | 0.003 | 94.8 | 82 | 6 | 0 | 338.5 | 0.84 |
| Mimic | No source features | 3 | 7.64 | 0.037 | 83.7 | 98 | 6 | 0 | 823.3 | 4.07 |
| Mimic | DDoS flow features | 3 | 5.63 | 0.013 | 81.4 | 88 | 6 | 0 | 464.4 | 0.52 |
| Aware | FEVER (all 17) | 3 | 13.75 | 0.007 | 48.0 | 93 | 6 | 0 | 1746.4 | 0.26 |
| Aware | No source features | 3 | 13.27 | 0.050 | 50.3 | 91 | 6 | 0 | 2175.3 | 3.16 |
| Aware | DDoS flow features | 3 | 14.02 | 0.013 | 48.2 | 92 | 6 | 0 | 1832.5 | 0.52 |

## Hypothesis

- T1: under Mimic, the DDoS-feature detector's mean attack occupancy 5.63 % against FEVER's 5.35 % (at least 3 points above): not supported.

Reported beside it (not tested): every other detector and attack pair in the table.
