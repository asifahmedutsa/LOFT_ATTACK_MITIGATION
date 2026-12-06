# Time to protection: testbed results

docs/ttp_prereg.md, sections 3 and 4. Mimic, 300 s runs, T1B at benign scale 0.5, tree3, two attackers, tables of 3,500 entries, attack from 50 s, seeds 4450-4452. FEVER's response with each detector. Means over seeds; blocks are totals. First attacker block: seconds after the attack starts. The two occupancy windows come from the per-switch MAC logs (over 50-300 s they give 4.69 % where the summary's measure gives 4.53 % on pz_T1B_A4_fever-fl-ll_s4430).

| Detector | Runs | Attack occupancy % | Occupancy 50-100 s % | Occupancy 100-300 s % | Harm % | New-connection success % | First attacker block (s) | Attacker blocks | Benign hosts blocked | Entries deleted/min | Benign entries deleted/min |
|---|---|---|---|---|---|---|---|---|---|---|---|
| M0 | 3 | 13.04 | 8.35 | 14.88 | 0.173 | 67.1 | 126 | 6 | 0 | 856.0 | 13.38 |
| M30 | 3 | 12.97 | 8.29 | 14.85 | 0.057 | 66.9 | 126 | 6 | 0 | 865.9 | 3.42 |
| M60 | 3 | 13.90 | 8.28 | 16.10 | 0.017 | 60.3 | 133 | 6 | 0 | 943.7 | 0.64 |
| M120 | 3 | 12.46 | 8.23 | 14.20 | 0.023 | 67.7 | 124 | 6 | 0 | 922.5 | 0.90 |
| Mfull | 3 | 4.04 | 8.21 | 3.19 | 0.003 | 98.8 | 71 | 6 | 0 | 302.5 | 0.13 |
| M0, M60 loaded at 100 s | 3 | 13.54 | 8.25 | 15.61 | 0.030 | 64.5 | 128 | 6 | 0 | 1003.2 | 1.16 |

## Hypotheses

- T1: M0's mean Mimic occupancy 13.04 % against Mfull's 4.04 % (at least 3 points above): supported.
- T2: M60's mean Mimic occupancy 13.90 % against Mfull's 4.04 % (within 2 points): not supported.
- T3: first attacker block after the load, per run: 75.9 s, 84.5 s, 72.8 s (each within 60 s): not supported.
  Load at 100.5, 100.5, 100.6 s; load time at most 48 ms per switch.

The other measures are reported beside them, not tested.
