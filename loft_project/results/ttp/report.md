# Time to protection: offline results (Part A)

docs/ttp_prereg.md, section 2. Lossless federated XGBoost (fl/run_fedxgb_hist.py, 300 trees, depth 6, eta 0.1, 256 bins, C1-C3); only C1's Mimic attack rows change. Threshold at 0.1 % of C3's benign T1A validation rows; T1B test seeds 4176-4178. Percent; training time in seconds on this machine.

- G0: Mfull against results/tbfl/fedxgb_hist.json, largest prediction difference 0.00e+00 (below 1e-6): pass.
- Q1: M0's Mimic recall 0.2 (at most 5): supported.
- Q2: M60's Mimic recall 3.6 against 80 % of Mfull's (48.7): not supported.
- Smallest recording that reaches 80 % of Mfull's Mimic recall (reported): Mfull.

| Model | C1's Mimic attack rows | Training (s) | F1 | Mimic | Seen locally | Seen only by another controller | Seen by no one | Benign false alarms |
|---|---|---|---|---|---|---|---|---|
| M0 | 0 | 33.3 | 78.4 | 0.2 | 100.0 | 75.8 | 0.1 | 0.60 |
| M15 | 40 | 32.5 | 78.5 | 0.2 | 100.0 | 75.8 | 0.1 | 0.31 |
| M30 | 431 | 30.3 | 78.5 | 0.4 | 100.0 | 75.9 | 0.2 | 0.84 |
| M60 | 3,021 | 31.5 | 78.9 | 3.6 | 99.9 | 76.6 | 0.6 | 0.72 |
| M120 | 14,851 | 31.5 | 80.4 | 15.8 | 99.9 | 79.6 | 2.9 | 0.56 |
| Mfull | 160,866 | 36.5 | 86.8 | 60.9 | 99.9 | 90.5 | 19.6 | 0.72 |

Recall per attack:

| Model | G1 | G2 | G3 | Mimic | Spoof | Slow | Pulse | Aware |
|---|---|---|---|---|---|---|---|---|
| M0 | 100.0 | 100.0 | 100.0 | 0.2 | 99.9 | 0.1 | 100.0 | 0.1 |
| M15 | 100.0 | 100.0 | 100.0 | 0.2 | 99.9 | 0.1 | 100.0 | 0.1 |
| M30 | 100.0 | 100.0 | 100.0 | 0.4 | 99.9 | 0.3 | 100.0 | 0.1 |
| M60 | 100.0 | 100.0 | 99.9 | 3.6 | 99.8 | 1.1 | 100.0 | 0.3 |
| M120 | 100.0 | 100.0 | 99.9 | 15.8 | 99.9 | 2.7 | 100.0 | 3.0 |
| Mfull | 100.0 | 100.0 | 99.9 | 60.9 | 99.9 | 9.2 | 100.0 | 25.4 |
