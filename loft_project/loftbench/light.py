"""Light federated detectors (docs/light_prereg.md, Part A, and the export for Part B).

Tree models (F, XS, XXS, RF) are trained by fl/run_fedxgb_hist.py with only the parameters changed.
LR, NB and NN are trained here: each controller (C1-C3) uses only its own rows of results/tbfl/fl_data
and sends only sums, masked as in fl/secagg_xgb.py (fixed point 2^40 modulo 2^64, X25519 pair keys,
ChaCha20 masks). Every sum is divided by the public constant NPUB before encoding so that it fits the
fixed-point range (a sum of squares reaches about 4e8); the aggregator multiplies the decoded total back.
The same code on the pooled rows with plain sums gives the reference for G1. Scored as loftbench.ttp
scores FEVER's detector: threshold at 0.1 % of C3's benign T1A validation rows, T1B test seeds 4176-4178.

    PYTHONPATH=. ~/.venvs/fl/bin/python -m loftbench.light train_trees   # F, XS, XXS, RF (with training logs)
    PYTHONPATH=. ~/.venvs/fl/bin/python -m loftbench.light train_lin     # LR, NB, NN, federated and pooled
    PYTHONPATH=. ~/.venvs/fl/bin/python -m loftbench.light export        # controller files, parity, scoring cost
    PYTHONPATH=. ~/.venvs/fl/bin/python -m loftbench.light evaluate      # G0, G1, L1, L2, report
    PYTHONPATH=. ~/.venvs/fl/bin/python -m loftbench.light testbed       # Part B: fever-light config

Writes results/light/.
"""
import json
import os
import pickle
import subprocess
import sys
import time

import numpy as np

from .lightjson import LightJSON, prep

OUT = "results/light"
DATA = "results/tbfl/fl_data"
CLIENTS = ("C1", "C2", "C3")
REF = "results/tbfl/fedxgb_hist.json"            # FEVER's detector
PY38 = "/opt/loft-testbed/bin/python38"
NPUB = 2.0 ** 21                                 # public bound on the rows (1,215,642 in all)
# name: (FL_TREES, FL_PARAMS)
TREES = {"F": (300, {}),
         "XS": (100, dict(max_depth=4, eta=0.3)),
         "XXS": (30, dict(max_depth=3, eta=0.5, max_bin=64)),
         "RF": (1, dict(num_parallel_tree=50, max_depth=8, eta=1.0, subsample=0.8, colsample_bynode=0.6))}
LIN = ("LR", "NB", "NN")
MODELS = list(TREES) + list(LIN)
LR_L2, LR_STEPS = 1e-4, 15
NN_H, NN_LR, NN_STEPS = 32, 0.01, 400


# ---- aggregation ----

class Plain:
    """Sums without masks (the pooled reference: one party)."""
    words = 0

    def sum(self, parts):
        return np.sum(parts, axis=0)


class Masked:
    """The controllers' masked sum (fl/secagg_xgb.py); counts the bytes each controller sends."""

    def __init__(self, n):
        sys.path.insert(0, "fl")
        from secagg_xgb import Masker, decode, encode
        sys.path.pop(0)
        self.encode, self.decode = encode, decode
        self.m = [Masker(i) for i in range(n)]
        for m in self.m:
            m.agree([x.public for x in self.m])
        self.msg, self.words = 0, 0
        self.key_bytes = 32 * n                 # each controller's X25519 public key

    def sum(self, parts):
        self.msg += 1
        tot = np.zeros(len(parts[0]), np.uint64)
        for m, v in zip(self.m, parts):
            tot = tot + m.mask(self.encode(np.asarray(v, np.float64) / NPUB), self.msg)
            self.words += len(v)
        return self.decode(tot) * NPUB


def load():
    return [(prep(z["X"]), z["y"].astype(np.float64)) for z in (np.load(f"{DATA}/{c}.npz") for c in CLIENTS)]


def standardise(parties, agg):
    s = agg.sum([np.concatenate([[len(x)], x.sum(0), (x ** 2).sum(0)]) for x, _ in parties])
    d = (len(s) - 1) // 2
    n, mu = s[0], s[1:1 + d] / s[0]
    sd = np.sqrt(np.maximum(s[1 + d:] / n - mu ** 2, 0.0))
    return n, mu, np.where(sd > 1e-6, sd, 1.0)


