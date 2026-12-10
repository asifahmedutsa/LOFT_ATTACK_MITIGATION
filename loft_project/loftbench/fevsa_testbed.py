"""Controller files for fever-sa and fever-sa8: FEVER's response (ens_config_fl_ll.json, unchanged) with the
detector trained by the communication-efficient secure trainer (fl/fever_secagg.py, results/fevsa):
n3_all (exact settings) and n3_q8 (8-bit gradients). The trees are written in the TreeJSON format the
controller reads; a split on grid cell b becomes x < lo + b * width, which is the trainer's own rule
(cell of x below b). The controller's scores are checked against the trainer's on every T1B test row,
and the threshold flags 0.1 % of C3's benign T1A validation rows, as for every FEVER detector.

    PYTHONPATH=. ~/.venvs/loft/bin/python -m loftbench.fevsa_testbed     # writes results/fevsa/testbed_export.json
"""
import json
import os
import pickle
import sys

import numpy as np

from .data import Dataset
from .models import threshold_at_fpr
from .realfl import ALL, BUDGET
from .tbfl import TEST, VAL
from .treejson import TreeJSON

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "fl"))
import secagg_xgb as sx  # noqa: E402

EXP = "results/v21/exported"
OUT = "results/fevsa"
MODELS = {"fever-sa": ("n3_all", "sa"), "fever-sa8": ("n3_q8", "sa8")}


def tree_json(model):
    trees = [{k: t[k] for k in ("feature", "threshold", "left", "right", "value")} for t in model["trees"]]
    return dict(kind="xgb", base_margin=float(model["base_margin"]), trees=trees)


def main():
    runs = pickle.load(open("results/tbfl/rows.pkl", "rb"))
    test = Dataset.concat([runs[("T1B", v, s)] for v in [None] + ALL for s in TEST]).X
    cal = Dataset.concat([runs[("T1A", None, s)] for s in VAL])
    cal = cal.X[cal.y == 0]
    del runs
    base = json.load(open(f"{EXP}/ens_config_fl_ll.json"))
    out = {}
    for name, (run, tag) in MODELS.items():
        model = json.load(open(f"{OUT}/{run}.json"))
        f = f"tb_xgb_{tag}.json"
        json.dump(tree_json(model), open(f"{EXP}/{f}", "w"))
        tj = TreeJSON(f"{EXP}/{f}")
        p_ctrl, p_train = tj.predict_proba(test)[:, 1], sx.predict_proba(model, test)
        diff = np.abs(p_ctrl - p_train)
        tau = float(threshold_at_fpr(tj.predict_proba(cal)[:, 1], BUDGET))
        tau_train = float(threshold_at_fpr(sx.predict_proba(model, cal), BUDGET))
        cfg = dict(base, xgb=[f], tau={"T1B": tau},
                   selected=f"Secure-aggregation federated XGBoost {run} (fl/fever_secagg.py, results/fevsa)")
        json.dump(cfg, open(f"{EXP}/ens_config_{tag}.json", "w"), indent=1)
        out[name] = dict(run=run, model_sha256=json.load(open(f"{OUT}/{run}_log.json"))["model_sha256"], file=f,
                         config=f"ens_config_{tag}.json", tau_T1B=tau, tau_trainer=tau_train,
                         test_rows=len(test), max_prob_diff=float(diff.max()),
                         rows_diff_over_1e6=int((diff > 1e-6).sum()))
        print(name, out[name])
        assert out[name]["rows_diff_over_1e6"] <= 1e-4 * len(test), "controller and trainer scores disagree"
    json.dump(out, open(f"{OUT}/testbed_export.json", "w"), indent=1)


if __name__ == "__main__":
    main()
