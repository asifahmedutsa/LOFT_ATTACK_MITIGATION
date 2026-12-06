# Time to protection: preregistration

Approved by the user on 6 December 2026 and committed before any code, training or run.

## 1. Question

When a new attack appears first at one controller, how long until the other controllers are protected
against it? Without federation they are protected only when they record and label the attack
themselves, or when the eviction and volume rules catch it. With FEVER, the controller that saw it
records it, all controllers retrain together, and every controller loads the new model. The time to
protection is

    T_protect = T_rec + T_label + T_train + T_load

where T_rec is how much of the attack the first controller must record, T_train the federated training
time and T_load the time for a controller to load the new model. T_label (an operator labelling the
recording) is not measured; the study uses the testbed's ground-truth labels.

Setting: Mimic (A4), which in FEVER's training only C1 recorded (on U1t, seeds 4170-4172, attack from
50 s). C3's network (T1B) is the one to protect.

## 2. Models (Part A, offline)

All trained with FEVER's pipeline (fl/run_fedxgb_hist.py, lossless federated XGBoost, 300 trees,
depth 6, eta 0.1, 256 bins, C1-C3), with C2's and C3's rows unchanged. Only C1's Mimic rows change:

| Model | C1's Mimic rows | Mimic attack rows |
|---|---|---|
| M0 | none (no controller has seen Mimic) | 0 |
| M15 | seed 4170, poll time below 65 s (first 15 s of attack) | 40 |
| M30 | seed 4170, below 80 s | 431 |
| M60 | seed 4170, below 110 s | 3,021 |
| M120 | seed 4170, below 170 s | 14,851 |
| Mfull | all three seeds (FEVER's model) | all |

C1's benign rows and its G1 rows stay as they are. Each model's threshold flags 0.1 % of C3's benign
T1A validation rows, as FEVER's. Evaluation on the T1B test recordings (seeds 4176-4178): F1 over all
attacks, Mimic recall, recall on each other attack, benign false alarms.

Measured beside them: T_train, the wall time of each training (3 controllers on this machine, as the
37.5 s logged for FEVER's model), and T_load, the time the controller takes to load a model (Part C).

- **G0 (gate):** Mfull retrained by the study's script gives the same predictions as
  results/tbfl/fedxgb_hist.json on the T1B test rows (largest difference below 1e-6). If not, the study
  stops.
- **Q1:** M0's Mimic recall is at most 5 %.
- **Q2:** M60's Mimic recall is at least 80 % of Mfull's.
- Reported, not tested: the recall curve over M0-Mfull, the smallest T whose Mimic recall reaches 80 %
  of Mfull's, and the other attacks' recall (none should fall; any fall is reported).

## 3. Part B: the models on the testbed

- **Methods:** FEVER's response (fever-fl-ll) with M0, M30, M60, M120 and Mfull, each exported to
  TreeJSON with parity below 1e-4, named fever-ttp-M0 ... fever-ttp-Mfull.
- **Attack:** Mimic. **Seeds:** 4450, 4451, 4452, used by no earlier run or check.
- **Settings:** the final campaign's (T1B, tree3, benign scale 0.5, capacity 3,500, two attackers, attack
  from 50 s, 300 s, new-connection probe on). 5 methods x 3 seeds = 15 runs, named
  tp_T1B_A4_<method>_s<seed>, about 1.5 h. Order by seed, then method. Invalid runs: the campaign's
  rule with amendment 1, one rerun pass.
- **Measures:** attack occupancy, harm, new-connection success, first attacker block, attacker blocks,
  benign hosts blocked, deletes per minute (as in the feature and poisoning studies).
- **T1:** M0's mean Mimic occupancy is at least 3 points above Mfull's.
- **T2:** M60's mean Mimic occupancy is within 2 points of Mfull's.

## 4. Part C: a model loaded during the attack

The controller gets one new option: at a given run time it loads another model and threshold, keeps
everything else (entry histories, evictions, blocklist), and logs the moment and the load time T_load.

- **Runs:** FEVER's response starting with M0 and loading M60 at 100 s, 50 s into the attack (about
  the 60 s of recording plus the training time, had C1 been attacked just before C3). Mimic, seeds
  4450-4452: 3 runs, named tp_T1B_A4_fever-ttp-swap_s<seed>, about 20 min.
- **T3:** in every run, the first attacker is blocked within 60 s after the load.
- Reported beside it: the occupancy before and after the load, against the M0 and M60 runs of Part B on
  the same seeds.

## 5. Order and time

1. Commit this file. 2. Code: the data and training script (loftbench/ttp.py), the model load option in
the controller, the testbed analysis (testbed/analyze_ttp.py); unit check that the load keeps the
blocklist. 3. Part A and G0 (about 15 min). 4. Parts B and C only if G0 passes, whatever Q1 and Q2 show
(18 runs, about 2 h, install.sh first). 5. Report, commit, paper.

## 6. Limits stated in advance

- T_label is not measured; real labelling by an operator may take far longer than training.
- The recording comes from C1's own training run on another trace (univ2); a real first victim's
  traffic may differ more or less from C3's.
- One attack (Mimic), one network to protect (C3), three seeds per arm.
- T_train is measured on one machine with loopback links; real controllers add network delay
  (2.6 GB of messages for 300 trees).