def train_lr(parties, agg):
    n, mu, sd = standardise(parties, agg)
    d = len(mu)
    w = np.zeros(d + 1)                              # [bias, weights]
    pen = np.full(d + 1, LR_L2)
    pen[0] = 0.0
    for _ in range(LR_STEPS):
        msgs = []
        for x, y in parties:
            z = np.column_stack([np.ones(len(x)), (x - mu) / sd])
            p = 1.0 / (1.0 + np.exp(-np.clip(z @ w, -500, 500)))
            msgs.append(np.concatenate([z.T @ (p - y), (z.T @ (z * (p * (1 - p))[:, None])).ravel()]))
        s = agg.sum(msgs)
        g = s[:d + 1] / n + pen * w
        h = s[d + 1:].reshape(d + 1, d + 1) / n + np.diag(pen)
        w = w - np.linalg.solve(h, g)
    return dict(kind="lr", mu=mu.tolist(), sd=sd.tolist(), b=float(w[0]), w=w[1:].tolist())


def train_nb(parties, agg):
    msgs = []
    for x, y in parties:
        m = []
        for c in (0, 1):
            xc = x[y == c]
            m += [[len(xc)], xc.sum(0), (xc ** 2).sum(0)]
        msgs.append(np.concatenate(m))
    s = agg.sum(msgs)
    d = parties[0][0].shape[1]
    k = 1 + 2 * d
    cnt, mean, var = [], [], []
    for c in (0, 1):
        b = s[c * k:(c + 1) * k]
        cnt.append(b[0])
        mean.append(b[1:1 + d] / b[0])
        var.append(np.maximum(b[1 + d:] / b[0] - mean[-1] ** 2, 0.0))
    eps = 1e-9 * max(v.max() for v in var)          # scikit-learn's var_smoothing
    n = sum(cnt)
    return dict(kind="nb", logprior=[float(np.log(c / n)) for c in cnt], mean=[m.tolist() for m in mean],
                var=[(v + eps).tolist() for v in var])


def train_nn(parties, agg):
    n, mu, sd = standardise(parties, agg)
    d = len(mu)
    rng = np.random.default_rng(0)
    th = [rng.normal(0, np.sqrt(2 / d), (d, NN_H)), np.zeros(NN_H), rng.normal(0, np.sqrt(1 / NN_H), (NN_H, 1)),
          np.zeros(1)]
    shapes = [a.shape for a in th]
    m1 = [np.zeros_like(a) for a in th]
    m2 = [np.zeros_like(a) for a in th]
    zs = [((x - mu) / sd, y) for x, y in parties]
    for step in range(1, NN_STEPS + 1):
        msgs = []
        for z, y in zs:
            a = z @ th[0] + th[1]
            h = np.maximum(a, 0.0)
            q = 1.0 / (1.0 + np.exp(-np.clip((h @ th[2])[:, 0] + th[3][0], -500, 500)))
            e = (q - y)[:, None]                       # d(sum of log loss)/d(output margin)
            dh = (e @ th[2].T) * (a > 0)
            msgs.append(np.concatenate([(z.T @ dh).ravel(), dh.sum(0), (h.T @ e).ravel(), e.sum(0)]))
        g = agg.sum(msgs) / n
        off = 0
        for i, shp in enumerate(shapes):
            k = int(np.prod(shp))
            gi = g[off:off + k].reshape(shp)
            off += k
            m1[i] = 0.9 * m1[i] + 0.1 * gi
            m2[i] = 0.999 * m2[i] + 0.001 * gi ** 2
            th[i] = th[i] - NN_LR * (m1[i] / (1 - 0.9 ** step)) / (np.sqrt(m2[i] / (1 - 0.999 ** step)) + 1e-8)
    return dict(kind="nn", mu=mu.tolist(), sd=sd.tolist(), W1=th[0].tolist(), b1=th[1].tolist(), W2=th[2].tolist(),
                b2=th[3].tolist())


TRAIN = {"LR": train_lr, "NB": train_nb, "NN": train_nn}


# ---- stages ----

def train_trees():
    log = {}
    for k, (trees, params) in TREES.items():
        env = dict(os.environ, FL_DATA=DATA, FL_OUT=OUT, FL_NAME=f"light_{k}", FL_TREES=str(trees),
                   FL_PARAMS=json.dumps(params))
        p = subprocess.run([os.path.expanduser("~/.venvs/fl/bin/python"), "fl/run_fedxgb_hist.py"], env=env)
        assert p.returncode == 0, k
        lg = json.load(open(f"{OUT}/light_{k}_log.json"))
        log[k] = dict(train_seconds=lg["seconds"], traffic_bytes=lg["loopback_bytes"])
        print(k, log[k], flush=True)
    json.dump(log, open(f"{OUT}/train_trees.json", "w"), indent=1)


