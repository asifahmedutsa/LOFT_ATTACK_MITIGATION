"""Time to protection (docs/ttp_prereg.md, Part A, and the export for Parts B and C).

Each model keeps C2's and C3's rows and C1's benign and G1 rows, and only as much of C1's Mimic
attack rows as the condition allows, then trains the lossless federated detector with
fl/run_fedxgb_hist.py (same settings). Scored as loftbench.tbfl scores FEVER's detector: the threshold
flags 0.1 % of C3's benign T1A validation rows; T1B test seeds 4176-4178.

    PYTHONPATH=. ~/.venvs/fl/bin/python -m loftbench.ttp train      # 6 detectors, with training times
    PYTHONPATH=. ~/.venvs/fl/bin/python -m loftbench.ttp evaluate   # G0, Q1, Q2, report
    PYTHONPATH=. ~/.venvs/fl/bin/python -m loftbench.ttp export     # M0, M30, M60, M120, Mfull for the testbed

Writes results/ttp/ and, for export, results/v21/exported/tb_xgb_ttp_<M>.json and ens_config_ttp_<M>.json
(ens_config_fl_ll.json with the detector and its T1B threshold replaced).
"""
import json
import os
import pickle
import subprocess
import sys
import time

import numpy as np
import pandas as pd
import xgboost as xgb

from .data import Dataset
from .models import threshold_at_fpr
from .realfl import ALL, BUDGET, _metrics
from .tbfl import CTRL, GROUPS, OUT as TB, TEST, TRAIN, VAL

OUT = "results/ttp"
EXP = "results/v21/exported"
REF = f"{TB}/fedxgb_hist.json"                  # FEVER's detector
ATTACK_START = 50.0
# model: (C1's seeds whose Mimic rows are kept, attack seconds kept; None = all)
CONDS = {"M0": ((), 0), "M15": ((4170,), 15), "M30": ((4170,), 30), "M60": ((4170,), 60),
         "M120": ((4170,), 120), "Mfull": (tuple(TRAIN), None)}
NAMES = {"A1": "G1", "A2": "G2", "A3": "G3", "A4": "Mimic", "A5": "Spoof", "A6": "Slow", "A7": "Pulse",
         "E9P": "Aware"}
TESTBED = ["M0", "M30", "M60", "M120", "Mfull"]


def runs():
    return pickle.load(open(f"{TB}/rows.pkl", "rb"))


def keep_mask(r, c):
    """C1's rows (in fl_data/C1.npz order) that model c keeps."""
    dom, att = CTRL["C1"]
    seeds, secs = CONDS[c]
    parts = []
    for v in att + [None]:
        for s in TRAIN:
            d = r[(dom, v, s)]
            keep = np.ones(len(d.y), bool)
            if v == "A4":
                mim = d.y == 1
                ok = np.full(len(d.y), s in seeds)
                if secs is not None:
                    ok &= d.t < ATTACK_START + secs
                keep[mim & ~ok] = False
            parts.append(keep)
    return np.concatenate(parts)


def train():
    r = runs()
    z = np.load(f"{TB}/fl_data/C1.npz")
    info = {}
    for c in CONDS:
        d = f"{OUT}/fl_data_{c}"
        os.makedirs(d, exist_ok=True)
        k = keep_mask(r, c)
        assert len(k) == len(z["y"]), (len(k), len(z["y"]))
        np.savez_compressed(f"{d}/C1.npz", X=z["X"][k], y=z["y"][k])
        for o in ("C2", "C3"):
            if not os.path.exists(f"{d}/{o}.npz"):
                os.symlink(os.path.abspath(f"{TB}/fl_data/{o}.npz"), f"{d}/{o}.npz")
        env = dict(os.environ, FL_DATA=d, FL_OUT=OUT, FL_NAME=f"fedxgb_hist_{c}")
        t0 = time.time()
        p = subprocess.run([os.path.expanduser("~/.venvs/fl/bin/python"), "fl/run_fedxgb_hist.py"], env=env)
        assert p.returncode == 0, c
        log = json.load(open(f"{OUT}/fedxgb_hist_{c}_log.json"))
        info[c] = dict(c1_rows=int(k.sum()), c1_mimic_attack_rows=int((z["y"][k] == 1).sum() - (z["y"][keep_mask(r, "M0")] == 1).sum()),
                       train_seconds=log.get("seconds"), wall_seconds=round(time.time() - t0, 1))
        print(c, info[c], flush=True)
    json.dump(info, open(f"{OUT}/train.json", "w"), indent=1)


def booster(path):
    b = xgb.Booster()
    b.load_model(path)
    return b


def evaluate():
    r = runs()
    cal = Dataset.concat([r[("T1A", None, s)] for s in VAL])
    cal = cal.X[cal.y == 0]
    tr = json.load(open(f"{OUT}/train.json"))
    test_all = Dataset.concat([r[("T1B", v, s)] for v in ALL + [None] for s in TEST])
    g0_diff = float(np.abs(booster(f"{OUT}/fedxgb_hist_Mfull.json").predict(xgb.DMatrix(test_all.X))
                           - booster(REF).predict(xgb.DMatrix(test_all.X))).max())
    rows = []
    for c in CONDS:
        b = booster(f"{OUT}/fedxgb_hist_{c}.json")

        def p(X):
            return b.predict(xgb.DMatrix(X))
        tau = threshold_at_fpr(p(cal), BUDGET)
        ben = Dataset.concat([r[("T1B", None, s)] for s in TEST])
        row = dict(model=c, mimic_rows=tr[c]["c1_mimic_attack_rows"], train_seconds=tr[c]["train_seconds"],
                   tau=tau, benign_fpr=_metrics(p(ben.X), ben.y, tau)["fpr"],
                   f1=_metrics(p(test_all.X), test_all.y, tau)["f1"])
        for g, vs in GROUPS["T1B"].items():
            ds = Dataset.concat([r[("T1B", v, s)] for v in vs for s in TEST])
            row[f"{g}: recall"] = _metrics(p(ds.X), ds.y, tau)["recall"]
        for v in ALL:
            ds = Dataset.concat([r[("T1B", v, s)] for s in TEST])
            row[f"recall {NAMES[v]}"] = _metrics(p(ds.X), ds.y, tau)["recall"]
        rows.append(row)
        print(c, round(row["f1"], 2), round(row["recall Mimic"], 1), flush=True)
    t = pd.DataFrame(rows).set_index("model")
    t.round(3).to_csv(f"{OUT}/offline.csv")
    report(t, g0_diff)


