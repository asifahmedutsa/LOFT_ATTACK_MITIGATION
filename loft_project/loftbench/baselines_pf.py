"""Paper-faithful baselines (docs/baselines_pf_prereg.md, Part B): the models and settings of the six
-pf versions, trained on C3's testbed recordings (T1A, seeds 4170-4172) like the campaign's baselines,
and their check on the T1B test recordings (seeds 4176-4178).

    PYTHONPATH=. ~/.venvs/loft/bin/python -m loftbench.baselines_pf table   # table rows with the port columns
    PYTHONPATH=. ~/.venvs/loft/bin/python -m loftbench.baselines_pf train   # models, configs; pf_T1B/
    PYTHONPATH=. ~/.venvs/loft/bin/python -m loftbench.baselines_pf check   # results/testbed_baselines_pf/check.md

What each -pf version takes (everything else is the campaign's C3-trained file, copied from
results/tbfl/baselines_tb/c3/):
- ftmaster-pf: a new state model on FTMaster's table features plus DDoP and CDD; the testbed rule model.
- ftop-pf: the testbed state model; a new rule model with IPs and ports; pykalman's defaults.
- ftodefender-pf: per-switch configs on SFT, ESIPs, VGFSP and VGFDP; no minimum eviction count.
- flora-pf: the paper's candidate rule. dms-btt-pf: H2 0.75, no blocklist. rdefender-pf: per overflow.
Exports to results/v21/exported/pf_T1B/ under the names the controller loads.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import csv  # noqa: E402
import glob  # noqa: E402
import ipaddress  # noqa: E402
import json  # noqa: E402
import pickle  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import sys  # noqa: E402
from multiprocessing import get_context  # noqa: E402

import numpy as np  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "testbed"))
import entrylog  # noqa: E402

from .baselines import FTODDetector, critic_weights, edr, ftop_rule_features_pf, port_disorder  # noqa: E402
from .data import Dataset  # noqa: E402
from .tbfl import CTRL, FRAC, OUT, RUNS, SWITCHES, TAG, TEST, TRAIN, VAL  # noqa: E402
from . import tbfl_train_baselines as TBB  # noqa: E402
from .tbfl_train_baselines import CAP, CNT, ENT, FTM, ON, T, _table  # noqa: E402

TBB.BSCALE["T1B"] = 0.5        # the T1B test recordings' benign scale (testbed/record_tbtrain.sh test)

SRC = f"{OUT}/baselines_tb/c3"
EXP = "results/v21/exported"
DST = f"{EXP}/pf_T1B"
RES = "results/testbed_baselines_pf"
WINDOW, EPS_FRAC = 10, 0.05
# Port columns appended to each table row: DDoP, CDD, foreign source ports, foreign destination ports.
DDOP, CDD, FSP, FDP = 0, 1, 2, 3


def keys(base):
    """fid -> (source, destination, source port, destination port) of one switch's flows."""
    rows = list(csv.DictReader(open(base + "_keys.csv")))
    nf = max((int(r["fid"]) for r in rows), default=-1) + 1
    out = np.zeros((4, nf), np.int64)
    for r in rows:
        f = int(r["fid"])
        out[:, f] = (int(ipaddress.IPv4Address(r["src"])), int(ipaddress.IPv4Address(r["dst"])),
                     int(r["sport"]), int(r["dport"]))
    return out


def _ports(args):
    """Port columns per poll and switch of one recording, in the order of _table's rows."""
    d, dom, v, s = args
    out = {}
    for sw in SWITCHES:
        base = f"{d}/switch_{dom}_{sw}"
        src, _, sp, dp = keys(base)
        sps, dps, rows = set(), set(), []
        for t, fids, *_ in entrylog.read_entries(base + "_entries.bin"):
            ddop, cdd = port_disorder(src[fids], sp[fids], dp[fids])
            fsp = FTODDetector._foreign(sp[fids], sps) if len(fids) else 0
            fdp = FTODDetector._foreign(dp[fids], dps) if len(fids) else 0
            rows.append((ddop, cdd, fsp, fdp))
        out[sw] = np.array(rows, np.float64).reshape(-1, 4)
    return (dom, None if v == "benign" else v, s), out


