# Which features FEVER's detector needs: preregistration

Approved by the user on 4 December 2026 and committed before any code, check or run below.
It changes none of the earlier results.

## 1. Why

FEVER's detector uses 17 features in three groups (loftbench/features.py; paper, section 4.3):
- **entry (11):** log_pkts, log_bytes, log_dur, mean_size, log_rate, log_pit, log_dpkts, idle_polls,
  active_ratio, gap_cv, gap_mean;
- **source host (3):** src_entries, src_new, src_small_frac;
- **table (3):** occupancy, install_rate, table_apit.

The paper argues that a LOFT entry looks benign on its own and that the source-host features carry the
attack signal, but no result shows this. The federated DDoS detectors cited in the paper classify each
flow from its own statistics. This study measures what each feature group contributes, and how a
detector restricted to the per-flow features of a federated DDoS detector does on LOFT.

## 2. The DDoS feature set

Of the cited federated DDoS detectors, two could be read in full (4 December 2026):
- Ali et al. (Applied Sciences 2023, doi 10.3390/app13031431) use the 78 CICFlowMeter features of a
  CAIDA capture, with a neural network and weighted FedAvg.
- Alkhamisi et al. (Algorithms 2024, doi 10.3390/a17070290) use NSL-KDD enriched with TTL, trust and
  node features, with a GCNN-GRU and FedAvg.

The full text of Fotse et al. (IEEE TC, doi 10.1109/TC.2024.3474180) was not accessible. The abstract of
Zhou et al. (Computer Journal 2025, doi 10.1093/comjnl/bxaf049) names CICDDoS2019 but no features.

Most of these features need packets: TCP flags, backward-direction counts, header lengths, per-packet
gaps and sizes, payload content. An OpenFlow 1.3 controller sees only the packet count, byte count and
duration of each entry. The CICFlowMeter features it can compute from these, and FEVER's matching
columns, are:

| CICFlowMeter feature (Ali et al.) | FEVER column |
|---|---|
| Flow Duration | log_dur |
| Total Fwd Packets | log_pkts |
| Total Length of Fwd Packets | log_bytes |
| Flow Packets/s | log_rate |
| Flow IAT Mean | log_pit (duration / packets) |
| Average Packet Size | mean_size |

Flow Bytes/s is also computable but is not one of FEVER's 17 columns. It is left out, so that the testbed
part needs no change to the controller's feature extractor. NSL-KDD's features beyond duration and bytes
have no OpenFlow counterpart, so Alkhamisi et al.'s set is not tested separately.

These six features stand for the per-flow input of a federated DDoS detector, not for any one paper's
system. The model, training and threshold stay FEVER's, so the only difference is the input.

## 3. Conditions

All conditions use the same rows, model and training as FEVER's detector. Rows are results/tbfl/fl_data
C1-C3, from testbed recordings, seeds 4170-4172. The model is lossless federated XGBoost
(fl/run_fedxgb_hist.py), with 300 trees, depth 6, eta 0.1 and 256 bins. Only the columns change.

| Condition | Columns | Count |
|---|---|---|
| F0 Full (FEVER) | all | 17 |
| F1 Entry only | entry | 11 |
| F2 No source | entry + table | 14 |
| F3 No table | entry + source | 14 |
| F4 No entry | source + table | 6 |
| F5 Source only | source | 3 |
| F6 DDoS flow features | log_dur, log_pkts, log_bytes, log_rate, log_pit, mean_size | 6 |

F6 is a subset of F1, which is a subset of F0.

## 4. Part A: offline

- **Threshold:** for each condition, the threshold flags 0.1 % of C3's benign T1A validation rows
  (seeds 4173-4175), as for FEVER.
- **Test data:** T1B test recordings, seeds 4176-4178, all eight attacks and benign. UH (held-out
  univ2) is reported beside it, with the threshold set on its own benign rows, as in loftbench/tbfl.py.
- **Measures:**
  - F1 over all T1B test rows;
  - recall by exposure: seen locally (G3, Pulse), seen only by another controller (G1, G2, Mimic,
    Spoof), seen by no one (Slow, Aware);
  - recall per attack;
  - benign false alarms on T1B.