def train_lin():
    parties = load()
    pooled = [(np.concatenate([x for x, _ in parties]), np.concatenate([y for _, y in parties]))]
    log = {}
    for k in LIN:
        agg = Masked(len(parties))
        t0 = time.time()
        fed = TRAIN[k](parties, agg)
        secs = time.time() - t0
        json.dump(fed, open(f"{OUT}/light_{k}.json", "w"))
        json.dump(TRAIN[k](pooled, Plain()), open(f"{OUT}/light_{k}_pooled.json", "w"))
        log[k] = dict(train_seconds=round(secs, 1), traffic_bytes=8 * agg.words + agg.key_bytes, messages=agg.msg)
        print(k, log[k], flush=True)
    json.dump(log, open(f"{OUT}/train_lin.json", "w"), indent=1)


def _rows():
    from .tbfl import OUT as TB
    return pickle.load(open(f"{TB}/rows.pkl", "rb"))


def _booster(path):
    import xgboost as xgb
    b = xgb.Booster()
    b.load_model(path)
    return b


def scorer(k):
    """P(attack) of model k as the evaluation uses it."""
    if k in TREES:
        import xgboost as xgb
        b = _booster(f"{OUT}/light_{k}.json")
        return lambda X: b.predict(xgb.DMatrix(X))
    m = LightJSON(f"{OUT}/light_{k}.json")
    return lambda X: m.predict_proba(X)[:, 1]


COST = '''
import json, sys, time
sys.path.insert(0, sys.argv[1])
import numpy as np
from loftbench.treejson import TreeJSON
from loftbench.lightjson import LightJSON
# VmHWM, not ru_maxrss: Linux carries ru_maxrss across exec, so it reported the parent's peak (565 MB)
def rss(k="VmRSS"): return int(open("/proc/self/status").read().split(k + ":")[1].split()[0]) / 1024
X = np.load(sys.argv[3])
r0 = rss()
m = (TreeJSON if json.load(open(sys.argv[2]))["kind"] in ("xgb", "rf") else LightJSON)(sys.argv[2])
r1 = rss()
t = time.time()
for _ in range(5):
    m.predict_proba(X)
ms = (time.time() - t) * 1000 / 5
print(json.dumps(dict(load_mb=round(r1 - r0, 2), score_mb=round(rss("VmHWM") - r1, 2),
                      score_ms=round(ms, 1))))
'''


def export():
    from .tbfl import TEST
    from .tbfl_export import tree_dict
    from .treejson import TreeJSON
    os.makedirs(f"{OUT}/export", exist_ok=True)
    r = _rows()
    test = np.concatenate([d.X for (dm, v, s), d in r.items() if dm == "T1B" and s in TEST]).astype(np.float32)
    del r
    chk = test[np.random.default_rng(0).choice(len(test), 20000, replace=False)]
    x35 = f"{OUT}/export/rows3500.npy"
    np.save(x35, test[np.random.default_rng(1).choice(len(test), 3500, replace=False)])
    open(f"{OUT}/export/cost.py", "w").write(COST)
    out = {}
    for k in MODELS:
        f = f"{OUT}/export/{k}.json"
        if k in TREES:
            import xgboost as xgb
            b = _booster(f"{OUT}/light_{k}.json")
            json.dump(tree_dict(b, chk), open(f, "w"))
            err = float(np.abs(TreeJSON(f).predict_proba(chk)[:, 1] - b.predict(xgb.DMatrix(chk))).max())
        else:
            json.dump(json.load(open(f"{OUT}/light_{k}.json")), open(f, "w"))
            err = 0.0
        assert err < 1e-4, (k, err)
        c = json.loads(subprocess.run([PY38, f"{OUT}/export/cost.py", os.getcwd(), f, x35], capture_output=True,
                                      text=True, check=True).stdout)
        out[k] = dict(parity=err, file_bytes=os.path.getsize(f), **c)
        print(k, out[k], flush=True)
    json.dump(out, open(f"{OUT}/export.json", "w"), indent=1)


