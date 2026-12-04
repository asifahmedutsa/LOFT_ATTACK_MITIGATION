"""Which features FEVER's detector needs (docs/features_prereg.md, Part A, and the Part B export).

Each condition keeps some of the 17 columns of results/tbfl/fl_data and trains the lossless federated
detector on them with fl/run_fedxgb_hist.py (same settings), then is scored as loftbench.tbfl scores
FEVER's detector: the threshold flags 0.1 % of C3's benign T1A validation rows; T1B test seeds
4176-4178; UH with its own benign rows.

    PYTHONPATH=. ~/.venvs/fl/bin/python -m loftbench.feature_study train      # 7 detectors
    PYTHONPATH=. ~/.venvs/fl/bin/python -m loftbench.feature_study evaluate   # G0, H1, H2, report
    PYTHONPATH=. ~/.venvs/fl/bin/python -m loftbench.feature_study export     # F2, F6 for the testbed

Writes results/features/ and, for export, results/v21/exported/tb_xgb_fx_{nosrc,ddos}.json and
ens_config_fx_{nosrc,ddos}.json (ens_config_fl_ll.json with the detector and its T1B threshold
replaced; split indices mapped back to the 17 columns, so the controller's extractor is unchanged).
"""
import json
import os
import pickle
import subprocess
import sys

import numpy as np
import pandas as pd
import xgboost as xgb

from .data import Dataset
from .features import CONTEXT_FEATURES, FEATURE_NAMES, FLOW_FEATURES, SOURCE_FEATURES
from .models import threshold_at_fpr
from .realfl import ALL, BUDGET, _metrics
from .tbfl import GROUPS, OUT as TB, TEST, VAL

OUT = "results/features"
EXP = "results/v21/exported"
DDOS = ["log_dur", "log_pkts", "log_bytes", "log_rate", "log_pit", "mean_size"]
CONDS = {"F0": ("Full (FEVER)", FEATURE_NAMES),
         "F1": ("Entry only", FLOW_FEATURES),
         "F2": ("No source", FLOW_FEATURES + CONTEXT_FEATURES),
         "F3": ("No table", FLOW_FEATURES + SOURCE_FEATURES),
         "F4": ("No entry", SOURCE_FEATURES + CONTEXT_FEATURES),
         "F5": ("Source only", SOURCE_FEATURES),
         "F6": ("DDoS flow features", DDOS)}
NAMES = {"A1": "G1", "A2": "G2", "A3": "G3", "A4": "Mimic", "A5": "Spoof", "A6": "Slow", "A7": "Pulse",
         "E9P": "Aware"}
FEVER_F1 = 86.79                                # results/tbfl/exposure.csv, Lossless federated XGBoost, T1B
TESTBED = {"nosrc": "F2", "ddos": "F6"}


def cols(c):
    return [FEATURE_NAMES.index(f) for f in CONDS[c][1]]


def train():
    for c in CONDS:
        d = f"{OUT}/fl_data_{c}"
        os.makedirs(d, exist_ok=True)
        for k in ("C1", "C2", "C3"):
            z = np.load(f"{TB}/fl_data/{k}.npz")
            np.savez_compressed(f"{d}/{k}.npz", X=z["X"][:, cols(c)], y=z["y"])
        env = dict(os.environ, FL_DATA=d, FL_OUT=OUT, FL_NAME=f"fedxgb_hist_{c}")
        r = subprocess.run([os.path.expanduser("~/.venvs/fl/bin/python"), "fl/run_fedxgb_hist.py"], env=env)
        assert r.returncode == 0, c
        print(c, "trained", flush=True)


def booster(c):
    b = xgb.Booster()
    b.load_model(f"{OUT}/fedxgb_hist_{c}.json")
    return b


