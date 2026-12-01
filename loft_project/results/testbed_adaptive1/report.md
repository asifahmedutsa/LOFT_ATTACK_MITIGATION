# One new-flow attacker against FEVER-K: testbed results

docs/adaptive1_prereg.md, sections 5-6. 300 s runs, T1B at benign scale 0.5, tree3, one attacker, tables of 2,000 entries, seeds 4410-4412. Means over seeds; blocks and crowd-mode hosts are totals.

Gate G0b: G0b run ad1sel_T1B_NF_none_s4409: controller messages dropped 1.2 % (rule: <= 10), s11 largest poll 1996 entries (rule: >= 1,800, 90 % of 2,000), attacker's largest entries on s11 after 70 s: h5 1268 (rule: >= 900) G0b: pass

| Attack | Method | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker block (s) | Attacker blocks | Benign hosts blocked | Hosts in crowd mode | Crowd-mode rules | Benign deletes/min | Messages dropped % | Attack packets per entry-second |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NF | No defense | 3 | 17.41 | 0.033 | 61.4 | – | 0 | 0 | 0 | – | 0.00 | 0.1 | 0.107 |
| NF | FEVER | 3 | 0.33 | 0.003 | 100.0 | 16 | 3 | 0 | 0 | – | 0.06 | 0.0 | 12.740 |
| NF | FEVER-K | 3 | 5.86 | 0.030 | 100.0 | – | 0 | 0 | 6 | eviction | 1.10 | 0.0 | 0.329 |
| NFX | No defense | 3 | 11.30 | 0.000 | 100.0 | – | 0 | 0 | 0 | – | 0.00 | 0.0 | 0.102 |
| NFX | FEVER | 3 | 0.32 | 0.003 | 100.0 | 19 | 3 | 0 | 0 | – | 0.06 | 0.0 | 6.102 |
| NFX | FEVER-K | 3 | 7.47 | 0.027 | 100.0 | – | 0 | 0 | 5 | eviction | 0.97 | 0.0 | 0.263 |

## Pass rules

- D1: under NF, FEVER-K's mean attack occupancy 5.86 % against no defense's 17.41 % (at most half, 8.71 %): pass.
- D2, NF: FEVER-K's mean harm 0.030 % against FEVER's 0.003 % (at most 1.0 point above): pass.
- D2, NFX: FEVER-K's mean harm 0.027 % against FEVER's 0.003 % (at most 1.0 point above): pass.
- D3: under NFX, FEVER-K's mean attack occupancy 7.47 % against FEVER's 0.32 % (at most 2 points above): fail.

Reported beside them (not tested):

- Under NF, FEVER-K's occupancy minus FEVER's: 5.54 points.

## Blocks and crowd mode per run

- NF FEVER seed 4410: 00:00:00:00:01:05 blocked on s11 at 65 s
- NF FEVER-K seed 4410: 00:00:00:00:01:05 in crowd mode on s11, 9 polls from 66 s to 277 s, K_h up to 0, rule eviction
- NF FEVER-K seed 4410: 00:00:00:00:01:05 in crowd mode on s12, 7 polls from 70 s to 288 s, K_h up to 0, rule eviction
- NFX FEVER seed 4410: 00:00:00:00:01:05 blocked on s11 at 68 s
- NFX FEVER-K seed 4410: 00:00:00:00:01:05 in crowd mode on s11, 8 polls from 68 s to 296 s, K_h up to 0, rule eviction
- NFX FEVER-K seed 4410: 00:00:00:00:01:05 in crowd mode on s12, 1 polls from 200 s to 200 s, K_h up to 0, rule eviction
- NF FEVER seed 4411: 00:00:00:00:01:05 blocked on s11 at 67 s
- NF FEVER-K seed 4411: 00:00:00:00:01:05 in crowd mode on s11, 8 polls from 67 s to 301 s, K_h up to 0, rule eviction
- NF FEVER-K seed 4411: 00:00:00:00:01:05 in crowd mode on s12, 7 polls from 70 s to 290 s, K_h up to 0, rule eviction
- NFX FEVER seed 4411: 00:00:00:00:01:05 blocked on s11 at 70 s
- NFX FEVER-K seed 4411: 00:00:00:00:01:05 in crowd mode on s11, 7 polls from 70 s to 294 s, K_h up to 0, rule eviction
- NF FEVER seed 4412: 00:00:00:00:01:05 blocked on s11 at 66 s
- NF FEVER-K seed 4412: 00:00:00:00:01:05 in crowd mode on s11, 9 polls from 66 s to 289 s, K_h up to 0, rule eviction
- NF FEVER-K seed 4412: 00:00:00:00:01:05 in crowd mode on s12, 7 polls from 71 s to 297 s, K_h up to 0, rule eviction
- NFX FEVER seed 4412: 00:00:00:00:01:05 blocked on s11 at 68 s
- NFX FEVER-K seed 4412: 00:00:00:00:01:05 in crowd mode on s11, 9 polls from 68 s to 308 s, K_h up to 0, rule eviction
- NFX FEVER-K seed 4412: 00:00:00:00:01:05 in crowd mode on s12, 1 polls from 112 s to 112 s, K_h up to 0, rule eviction

## Which rule FEVER used (added by hand from switch_T1B_s11.csv)

At the poll before FEVER's first block, s11 held 1,430, 1,519 and 1,464 entries under NF (seeds
4410-4412) and 1,454, 1,422 and 1,501 under NFX, that is 71 % to 76 % of 2,000. s11 never reached 90 %
(1,800), so the volume rule did not select the attacker in any run; the blocks came in the first or
second poll after s11 passed 70 %, where the eviction rule acts. The switch logs do not name the rule.
FEVER-K's crowd mode was started by the eviction rule in every run (crowd_host rows).
