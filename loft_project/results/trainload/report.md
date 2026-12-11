# Training during an attack: testbed results

testbed/campaign_trainload.sh. 300 s runs, T1B at benign scale 0.5, tree3, two attackers, tables of 3,500 entries, seeds 4480-4482, FEVER with the secure-mode detector (fever-sa8). In tlB and tlC a hardened secure training (3 controllers, 8-bit, 300 trees) ran on the same machine during the attack, at normal priority and at nice 19; in tlD at normal priority confined to one core (taskset -c 3); in tlE a busy loop on that core and no training, a control. Everything shares one 4-core machine, so this is a worst case. Means over seeds; blocks are totals.

| Attack | Condition | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker block (s, runs with a block) | Attacker blocks | Benign hosts blocked | Controller memory (MB) | Decision ms (mean / max) | Training (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mimic | no training | 3 | 4.99 | 0.013 | 93.8 | 79 | 6 | 0 | 168.2 | 14.0 / 1273 | – |
| Mimic | training, normal priority | 3 | 14.03 | 0.000 | 0.0 | – | 0 | 0 | 237.8 | 24.3 / 180 | 491 |
| Mimic | training, nice 19 | 3 | 19.07 | 0.003 | 0.8 | 264 | 2 | 0 | 216.7 | 38.0 / 2426 | 490 |
| Mimic | training on one core | 3 | 18.71 | 0.003 | 10.9 | 180 | 6 | 0 | 224.9 | 60.0 / 2607 | 543 |
| Mimic | busy loop on one core (control) | 3 | 6.03 | 0.003 | 74.4 | 88 | 6 | 0 | 168.1 | 16.7 / 1436 | – |
| Aware | no training | 3 | 11.98 | 0.030 | 53.7 | 79 | 6 | 0 | 199.8 | 50.0 / 2173 | – |
| Aware | training, normal priority | 3 | 16.09 | 0.000 | 0.0 | – | 0 | 0 | 209.1 | 28.0 / 189 | 494 |
| Aware | training, nice 19 | 3 | 21.73 | 0.000 | 1.6 | – | 0 | 0 | 229.4 | 35.0 / 781 | 507 |
| Aware | training on one core | 3 | 24.66 | 0.000 | 5.9 | – | 0 | 0 | 225.8 | 33.3 / 498 | 553 |
| Aware | busy loop on one core (control) | 3 | 19.27 | 0.037 | 20.9 | 112 | 6 | 0 | 212.2 | 83.3 / 2306 | – |

## Controller load

| Attack | Condition | Event backlog (mean) | Controller samples (one per second when on time) | Peak entries counted by the controller | New-connection success before the attack % |
|---|---|---|---|---|---|
| Mimic | no training | 18 | 306 | 2472 | 100.0 |
| Mimic | training, normal priority | 103 | 277 | 2202 | 30.0 |
| Mimic | training, nice 19 | 107 | 250 | 2573 | 63.4 |
| Mimic | training on one core | 90 | 264 | 2588 | 100.0 |
| Mimic | busy loop on one core (control) | 37 | 304 | 2468 | 100.0 |
| Aware | no training | 50 | 296 | 3266 | 100.0 |
| Aware | training, normal priority | 108 | 205 | 2019 | 28.8 |
| Aware | training, nice 19 | 108 | 213 | 2552 | 52.7 |
| Aware | training on one core | 89 | 227 | 2513 | 100.0 |
| Aware | busy loop on one core (control) | 78 | 294 | 3287 | 100.0 |

Trainings beside the runs: 18; finished all 300 trees: 18; same trees as fever-sa8: 18 (alone: 439 s).

## Decision rule (fixed before the runs)

- R1, training, normal priority, Mimic: occupancy 14.03 % against 4.99 % (within 2 points): no.
- R2, training, normal priority, Mimic: first block – s against 79 s, no attacker blocked in 3 of 3 runs (at most 10 s later): no.
- R1, training, normal priority, Aware: occupancy 16.09 % against 11.98 % (within 2 points): no.
- R2, training, normal priority, Aware: first block – s against 79 s, no attacker blocked in 3 of 3 runs (at most 10 s later): no.
- R3, training, normal priority: 0 benign hosts blocked: yes.
- training, normal priority: weakens the defence.
- R1, training, nice 19, Mimic: occupancy 19.07 % against 4.99 % (within 2 points): no.
- R2, training, nice 19, Mimic: first block 264 s against 79 s, no attacker blocked in 2 of 3 runs (at most 10 s later): no.
- R1, training, nice 19, Aware: occupancy 21.73 % against 11.98 % (within 2 points): no.
- R2, training, nice 19, Aware: first block – s against 79 s, no attacker blocked in 3 of 3 runs (at most 10 s later): no.
- R3, training, nice 19: 0 benign hosts blocked: yes.
- training, nice 19: weakens the defence.
- R1, training on one core, Mimic: occupancy 18.71 % against 4.99 % (within 2 points): no.
- R2, training on one core, Mimic: first block 180 s against 79 s (at most 10 s later): no.
- R1, training on one core, Aware: occupancy 24.66 % against 11.98 % (within 2 points): no.
- R2, training on one core, Aware: first block – s against 79 s, no attacker blocked in 3 of 3 runs (at most 10 s later): no.
- R3, training on one core: 0 benign hosts blocked: yes.
- training on one core: weakens the defence.
- R1, busy loop on one core (control), Mimic: occupancy 6.03 % against 4.99 % (within 2 points): yes.
- R2, busy loop on one core (control), Mimic: first block 88 s against 79 s (at most 10 s later): yes.
- R1, busy loop on one core (control), Aware: occupancy 19.27 % against 11.98 % (within 2 points): no.
- R2, busy loop on one core (control), Aware: first block 112 s against 79 s (at most 10 s later): no.
- R3, busy loop on one core (control): 0 benign hosts blocked: yes.
- busy loop on one core (control): weakens the defence.