def _tasks(dom, seeds):
    pat = re.compile(rf"{TAG}_{dom}_(A\d|E9P|benign)_none_s(\d+)$")
    out = []
    for d in sorted(glob.glob(os.path.join(RUNS, f"{TAG}_{dom}_*_none_s*"))):
        m = pat.search(os.path.basename(d))
        if m and int(m.group(2)) in seeds and os.path.exists(f"{d}/summary.txt"):
            out.append((d, dom, m.group(1), int(m.group(2))))
    return out


def stage_table():
    """Port columns for C3's training and validation recordings; full table rows (with the port
    columns) for the T1B test recordings, for the check."""
    os.makedirs(RES, exist_ok=True)
    tab = pickle.load(open(f"{OUT}/table_rows.pkl", "rb"))
    train = _tasks(CTRL["C3"][0], TRAIN + VAL)
    test = _tasks("T1B", TEST)
    with get_context("fork").Pool(4) as p:
        ports = dict(p.map(_ports, train + test, chunksize=1))
        ttab = dict(p.map(_table, test, chunksize=1))
    for k, r in ttab.items():
        tab[k] = r
    for k in ports:
        for sw in SWITCHES:
            assert len(ports[k][sw]) == len(tab[k][sw]), (k, sw, len(ports[k][sw]), len(tab[k][sw]))
    pickle.dump(dict(table=tab, ports=ports), open(f"{RES}/table_pf.pkl", "wb"))
    print(len(train), "training recordings,", len(test), "test recordings")


def entry_rows(dom, seeds, atts):
    """Entry rows of C3-style recordings with each row's keys, as loftbench.tbfl builds them."""
    parts, ks = [], []
    for v in atts + ["benign"]:
        for s in seeds:
            d = os.path.join(RUNS, f"{TAG}_{dom}_{v}_none_s{s}")
            for sw in SWITCHES:
                b = entrylog.build(d, sw=sw, domain=dom, clock="wall", frac=FRAC, seed=s)
                k = keys(f"{d}/switch_{dom}_{sw}")
                parts.append(b)
                ks.append(k[:, b["fid"].astype(np.int64)])
    X = np.concatenate([b["X"] for b in parts])
    y = np.concatenate([b["y"] for b in parts]).astype(np.int8)
    return X, y, np.concatenate(ks, axis=1)


def _ftod_features(seq, ports, bench, eps):
    """FTODefender-pf's detection features for every poll of one run (as FTODDetector online)."""
    out = []
    for i in range(len(seq)):
        c = seq[max(0, i - WINDOW + 1):i + 1, CNT]
        g1 = ports[max(0, i - WINDOW + 1):i + 1, FSP]
        g2 = ports[max(0, i - WINDOW + 1):i + 1, FDP]
        out.append((edr(c, bench, eps), seq[i, ENT], float(g1.std(ddof=1)) if len(g1) > 1 else 0.0,
                    float(g2.std(ddof=1)) if len(g2) > 1 else 0.0, seq[i, ON]))
    return np.array(out)


def _c3_keys():
    dom, att = CTRL["C3"]
    return [(dom, v, s) for v in att + [None] for s in TRAIN]


