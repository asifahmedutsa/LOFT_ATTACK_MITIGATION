"""Communication-efficient secure aggregation (fl/fever_secagg.py): detection and cost of every run in
results/fevsa against the current secure trainer (results/secagg/secagg_masked), on the T1B test rows
(seeds 4176-4178) with the threshold rule tau_C3 (0.1 % of C3's benign T1A validation rows).

    PYTHONPATH=. ~/.venvs/loft/bin/python -m loftbench.fevsa_eval     # writes results/fevsa/report.md, runs.csv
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
from .tbfl_baselines import metrics

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "fl"))
import secagg_xgb as sx  # noqa: E402

OUT = "results/fevsa"
NAME = {"A1": "G1", "A2": "G2", "A3": "G3", "A4": "Mimic", "A5": "Spoof", "A6": "Slow", "A7": "Pulse",
        "E9P": "Aware"}
RUNS = [("n3_none", "3 controllers, split-only replies"),
        ("n3_sub", "+ histogram subtraction"),
        ("n3_all", "+ used bins only (all exact changes)"),
        ("n3_q8", "all exact changes + 8-bit gradients"),
        ("n3_q3", "all exact changes + 3-bit gradients"),
        ("n24_all", "24 controllers, sparse graph (degree 10)"),
        ("n24_full", "24 controllers, all pairs"),
        ("n24_reg4", "24 controllers, sparse graph, 4 regional aggregators"),
        ("n12_drop", "12 controllers, C2.1 leaves at message 900"),
        ("n3_inc20", "20 trees added to n3_all")]


def mb(b):
    return b / 1e6


def main():
    runs = pickle.load(open("results/tbfl/rows.pkl", "rb"))
    keys = [(v, s) for v in [None] + ALL for s in TEST]
    test = Dataset.concat([runs[("T1B", v, s)] for v, s in keys])
    owner = np.concatenate([np.full(len(runs[("T1B", v, s)].y), i) for i, (v, s) in enumerate(keys)])
    ben = np.isin(owner, [keys.index((None, s)) for s in TEST])
    per = {v: np.isin(owner, [i for i, (w, _) in enumerate(keys) if w == v]) & (test.y == 1) for v in ALL}
    cal = np.concatenate([runs[("T1A", None, s)].X[runs[("T1A", None, s)].y == 0] for s in VAL])
    del runs

    ref = json.load(open("results/secagg/secagg_masked.json"))
    ref_log = json.load(open("results/secagg/secagg_masked_log.json"))
    ref_m = sx.predict_margin(ref, test.X)
    models = [("secagg_masked", "current secure trainer (results/secagg)", ref, ref_log)]
    for name, label in RUNS:
        if os.path.exists(f"{OUT}/{name}_log.json"):
            models.append((name, label, json.load(open(f"{OUT}/{name}.json")),
                           json.load(open(f"{OUT}/{name}_log.json"))))

    rows = []
    for name, label, model, log in models:
        m = ref_m if name == "secagg_masked" else sx.predict_margin(model, test.X)
        p = 1 / (1 + np.exp(-m))
        tau = float(threshold_at_fpr(sx.predict_proba(model, cal), BUDGET))
        met = metrics(p, test.y, tau)
        ctrl = [r for r in log["parties"] if r["client"].startswith("C")]
        agg = [r for r in log["parties"] if r["client"] == "aggregator"][0]
        if name == "secagg_masked":
            sent = max(r["payload_sent"] for r in ctrl)
            recv = max(r["payload_received"] for r in ctrl)
            top_in, top_out = sum(r["payload_sent"] for r in ctrl), agg["payload_sent"]
            rounds, mask = agg["messages"], max(r["mask_seconds"] for r in ctrl)
        else:
            sent, recv = log["max_controller_sent"], log["max_controller_received"]
            top_in, top_out = agg["received"], agg["sent"]
            rounds, mask = agg["rounds"], log["max_mask_seconds"]
        rows.append(dict(run=name, setting=label, controllers=log.get("controllers", 3), trees=len(model["trees"]),
                         seconds=log["seconds"], mask_s=mask, rounds=rounds,
                         ctrl_sent_MB=mb(sent), ctrl_recv_MB=mb(recv), top_in_MB=mb(top_in), top_out_MB=mb(top_out),
                         max_score_diff=float(np.abs(m - ref_m).max()) if len(model["trees"]) == 300 else np.nan,
                         tau=tau, f1=met["f1"], recall=met["recall"],
                         false_alarms=100 * float((p[ben] >= tau).mean()),
                         mimic=100 * float((p[per["A4"]] >= tau).mean()),
                         aware=100 * float((p[per["E9P"]] >= tau).mean()),
                         drops=agg.get("drops", []), checks=agg.get("recovery_checks", []),
                         degree=agg.get("graph_degree"), sha=log.get("model_sha256")))
    import pandas as pd
    df = pd.DataFrame(rows)
    df.drop(columns=["drops", "checks"]).round(4).to_csv(f"{OUT}/runs.csv", index=False)
    b = df.iloc[0]
    L = ["# Communication-efficient secure aggregation", "",
         "fl/fever_secagg.py, runs by fl/run_fevsa.sh. Not preregistered: an implementation check with measured "
         "costs. T1B test rows, seeds 4176-4178; threshold flags 0.1 % of C3's benign T1A validation rows.", "",
         "## Traffic and time per training", "",
         "Controller columns: the controller that sent or received most. Top aggregator: everything it "
         "received or sent. Payload bytes counted by the scripts.", "",
         "| Run | Setting | Trees | Controller sent (MB) | Controller received (MB) | Top aggregator in (MB) | "
         "Top aggregator out (MB) | Rounds | Masking (s) | Time (s) |", "|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in df.iterrows():
        L.append(f"| {r.run} | {r.setting} | {r.trees} | {r.ctrl_sent_MB:.1f} | {r.ctrl_recv_MB:.2f} | "
                 f"{r.top_in_MB:.1f} | {r.top_out_MB:.2f} | {r.rounds} | {r.mask_s:.2f} | {r.seconds:.0f} |")
    L += ["", "## Detection", "",
          "| Run | Largest score difference from the current trainer | F1 | Recall | Mimic recall | Aware recall | "
          "False alarms % |", "|---|---|---|---|---|---|---|"]
    for _, r in df.iterrows():
        d = "–" if np.isnan(r.max_score_diff) else f"{r.max_score_diff:.2e}"
        L.append(f"| {r.run} | {d} | {r.f1:.2f} | {r.recall:.2f} | {r.mimic:.1f} | {r.aware:.1f} | "
                 f"{r.false_alarms:.3f} |")
    L += ["", "## Summary", ""]
    a = df.set_index("run")
    if "n3_all" in a.index:
        x = a.loc["n3_all"]
        tot_b, tot_x = b.ctrl_sent_MB + b.ctrl_recv_MB, x.ctrl_sent_MB + x.ctrl_recv_MB
        L.append(f"- Exact changes, 3 controllers: each controller moves {tot_x:.0f} MB against {tot_b:.0f} MB "
                 f"({100 * (1 - tot_x / tot_b):.1f} % less); the top aggregator sends {x.top_out_MB:.2f} MB against "
                 f"{b.top_out_MB:.0f} MB; largest score difference {x.max_score_diff:.1e}; F1 {x.f1:.2f} against "
                 f"{b.f1:.2f}.")
    for q in ("n3_q8", "n3_q3"):
        if q in a.index:
            x = a.loc[q]
            tot = x.ctrl_sent_MB + x.ctrl_recv_MB
            L.append(f"- {q}: each controller moves {tot:.0f} MB ({100 * (1 - tot / (b.ctrl_sent_MB + b.ctrl_recv_MB)):.1f}"
                     f" % less than now); F1 {x.f1:.2f}, Mimic recall {x.mimic:.1f} against {b.f1:.2f} and "
                     f"{b.mimic:.1f}.")
    if {"n24_all", "n24_full"} <= set(a.index):
        L.append(f"- 24 controllers: masking {a.loc['n24_all', 'mask_s']:.2f} s with 10 neighbours against "
                 f"{a.loc['n24_full', 'mask_s']:.2f} s with all 23.")
    if {"n24_all", "n24_reg4"} <= set(a.index):
        L.append(f"- Regional aggregators: the top aggregator receives {a.loc['n24_reg4', 'top_in_MB']:.0f} MB "
                 f"with 4 regions against {a.loc['n24_all', 'top_in_MB']:.0f} MB without.")
    if "n12_drop" in a.index:
        x = df[df.run == "n12_drop"].iloc[0]
        L.append(f"- Dropout: {x.drops}; recovery check (spread of feature totals in the rebuilt sum, 0 = a real "
                 f"histogram): {x.checks}; trees finished: {x.trees}.")
    if "n3_inc20" in a.index:
        x = a.loc["n3_inc20"]
        L.append(f"- Adding 20 trees: each controller sends {x.ctrl_sent_MB:.0f} MB in {x.seconds:.0f} s.")
    open(f"{OUT}/report.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
