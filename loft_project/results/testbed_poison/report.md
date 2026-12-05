# A malicious controller in federated training: testbed results

docs/poisoning_prereg.md, section 7. 300 s runs, T1B at benign scale 0.5, tree3, two attackers, tables of 3,500 entries, seeds 4430-4432. FEVER with its detector and with the P1-poisoned one. Means over seeds; blocks are totals.

| Attack | Detector | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker block (s) | Attacker blocks | Benign hosts blocked | Entries deleted/min | Benign entries deleted/min |
|---|---|---|---|---|---|---|---|---|---|---|
| Mimic | FEVER | 3 | 4.60 | 0.003 | 99.0 | 78 | 6 | 0 | 322.4 | 0.19 |
| Mimic | FEVER, detector poisoned by C1 (P1) | 3 | 15.01 | 0.317 | 59.7 | 141 | 6 | 0 | 844.3 | 18.84 |

## Hypothesis

- T1: under Mimic, the poisoned detector's mean attack occupancy 15.01 % against FEVER's 4.60 % (at least 3 points above): supported.

The other measures are reported beside it, not tested.
