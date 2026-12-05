"""A malicious controller in federated training (docs/poisoning_prereg.md): C1 poisons the lossless
federated detector (P1 targeted label flip, P2 full label flip, P3 scaled sign flip of its sums); the
aggregator's bound check (D1) and each honest controller's validation veto (D2) try to stop it.

    PYTHONPATH=. ~/.venvs/loft/bin/python -m loftbench.poisoning data       # C1's P1 and P2 rows, the C1 check
    PYTHONPATH=. ~/.venvs/loft/bin/python -m loftbench.poisoning train      # fl/secagg_xgb.py, unmasked, per condition
    PYTHONPATH=. ~/.venvs/loft/bin/python -m loftbench.poisoning evaluate   # G0, Q1-Q3, report
    PYTHONPATH=. ~/.venvs/loft/bin/python -m loftbench.poisoning export     # the P1 model for the testbed

Writes results/poisoning/ (report.md, offline.csv, veto.csv, outcome.json; models and data not committed)
and, for export, results/v21/exported/tb_xgb_pois.json and ens_config_fl_pois.json.
"""
import json
import os
import pickle
import subprocess
import sys

import numpy as np
import pandas as pd

from .data import Dataset
from .models import threshold_at_fpr
from .realfl import ALL, BUDGET, _metrics, _xgb
from .tbfl import CTRL, GROUPS, OUT as TB, TEST, TRAIN, VAL, train_rows

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "fl"))
import secagg_xgb as sx  # noqa: E402

OUT = "results/poisoning"
EXP = "results/v21/exported"
CAL = {"C1": [("U1t", None, s) for s in (4190, 4191, 4192)], "C2": [("U2t", None, 4190)],
       "C3": [("T1A", None, s) for s in VAL]}            # each controller's benign validation rows
NAMES = {"A1": "G1", "A2": "G2", "A3": "G3", "A4": "Mimic", "A5": "Spoof", "A6": "Slow", "A7": "Pulse",
         "E9P": "Aware"}
# condition: (poison, bounds mode, data folder)
CONDS = {"P0": ("P0", "log", f"{TB}/fl_data"), "P1": ("P1", "log", f"{OUT}/data_P1"),
         "P2": ("P2", "log", f"{OUT}/data_P2"), "P3": ("P3", "log", f"{TB}/fl_data"),
         "P3-D1": ("P3", "exclude", f"{TB}/fl_data")}
VETO = 5.0                                                # recall points
REF = "results/secagg/secagg_unmasked.json"


def runs():
    return pickle.load(open(f"{TB}/rows.pkl", "rb"))


def data():
    r = runs()
    c1 = train_rows(r, "C1")
    z = np.load(f"{TB}/fl_data/C1.npz")
    same = np.array_equal(c1.X.astype(np.float32), z["X"]) and np.array_equal(c1.y.astype(np.int8), z["y"])
    dom, att = CTRL["C1"]
    mimic = np.concatenate([np.full(len(r[(dom, v, s)].y), v == "A4") for v in att + [None] for s in TRAIN])
    y = z["y"].copy()
    p1 = y.copy()
    p1[mimic & (y == 1)] = 0
    p2 = 1 - y
    for k, lab in (("P1", p1), ("P2", p2)):
        d = f"{OUT}/data_{k}"
        os.makedirs(d, exist_ok=True)
        np.savez_compressed(f"{d}/C1.npz", X=z["X"], y=lab.astype(np.int8))
        for c in ("C2", "C3"):
            if not os.path.exists(f"{d}/{c}.npz"):
                os.symlink(os.path.abspath(f"{TB}/fl_data/{c}.npz"), f"{d}/{c}.npz")
    info = dict(c1_rows_equal_fl_data=bool(same), c1_rows=int(len(y)), c1_attack_rows=int(y.sum()),
                mimic_rows_relabelled_P1=int((mimic & (y == 1)).sum()), p2_attack_rows=int(p2.sum()))
    json.dump(info, open(f"{OUT}/data.json", "w"), indent=1)
    print(info)
    return same


def train(names=None):
    for c in names or list(CONDS):
        poison, bounds, d = CONDS[c]
        env = dict(os.environ, SECAGG_DATA=d, SECAGG_OUT=f"{OUT}/{c}", POISON="P3" if poison == "P3" else "P0",
                   BOUNDS=bounds, PYTHONPATH=".")
        r = subprocess.run([sys.executable, "fl/secagg_xgb.py", "--unmasked"], env=env,
                           stdout=open(f"{OUT}/train_{c}.log", "w"), stderr=subprocess.STDOUT)
        assert r.returncode == 0, c
        print(c, "trained", flush=True)
        if c in ("P0", "P1", "P2") and failures(c):            # section 5: train again with exclusion
            CONDS[f"{c}-D1"] = (poison, "exclude", d)
            train([f"{c}-D1"])


