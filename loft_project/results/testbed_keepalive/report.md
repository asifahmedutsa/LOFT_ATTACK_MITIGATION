# Keep-alive block condition: testbed results

docs/keepalive_prereg.md, sections 6-7. 300 s runs, T1B at benign scale 0.5, tree3, seeds 4300-4302. Means over seeds.

## Crowds (tables of 2,000 entries)

| Crowd | Method | Runs | Harm % | Runs with a benign block | Benign hosts blocked | Hosts in crowd mode | Benign deletes/min | New-connection success % |
|---|---|---|---|---|---|---|---|---|
| F2 | No defense | 3 | 0.080 | 0 | 0 | 0 | 0.00 | 96.2 |
| F2 | FEVER | 3 | 0.023 | 0 | 0 | 0 | 1.35 | 95.2 |
| F2 | FEVER-K | 3 | 0.023 | 0 | 0 | 0 | 1.35 | 95.0 |
| F2 | FTOP | 3 | 1.007 | 0 | 0 | 0 | 201.16 | 96.8 |
| F2H | No defense | 3 | 0.027 | 0 | 0 | 0 | 0.00 | 100.0 |
| F2H | FEVER | 3 | 20.703 | 3 | 3 | 0 | 224.71 | 100.0 |
| F2H | FEVER-K | 3 | 0.630 | 0 | 0 | 3 | 770.26 | 100.0 |
| F2H | FTOP | 3 | 1.110 | 0 | 0 | 0 | 190.34 | 100.0 |
| RH | No defense | 3 | 0.000 | 0 | 0 | 0 | 0.00 | 99.9 |
| RH | FEVER | 3 | 9.373 | 1 | 1 | 0 | 74.97 | 100.0 |
| RH | FEVER-K | 3 | 0.990 | 0 | 0 | 2 | 303.10 | 99.9 |
| RH | FTOP | 3 | 1.170 | 0 | 0 | 0 | 132.89 | 100.0 |

## K1

- FEVER-K blocked no benign host in its 9 crowd runs (9 planned): yes.
- F2: FEVER-K's mean harm 0.023 % against no defense's 0.080 % (at most 1.0 point above): pass.
- F2H: FEVER-K's mean harm 0.630 % against no defense's 0.027 % (at most 1.0 point above): pass.
- RH: FEVER-K's mean harm 0.990 % against no defense's 0.000 % (at most 1.0 point above): pass.
- K1: pass.

## Attacks (tables of 3,500 entries)

| Attack | Method | Runs | Attack occupancy % | Harm % | First attacker block (s) | Benign hosts blocked | Hosts in crowd mode | K_h at blocks | Benign deletes/min |
|---|---|---|---|---|---|---|---|---|---|
| G2 | FEVER | 3 | 3.76 | 0.010 | 69 | 0 | 0 | – | 0.32 |
| G2 | FEVER-K | 3 | 3.57 | 0.010 | 68 | 0 | 0 | 600;700 468;600 500;572 | 0.32 |
| Spoof | FEVER | 3 | 4.24 | 0.003 | 72 | 0 | 0 | – | 0.06 |
| Spoof | FEVER-K | 3 | 4.21 | 0.007 | 72 | 0 | 0 | 700;687 600;700 500;600 | 0.19 |
| Pulse | FEVER | 3 | 1.86 | 0.000 | 31 | 0 | 0 | – | 0.00 |
| Pulse | FEVER-K | 3 | 1.86 | 0.000 | 31 | 0 | 0 | 300;300 300;300 300;300 | 0.00 |
| Mimic | FEVER | 3 | 4.98 | 0.003 | 81 | 0 | 0 | – | 0.19 |
| Mimic | FEVER-K | 3 | 4.60 | 0.003 | 77 | 0 | 0 | 683;663 585;593 587;526 | 0.19 |
| Aware | FEVER | 3 | 11.88 | 0.000 | 80 | 0 | 0 | – | 0.39 |
| Aware | FEVER-K | 3 | 10.70 | 0.000 | 76 | 0 | 0 | 738;913 880;838 678;857 | 0.13 |
| Slow | FEVER | 3 | 20.75 | 0.037 | – | 0 | 0 | – | 2.19 |
| Slow | FEVER-K | 3 | 19.41 | 0.033 | 179 | 0 | 0 | 742 | 1.94 |
| EVX | FEVER | 3 | 14.05 | 0.020 | 149 | 0 | 0 | – | 0.65 |
| EVX | FEVER-K | 3 | 20.67 | 0.003 | 259 | 0 | 0 | 628;628 | 0.32 |
| DIL | FEVER | 3 | 3.23 | 0.020 | 44 | 0 | 0 | – | 0.65 |
| DIL | FEVER-K | 3 | 3.03 | 0.020 | 43 | 0 | 0 | 200;200 200;300 300;300 | 0.65 |

## K2 (each attack on its own)

| Attack | Occupancy FEVER | FEVER-K | Harm FEVER | FEVER-K | Result |
|---|---|---|---|---|---|
| G2 | 3.76 | 3.57 | 0.010 | 0.010 | pass |
| Spoof | 4.24 | 4.21 | 0.003 | 0.007 | pass |
| Pulse | 1.86 | 1.86 | 0.000 | 0.000 | pass |
| Mimic | 4.98 | 4.60 | 0.003 | 0.003 | pass |
| Aware | 11.88 | 10.70 | 0.000 | 0.000 | pass |
| Slow | 20.75 | 19.41 | 0.037 | 0.033 | pass |
| EVX | 14.05 | 20.67 | 0.020 | 0.003 | fail |
| DIL | 3.23 | 3.03 | 0.020 | 0.020 | pass |

