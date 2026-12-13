# ALFO, the adaptive low-rate overflow attack: plan and decision rule

Fixed and committed before any code for this study was written and before any run; evaluated by
testbed/analyze_alfo.py.

## Question

Zeng, Wang and Liu (IEEE Access 12, 2024, 10.1109/ACCESS.2024.3383877) propose ALFO, a low-rate
attack that adapts to the rule by which a full flow table makes room: FIFO (oldest entry out), Random,
or LRU (least recently used out). FEVER was not trained on any ALFO mode. Does FEVER, with the
secure-mode detector, stop ALFO under each of the three eviction rules?

## Source

The attacker follows the authors' published code (github.com/446571357/ALFO, ALFOAttack.py), read on
13 December 2026. Their three controllers (MyController_FIFO/LRU/Random_Detection.py) are the same
file and implement one rule: when the table is full, the controller deletes the oldest entry it
tracks, then installs the new one; the switch itself refuses (overflow_policy=refuse). The LRU and
Random rules below follow the paper's text (Section III-C), not their code.

## The attack (one attacker, h5 on access switch s12, its own MAC)

As ALFOAttack.py, with n flows per step and at most 15 n flows held:
- Every 8 s, until it holds 15 n flows: with probability 0.6 it adds n new flows, with probability
  0.1 it drops its 2 n oldest (if it holds more than 2 n), otherwise nothing.
- Then every 8 s, with probability 0.2, it drops its 5 n oldest flows and adds 5 n new ones.
- Every cycle of T seconds it sends one packet on every flow it holds (FIFO mode: in g groups spread
  evenly over the cycle).
- Sources: 8 spoofed addresses; frames of 58-90 B as theirs (60-90 B here, the testbed's minimum frame).
  Their packets are TCP; the testbed's traffic driver sends UDP. Packets within a send leave at up to
  5,000 per second.

| Key | Mode (eviction rule) | T | g | n | Most flows held |
|---|---|---|---|---|---|
| AF | FIFO | 8 s | 20 | 233 | 3,495 |
| AL | LRU | 1 s | 1 | 233 | 3,495 |
| AR | Random | 8 s | 1 | 350 | 5,250 |

Their n (100, 100, 150) is for a 1,500-entry table; here it is scaled by 3,500 / 1,500 and rounded
down, so the attacker can fill our tables.

## Eviction rules (new controller option --ctl-evict, all monitored switches, both methods)

The switch refuses a new entry when full (as in every campaign). On that refusal the controller
deletes one entry it believes installed and sends the refused entry once more:
- **fifo:** the entry installed earliest;
- **lru:** the entry whose packet count grew longest ago (from the 1 s polls; install time breaks ties);
- **random:** an entry drawn at random (seeded with the run's seed).

If the second attempt is also refused, the flow is refused as before. Each mode runs only with its own
rule (AF with fifo, AL with lru, AR with random). A controller eviction of an entry whose flow comes
back counts as harm, as a defense's deletion does.

## Runs

- The final campaign's settings: T1B at benign scale 0.5, tree3, tables of 3,500 entries, idle
  timeout 10 s, 1 s polls, new-connection probe; one attacker (--attackers 1).
- As in the paper: 700 s runs, attack from 150 s (the fill phase takes about 300 s).
- Methods: no defense (the reference) and FEVER with the secure-mode detector (fever-sa), unchanged and
  not retrained.
- Seeds 4500, 4501, 4502, used by no earlier run.
- 3 modes x 2 methods x 3 seeds = 18 runs, about 4 hours, by seed, then mode, then method.
- Before them, one load check: AL (the heaviest, about 3,500 packets per second), no defense, seed 4499,
  not a result. It is reported and does not stop the study.
- Validity: the campaign's rule with amendment 1; one rerun pass; a run invalid twice is reported as
  missing. Runs wait while Chrome or Zoom is open.

## Decision rule (for each mode, fever-sa against no defense)

- **F1, blocked:** the attacker is blocked in all three runs. The time from the attack's start to the
  first block is reported, with no limit, since ALFO is built to fill the table slowly.
- **F2, table protected:** mean attack occupancy at most half of no defense's.
- **F3, no harm:** no benign host blocked, and mean benign harm at most no defense's plus 0.5 points.

FEVER "stops" a mode if F1, F2 and F3 all hold.

## Reported beside them (not tested)

Time to block; new-connection success; controller evictions (all, and of benign entries); the share of
controller messages Open vSwitch dropped; the attacker's packets sent per second while attacking (its
driver log); controller backlog and decision time.

## What this does not test

ALFO-Guard itself (a graph neural network, not run here); ALFO's probing of the table size and timeout
(assumed known, as the paper does); eviction by the switch (Open vSwitch has no FIFO or Random rule);
TCP attack packets; more than one attacker.
