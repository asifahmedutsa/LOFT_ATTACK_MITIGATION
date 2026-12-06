# Light federated detectors: preregistration

Approved by the user on 6 December 2026 and committed before any code, training or run.

## 1. Question

FEVER's detector is lossless federated XGBoost (300 trees, depth 6, 256 bins). It gives the same model
as XGBoost trained on the three controllers' pooled rows, but its training sends gradient and hessian
sums for every bin of every feature at every node: 2.6 GB on loopback and 30-37 s for three
controllers. Can a lighter model, trained across C1-C3 in the same lossless way (the controllers add
sums; no model is averaged) and under the same secure aggregation, detect about as well at a fraction
of that cost? And can any of them detect better?

Controller memory is not the question: the model takes 4.4 MB, and scoring was reduced from 67 MB to
9 MB per 3,500 entries by scoring in chunks (same scores); that change is checked separately.

## 2. Models (Part A, offline)

All use FEVER's 17 features, C1-C3's training rows (results/tbfl/fl_data, unchanged) and labels. Every
setting below is fixed now; nothing is tuned on the test rows.

| Model | What the controllers add | Settings |
|---|---|---|
| F (reference) | gradient and hessian sums per node, feature and bin | FEVER's: 300 trees, depth 6, eta 0.1, 256 bins (fl/run_fedxgb_hist.py) |
| XS | same | 100 trees, depth 4, eta 0.3, 256 bins |
| XXS | same | 30 trees, depth 3, eta 0.5, 64 bins |
| RF | same (XGBoost random-forest mode, one round) | 50 parallel trees, depth 8, eta 1, row subsample 0.8 and column subsample per node 0.6 drawn locally by each controller, 256 bins |
| LR | gradient and Hessian sums of the logistic loss (Newton steps) | log1p of each feature, standardised with federated means and variances; L2 penalty 1e-4; 15 Newton steps |
| NB | per class: row count, sum and sum of squares of each feature | Gaussian naive Bayes on the same log1p features; one round |
| NN | full-batch gradient sums (FedSGD) | 17-32-1 network, ReLU, log1p and standardised features, Adam (lr 0.01) at the aggregator, 400 steps, seed 0 |

XS, XXS and RF are trained by fl/run_fedxgb_hist.py with only the parameters changed. LR, NB and NN
are trained by a new script in which every controller loads only its own rows and sends only the sums
listed, masked as in the secure aggregation study (fl/secagg_xgb.py: fixed point 2^40 modulo 2^64,
X25519 pair keys, ChaCha20 masks).

Scoring as for FEVER: each model's threshold flags 0.1 % of C3's benign T1A validation rows; the T1B
test recordings (seeds 4176-4178). Measures: F1 over all attacks; Mimic recall; recall on attacks seen
locally, seen only by another controller, and seen by no controller; benign false alarms; recall per
attack.

Cost measures:
- **Training traffic:** loopback bytes for the XGBoost-type models (as logged for F); for LR, NB and NN
  the bytes of the masked messages, counted by the script.
- **Training time** (wall, three controllers on this machine).
- **Model size** (bytes of the exported file) and **scoring memory and time** for 3,500 rows in the
  controller's Python 3.8 (as measured for F: 4.4 MB, 9 MB, about 220 ms).

## 3. Gates and hypotheses (Part A)

- **G0:** F retrained by the study's scripts gives the same predictions as results/tbfl/fedxgb_hist.json
  on the T1B test rows (largest difference below 1e-6). If not, the study stops.
- **G1 (lossless):** LR, NB and NN trained with masked federated sums give the same model as the same
  code on the pooled rows (largest prediction difference below 1e-6 on the test rows). A model that
  fails G1 is reported but not counted for L1.
- **L1 (a light model is good enough):** at least one of XS, XXS, RF, LR, NB, NN meets all of:
  Mimic recall at least 80 % of F's; recall on attacks seen only by another controller at least F's
  minus 5 points; F1 at least F's minus 2 points; benign false alarms at most 1 %; training traffic at
  most 25 % of F's.
- **L2 (none beats it):** no light model has both a higher F1 and a higher Mimic recall than F.
- Reported, not tested: every model's full row of measures and costs.

## 4. Part B: the testbed (only if L1 is supported)

- **Model:** among the models that meet L1, the one with the least training traffic (ties: the smaller
  model file). It is exported for the controller (TreeJSON with parity below 1e-4 for the tree models;
  a new NumPy scorer for LR, NB or NN, with the same parity check) and run with FEVER's response,
  unchanged, as fever-light.
- **Runs:** fever-light and FEVER (fever-fl-ll) on G2 (A2), Mimic (A4) and Aware (E9P), seeds
  4460-4462, used by no earlier run: 2 x 3 x 3 = 18 runs at the final campaign's settings (T1B, tree3,
  benign scale 0.5, capacity 3,500, two attackers, 300 s), named lt_T1B_<attack>_<method>_s<seed>,
  about 2 h. Order by seed, then attack, then method. Invalid runs: the campaign's rule with
  amendment 1, one rerun pass.
- **Measures:** as in the time-to-protection study, plus controller memory (peak RSS) and decision time.
- **T1:** on each of the three attacks, fever-light's mean attack occupancy is within 2 points of
  FEVER's.
- **T2:** fever-light blocks no benign host in any run, and its mean harm is at most FEVER's plus 0.05
  points.

## 5. Order and time

1. Commit this file. 2. Code: the LR, NB and NN trainer with masked sums; the parameter sets for XS, XXS
and RF; scoring and cost measurement; unit check of the masking (masked sums equal plain sums).
3. Part A, G0 and G1 (about 30 min of CPU, no testbed run at the same time). 4. Part B only if L1 is
supported (install.sh first, 18 runs). 5. Report, commit, paper.

## 6. Limits stated in advance

- One feature set (FEVER's 17), one set of settings per model, no tuning; a tuned light model might do
  better.
- Training traffic on loopback on one machine; real links add delay, not bytes.
- XGBoost's random-forest mode samples rows and columns at each controller, so RF equals pooled
  training only up to that sampling.
- Three seeds per arm on the testbed; three attacks.
