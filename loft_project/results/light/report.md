# Light federated detectors: offline results (Part A)

docs/light_prereg.md, sections 2 and 3. FEVER's 17 features and training rows; threshold at 0.1 % of C3's benign T1A validation rows; T1B test seeds 4176-4178. Recall, F1 and false alarms in percent. Training on this machine (three controllers); traffic: loopback bytes for the tree models, masked message bytes for LR, NB and NN. Scoring: 3,500 test rows in the controller's Python 3.8.

- G0: F against results/tbfl/fedxgb_hist.json, largest prediction difference 0.00e+00: pass.
- G1 (LR): masked federated against pooled, largest prediction difference 2.44e-10: pass.
- G1 (NB): masked federated against pooled, largest prediction difference 2.35e-09: pass.
- G1 (NN): masked federated against pooled, largest prediction difference 8.66e-10: pass.
- L1: models meeting every condition: XS, XXS: supported. Part B model: XXS.
- L2: models with both higher F1 and higher Mimic recall than F: none: supported.

| Model | F1 | Mimic | Seen locally | Seen only by another controller | Seen by no one | Benign false alarms | Training (s) | Traffic (MB) | File (KB) | Scoring memory (MB) | Scoring (ms) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F | 86.8 | 60.9 | 99.9 | 90.5 | 19.6 | 0.72 | 38.4 | 2602.11 | 847 | 9.2 | 261 |
| XS | 86.6 | 61.0 | 99.9 | 90.5 | 17.9 | 0.56 | 14.6 | 270.92 | 99 | 10.4 | 66 |
| XXS | 85.3 | 53.9 | 99.4 | 88.6 | 14.2 | 0.20 | 8.3 | 11.43 | 16 | 7.0 | 15 |
| RF | 85.2 | 54.6 | 98.7 | 87.6 | 16.4 | 0.12 | 13.5 | 1243.19 | 375 | 9.2 | 47 |
| LR | 60.5 | 28.8 | 71.2 | 49.0 | 0.2 | 0.11 | 8.4 | 0.12 | 1 | 1.2 | 2 |
| NB | 69.8 | 14.1 | 67.6 | 64.0 | 14.2 | 0.00 | 0.2 | 0.00 | 2 | 1.9 | 3 |
| NN | 81.4 | 54.6 | 91.8 | 75.4 | 28.6 | 0.36 | 460.2 | 5.85 | 14 | 2.8 | 4 |

L1 conditions per model (Mimic >= 80 % of F's; seen only elsewhere >= F's - 5; F1 >= F's - 2; false alarms <= 1 %; traffic <= 25 % of F's; lossless):

| Model | Mimic | Elsewhere | F1 | False alarms | Traffic | Lossless |
|---|---|---|---|---|---|---|
| XS | yes | yes | yes | yes | yes | yes |
| XXS | yes | yes | yes | yes | yes | yes |
| RF | yes | yes | yes | yes | no | yes |
| LR | no | no | no | yes | yes | yes |
| NB | no | no | no | yes | yes | yes |
| NN | yes | no | no | yes | yes | yes |

Recall per attack:

| Model | G1 | G2 | G3 | Mimic | Spoof | Slow | Pulse | Aware |
|---|---|---|---|---|---|---|---|---|
| F | 100.0 | 100.0 | 99.9 | 60.9 | 99.9 | 9.2 | 100.0 | 25.4 |
| XS | 99.9 | 100.0 | 99.8 | 61.0 | 99.8 | 5.8 | 99.9 | 24.7 |
| XXS | 99.6 | 100.0 | 99.1 | 53.9 | 99.4 | 3.5 | 99.7 | 20.2 |
| RF | 97.9 | 100.0 | 98.1 | 54.6 | 96.6 | 43.8 | 99.4 | 0.9 |
| LR | 61.0 | 91.5 | 72.8 | 28.8 | 16.2 | 0.4 | 69.5 | 0.1 |
| NB | 72.1 | 85.6 | 75.6 | 14.1 | 81.5 | 39.3 | 58.5 | 0.0 |
| NN | 87.2 | 98.9 | 87.5 | 54.6 | 61.1 | 16.8 | 96.8 | 35.3 |