- **Gate G0 (pipeline check):** F0 must reproduce FEVER's detector. Its F1 on T1B must be within 0.5
  points of 86.8 % (results/tbfl/exposure.csv). If it is not, the study stops and is reported.
- **Hypotheses (no significance tests; one model per condition, since training is deterministic):**
  - **H1, source features matter:** F2's F1 is at least 3 points below F0's.
  - **H2, DDoS flow features are not enough:** F6's F1 is at least 5 points below F0's, and its Mimic
    recall is at least 20 points below F0's.
- **Reported beside them, not tested:**
  - all conditions in full;
  - F5 against F0 (how far the three source features go alone);
  - the share of F0's total split gain per feature group (from XGBoost's gain importance).

Stated now: if H1 fails, the paper's sentence that the source features carry the signal is withdrawn
or weakened to what the results show. If H2 fails, the paper says that per-flow features were enough
offline.

## 5. Part B: testbed

Part B is run whatever Part A shows, so the choice of conditions does not depend on its results.

- **Methods:**
  - fever-fl-ll (F0, FEVER as in the campaign);
  - fever-fx-nosrc (F2);
  - fever-fx-ddos (F6).
- **Settings:** the response is FEVER's (v6 rules, rho, k, volume rule). Each new method's detector is
  exported to TreeJSON with its split indices mapped back to the 17 columns, so the controller computes
  the same features as now. Its threshold is set by the rule of Part A.
- **Attacks:** G2 (A2), Mimic (A4) and Aware (E9P), the attacks of the federated-learning tests in the
  final campaign.
- **Runs:** T1B, tree3, the final campaign's settings (capacity 3,500, two attackers, 300 s runs, idle
  timeout 10 s, 1 s polls, new-connection probe on).
  - Seeds 4420, 4421 and 4422, used by no earlier run or check.
  - 3 attacks x 3 methods x 3 seeds = 27 runs, named fx_T1B_<A2|A4|E9P>_<method>_s<seed>, about 2.5 h.
  - Order: by seed, then attack, then method.
  - Invalid runs: the campaign's rule with amendment 1, and one rerun pass. A run invalid twice is
    reported as missing.
- **Measures:** attack occupancy, benign harm, new-connection success, first attacker block, attackers
  blocked, benign hosts blocked, and detector-evicted entries per minute.
- **Hypothesis (mean over seeds):**
  - **T1:** under Mimic, fever-fx-ddos's attack occupancy is at least 3 points above fever-fl-ll's.
- **Reported, not tested:** every other method and attack pair.

Stated now: the volume rule blocks without the detector, so a weak detector may cost little where the
volume rule acts (ablation: G2 and Aware). Part B measures what the feature set changes in mitigation,
not detection alone.

## 6. Limits stated in advance

- The DDoS set is the part of one paper's feature list that an OpenFlow controller can compute. Its
  packet-level features cannot be tested here, because an OpenFlow controller does not see them.
- The model is XGBoost for every condition. The neural models of the DDoS papers are not reproduced;
  FedAvg and FedProx on a small network are already in the paper's federation-cost table.
- One network for training thresholds (T1A) and one test network (T1B), with UH beside it. Three
  testbed seeds.

## 7. Files

- **loftbench/feature_study.py:**
  - writes results/features/fl_data_<cond>/C*.npz;
  - trains each condition with fl/run_fedxgb_hist.py (FL_DATA, FL_OUT, FL_NAME);
  - runs G0 and Part A, writing results/features/offline.csv and report.md;
  - exports the F2 and F6 configs to results/v21/exported/ (not committed, as before).
- **testbed/run_testbed.py and testbed/root/loft-testbed:** accept fever-fx-nosrc and fever-fx-ddos.
  The wrapper needs install.sh, run by the user, before any testbed run.
- **testbed/campaign_features.sh and testbed/analyze_features.py:** produce
  results/testbed_features/runs.csv and report.md.
