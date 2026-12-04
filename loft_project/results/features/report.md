# Which features FEVER's detector needs: offline results (Part A)

docs/features_prereg.md, section 4. Lossless federated XGBoost (fl/run_fedxgb_hist.py, 300 trees, depth 6, eta 0.1, 256 bins) on the columns of each condition; threshold at 0.1 % of C3's benign T1A validation rows; T1B test seeds 4176-4178. Percent.

- G0: F0's F1 on T1B 86.79 against FEVER's 86.79 (within 0.5): pass.
- H1: F2 (no source) F1 83.88 against F0's 86.79 (at least 3 points below): not supported.
- H2: F6 (DDoS flow features) F1 83.24 against 86.79 (at least 5 below), Mimic recall 61.1 against 60.9 (at least 20 below): not supported.

## T1B

| Condition | Features | F1 | Seen locally | Seen only by another controller | Seen by no one | Benign false alarms |
|---|---|---|---|---|---|---|
| F0 Full (FEVER) | 17 | 86.8 | 99.9 | 90.5 | 19.6 | 0.72 |
| F1 Entry only | 11 | 83.4 | 94.3 | 88.4 | 7.5 | 0.08 |
| F2 No source | 14 | 83.9 | 99.5 | 86.8 | 8.8 | 0.25 |
| F3 No table | 14 | 86.7 | 99.6 | 95.9 | 6.8 | 0.14 |
| F4 No entry | 6 | 81.1 | 91.3 | 69.0 | 43.7 | 0.73 |
| F5 Source only | 3 | 64.9 | 69.4 | 43.4 | 35.4 | 0.12 |
| F6 DDoS flow features | 6 | 83.2 | 92.6 | 87.6 | 10.2 | 0.14 |

Recall per attack:

| Condition | G1 | G2 | G3 | Mimic | Spoof | Slow | Pulse | Aware |
|---|---|---|---|---|---|---|---|---|
| F0 | 100.0 | 100.0 | 99.9 | 60.9 | 99.9 | 9.2 | 100.0 | 25.4 |
| F1 | 96.6 | 96.8 | 96.1 | 62.3 | 96.6 | 20.5 | 92.3 | 0.2 |
| F2 | 99.6 | 99.6 | 99.5 | 46.7 | 99.5 | 14.4 | 99.5 | 5.7 |
| F3 | 99.7 | 100.0 | 99.3 | 84.1 | 99.3 | 7.6 | 99.8 | 6.4 |
| F4 | 82.5 | 100.0 | 84.2 | 72.6 | 24.3 | 25.7 | 99.3 | 53.9 |
| F5 | 37.6 | 100.0 | 43.1 | 37.2 | 0.0 | 0.0 | 99.0 | 55.4 |
| F6 | 96.1 | 96.1 | 95.5 | 61.1 | 96.1 | 24.2 | 89.3 | 2.2 |

UH is not reported: the testbed rows (results/tbfl/rows.pkl) hold no UH recordings at the test seeds 4176-4178, so FEVER's own evaluation (loftbench.tbfl, results/tbfl/exposure.csv) has no UH rows either. The preregistration's UH comparison cannot be made.

## Reported beside them (not tested)

- F5 (three source features) against F0: F1 64.9 against 86.8.
- Share of F0's total split gain: entry 82.8 %, source 11.6 %, table 5.6 %.
- Largest single features: gap_mean 57.4 %, mean_size 15.1 %, src_entries 8.7 %, active_ratio 3.8 %, log_bytes 3.6 %.