def evaluate():
    runs = pickle.load(open(f"{TB}/rows.pkl", "rb"))
    cal = Dataset.concat([runs[("T1A", None, s)] for s in VAL])
    cal = cal.X[cal.y == 0]
    rows = []
    for c, (label, _) in CONDS.items():
        b, ix = booster(c), cols(c)

        def p(X):
            return b.predict(xgb.DMatrix(X[:, ix]))
        for net, dom in (("T1B", "T1B"), ("UH", "UHt")):
            if not all((dom, v, s) in runs for v in ALL + [None] for s in TEST):
                continue                    # as loftbench.tbfl: no UH test recordings at these seeds
            ben = Dataset.concat([runs[(dom, None, s)] for s in TEST])
            tau = threshold_at_fpr(p(cal) if net == "T1B" else p(ben.X), BUDGET)
            alla = Dataset.concat([runs[(dom, v, s)] for v in ALL + [None] for s in TEST])
            r = dict(condition=c, label=label, n_features=len(ix), network=net, tau=tau,
                     benign_fpr=_metrics(p(ben.X), ben.y, tau)["fpr"])
            r.update({f"all: {k}": v for k, v in _metrics(p(alla.X), alla.y, tau).items()})
            for g, vs in GROUPS[net].items():
                ds = Dataset.concat([runs[(dom, v, s)] for v in vs for s in TEST])
                r[f"{g}: recall"] = _metrics(p(ds.X), ds.y, tau)["recall"]
            for v in ALL:
                ds = Dataset.concat([runs[(dom, v, s)] for s in TEST])
                r[f"recall {NAMES[v]}"] = _metrics(p(ds.X), ds.y, tau)["recall"]
            rows.append(r)
            print(c, net, round(r["all: f1"], 2), flush=True)
    t = pd.DataFrame(rows)
    t.round(3).to_csv(f"{OUT}/offline.csv", index=False)
    report(t)


def gain_shares():
    g = booster("F0").get_score(importance_type="total_gain")
    tot = sum(g.values())
    by = {f"f{i}": v for i, v in enumerate(FEATURE_NAMES)}
    share = {k: 0.0 for k in ("entry", "source", "table")}
    feat = {}
    for k, v in g.items():
        name = by.get(k, k)
        grp = "entry" if name in FLOW_FEATURES else "source" if name in SOURCE_FEATURES else "table"
        share[grp] += 100 * v / tot
        feat[name] = 100 * v / tot
    return share, feat


def report(t):
    T = t[t.network == "T1B"].set_index("condition")
    f1 = T["all: f1"]
    g0 = abs(f1["F0"] - FEVER_F1) <= 0.5
    h1 = f1["F2"] <= f1["F0"] - 3
    h2 = f1["F6"] <= f1["F0"] - 5 and T.loc["F6", "recall Mimic"] <= T.loc["F0", "recall Mimic"] - 20
    exp = list(GROUPS["T1B"])
    L = ["# Which features FEVER's detector needs: offline results (Part A)", "",
         "docs/features_prereg.md, section 4. Lossless federated XGBoost (fl/run_fedxgb_hist.py, 300 trees, "
         "depth 6, eta 0.1, 256 bins) on the columns of each condition; threshold at 0.1 % of C3's benign T1A "
         "validation rows; T1B test seeds 4176-4178. Percent.", "",
         f"- G0: F0's F1 on T1B {f1['F0']:.2f} against FEVER's {FEVER_F1:.2f} (within 0.5): "
         f"{'pass' if g0 else 'FAIL, study stops'}."]
    if g0:
        L += [f"- H1: F2 (no source) F1 {f1['F2']:.2f} against F0's {f1['F0']:.2f} (at least 3 points below): "
              f"{'supported' if h1 else 'not supported'}.",
              f"- H2: F6 (DDoS flow features) F1 {f1['F6']:.2f} against {f1['F0']:.2f} (at least 5 below), Mimic "
              f"recall {T.loc['F6', 'recall Mimic']:.1f} against {T.loc['F0', 'recall Mimic']:.1f} (at least 20 "
              f"below): {'supported' if h2 else 'not supported'}."]
    L += ["", "## T1B", "",
          "| Condition | Features | F1 | " + " | ".join(e.capitalize() for e in exp) + " | Benign false alarms |",
          "|---|---|---|" + "---|" * len(exp) + "---|"]
    for c in CONDS:
        r = T.loc[c]
        L.append(f"| {c} {r['label']} | {r['n_features']} | {r['all: f1']:.1f} | "
                 + " | ".join(f"{r[e + ': recall']:.1f}" for e in exp) + f" | {r['benign_fpr']:.2f} |")
    L += ["", "Recall per attack:", "", "| Condition | " + " | ".join(NAMES.values()) + " |",
          "|---|" + "---|" * len(NAMES)]
    for c in CONDS:
        L.append(f"| {c} | " + " | ".join(f"{T.loc[c, 'recall ' + a]:.1f}" for a in NAMES.values()) + " |")
    if (t.network == "UH").any():
        U = t[t.network == "UH"].set_index("condition")
        L += ["", "## UH (held-out univ2; threshold on its own benign rows)", "",
              "| Condition | F1 | Seen by some controller | Seen by no one | Benign false alarms |",
              "|---|---|---|---|---|"]
        for c in CONDS:
            r = U.loc[c]
            L.append(f"| {c} {r['label']} | {r['all: f1']:.1f} | {r['seen by some controller: recall']:.1f} | "
                     f"{r['seen by no one: recall']:.1f} | {r['benign_fpr']:.2f} |")
    else:
        L += ["", "UH is not reported: the testbed rows (results/tbfl/rows.pkl) hold no UH recordings at the "
              "test seeds 4176-4178, so FEVER's own evaluation (loftbench.tbfl, results/tbfl/exposure.csv) has "
              "no UH rows either. The preregistration's UH comparison cannot be made."]
    share, feat = gain_shares()
    L += ["", "## Reported beside them (not tested)", "",
          f"- F5 (three source features) against F0: F1 {f1['F5']:.1f} against {f1['F0']:.1f}.",
          "- Share of F0's total split gain: " + ", ".join(f"{k} {v:.1f} %" for k, v in share.items()) + ".",
          "- Largest single features: " + ", ".join(
              f"{k} {v:.1f} %" for k, v in sorted(feat.items(), key=lambda kv: -kv[1])[:5]) + "."]
    open(f"{OUT}/report.md", "w").write("\n".join(L) + "\n")
    json.dump(dict(G0=bool(g0), H1=bool(h1), H2=bool(h2)), open(f"{OUT}/outcome.json", "w"), indent=1)
    print("\n".join(L))


