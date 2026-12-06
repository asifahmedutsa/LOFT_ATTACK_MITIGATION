# Light federated detectors: testbed results (Part B)

docs/light_prereg.md, section 4. 300 s runs, T1B at benign scale 0.5, tree3, two attackers, tables of 3,500 entries, seeds 4460-4462. FEVER's response with FEVER's detector and with the light XXS detector. Means over seeds; blocks are totals.

| Attack | Detector | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker block (s) | Attacker blocks | Benign hosts blocked | Entries deleted/min | Benign entries deleted/min | Controller memory (MB) | Decision ms (mean / max) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G2 | FEVER (300 trees) | 3 | 4.11 | 0.000 | 97.3 | 71 | 6 | 0 | 307.3 | 0.00 | 169.8 | 13.3 / 1260 |
| G2 | fever-light (XXS, 30 trees) | 3 | 4.04 | 0.003 | 97.9 | 70 | 6 | 0 | 307.3 | 0.06 | 164.5 | 12.7 / 1083 |
| Mimic | FEVER (300 trees) | 3 | 5.53 | 0.043 | 89.3 | 88 | 6 | 0 | 354.2 | 1.87 | 170.5 | 16.0 / 2096 |
| Mimic | fever-light (XXS, 30 trees) | 3 | 9.57 | 0.027 | 79.7 | 111 | 6 | 0 | 959.0 | 1.16 | 175.5 | 21.0 / 1469 |
| Aware | FEVER (300 trees) | 3 | 16.57 | 0.397 | 35.2 | 99 | 6 | 0 | 3521.6 | 4.84 | 230.2 | 72.0 / 2122 |
| Aware | fever-light (XXS, 30 trees) | 3 | 12.52 | 0.003 | 41.9 | 83 | 6 | 0 | 1015.9 | 0.19 | 204.1 | 24.7 / 1789 |

## Hypotheses

- T1, G2: fever-light's mean attack occupancy 4.04 % against FEVER's 4.11 % (within 2 points): yes.
- T1, Mimic: fever-light's mean attack occupancy 9.57 % against FEVER's 5.53 % (within 2 points): no.
- T1, Aware: fever-light's mean attack occupancy 12.52 % against FEVER's 16.57 % (within 2 points): no.
- T1: not supported.
- T2: fever-light blocked 0 benign hosts; mean harm 0.011 % against FEVER's 0.147 % (no benign block and at most FEVER's + 0.05): supported.

Reported beside them (not tested): every other measure in the table.