def stage_train():
    from sklearn.ensemble import RandomForestClassifier
    from xgboost import XGBClassifier

    from .treejson import export as tree_export

    os.makedirs(DST, exist_ok=True)
    P = pickle.load(open(f"{RES}/table_pf.pkl", "rb"))
    tab, ports = P["table"], P["ports"]
    info, err = {}, {}
    for f in ("ftmaster_rule_T1B.json", "ftop_state_T1B.json", "ftod_rule_T1B.json", "flora_rule_T1B.json",
              "dmsB_state_T1B.json", "dmsB_flow_T1B.json"):
        shutil.copy(f"{SRC}/{f}", f"{DST}/{f}")
    rng = np.random.default_rng(0)

    # ftmaster-pf: state model on FTMaster's eight table features plus DDoP and CDD.
    Tb = np.concatenate([np.c_[tab[k][sw][:, FTM], ports[k][sw][:, [DDOP, CDD]], tab[k][sw][:, ON]]
                         for k in _c3_keys() for sw in SWITCHES])
    m = XGBClassifier(n_estimators=200, max_depth=6, n_jobs=4, random_state=0).fit(Tb[:, :10], Tb[:, 10])
    err["ftmaster_state"] = tree_export(m, f"{DST}/ftmaster_state_T1B.json",
                                        Tb[rng.choice(len(Tb), min(3000, len(Tb)), replace=False), :10])
    info["ftmaster_state_rows"] = int(len(Tb))

    # ftop-pf: rule model on pkt, byte, ports, IPs, APAI and APS.
    dom, att = CTRL["C3"]
    X, y, K = entry_rows(dom, TRAIN, att)
    runs = pickle.load(open(f"{OUT}/rows.pkl", "rb"))
    ref = Dataset.concat([runs[(dom, v, s)] for v in att + [None] for s in TRAIN])
    del runs
    info["entry_rows_equal_rows_pkl"] = bool(np.array_equal(X.astype(np.float32), ref.X.astype(np.float32))
                                             and np.array_equal(y, ref.y.astype(np.int8)))
    assert info["entry_rows_equal_rows_pkl"], "rebuilt entry rows differ from results/tbfl/rows.pkl"
    Z = ftop_rule_features_pf(X, *K)
    m = RandomForestClassifier(100, min_samples_leaf=5, n_jobs=4, random_state=0).fit(Z, y)
    err["ftop_rule"] = tree_export(m, f"{DST}/ftop_rule_T1B.json", Z[rng.choice(len(Z), 3000, replace=False)])
    info["ftop_rule_rows"] = int(len(y))
    del m, Z, X

    # ftodefender-pf: each switch's benchmark window (as the campaign) and CRITIC weights on four features.
    eps = EPS_FRAC * CAP
    for sw in SWITCHES:
        vk = (dom, None, VAL[0])
        k = int(np.searchsorted(tab[vk][sw][:, T], 60.0))
        bench = tab[vk][sw][k:k + WINDOW, CNT]
        F = np.concatenate([_ftod_features(tab[key][sw], ports[key][sw], bench, eps) for key in _c3_keys()])
        w, fmax, fmin = critic_weights(F[:, :4])
        json.dump(dict(weights=w.tolist(), fmax=fmax.tolist(), fmin=fmin.tolist(), benchmark=bench.tolist(),
                       eps=eps, window=WINDOW, th1=0.65, th2=0.5, min_evict=0, ports=True),
                  open(f"{DST}/ftod_config_T1B_{sw}.json", "w"), indent=1)
        info[f"ftod_weights_{sw}"] = w.tolist()

    b = json.load(open(f"{EXP}/baselines.json"))
    b["ftmaster"] = dict(b["ftmaster"], pf=True)
    b["ftop"] = dict(b["ftop"], pf=True)
    b["flora"] = dict(b["flora"], pf=True)
    b["rdefender"] = dict(b["rdefender"], events="event")
    b["source"] = "docs/baselines_pf_prereg.md (loftbench.baselines_pf); " + b.get("source", "")
    json.dump(b, open(f"{DST}/baselines.json", "w"), indent=1)
    d = json.load(open(f"{EXP}/defenses.json"))
    d["dms_blocklist"] = dict(d["dms_blocklist"], h2=0.75, blocklist_s=0,
                              source="docs/baselines_pf_prereg.md: the paper's H2, no blocklist")
    json.dump(d, open(f"{DST}/defenses.json", "w"), indent=1)
    info["parity_max_abs_diff"] = err
    json.dump(info, open(f"{RES}/train_info.json", "w"), indent=1)
    print(json.dumps(info, indent=1))
    assert max(err.values()) < 1e-5, err


