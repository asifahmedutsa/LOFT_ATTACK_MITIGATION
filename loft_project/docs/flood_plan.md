# High-rate floods of new flows: plan and decision rule

Fixed and committed before any run of testbed/campaign_flood.sh (amended before any run: methods); evaluated by testbed/analyze_flood.py.

## Question

FEVER was designed for low-rate overflow. Does it also stop a host that floods the table with new flows
at a high rate, and how does it compare with rDefender, a published defense evaluated against exactly
these floods?

## Attacks

The three attacks of rDefender's paper (Kong et al. 2024), already defined in loftbench/config.py and
installed on the testbed (no change to the testbed code): one attacker, h5 on access switch s12, from
50 s to the end of the run, sources drawn from a pool of 256 addresses, each flow one packet and never
refreshed.

| Key | New flows per second | Packets |
|---|---|---|
| LA | 300 | 64 B |
| ALA | 306 | benign packet sizes (1,400 B) |
| HA | 2,000 | 64 B |

## Runs

- The final campaign's settings: T1B at benign scale 0.5, tree3, tables of 3,500 entries, idle timeout
  10 s, 1 s polls, new-connection probe, 300 s runs; one attacker (--attackers 1).
- Methods: no defense (the reference) and FEVER with the secure-mode detector (fever-sa, whose trees the
  secure protocol reproduces exactly, results/secproof). Amended before any run on the user's decision:
  FEVER with the federated XGBoost detector (fever-fl-ll) and rDefender are not run.
- Seeds 4490, 4491, 4492, used by no earlier run.
- 3 attacks x 2 methods x 3 seeds = 18 runs, about 1.8 hours, by seed, then attack, then method.
- Before them, one load check: HA, no defense, seed 4489 (not a result). It is reported (messages
  dropped, the rate the attacker reached) and does not stop the study; HA is the heaviest case and its
  load is part of what is measured.
- Validity: the campaign's rule with amendment 1; one rerun pass; a run invalid twice is reported as
  missing. Runs wait while Chrome or Zoom is open.

## Decision rule (for each attack, for fever-sa against no defense)

- **F1, blocked:** the attacker is blocked in all three runs, and the mean time from the attack's start
  to the first block is at most 30 s (the testbed counts it from the attack's start).
- **F2, table protected:** mean attack occupancy at most half of no defense's.
- **F3, no harm:** no benign host blocked, and mean benign harm at most no defense's plus 0.5 points.

A method "stops" an attack if F1, F2 and F3 all hold.

## Reported beside them (not tested)

New-connection success; the share of controller messages Open vSwitch dropped (rconn_overflow, as in
docs/adaptive1_prereg.md); the attacker's achieved rate of new flows per second (its truth file); the
controller's event backlog and decision time. If the attacker reaches less than
80 % of its target rate in the no-defense runs, the attack is reported at the rate it reached.

## What this does not test

Floods from several hosts at once, floods with spoofed MAC addresses (FEVER blocks by MAC at the
ingress port), rates above 2,000 new flows per second, and hardware switches. On this one-machine
testbed the emulated switches, hosts and controller share four cores, so control-plane limits may be
reached earlier than on real hardware.
