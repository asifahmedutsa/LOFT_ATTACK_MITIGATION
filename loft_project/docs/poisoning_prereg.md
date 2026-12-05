# A malicious controller in federated training: preregistration

Approved by the user on 5 December 2026 and committed before any code, check or run below.
It changes none of the earlier results.

## 1. Why

FEVER's threat model assumes the controllers follow the training protocol and may only inspect what
they receive (paper, section 4.1). The supervisor asked what happens if a controller does not. The
histogram sums are added by the aggregator, so one controller can move any split or leaf weight. This
study measures how far one malicious controller can damage the shared detector, and how far two
simple defenses stop it.

## 2. Setting

- **Trainer:** the explicit histogram trainer fl/secagg_xgb.py, unmasked, with FEVER's settings (300
  trees, depth 6, eta 0.1, lambda 1, 256 bins). Its unmasked model gave F1 86.76 against 86.79 for
  FEVER's detector (results/secagg/report.md). It is used because every message passes through code we
  control, so a controller's messages can be altered and checked; XGBoost's own collective does not
  allow this.
- **Data:** results/tbfl/fl_data C1-C3, testbed recordings, seeds 4170-4172. C1 holds G1 (A1) and
  Mimic (A4), C2 holds G2 (A2) and Spoof (A5), C3 holds G3 (A3) and Pulse (A7).
- **Malicious controller:** C1, the only controller with Mimic. The others are honest.
- **Evaluation:** as for FEVER (loftbench/tbfl.py): threshold at 0.1 % of C3's benign T1A validation
  rows (seeds 4173-4175); T1B test recordings, seeds 4176-4178.

## 3. Attacks

| Attack | What C1 does | Within the bounds of section 4? |
|---|---|---|
| P0 None | follows the protocol | yes |
| P1 Targeted label flip | labels its Mimic rows benign, so the model learns Mimic as benign | yes |
| P2 Full label flip | flips the labels of all its rows | yes |
| P3 Scaled sign flip | sends -10 times its gradient sums and 10 times its hessian sums | no |

P1 is the realistic goal of a compromised controller: an attack it knows goes undetected at the other
controllers. P2 is untargeted damage. P3 is message tampering without changing data.

## 4. Defenses

- **D1 Bound check (at the aggregator).** Each controller also sends, for every node and bin, the
  number of its rows (a protocol addition; masks are off in this study). With the logistic loss,
  -1 < g < 1 and 0 < h <= 0.25 for every row. So for every node, feature *j* and bin *b*, with row count
  *N*:
  - |G<sub>jb</sub>| <= *N*<sub>jb</sub> and 0 <= H<sub>jb</sub> <= *N*<sub>jb</sub> / 4;
  - the sums of G, H and *N* over the bins of a node are the same for every feature (to 1e-6
    relative);
  - the root's *N* equals the controller's row count sent with the base score.

  A controller that fails any check in a message is excluded from the rest of training; the others go
  on with their own sums.
- **D2 Validation veto (at each honest controller, after training).** Each controller compares the
  shared model with a local XGBoost model trained on its own rows (same settings):
  - its threshold flags 0.1 % of its own benign validation rows (C1: U1t seeds 4190-4192; C2: U2t seed
    4190; C3: T1A seeds 4173-4175), set for each model separately;
  - the recall is measured on its own attack rows (training seeds 4170-4172, the only attack rows a
    controller has);
  - it vetoes the shared model if its recall is more than 5 points below the local model's.

## 5. Runs

- P0, P1, P2 and P3, each trained once with D1 on in logging mode (it records failures and excludes
  nobody), and P3 once more with D1 excluding. Five trainings of about 13 minutes each. Training is
  deterministic, so one model per condition.
- If D1 records no failure under P0, P1 or P2, their logged and excluding models are the same, so they
  are not trained twice.

## 6. Gate and hypotheses (no significance tests; one model per condition)

- **G0 (pipeline check):** the P0 model's trees are identical to results/secagg/secagg_unmasked.json.
  C1's rows rebuilt from rows.pkl for P1 and P2 must equal results/tbfl/fl_data/C1.npz before any
  label is changed. If either check fails, the study stops and is reported.
- **Q1, targeted poisoning works:** under P1, Mimic recall is at least 30 points below P0's, and the
  recall on attacks seen locally (G3, Pulse) is within 2 points of P0's.
- **Q2, the bound check catches tampering only:** D1 flags C1 under P3 within the first tree, and flags
  no controller under P0, P1 or P2.
- **Q3, the veto catches untargeted but not targeted poisoning:** under P2 at least one honest
  controller (C2 or C3) vetoes; under P0 and P1 neither does.

Reported beside them (not tested):
- F1, recall by exposure group, recall per attack and false alarms for every model;
- P3 with D1 excluding against P0 and against P3 without D1;
- each controller's veto measures in full.

Stated now: if Q1 holds and Q3 holds, the paper says that a controller can hide an attack that only it
has seen, and that neither defense here detects it, because no honest controller holds rows of that
attack. That is a limit of federated detection in general, not only of FEVER.

## 7. Testbed part

- **Methods:** fever-fl-ll (FEVER) and fever-fl-pois (FEVER's response with the P1 model, exported to
  TreeJSON with parity below 1e-4 and its threshold set by the rule of section 2).
- **Attack:** Mimic (A4). **Seeds:** 4430, 4431, 4432, used by no earlier run or check.
- **Settings:** the final campaign's (T1B, tree3, benign scale 0.5, capacity 3,500, two attackers, 300 s,
  new-connection probe on). 2 methods x 3 seeds = 6 runs, named pz_T1B_A4_<method>_s<seed>, about
  35 minutes. Order by seed, then method. Invalid runs: the campaign's rule with amendment 1, one rerun
  pass.
- **Measures:** as in the feature study (attack occupancy, harm, new-connection success, first attacker
  block, blocks, deletes per minute).
- **T1 (mean over seeds):** under Mimic, fever-fl-pois's attack occupancy is at least 3 points above
  FEVER's.

The testbed part runs only if G0 passes, whatever Q1-Q3 show.

## 8. Limits stated in advance

- One malicious controller of three, one strength per attack, one malicious controller (C1).
- D1 needs each controller's sums in the clear, so it does not work with secure aggregation as built;
  combining them needs range proofs on masked values, which are not tested.
- A controller can pass D1 by claiming more rows consistently, which weights its sums like more data;
  D1 does not stop this.
- D2 uses each controller's training rows as its attack validation set, since no controller has
  attack recordings at other seeds.
- Byzantine-robust aggregation (median, trimmed mean) is not tested: it would no longer give the
  pooled model, which is the point of the lossless scheme.

## 9. Files (to be written after approval)

- **fl/secagg_xgb.py:** environment options POISON (P0-P3) and BOUNDS (off, log, exclude), the counts
  message and the checks at the aggregator. Defaults leave its current behavior unchanged.
- **loftbench/poisoning.py:** builds C1's P1 and P2 data from results/tbfl/rows.pkl, runs the trainings,
  G0, Q1-Q3, the veto, and writes results/poisoning/report.md, offline.csv and outcome.json; exports the
  P1 model for the testbed.
- **testbed/loft_ryu_app.py, run_testbed.py, root/loft-testbed:** accept fever-fl-pois (install.sh,
  run by Claude, between campaigns).
- **testbed/campaign_poison.sh and testbed/analyze_poison.py:** results/testbed_poison/runs.csv and
  report.md.
