# Closing the gaps in the baseline reimplementations: preregistration

Approved by the user on 5 December 2026 and committed before any code, check or run below.
It changes none of the earlier results; the final campaign's baselines stay reported as run.

## 1. Why

The six published defenses in the final campaign (FTMaster, FTOP, FTODefender, FloRa, DMS-BTT,
rDefender) are our reimplementations. A review of them on 5 December found:
- deviations from the papers, some forced by the simulator they were first written for and no longer
  needed on the testbed (its entries carry TCP and UDP ports), some our own readings;
- two state detectors (FTMaster, FTOP) still trained in the simulator, by the fidelity rule of
  docs/baselines_fidelity_plan.md;
- no file listing the deviations, although docs/final_campaign_prereg.md (section 4) promised
  results/testbed_baselines_tb/gaps.md;
- no check that any baseline reproduces its paper's mitigation result in that paper's own setting.

This study closes what the testbed allows, documents what it does not, and measures whether FEVER's
comparison with the baselines changes.

## 2. Part A: the gaps file

results/testbed_baselines_tb/gaps.md lists, per baseline, every difference from its paper, whether
Part B removes it, and its likely direction (helps or weakens the baseline). Written before any Part B
or C run.

## 3. Part B: paper-faithful versions

Each baseline gets a version named <baseline>-pf that changes only the items below. Everything else
stays as in the campaign.

| Version | Changes towards the paper |
|---|---|
| ftmaster-pf | table features add DDoP and CDD (Eqs. 6-9, a = b = 0.5) from the entries' ports; state and rule models trained on the testbed (C3's rows, seeds 4170-4172), with no fallback to the simulator models |
| ftop-pf | rule features add the source and destination IP and ports as the paper lists them; state model trained on the testbed (C3's rows); Kalman filter with the library defaults the paper uses |
| ftodefender-pf | VGFSP and VGFDP computed from the ports, replacing our VGNS; our minimum eviction count before a block removed |
| flora-pf | the candidate rule as the paper states it ("and", where ours has "or") |
| dms-btt-pf | first-level threshold H2 = 0.75 as the paper; our 60 s blocklist removed; otherwise dms-btt-h1 |
| rdefender-pf | detection and deletion run on each table-full error the controller receives, as the paper reacts to each overflow, instead of once per 1 s poll |

Gaps that stay, stated in gaps.md and the paper: FloRa's CRS needs payloads; rDefender's deletion in
the switch operating system needs its hardware switch; settings a paper does not state stay tuned on
our validation seeds; training data stays C3's recordings, as each paper trains on one network.

Before any run, each -pf version must build in the controller on every switch and, for the retrained
models, score the T1B test recordings (seeds 4176-4178) as in docs/baselines_fidelity_plan.md. These
numbers are reported; no model is replaced by an earlier one whatever they show.

## 4. Part C: reproduction in DMS-BTT's setting

DMS-BTT's paper (Table 6) reports, in one setting, the average attack-flow share Pa of no defense
(60.43 %), FTOP (19.82 %) and DMS-BTT (5.25 %).

- **Setting:** the testbed's dumbbell topology (two switches, 250 Mbit/s and 15 ms between them, six
  user hosts of which two attack, one server), tables of 3,500 entries, idle timeout 10 s, bigFlows
  replayed by each benign host at about 300 packets per second (checked in one smoke run), 600 s runs,
  attack G2 (S = 100, gap 5.5-9.0 s, M = 1,700).
- **Methods:** none, ftop-pf, dms-btt-pf. **Seeds:** 4440-4442. 9 runs, about 1.6 h.
- **Measure:** Pa as the paper defines it, the attack entries' share of the monitored switch's table,
  averaged over the run.
- **R1 (reproduction):** mean Pa within 15 points of the paper for none, within 10 points for ftop-pf
  and within 5 points for dms-btt-pf. Each is reported as reproduced or not; a gap that remains is
  stated in the paper with the comparison.

## 5. Part D: FEVER against the paper-faithful baselines

- **Runs:** the final campaign's T1B setting (tree3, benign scale 0.5, capacity 3,500, two attackers,
  300 s), attacks G2, Spoof, Pulse, Mimic and Aware, the six -pf versions, seeds 4160-4162: 90 runs,
  about 8.5 h. FEVER's runs are the final campaign's on the same seeds (FEVER's code and models are
  unchanged since); this is checked by rerunning FEVER on G2 and Mimic, seed 4160 (2 runs), and
  requiring their occupancy within 1 point of the campaign's.
- **Order and validity:** by seed, then attack, then method; the campaign's validity rule with
  amendment 1 and one rerun pass. A run invalid twice is missing.
- **Hypotheses, as H1-H3 of the final campaign, against each -pf version (15 seed-paired runs each):**
  - **P1 (harm):** FEVER harms fewer benign flows;
  - **P2 (occupancy):** FEVER leaves a lower attack occupancy;
  - **P3 (service):** FEVER's new-connection success is no more than 5 points below the baseline's.
  - One-sided exact sign tests, a tie counts against, Holm over the 18 tests at alpha = 0.05.
- **Reported, not tested:** every measure per attack and method, beside the campaign's version of the
  same baseline.

Stated now: wherever a -pf baseline beats its campaign version, the paper reports both, and the
comparison with FEVER uses the -pf result.

## 6. Limits stated in advance

- Newer defenses are not added here (LRFTO-ADMS, MWD-CFM, ALFO-Guard, SFTO-Guard, LOFTGuard); FTShield
  needs a P4 switch.
- Part C reproduces one paper's setting and one attack group; the other papers' settings are not
  reproduced.
- Three seeds per cell in Part D, against five for Mimic and Aware in the campaign.

## 7. Files (to be written after approval)

- results/testbed_baselines_tb/gaps.md (Part A).
- loftbench/baselines.py and loftbench/defenses.py: the -pf options; loftbench/tbfl_train_baselines.py:
  the port features and the testbed-trained state models, exported under results/v21/exported/pf_T1B/.
- testbed/loft_ryu_app.py, run_testbed.py, root/loft-testbed: the six -pf names and rDefender's
  table-full handler (install.sh run by Claude, between campaigns).
- testbed/campaign_pf.sh and testbed/analyze_pf.py: results/testbed_baselines_pf/ (report.md, runs.csv,
  reruns.md, tests.csv).

Time: code and checks about one day; runs about 10.5 h, run overnight with sleep blocked.