K2: 7 of 8 attacks pass.

## Blocks and crowd mode in FEVER-K's runs

- F2H seed 4300: 00:00:00:00:01:03 in crowd mode on s11, 2 polls from 55 s to 299 s, K_h up to 8, rule volume
- G2 seed 4300: 00:00:00:00:01:05 blocked on s11 at 122 s, K_h 600
- G2 seed 4300: 00:00:00:00:01:06 blocked on s11 at 122 s, K_h 700
- Spoof seed 4300: 00:00:00:00:01:05 blocked on s11 at 129 s, K_h 700
- Spoof seed 4300: 00:00:00:00:01:06 blocked on s11 at 129 s, K_h 687
- Pulse seed 4300: 00:00:00:00:01:05 blocked on s11 at 79 s, K_h 300
- Pulse seed 4300: 00:00:00:00:01:06 blocked on s11 at 79 s, K_h 300
- Mimic seed 4300: 00:00:00:00:01:05 blocked on s11 at 131 s, K_h 683
- Mimic seed 4300: 00:00:00:00:01:06 blocked on s11 at 131 s, K_h 663
- Aware seed 4300: 00:00:00:00:01:05 blocked on s11 at 133 s, K_h 738
- Aware seed 4300: 00:00:00:00:01:06 blocked on s11 at 133 s, K_h 913
- DIL seed 4300: 00:00:00:00:01:05 blocked on s11 at 93 s, K_h 200
- DIL seed 4300: 00:00:00:00:01:06 blocked on s11 at 93 s, K_h 200
- F2H seed 4301: 00:00:00:00:01:03 in crowd mode on s11, 1 polls from 64 s to 64 s, K_h up to 5, rule volume
- RH seed 4301: 00:00:00:00:01:03 in crowd mode on s11, 1 polls from 65 s to 65 s, K_h up to 12, rule volume
- G2 seed 4301: 00:00:00:00:01:05 blocked on s11 at 116 s, K_h 468
- G2 seed 4301: 00:00:00:00:01:06 blocked on s11 at 116 s, K_h 600
- Spoof seed 4301: 00:00:00:00:01:05 blocked on s11 at 119 s, K_h 600
- Spoof seed 4301: 00:00:00:00:01:06 blocked on s11 at 119 s, K_h 700
- Pulse seed 4301: 00:00:00:00:01:05 blocked on s11 at 84 s, K_h 300
- Pulse seed 4301: 00:00:00:00:01:06 blocked on s11 at 84 s, K_h 300
- Mimic seed 4301: 00:00:00:00:01:05 blocked on s11 at 129 s, K_h 585
- Mimic seed 4301: 00:00:00:00:01:06 blocked on s11 at 129 s, K_h 593
- Aware seed 4301: 00:00:00:00:01:05 blocked on s11 at 120 s, K_h 880
- Aware seed 4301: 00:00:00:00:01:06 blocked on s11 at 120 s, K_h 838
- Slow seed 4301: 00:00:00:00:01:06 blocked on s11 at 229 s, K_h 742
- DIL seed 4301: 00:00:00:00:01:05 blocked on s11 at 92 s, K_h 200
- DIL seed 4301: 00:00:00:00:01:06 blocked on s11 at 92 s, K_h 300
- F2H seed 4302: 00:00:00:00:01:03 in crowd mode on s11, 2 polls from 45 s to 201 s, K_h up to 7, rule volume
- RH seed 4302: 00:00:00:00:01:03 in crowd mode on s11, 1 polls from 201 s to 201 s, K_h up to 14, rule volume
- G2 seed 4302: 00:00:00:00:01:05 blocked on s11 at 114 s, K_h 500
- G2 seed 4302: 00:00:00:00:01:06 blocked on s11 at 114 s, K_h 572
- Spoof seed 4302: 00:00:00:00:01:05 blocked on s11 at 116 s, K_h 500
- Spoof seed 4302: 00:00:00:00:01:06 blocked on s11 at 116 s, K_h 600
- Pulse seed 4302: 00:00:00:00:01:05 blocked on s11 at 82 s, K_h 300
- Pulse seed 4302: 00:00:00:00:01:06 blocked on s11 at 82 s, K_h 300
- Mimic seed 4302: 00:00:00:00:01:05 blocked on s11 at 122 s, K_h 587
- Mimic seed 4302: 00:00:00:00:01:06 blocked on s11 at 122 s, K_h 526
- Aware seed 4302: 00:00:00:00:01:05 blocked on s11 at 125 s, K_h 678
- Aware seed 4302: 00:00:00:00:01:06 blocked on s11 at 125 s, K_h 857
- EVX seed 4302: 00:00:00:00:01:05 blocked on s11 at 309 s, K_h 628
- EVX seed 4302: 00:00:00:00:01:06 blocked on s11 at 309 s, K_h 628
- DIL seed 4302: 00:00:00:00:01:05 blocked on s11 at 93 s, K_h 300
- DIL seed 4302: 00:00:00:00:01:06 blocked on s11 at 93 s, K_h 300