def report(t, g0_diff):
    g0 = g0_diff < 1e-6
    full = t.loc["Mfull", "recall Mimic"]
    q1 = t.loc["M0", "recall Mimic"] <= 5
    q2 = t.loc["M60", "recall Mimic"] >= 0.8 * full
    reach = [c for c in CONDS if t.loc[c, "recall Mimic"] >= 0.8 * full]
    L = ["# Time to protection: offline results (Part A)", "",
         "docs/ttp_prereg.md, section 2. Lossless federated XGBoost (fl/run_fedxgb_hist.py, 300 trees, depth 6, "
         "eta 0.1, 256 bins, C1-C3); only C1's Mimic attack rows change. Threshold at 0.1 % of C3's benign T1A "
         "validation rows; T1B test seeds 4176-4178. Percent; training time in seconds on this machine.", "",
         f"- G0: Mfull against results/tbfl/fedxgb_hist.json, largest prediction difference {g0_diff:.2e} "
         f"(below 1e-6): {'pass' if g0 else 'FAIL, study stops'}."]
    if g0:
        L += [f"- Q1: M0's Mimic recall {t.loc['M0', 'recall Mimic']:.1f} (at most 5): "
              f"{'supported' if q1 else 'not supported'}.",
              f"- Q2: M60's Mimic recall {t.loc['M60', 'recall Mimic']:.1f} against 80 % of Mfull's "
              f"({0.8 * full:.1f}): {'supported' if q2 else 'not supported'}.",
              f"- Smallest recording that reaches 80 % of Mfull's Mimic recall (reported): "
              f"{reach[0] if reach else 'none'}."]
    exp = list(GROUPS["T1B"])
    L += ["", "| Model | C1's Mimic attack rows | Training (s) | F1 | Mimic | "
          + " | ".join(e.capitalize() for e in exp) + " | Benign false alarms |",
          "|---|---|---|---|---|" + "---|" * len(exp) + "---|"]
    for c in CONDS:
        x = t.loc[c]
        L.append(f"| {c} | {int(x['mimic_rows']):,} | {x['train_seconds']:.1f} | {x['f1']:.1f} | {x['recall Mimic']:.1f} | "
                 + " | ".join(f"{x[e + ': recall']:.1f}" for e in exp) + f" | {x['benign_fpr']:.2f} |")
    L += ["", "Recall per attack:", "", "| Model | " + " | ".join(NAMES.values()) + " |",
          "|---|" + "---|" * len(NAMES)]
    for c in CONDS:
        L.append(f"| {c} | " + " | ".join(f"{t.loc[c, 'recall ' + a]:.1f}" for a in NAMES.values()) + " |")
    open(f"{OUT}/report.md", "w").write("\n".join(L) + "\n")
    json.dump(dict(G0=bool(g0), G0_max_diff=g0_diff, Q1=bool(q1), Q2=bool(q2)),
              open(f"{OUT}/outcome.json", "w"), indent=1)
    print("\n".join(L))


def export():
    from .tbfl_export import tree_dict
    from .treejson import TreeJSON
    r = runs()
    cal = Dataset.concat([r[("T1A", None, s)] for s in VAL])
    cal = cal.X[cal.y == 0].astype(np.float32)
    test = Dataset.concat([d for (dm, v, s), d in r.items() if dm == "T1B" and s in TEST]).X.astype(np.float32)
    del r
    chk = test[np.random.default_rng(0).choice(len(test), 20000, replace=False)]
    base = json.load(open(f"{EXP}/ens_config_fl_ll.json"))
    out = {}
    for c in TESTBED:
        b = booster(f"{OUT}/fedxgb_hist_{c}.json")
        f = f"tb_xgb_ttp_{c}.json"
        json.dump(tree_dict(b, chk), open(f"{EXP}/{f}", "w"))
        err = float(np.abs(TreeJSON(f"{EXP}/{f}").predict_proba(chk)[:, 1] - b.predict(xgb.DMatrix(chk))).max())
        assert err < 1e-4, (c, err)
        tau = float(threshold_at_fpr(b.predict(xgb.DMatrix(cal)), BUDGET))
        cfg = dict(base, selected=f"Lossless federated detector, {c} (docs/ttp_prereg.md)", xgb=[f],
                   tau={"T1B": tau})
        json.dump(cfg, open(f"{EXP}/ens_config_ttp_{c}.json", "w"), indent=1)
        out[c] = dict(tau_T1B=tau, parity_max_abs_diff=err)
        print(c, out[c], flush=True)
    json.dump(out, open(f"{OUT}/export.json", "w"), indent=1)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    {"train": train, "evaluate": evaluate, "export": export}[sys.argv[1]]()