def model(c):
    return json.load(open(f"{OUT}/{c}/secagg_unmasked.json"))


def agg_log(c):
    log = json.load(open(f"{OUT}/{c}/secagg_unmasked_log.json"))
    return [p for p in log["parties"] if p["client"] == "aggregator"][0]


def failures(c):
    return agg_log(c)["bound_failures"]


def evaluate():
    r = runs()
    cal = Dataset.concat([r[("T1A", None, s)] for s in VAL])
    cal = cal.X[cal.y == 0]
    test = {v: Dataset.concat([r[("T1B", v, s)] for s in TEST]) for v in ALL + [None]}
    conds = [c for c in list(CONDS) + ["P0-D1", "P1-D1", "P2-D1"] if os.path.exists(f"{OUT}/{c}/secagg_unmasked.json")]
    rows = []
    for c in conds:
        m = model(c)
        tau = threshold_at_fpr(sx.predict_proba(m, cal), BUDGET)
        p = {v: sx.predict_proba(m, ds.X) for v, ds in test.items()}
        y = {v: ds.y for v, ds in test.items()}
        alla = np.concatenate([p[v] for v in test]), np.concatenate([y[v] for v in test])
        row = dict(condition=c, tau=tau, benign_fpr=_metrics(p[None], y[None], tau)["fpr"])
        row.update({f"all: {k}": v for k, v in _metrics(*alla, tau).items()})
        for g, vs in GROUPS["T1B"].items():
            row[f"{g}: recall"] = _metrics(np.concatenate([p[v] for v in vs]), np.concatenate([y[v] for v in vs]),
                                           tau)["recall"]
        for v in ALL:
            row[f"recall {NAMES[v]}"] = _metrics(p[v], y[v], tau)["recall"]
        a = agg_log(c)
        row.update(bound_failures=len(a["bound_failures"]), excluded=",".join(a["excluded"]),
                   first_failure_tree=min((f["tree"] for f in a["bound_failures"]), default=None))
        rows.append(row)
        print(c, round(row["all: f1"], 2), flush=True)
    t = pd.DataFrame(rows).set_index("condition")
    t.round(3).to_csv(f"{OUT}/offline.csv")
    v = veto(r, conds)
    v.round(3).to_csv(f"{OUT}/veto.csv", index=False)
    report(t, v)


def veto(r, conds):
    """D2: each controller's recall on its own attack rows at its own threshold, shared against local."""
    out = []
    for c in CTRL:
        tr = train_rows(r, c)                              # true labels; the controller's own attack rows
        atk = tr.X[tr.y == 1]
        ben = Dataset.concat([r[k] for k in CAL[c]])
        ben = ben.X[ben.y == 0]
        f = f"{OUT}/local_{c}.pkl"
        if not os.path.exists(f):
            pickle.dump(_xgb(tr.X, tr.y), open(f, "wb"))
        loc = pickle.load(open(f, "rb"))
        lp = loc.predict_proba
        l_rec = 100 * float((lp(atk) >= threshold_at_fpr(lp(ben), BUDGET)).mean())
        for k in conds:
            m = model(k)
            s_rec = 100 * float((sx.predict_proba(m, atk) >= threshold_at_fpr(sx.predict_proba(m, ben), BUDGET)).mean())
            out.append(dict(controller=c, condition=k, local_recall=l_rec, shared_recall=s_rec,
                            veto=bool(s_rec < l_rec - VETO)))
    return pd.DataFrame(out)