def evaluate():
    import pandas as pd
    import xgboost as xgb
    from .data import Dataset
    from .models import threshold_at_fpr
    from .realfl import ALL, BUDGET, _metrics
    from .tbfl import GROUPS, TEST, VAL
    from .ttp import NAMES
    r = _rows()
    cal = Dataset.concat([r[("T1A", None, s)] for s in VAL])
    cal = cal.X[cal.y == 0]
    test_all = Dataset.concat([r[("T1B", v, s)] for v in ALL + [None] for s in TEST])
    g0 = float(np.abs(_booster(f"{OUT}/light_F.json").predict(xgb.DMatrix(test_all.X))
                      - _booster(REF).predict(xgb.DMatrix(test_all.X))).max())
    g1 = {k: float(np.abs(LightJSON(f"{OUT}/light_{k}.json").predict_proba(test_all.X)[:, 1]
                          - LightJSON(f"{OUT}/light_{k}_pooled.json").predict_proba(test_all.X)[:, 1]).max())
          for k in LIN}
    cost = {**json.load(open(f"{OUT}/train_trees.json")), **json.load(open(f"{OUT}/train_lin.json"))}
    exp = json.load(open(f"{OUT}/export.json"))
    ben = Dataset.concat([r[("T1B", None, s)] for s in TEST])
    rows = []
    for k in MODELS:
        p = scorer(k)
        tau = threshold_at_fpr(p(cal), BUDGET)
        row = dict(model=k, tau=tau, benign_fpr=_metrics(p(ben.X), ben.y, tau)["fpr"],
                   f1=_metrics(p(test_all.X), test_all.y, tau)["f1"], **cost[k],
                   file_bytes=exp[k]["file_bytes"], score_mb=exp[k]["score_mb"], score_ms=exp[k]["score_ms"],
                   load_mb=exp[k]["load_mb"])
        for g, vs in GROUPS["T1B"].items():
            ds = Dataset.concat([r[("T1B", v, s)] for v in vs for s in TEST])
            row[f"{g}: recall"] = _metrics(p(ds.X), ds.y, tau)["recall"]
        for v in ALL:
            ds = Dataset.concat([r[("T1B", v, s)] for s in TEST])
            row[f"recall {NAMES[v]}"] = _metrics(p(ds.X), ds.y, tau)["recall"]
        rows.append(row)
        print(k, round(row["f1"], 2), round(row["recall Mimic"], 1), flush=True)
    t = pd.DataFrame(rows).set_index("model")
    t.round(4).to_csv(f"{OUT}/offline.csv")
    report(t, g0, g1)


