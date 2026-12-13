# ALFO, the adaptive low-rate overflow attack: testbed results

testbed/campaign_alfo.sh, docs/alfo_plan.md. 700 s runs, T1B at benign scale 0.5, tree3, tables of 3,500 entries, one attacker (h5) from 150 s, seeds 4500-4502. Means over seeds; blocks and evictions are totals.

Load check (AL, no defense, seed 4499, not a result): controller messages dropped 77.2 %, attacker's packets 2752 per second, new-connection success 25.8 %.

| Mode | Method | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker block (s after start) | Attacker blocked (runs) | Benign hosts blocked | Controller evictions (benign) | Messages dropped % | Attacker's packets/s | Controller backlog |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALFO FIFO mode, FIFO eviction | No defense | 3 | 35.62 | 0.377 | 13.7 | – | 0 | 0 | 8928 (17) | 32.6 | 334 | 71 |
| ALFO FIFO mode, FIFO eviction | FEVER, secure-mode detector | 3 | 14.81 | 0.013 | 54.4 | 292 | 3 | 0 | 0 (0) | 14.8 | 334 | 42 |
| ALFO LRU mode, LRU eviction | No defense | 3 | 27.71 | 0.103 | 22.6 | – | 0 | 0 | 2883 (1197) | 63.1 | 2433 | 73 |
| ALFO LRU mode, LRU eviction | FEVER, secure-mode detector | 3 | 19.40 | 0.057 | 40.6 | 409 | 3 | 0 | 0 (0) | 50.3 | 2433 | 57 |
| ALFO Random mode, random eviction | No defense | 3 | 31.90 | 0.643 | 13.5 | – | 0 | 0 | 21863 (3287) | 35.0 | 477 | 80 |
| ALFO Random mode, random eviction | FEVER, secure-mode detector | 3 | 6.31 | 0.013 | 81.0 | 136 | 3 | 0 | 33 (33) | 2.5 | 477 | 26 |

## Decision rule (fixed before the runs)

- FEVER, secure-mode detector, ALFO FIFO mode, FIFO eviction: F1 blocked in 3/3 runs (first block 522.3, 162.5, 190.0 s after the start): yes; F2 occupancy 14.81 % against 35.62 % (at most half): yes; F3 0 benign hosts blocked, harm 0.013 % against 0.377 % (at most +0.5): yes; stops the attack.
- FEVER, secure-mode detector, ALFO LRU mode, LRU eviction: F1 blocked in 3/3 runs (first block 382.4, 572.8, 273.2 s after the start): yes; F2 occupancy 19.40 % against 27.71 % (at most half): no; F3 0 benign hosts blocked, harm 0.057 % against 0.103 % (at most +0.5): yes; does not stop the attack.
- FEVER, secure-mode detector, ALFO Random mode, random eviction: F1 blocked in 3/3 runs (first block 140.3, 109.9, 158.6 s after the start): yes; F2 occupancy 6.31 % against 31.90 % (at most half): yes; F3 0 benign hosts blocked, harm 0.013 % against 0.643 % (at most +0.5): yes; stops the attack.
