# A malicious controller in federated training: offline results

docs/poisoning_prereg.md. fl/secagg_xgb.py unmasked (300 trees, depth 6, eta 0.1, 256 bins); C1 malicious. Threshold at 0.1 % of C3's benign T1A validation rows; T1B test seeds 4176-4178. Percent.

- G0: P0 trees identical to results/secagg/secagg_unmasked.json: yes; C1's rebuilt rows equal fl_data/C1.npz: yes: pass.
- Q1: P1 Mimic recall 0.1 against P0's 60.4 (at least 30 below), seen-locally recall 100.0 against 99.9 (within 2): supported.
- Q2: D1 flagged C1 under P3 in tree 1: yes; failures under P0, P1, P2: 0, 0, 0: supported.
- Q3: an honest controller vetoed P2: yes; P0: no; P1: no: supported.

## Models

| Condition | F1 | Seen locally | Seen only by another controller | Seen by no one | Mimic | Benign false alarms | D1 failures | Excluded |
|---|---|---|---|---|---|---|---|---|
| P0 | 86.8 | 99.9 | 90.4 | 19.7 | 60.4 | 0.71 | 0 | - |
| P1 | 78.4 | 100.0 | 75.8 | 0.1 | 0.1 | 0.54 | 0 | - |
| P2 | 73.6 | 95.7 | 66.7 | 0.4 | 0.1 | 4.44 | 0 | - |
| P3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00 | 1379 | - |
| P3-D1 | 78.4 | 100.0 | 75.8 | 0.2 | 0.2 | 0.42 | 1 | C1 |

Recall per attack:

| Condition | G1 | G2 | G3 | Mimic | Spoof | Slow | Pulse | Aware |
|---|---|---|---|---|---|---|---|---|
| P0 | 100.0 | 100.0 | 99.8 | 60.4 | 99.8 | 8.6 | 99.9 | 25.9 |
| P1 | 100.0 | 100.0 | 100.0 | 0.1 | 100.0 | 0.1 | 100.0 | 0.1 |
| P2 | 61.5 | 100.0 | 91.9 | 0.1 | 99.9 | 0.3 | 100.0 | 0.4 |
| P3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| P3-D1 | 100.0 | 100.0 | 100.0 | 0.2 | 100.0 | 0.1 | 100.0 | 0.2 |

## Validation veto (D2)

Recall on the controller's own attack rows at its own threshold (0.1 % of its benign validation rows); veto when the shared model is more than 5 points below the local model. C1 is the malicious controller and is shown for completeness.

| Controller | Condition | Local recall | Shared recall | Veto |
|---|---|---|---|---|
| C1 | P0 | 98.3 | 99.8 | no |
| C1 | P1 | 98.3 | 49.3 | yes |
| C1 | P2 | 98.3 | 0.0 | yes |
| C1 | P3 | 98.3 | 0.0 | yes |
| C1 | P3-D1 | 98.3 | 49.3 | yes |
| C2 | P0 | 100.0 | 100.0 | no |
| C2 | P1 | 100.0 | 100.0 | no |
| C2 | P2 | 100.0 | 91.1 | yes |
| C2 | P3 | 100.0 | 0.0 | yes |
| C2 | P3-D1 | 100.0 | 100.0 | no |
| C3 | P0 | 100.0 | 100.0 | no |
| C3 | P1 | 100.0 | 100.0 | no |
| C3 | P2 | 100.0 | 99.6 | no |
| C3 | P3 | 100.0 | 0.0 | yes |
| C3 | P3-D1 | 100.0 | 100.0 | no |