def report(t, g0, g1):
    F = t.loc["F"]
    els = "seen only by another controller: recall"

    def l1(k):
        x = t.loc[k]
        return dict(mimic=x["recall Mimic"] >= 0.8 * F["recall Mimic"], elsewhere=x[els] >= F[els] - 5,
                    f1=x["f1"] >= F["f1"] - 2, fpr=x["benign_fpr"] <= 1.0,
                    traffic=x["traffic_bytes"] <= 0.25 * F["traffic_bytes"],
                    lossless=(k not in g1) or g1[k] < 1e-6)
    light = [k for k in MODELS if k != "F"]
    checks = {k: l1(k) for k in light}
    passing = [k for k in light if all(checks[k].values())]
    beats = [k for k in light if t.loc[k, "f1"] > F["f1"] and t.loc[k, "recall Mimic"] > F["recall Mimic"]]
    pick = min(passing, key=lambda k: (t.loc[k, "traffic_bytes"], t.loc[k, "file_bytes"])) if passing else None
    G0 = g0 < 1e-6
    L = ["# Light federated detectors: offline results (Part A)", "",
         "docs/light_prereg.md, sections 2 and 3. FEVER's 17 features and training rows; threshold at 0.1 % of "
         "C3's benign T1A validation rows; T1B test seeds 4176-4178. Recall, F1 and false alarms in percent. "
         "Training on this machine (three controllers); traffic: loopback bytes for the tree models, masked "
         "message bytes for LR, NB and NN. Scoring: 3,500 test rows in the controller's Python 3.8.", "",
         f"- G0: F against {REF}, largest prediction difference {g0:.2e}: {'pass' if G0 else 'FAIL, study stops'}."]
    L += [f"- G1 ({k}): masked federated against pooled, largest prediction difference {g1[k]:.2e}: "
          f"{'pass' if g1[k] < 1e-6 else 'fail (not counted for L1)'}." for k in LIN]
    if G0:
        L += [f"- L1: models meeting every condition: {', '.join(passing) if passing else 'none'}: "
              f"{'supported' if passing else 'not supported'}."
              + (f" Part B model: {pick}." if pick else ""),
              f"- L2: models with both higher F1 and higher Mimic recall than F: {', '.join(beats) if beats else 'none'}: "
              f"{'supported' if not beats else 'not supported'}."]
    L += ["", "| Model | F1 | Mimic | Seen locally | Seen only by another controller | Seen by no one | Benign false "
          "alarms | Training (s) | Traffic (MB) | File (KB) | Scoring memory (MB) | Scoring (ms) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k in MODELS:
        x = t.loc[k]
        L.append(f"| {k} | {x['f1']:.1f} | {x['recall Mimic']:.1f} | {x['seen locally: recall']:.1f} | {x[els]:.1f} | "
                 f"{x['seen by no one: recall']:.1f} | {x['benign_fpr']:.2f} | {x['train_seconds']:.1f} | "
                 f"{x['traffic_bytes'] / 1e6:.2f} | {x['file_bytes'] / 1e3:.0f} | {x['score_mb']:.1f} | {x['score_ms']:.0f} |")
    L += ["", "L1 conditions per model (Mimic >= 80 % of F's; seen only elsewhere >= F's - 5; F1 >= F's - 2; false "
          "alarms <= 1 %; traffic <= 25 % of F's; lossless):", "",
          "| Model | Mimic | Elsewhere | F1 | False alarms | Traffic | Lossless |", "|---|---|---|---|---|---|---|"]
    for k in light:
        c = checks[k]
        L.append(f"| {k} | " + " | ".join("yes" if c[n] else "no" for n in
                                         ("mimic", "elsewhere", "f1", "fpr", "traffic", "lossless")) + " |")
    L += ["", "Recall per attack:", "", "| Model | " + " | ".join(c[7:] for c in t.columns if c.startswith("recall ")) + " |",
          "|---|" + "---|" * sum(c.startswith("recall ") for c in t.columns)]
    for k in MODELS:
        L.append(f"| {k} | " + " | ".join(f"{t.loc[k, c]:.1f}" for c in t.columns if c.startswith("recall ")) + " |")
    open(f"{OUT}/report.md", "w").write("\n".join(L) + "\n")
    json.dump(dict(G0=bool(G0), G0_max_diff=g0, G1=g1, L1=bool(passing), passing=passing, L2=not beats,
                   beats=beats, part_b_model=pick), open(f"{OUT}/outcome.json", "w"), indent=1)
    print("\n".join(L))


def testbed():
    """Part B: the controller's files for fever-light (the Part B model with FEVER's response, unchanged)."""
    import pandas as pd
    exp = "results/v21/exported"
    k = json.load(open(f"{OUT}/outcome.json"))["part_b_model"]
    assert k in TREES, f"{k}: fever-light reads a TreeJSON file"
    f = "tb_xgb_light.json"
    json.dump(json.load(open(f"{OUT}/export/{k}.json")), open(f"{exp}/{f}", "w"))
    from .data import Dataset
    from .models import threshold_at_fpr
    from .realfl import BUDGET
    from .tbfl import VAL
    from .treejson import TreeJSON
    r = _rows()
    cal = Dataset.concat([r[("T1A", None, s)] for s in VAL])
    tau = float(threshold_at_fpr(TreeJSON(f"{exp}/{f}").predict_proba(cal.X[cal.y == 0])[:, 1], BUDGET))
    assert abs(tau - pd.read_csv(f"{OUT}/offline.csv", index_col=0).loc[k, "tau"]) < 1e-3, tau
    cfg = dict(json.load(open(f"{exp}/ens_config_fl_ll.json")), xgb=[f], tau={"T1B": tau},
               selected=f"Light federated XGBoost {k} (docs/light_prereg.md, Part B)")
    json.dump(cfg, open(f"{exp}/ens_config_light.json", "w"), indent=1)
    json.dump(dict(model=k, tau_T1B=tau, file=f), open(f"{OUT}/testbed_export.json", "w"), indent=1)
    print(k, tau)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    {"train_trees": train_trees, "train_lin": train_lin, "export": export, "evaluate": evaluate,
     "testbed": testbed}[sys.argv[1]]()
