# Secure-aggregation detector: testbed results, six seeds (addition)

testbed/campaign_fevsa.sh. 300 s runs, T1B at benign scale 0.5, tree3, two attackers, tables of 3,500 entries, seeds 4470-4475. FEVER's response with FEVER's detector and with the detectors of the secure trainer (fl/fever_secagg.py: n3_all and n3_q8, results/fevsa). Means over seeds; blocks are totals. Seeds 4473-4475 were added after the three-seed result (results/testbed_fevsa/report.md), for Mimic and Aware only; the rule below is the one fixed before the first runs, applied unchanged, with S2 over these two attacks.

| Attack | Detector | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker block (s) | Attacker blocks | Benign hosts blocked | Entries deleted/min | Benign entries deleted/min | Controller memory (MB) | Decision ms (mean / max) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mimic | FEVER (XGBoost federation) | 6 | 8.51 | 0.028 | 76.8 | 103 | 12 | 0 | 1883.0 | 3.46 | 182.4 | 29.8 / 1903 |
| Mimic | fever-sa (secure, exact settings) | 6 | 8.05 | 0.013 | 77.0 | 85 | 12 | 0 | 357.0 | 0.52 | 174.5 | 15.5 / 1289 |
| Mimic | fever-sa8 (secure, 8-bit gradients) | 6 | 5.12 | 0.027 | 90.0 | 82 | 12 | 0 | 333.8 | 1.48 | 168.6 | 13.7 / 1154 |
| Aware | FEVER (XGBoost federation) | 6 | 18.44 | 0.042 | 28.4 | 104 | 12 | 0 | 4294.7 | 11.81 | 237.6 | 87.3 / 2411 |
| Aware | fever-sa (secure, exact settings) | 6 | 15.25 | 0.030 | 42.0 | 97 | 12 | 0 | 1704.6 | 7.10 | 203.8 | 55.7 / 1913 |
| Aware | fever-sa8 (secure, 8-bit gradients) | 6 | 13.25 | 0.002 | 49.8 | 87 | 12 | 0 | 1144.1 | 0.29 | 206.2 | 45.7 / 2046 |

## Decision rule (fixed before the runs)

- S1, fever-sa, Mimic: mean attack occupancy 8.05 % against FEVER's 8.51 % (within 2 points): yes.
- S1, fever-sa, Aware: mean attack occupancy 15.25 % against FEVER's 18.44 % (within 2 points): no.
- S1, fever-sa: not met.
- S2, fever-sa: 0 benign hosts blocked; mean harm 0.022 % against FEVER's 0.035 % (no benign block and at most FEVER's + 0.05): met.
- S1, fever-sa8, Mimic: mean attack occupancy 5.12 % against FEVER's 8.51 % (within 2 points): no.
- S1, fever-sa8, Aware: mean attack occupancy 13.25 % against FEVER's 18.44 % (within 2 points): no.
- S1, fever-sa8: not met.
- S2, fever-sa8: 0 benign hosts blocked; mean harm 0.014 % against FEVER's 0.035 % (no benign block and at most FEVER's + 0.05): met.

Reported beside them (not tested): every other measure in the table.