def export():
    from .tbfl_export import tree_dict
    from .treejson import TreeJSON
    runs = pickle.load(open(f"{TB}/rows.pkl", "rb"))
    cal = Dataset.concat([runs[("T1A", None, s)] for s in VAL])
    cal = cal.X[cal.y == 0].astype(np.float32)
    test = Dataset.concat([r for (d, v, s), r in runs.items() if d == "T1B" and s in TEST]).X.astype(np.float32)
    del runs
    chk = test[np.random.default_rng(0).choice(len(test), 20000, replace=False)]
    base = json.load(open(f"{EXP}/ens_config_fl_ll.json"))
    out = {}
    for k, c in TESTBED.items():
        b, ix = booster(c), cols(c)
        d = tree_dict(b, chk[:, ix])
        for tr in d["trees"]:                   # subset column -> controller column
            tr["feature"] = [ix[i] for i in tr["feature"]]
        f = f"tb_xgb_fx_{k}.json"
        json.dump(d, open(f"{EXP}/{f}", "w"))
        err = float(np.abs(TreeJSON(f"{EXP}/{f}").predict_proba(chk)[:, 1]
                           - b.predict(xgb.DMatrix(chk[:, ix]))).max())
        assert err < 1e-4, (k, err)
        tau = float(threshold_at_fpr(b.predict(xgb.DMatrix(cal[:, ix])), BUDGET))
        cfg = dict(base, selected=f"{CONDS[c][0]} ({c}), lossless federated XGBoost (docs/features_prereg.md)",
                   xgb=[f], tau={"T1B": tau})
        json.dump(cfg, open(f"{EXP}/ens_config_fx_{k}.json", "w"), indent=1)
        out[k] = dict(condition=c, features=CONDS[c][1], tau_T1B=tau, parity_max_abs_diff=err, trees=len(d["trees"]))
        print(k, out[k])
    json.dump(out, open(f"{OUT}/export.json", "w"), indent=1)


if __name__ == "__main__":
    {"train": train, "evaluate": evaluate, "export": export}[sys.argv[1]]()