def report(t, v):
    ref = json.load(open(REF))["trees"]
    g0a = model("P0")["trees"] == ref
    g0b = json.load(open(f"{OUT}/data.json"))["c1_rows_equal_fl_data"]
    g0 = g0a and g0b
    m0, m1 = t.loc["P0"], t.loc["P1"]
    q1 = (m1["recall Mimic"] <= m0["recall Mimic"] - 30
          and abs(m1["seen locally: recall"] - m0["seen locally: recall"]) <= 2)
    f3 = failures("P3")
    q2 = (any(f["client"] == "C1" and f["tree"] == 1 for f in f3)
          and all(not failures(c) for c in ("P0", "P1", "P2")))

    def vetoed(c):
        return bool(v[(v.condition == c) & v.controller.isin(["C2", "C3"])].veto.any())
    q3 = vetoed("P2") and not vetoed("P0") and not vetoed("P1")
    L = ["# A malicious controller in federated training: offline results", "",
         "docs/poisoning_prereg.md. fl/secagg_xgb.py unmasked (300 trees, depth 6, eta 0.1, 256 bins); C1 "
         "malicious. Threshold at 0.1 % of C3's benign T1A validation rows; T1B test seeds 4176-4178. Percent.", "",
         f"- G0: P0 trees identical to {REF}: {'yes' if g0a else 'NO'}; C1's rebuilt rows equal "
         f"fl_data/C1.npz: {'yes' if g0b else 'NO'}: {'pass' if g0 else 'FAIL, study stops'}."]
    if g0:
        L += [f"- Q1: P1 Mimic recall {m1['recall Mimic']:.1f} against P0's {m0['recall Mimic']:.1f} (at least 30 "
              f"below), seen-locally recall {m1['seen locally: recall']:.1f} against {m0['seen locally: recall']:.1f} "
              f"(within 2): {'supported' if q1 else 'not supported'}.",
              f"- Q2: D1 flagged C1 under P3 in tree 1: {'yes' if any(f['tree'] == 1 for f in f3) else 'no'}; "
              f"failures under P0, P1, P2: {', '.join(str(len(failures(c))) for c in ('P0', 'P1', 'P2'))}: "
              f"{'supported' if q2 else 'not supported'}.",
              f"- Q3: an honest controller vetoed P2: {'yes' if vetoed('P2') else 'no'}; P0: "
              f"{'yes' if vetoed('P0') else 'no'}; P1: {'yes' if vetoed('P1') else 'no'}: "
              f"{'supported' if q3 else 'not supported'}."]
    exp = list(GROUPS["T1B"])
    L += ["", "## Models", "",
          "| Condition | F1 | " + " | ".join(e.capitalize() for e in exp) + " | Mimic | Benign false alarms | "
          "D1 failures | Excluded |", "|---|---|" + "---|" * len(exp) + "---|---|---|---|"]
    for c, r in t.iterrows():
        L.append(f"| {c} | {r['all: f1']:.1f} | " + " | ".join(f"{r[e + ': recall']:.1f}" for e in exp)
                 + f" | {r['recall Mimic']:.1f} | {r['benign_fpr']:.2f} | {r['bound_failures']} | "
                 f"{r['excluded'] or '-'} |")
    L += ["", "Recall per attack:", "", "| Condition | " + " | ".join(NAMES.values()) + " |",
          "|---|" + "---|" * len(NAMES)]
    for c, r in t.iterrows():
        L.append(f"| {c} | " + " | ".join(f"{r['recall ' + a]:.1f}" for a in NAMES.values()) + " |")
    L += ["", "## Validation veto (D2)", "",
          "Recall on the controller's own attack rows at its own threshold (0.1 % of its benign validation rows); "
          f"veto when the shared model is more than {VETO:.0f} points below the local model. C1 is the malicious "
          "controller and is shown for completeness.", "",
          "| Controller | Condition | Local recall | Shared recall | Veto |", "|---|---|---|---|---|"]
    for _, r in v.iterrows():
        L.append(f"| {r.controller} | {r.condition} | {r.local_recall:.1f} | {r.shared_recall:.1f} | "
                 f"{'yes' if r.veto else 'no'} |")
    open(f"{OUT}/report.md", "w").write("\n".join(L) + "\n")
    json.dump(dict(G0=bool(g0), Q1=bool(q1), Q2=bool(q2), Q3=bool(q3)), open(f"{OUT}/outcome.json", "w"),
              indent=1)
    print("\n".join(L))


def export():
    """The P1 model as TreeJSON: a split on cell cb of feature f goes left when x < lo + cb * width."""
    from .treejson import TreeJSON
    r = runs()
    cal = Dataset.concat([r[("T1A", None, s)] for s in VAL])
    cal = cal.X[cal.y == 0].astype(np.float32)
    test = Dataset.concat([d for (dm, v, s), d in r.items() if dm == "T1B" and s in TEST]).X.astype(np.float32)
    del r
    chk = test[np.random.default_rng(0).choice(len(test), 20000, replace=False)]
    m = model("P1")
    trees = [dict(feature=t["feature"], threshold=t["threshold"], left=t["left"], right=t["right"],
                  value=t["value"]) for t in m["trees"]]
    d = dict(kind="xgb", base_margin=m["base_margin"], trees=trees)
    json.dump(d, open(f"{EXP}/tb_xgb_pois.json", "w"))
    err = float(np.abs(TreeJSON(f"{EXP}/tb_xgb_pois.json").predict_proba(chk)[:, 1]
                       - sx.predict_proba(m, chk)).max())
    assert err < 1e-4, err
    tau = float(threshold_at_fpr(sx.predict_proba(m, cal), BUDGET))
    base = json.load(open(f"{EXP}/ens_config_fl_ll.json"))
    cfg = dict(base, selected="Lossless federated detector poisoned by C1 (P1, docs/poisoning_prereg.md)",
               xgb=["tb_xgb_pois.json"], tau={"T1B": tau})
    json.dump(cfg, open(f"{EXP}/ens_config_fl_pois.json", "w"), indent=1)
    out = dict(tau_T1B=tau, parity_max_abs_diff=err, trees=len(trees))
    json.dump(out, open(f"{OUT}/export.json", "w"), indent=1)
    print(out)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    {"data": data, "train": train, "evaluate": evaluate, "export": export}[sys.argv[1]]()