def stage_check():
    """docs/baselines_fidelity_plan.md's measures for the new -pf models on the T1B test recordings."""
    from .baselines import FTODefender
    from .treejson import TreeJSON

    P = pickle.load(open(f"{RES}/table_pf.pkl", "rb"))
    tab, ports = P["table"], P["ports"]
    names = {"A1": "G1", "A2": "G2", "A3": "G3", "A5": "Spoof", "A7": "Pulse", "A4": "Mimic", "A6": "Slow",
             "E9P": "Aware"}
    std = ["A1", "A2", "A3", "A5", "A7"]
    rows = []

    def poll_scores(model_fn, cols_fn):
        flag = {}
        for v in list(names) + [None]:
            f = np.concatenate([model_fn(cols_fn(("T1B", v, s), sw), sw) for s in TEST for sw in SWITCHES])
            on = np.concatenate([tab[("T1B", v, s)][sw][:, ON] for s in TEST for sw in SWITCHES])
            flag[v] = (f, on)
        return flag

    st = TreeJSON(f"{DST}/ftmaster_state_T1B.json")
    fm = poll_scores(lambda Z, sw: st.predict_proba(Z)[:, 1] >= 0.5,
                     lambda k, sw: np.c_[tab[k][sw][:, FTM], ports[k][sw][:, [DDOP, CDD]]])

    def ftod(k, sw):
        c = json.load(open(f"{DST}/ftod_config_T1B_{sw}.json"))
        F = _ftod_features(tab[k][sw], ports[k][sw], np.asarray(c["benchmark"]), c["eps"])
        d = FTODefender(None, None, c["weights"], c["fmax"], c["fmin"])
        return np.array([d.score(x) < c["th1"] for x in F[:, :4]])
    fd = {v: (np.concatenate([ftod(("T1B", v, s), sw) for s in TEST for sw in SWITCHES]),
              np.concatenate([tab[("T1B", v, s)][sw][:, ON] for s in TEST for sw in SWITCHES]))
          for v in list(names) + [None]}
    for label, fl in (("FTMaster-pf state (poll)", fm), ("FTODefender-pf detector (poll)", fd)):
        r = dict(model=label, false_alarms=100 * float(fl[None][0].mean()))
        r["recall_standard"] = 100 * float(np.concatenate([fl[v][0][fl[v][1] == 1] for v in std]).mean())
        for v, n in names.items():
            r[n] = 100 * float(fl[v][0][fl[v][1] == 1].mean())
        rows.append(r)

    rm = TreeJSON(f"{DST}/ftop_rule_T1B.json")
    rec = {}
    for v in list(names) + [None]:
        X, y, K = entry_rows("T1B", TEST, [v] if v else [])
        if v is not None:                      # entry_rows adds the benign recordings; keep the attack ones
            n_att = sum(len(entrylog.build(os.path.join(RUNS, f"{TAG}_T1B_{v}_none_s{s}"), sw=sw, domain="T1B",
                                           clock="wall", frac=FRAC, seed=s)["y"]) for s in TEST for sw in SWITCHES)
            X, y, K = X[:n_att], y[:n_att], K[:, :n_att]
        p = rm.predict_proba(ftop_rule_features_pf(X, *K))[:, 1] >= 0.5
        rec[v] = (p, y)
    r = dict(model="FTOP-pf rule (entry)", false_alarms=100 * float(rec[None][0][rec[None][1] == 0].mean()))
    r["recall_standard"] = 100 * float(np.concatenate([rec[v][0][rec[v][1] == 1] for v in std]).mean())
    for v, n in names.items():
        r[n] = 100 * float(rec[v][0][rec[v][1] == 1].mean())
    rows.append(r)
    cols = ["false_alarms", "recall_standard"] + list(names.values())
    L = ["# Paper-faithful baselines: check of the new models (T1B test recordings)", "",
         "docs/baselines_pf_prereg.md, Part B; measures of docs/baselines_fidelity_plan.md (poll models without "
         "the defenses' occupancy gates, so their false alarms are an upper bound). Seeds 4176-4178. Percent. "
         "Reported; no model is replaced whatever these show.", "",
         "| Model | False alarms | Recall, standard | " + " | ".join(names.values()) + " |",
         "|---|" + "---|" * (len(cols)) ]
    for r in rows:
        L.append(f"| {r['model']} | " + " | ".join(f"{r[c]:.2f}" for c in cols) + " |")
    open(f"{RES}/check.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    {"table": stage_table, "train": stage_train, "check": stage_check}[sys.argv[1]]()
