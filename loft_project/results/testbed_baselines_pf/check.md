# Paper-faithful baselines: check of the new models (T1B test recordings)

docs/baselines_pf_prereg.md, Part B; measures of docs/baselines_fidelity_plan.md (poll models without the defenses' occupancy gates, so their false alarms are an upper bound). Seeds 4176-4178. Percent. Reported; no model is replaced whatever these show.

| Model | False alarms | Recall, standard | G1 | G2 | G3 | Spoof | Pulse | Mimic | Slow | Aware |
|---|---|---|---|---|---|---|---|---|---|---|
| FTMaster-pf state (poll) | 28.59 | 69.40 | 87.34 | 22.51 | 90.06 | 91.23 | 51.12 | 89.01 | 85.32 | 70.38 |
| FTODefender-pf detector (poll) | 38.34 | 94.99 | 94.24 | 94.65 | 96.06 | 95.59 | 94.27 | 96.19 | 87.50 | 98.09 |
| FTOP-pf rule (entry) | 0.00 | 79.55 | 100.00 | 100.00 | 100.00 | 4.92 | 100.00 | 0.32 | 0.06 | 0.26 |
