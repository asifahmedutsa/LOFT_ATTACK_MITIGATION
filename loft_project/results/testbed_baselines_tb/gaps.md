# Gaps between our baseline reimplementations and their papers

docs/baselines_pf_prereg.md, Part A (promised in docs/final_campaign_prereg.md, section 4). Written on
5 December 2026, after the final campaign and before any run of the paper-faithful (-pf) versions.
Sources: loftbench/baselines.py, loftbench/defenses.py, loftbench/tbfl_train_baselines.py,
docs/baselines_fidelity_plan.md, docs/final_campaign_prereg.md (amendment 3), and the papers in
"Other Paper/M Sc Paper".

Direction: "weakens" means the gap likely makes the baseline do worse than its paper, "favours" the
opposite, "unclear" either. "-pf" says whether the paper-faithful version removes the gap.

## Common to all six

| Gap | Paper | Campaign version | Direction | -pf |
|---|---|---|---|---|
| Training data | each paper's own trace (IMC-10 or bigFlows) and its 3-4 attack strength groups | C3's testbed recordings: benign, G3 and Pulse (seeds 4170-4172) | weakens on attacks C3 did not record; the pooled arm (C1-C3) shows the effect | no (each paper trains on one network) |
| Network and traffic | Napnet, fat-tree, dumbbell; 1,000-1,200 packets/s | tree of three switches, bigFlows at 600 packets/s, two attackers | unclear | Part C runs DMS-BTT's own setting |
| Observation | some read the switch with ovs-ofctl or packet data | the controller's 1 s flow-statistics poll, the same as FEVER | unclear | no |
| Source blocks | a drop rule, no timeout or switch stated | a permanent drop rule on the source IP, on the switch that decided (since 9 November) | same strength as FEVER's | no |
| Settings a paper does not state | not given | tuned on our validation seeds | unclear | no |
| Mitigation fidelity | each paper's attack share | detection accuracy checked against the papers (97.6-99.9 %, at or above them); mitigation never reproduced | unknown | Part C |

## Per baseline

### FTMaster (Tang et al., IEEE TNSM 2023)

| Gap | Paper | Campaign version | Direction | -pf |
|---|---|---|---|---|
| Table features | MT, MB, MP, CVT, CVB, CVP, DDoIP, DDoP, CDD | DDoP and CDD left out (no ports in the simulator) | weakens | yes: both added from the entries' ports |
| State model | trained on its own network | the simulator-trained model (the testbed-trained one flagged 27.7 % of benign polls; fidelity rule) | weakens | yes: trained on the testbed, no fallback |
| Rule model | XGBoost on DT, NP, NB, MPS, MPIT, MTS | the simulator-trained model | weakens | yes: the testbed-trained model |

### FTOP (Tang et al., IEEE TNSE 2024)

| Gap | Paper | Campaign version | Direction | -pf |
|---|---|---|---|---|
| Rule features | pkt, byte, source and destination ports and IPs, APAI, APS | IPs and ports left out | weakens | yes |
| Predictor | pykalman with its defaults | our constant-velocity filter, noise ours | unclear | yes: pykalman's defaults |
| State model | trained on its own network | the simulator-trained model (testbed-trained one flagged 13.9 % of benign polls) | weakens | yes: the testbed-trained model |

### FTODefender (Tang et al., ESWA 2024)

| Gap | Paper | Campaign version | Direction | -pf |
|---|---|---|---|---|
| Detection features | SFT, ESIPs, VGFSP, VGFDP | VGFSP and VGFDP replaced by one feature on new source addresses (VGNS) | unclear | yes: VGFSP and VGFDP from the ports |
| EDR tolerance and benchmark window | not stated | 5 % of the table; 10 polls of benign validation traffic, one window per switch | unclear | no |
| Minimum eviction count before a block | none | 20 rules (ours) | weakens slightly | yes: removed |
| Block rule | block a source whose count in the eviction list exceeds TH2 x capacity (0.5 x 3,500) | block a source whose share of the eviction list reaches TH2 = 0.5 | **favours**: it blocks far sooner | no (not listed in Part B; reported) |
| Detector on this traffic | not reported | flags 49.4 % of benign polls (C3), so the mitigator runs most of the time | favours occupancy, costs harm | measured again for -pf |

### FloRa (Mudgal et al., IEEE TNSM 2024)

| Gap | Paper | Campaign version | Direction | -pf |
|---|---|---|---|---|
| CRS (content relevance, payload entropy) | used | left out: OpenFlow statistics carry no payloads | weakens | no (impossible) |
| Candidate rule | older than 100 s and (PAF below the idle timeout or CRS below 50 % or a possibly spoofed source) | older than 100 s or a possibly spoofed source | **favours** (more candidates) | yes: the paper's rule without CRS |
| BCP38 check | a spoofed-source test | "source outside 10.0.0.0/8" | unclear | no |
| Occupancy trigger and block limit | not stated | tuned (trigger 0.5, block after 10) | unclear | no |

### DMS-BTT (Tang et al., ESWA 2025)

| Gap | Paper | Campaign version | Direction | -pf |
|---|---|---|---|---|
| Eviction above H1 | evicts without the state detector (Algorithm 1) | fixed by amendment 3 (dms-btt-h1, 64 runs redone; no outcome changed) | was weakening | already fixed |
| First-level threshold H2 | 0.75 | 0.60 (selected on validation seeds) | favours | yes: 0.75 |
| Blocklist | none | 60 s per-flow blocklist (ours) | favours | yes: removed |
| Eviction share Pe above H1 | 15-30 %, not fixed for the comparison | evict in decreasing probability until below H2 (our reading) | unclear | no |

### rDefender (Kong et al., IEEE TIFS 2024)

| Gap | Paper | Campaign version | Direction | -pf |
|---|---|---|---|---|
| Reaction | on every overflow (each refused Packet-In) | once per 1 s poll, with the poll's overflow events replayed | weakens (its strength is speed) | yes: on each table-full error at the controller |
| Deletion | offloaded to the switch's operating system on a Dell N3248TE | flow-mod deletes from the controller | weakens | no (needs that hardware) |
| Credit scale gamma | not stated | tuned (0.02) | unclear | no |

## Not reimplemented

SFTO-Guard (JNCA 2023), LOFTGuard (IEEE/ACM ToN 2023), ALFO-Guard (IEEE Access 2024), FTShield (ESWA
2025, needs a P4 Tofino switch), LRFTO-ADMS (IEEE TC 2026) and MWD-CFM (IEEE ToN 2026).
