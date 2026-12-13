# High-rate floods of new flows: testbed results

testbed/campaign_flood.sh, docs/flood_plan.md. 300 s runs, T1B at benign scale 0.5, tree3, tables of 3,500 entries, one attacker (h5) from 50 s, seeds 4490-4492. Means over seeds; blocks are totals.

Load check (HA, no defense, seed 4489, not a result): controller messages dropped 75.6 %, attacker's rate 2000 new flows/s, new-connection success 4.1 %.

| Attack | Method | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker block (s after start) | Attacker blocked (runs) | Benign hosts blocked | Messages dropped % | Attacker's rate (flows/s) | Controller backlog | Decision ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LA, 300 new flows/s | No defense | 3 | 23.78 | 2.130 | 6.2 | – | 0 | 0 | 30.0 | 300 | 91 | 18.7 |
| LA, 300 new flows/s | FEVER, secure-mode detector | 3 | 2.13 | 0.010 | 89.6 | 26 | 3 | 0 | 1.7 | 300 | 19 | 13.0 |
| ALA, 306 new flows/s, benign sizes | No defense | 3 | 22.92 | 0.647 | 6.5 | – | 0 | 0 | 32.9 | 306 | 82 | 17.0 |
| ALA, 306 new flows/s, benign sizes | FEVER, secure-mode detector | 3 | 15.91 | 0.170 | 30.9 | 159 | 3 | 0 | 23.8 | 306 | 67 | 25.7 |
| HA, 2,000 new flows/s | No defense | 3 | 30.11 | 2.270 | 4.2 | – | 0 | 0 | 72.5 | 2000 | 88 | 19.3 |
| HA, 2,000 new flows/s | FEVER, secure-mode detector | 3 | 6.18 | 0.873 | 52.8 | 36 | 3 | 0 | 42.4 | 2000 | 49 | 33.3 |

## Decision rule (fixed before the runs)

- FEVER, secure-mode detector, LA, 300 new flows/s: F1 blocked in 3/3 runs, mean first block 26 s after the start (at most 30): yes; F2 occupancy 2.13 % against 23.78 % (at most half): yes; F3 0 benign hosts blocked, harm 0.010 % against 2.130 % (at most +0.5): yes; stops the attack.
- FEVER, secure-mode detector, ALA, 306 new flows/s, benign sizes: F1 blocked in 3/3 runs, mean first block 159 s after the start (at most 30): no; F2 occupancy 15.91 % against 22.92 % (at most half): no; F3 0 benign hosts blocked, harm 0.170 % against 0.647 % (at most +0.5): yes; does not stop the attack.
- FEVER, secure-mode detector, HA, 2,000 new flows/s: F1 blocked in 3/3 runs, mean first block 36 s after the start (at most 30): no; F2 occupancy 6.18 % against 30.11 % (at most half): yes; F3 0 benign hosts blocked, harm 0.873 % against 2.270 % (at most +0.5): yes; does not stop the attack.
