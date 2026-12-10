# Secure-aggregation detector: testbed results

testbed/campaign_fevsa.sh. 300 s runs, T1B at benign scale 0.5, tree3, two attackers, tables of 3,500 entries, seeds 4470-4472. FEVER's response with FEVER's detector and with the detectors of the secure trainer (fl/fever_secagg.py: n3_all and n3_q8, results/fevsa). Means over seeds; blocks are totals.

| Attack | Detector | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker block (s) | Attacker blocks | Benign hosts blocked | Entries deleted/min | Benign entries deleted/min | Controller memory (MB) | Decision ms (mean / max) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G2 | FEVER (XGBoost federation) | 3 | 4.38 | 0.000 | 99.5 | 76 | 6 | 0 | 322.7 | 0.06 | 168.7 | 13.0 / 1173 |
| G2 | fever-sa (secure, exact settings) | 3 | 5.07 | 0.007 | 91.2 | 82 | 6 | 0 | 348.0 | 0.32 | 169.7 | 13.7 / 1350 |
| G2 | fever-sa8 (secure, 8-bit gradients) | 3 | 4.68 | 0.003 | 94.4 | 78 | 6 | 0 | 322.6 | 0.19 | 167.0 | 13.3 / 1131 |
| Mimic | FEVER (XGBoost federation) | 3 | 10.84 | 0.033 | 72.6 | 114 | 6 | 0 | 3409.1 | 4.39 | 195.5 | 44.0 / 1903 |
| Mimic | fever-sa (secure, exact settings) | 3 | 6.03 | 0.007 | 82.3 | 89 | 6 | 0 | 350.4 | 0.26 | 168.5 | 15.0 / 1232 |
| Mimic | fever-sa8 (secure, 8-bit gradients) | 3 | 4.60 | 0.020 | 92.5 | 78 | 6 | 0 | 325.9 | 0.77 | 168.2 | 13.3 / 1148 |
| Aware | FEVER (XGBoost federation) | 3 | 21.62 | 0.067 | 19.5 | 112 | 6 | 0 | 6431.3 | 16.59 | 243.7 | 117.3 / 2411 |
| Aware | fever-sa (secure, exact settings) | 3 | 16.68 | 0.047 | 39.7 | 104 | 6 | 0 | 2070.9 | 13.81 | 206.8 | 60.7 / 1830 |
| Aware | fever-sa8 (secure, 8-bit gradients) | 3 | 12.70 | 0.000 | 53.8 | 84 | 6 | 0 | 1209.0 | 0.32 | 207.5 | 43.3 / 1782 |

## Decision rule (fixed before the runs)

- S1, fever-sa, G2: mean attack occupancy 5.07 % against FEVER's 4.38 % (within 2 points): yes.
- S1, fever-sa, Mimic: mean attack occupancy 6.03 % against FEVER's 10.84 % (within 2 points): no.
- S1, fever-sa, Aware: mean attack occupancy 16.68 % against FEVER's 21.62 % (within 2 points): no.
- S1, fever-sa: not met.
- S2, fever-sa: 0 benign hosts blocked; mean harm 0.020 % against FEVER's 0.033 % (no benign block and at most FEVER's + 0.05): met.
- S1, fever-sa8, G2: mean attack occupancy 4.68 % against FEVER's 4.38 % (within 2 points): yes.
- S1, fever-sa8, Mimic: mean attack occupancy 4.60 % against FEVER's 10.84 % (within 2 points): no.
- S1, fever-sa8, Aware: mean attack occupancy 12.70 % against FEVER's 21.62 % (within 2 points): no.
- S1, fever-sa8: not met.
- S2, fever-sa8: 0 benign hosts blocked; mean harm 0.008 % against FEVER's 0.033 % (no benign block and at most FEVER's + 0.05): met.

Reported beside them (not tested): every other measure in the table.
