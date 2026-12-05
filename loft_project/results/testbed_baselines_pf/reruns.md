# Baseline gaps study reruns (runs invalid or failed once; a run listed twice is missing)

- pfd_T1B_A5_rdefender-pf_s4161.1796491708
- pfd_T1B_E9P_dms-btt-pf_s4162.1796491390
- pfd_T1B_E9P_dms-btt-pf_s4162.1796492598

Notes (2026-12-05):
- pfd_T1B_A5_rdefender-pf_s4161: interrupted by a power-off; its partial copy was moved to _failed and the run was redone in pass 2.
- pfd_T1B_E9P_dms-btt-pf_s4162: invalid twice on wall time only (547 s and 568 s against the 510 s limit). Traffic ended at about 310 s and the controller logged throughout; the ping probe's replies came back up to 122 s late and ping waited for them before exiting. The first copy counts under amendment 1 (rescuable: controller log past 90 % of the duration, no suspend), so Part D has all 90 runs.
