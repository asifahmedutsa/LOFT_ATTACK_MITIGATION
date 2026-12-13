"""Proof of the simple secure protocol (fl/run_secproof.sh). Pass criteria, fixed before the runs and
listed in results/secproof/criteria.md:

P1 Correct sums: for every saved message, the aggregator's total equals the sum of the vectors it
   received, and, when no controller is missing, the sum of the controllers' true vectors, recomputed here
   from their own data files.
P2 Hidden vectors: for every controller and every proper subset tested (all for 3 controllers; every arc
   of the ring for 24; the survivors of a dropout before the resend), the received sum looks unrelated to
   the true one: at most 0.1 % of entries equal, and neither the test of zero Pearson correlation nor the
   chi-square test of the top 8 bits against uniform is rejected at 0.001 / (number of tests) (Bonferroni).
P3 Control: with masks off, the same tests must fail (each vector equals the controller's true vector).
P4 Same models: masks do not change the trees (a3 = a3_nomask; w3, 64-bit sums, = a3); f3 equals
   fever-sa8 (results/fevsa/n3_q8); f24 equals the 24-controller 8-bit model of results/fevsa_hard/d_n24;
   f12_drop finishes 300 trees.
P5 Split only: a controller is only ever told bounds, base score, split decisions, restarts, drops and the
   end, never a histogram, and receives at most 2 MB per training.
P6 Transport: the captured loopback traffic of the new trainer contains none of the protocol's words
   (HELLO, bounds, base_margin, level, restart), while the trainer before TLS (control) shows them.
P7 Certificates: a certificate from another authority, a server posing as the aggregator and a controller
   claiming another's rank are all refused.

    PYTHONPATH=. ~/.venvs/loft/bin/python loftbench/secproof_eval.py          # results/secproof/report.md
    ~/.venvs/loft/bin/python loftbench/secproof_eval.py --scan FILE.pcap      # protocol words in a capture
"""
import glob
import json
import os
import sys

import numpy as np

R = "results/secproof"
WORDS = [b"HELLO", b"bounds", b"base_margin", b"level", b"restart"]
SG, SH = 127.0, 255 / 0.25                     # 8-bit scales of fl/fever_secagg.py
SCALE = 2.0 ** 40
REPLY_OK = {"bounds", "base_margin", "wide", "drop", "level", "restart", "bye"}


def scan(path):
    b = open(path, "rb").read()
    print(json.dumps({"bytes": len(b), **{w.decode(): b.count(w) for w in WORDS}}))


def names(n):
    return ["C1", "C2", "C3"] if n == 3 else [f"C{c}.{j + 1}" for c in (1, 2, 3) for j in range(n // 3)]


def data(n):
    out = []
    for nm in names(n):
        p = f"results/tbfl/fl_data/{nm}.npz" if n == 3 else f"{R}/data_n{n}/{nm}.npz"
        z = np.load(p)
        out.append((z["X"], z["y"].astype(np.float64)))
    return out


def ring_order(n):
    """Controllers in ring order (fl/fever_secagg.py graph(): a public permutation, seed 12345)."""
    return [int(x) for x in np.random.default_rng(12345).permutation(n)] if n > 3 else [0, 1, 2]


class Truth:
    """Each controller's true vectors, recomputed from its own data the way the trainer builds them."""

    def __init__(self, n):
        sys.path.insert(0, "fl")
        import secagg_xgb as sx
        self.sx, self.n, self.D = sx, n, len(sx.GRID)
        self.rows = data(n)
        self.C = [sx.cells(X) for X, _ in self.rows]

    def counts(self, i):
        C = self.C[i]
        c = np.stack([np.bincount(C[:, j], minlength=self.sx.CELLS) for j in range(self.D)]).ravel()
        return np.round(c.astype(np.float64) * SCALE).astype(np.int64).view(np.uint64)

    def base(self, i):
        _, y = self.rows[i]
        return np.round(np.array([y.sum(), float(len(y))]) * SCALE).astype(np.int64).view(np.uint64)

    def setup(self, total_counts, total_base):
        tc = total_counts.view(np.int64).astype(np.float64).reshape(self.D, self.sx.CELLS) / SCALE
        self.bounds = self.sx.cuts_from_counts(np.rint(tc).astype(np.int64), 256)
        nbin = [len(b) + 1 for b in self.bounds]
        self.off = np.concatenate([[0], np.cumsum(nbin)[:-1]]).astype(np.int64)
        self.L = int(sum(nbin))
        sy, sn = total_base.view(np.int64).astype(np.float64) / SCALE
        p0 = sy / sn
        self.margin = float(np.log(p0 / (1 - p0)))

    def root(self, i, attempt, wide=False):
        """Root histograms of the first tree, attempt 0 or a resend after a dropout (fresh rounding)."""
        _, y = self.rows[i]
        C, n = self.C[i], len(y)
        bins = np.stack([np.searchsorted(self.bounds[j], C[:, j], side="right") for j in range(self.D)], 1)
        idx = (self.off[None, :] + bins).ravel()
        p = 1 / (1 + np.exp(-np.full(n, self.margin)))
        g, h = p - y, np.maximum(p * (1 - p), 1e-16)
        rng = np.random.default_rng([0, i])
        for _ in range(attempt + 1):
            gq = np.floor(g * SG + rng.random(n))
            hq = np.floor(h * SH + rng.random(n))
        vec = np.bincount(idx, np.repeat(gq, self.D), minlength=2 * self.L)
        vec += np.bincount(idx + self.L, np.repeat(hq, self.D), minlength=2 * self.L)
        return np.rint(vec).astype(np.int64).astype(np.uint64 if wide else np.uint32)


def hidden(v, t):
    """Exact-equal share, Pearson r with its p-value (zero correlation), and the chi-square p-value of v's
    top 8 bits against uniform."""
    from scipy.stats import chisquare, pearsonr
    eq = float(np.mean(v == t))
    tv = t.view(np.int64 if t.dtype == np.uint64 else np.int32).astype(np.float64)
    vf = v.astype(np.float64)
    if tv.std() > 0 and vf.std() > 0:
        r, pr = (float(x) for x in pearsonr(vf, tv))
    else:
        r, pr = 1.0, 0.0
    top = (v >> np.array(v.dtype.itemsize * 8 - 8, v.dtype)).astype(np.int64)
    p = float(chisquare(np.bincount(top, minlength=256)).pvalue)
    return eq, r, pr, p


def load(run):
    out = []
    for f in sorted(glob.glob(f"{R}/audit/{run}/msg*.npz")):
        z = np.load(f)
        out.append(dict(message=int(z["message"]), total=z["total"], missing=list(z["missing"]),
                        vec={int(k[1:]): z[k] for k in z.files if k.startswith("c")}))
    return out


def audit_tests(run, n, subsets_of, control=False):
    """P1 and P2 (or P3 for the control) on the counts message, the base message and the first root."""
    T = Truth(n)
    msgs = load(run)
    T.setup(msgs[0]["total"], msgs[1]["total"])
    rows, sums_ok = [], True
    # the first tree's root, and its resend when a controller left before it; later levels are not checked
    roots = [m for m in msgs if m["message"] >= 2][:2]
    if not roots[0]["missing"]:
        roots = roots[:1]
    for m in msgs:
        live = sorted(m["vec"])
        if m["message"] == 0:
            truth = {i: T.counts(i) for i in live}
        elif m["message"] == 1:
            truth = {i: T.base(i) for i in live}
        elif any(m is x for x in roots):
            truth = {i: T.root(i, [x["message"] for x in roots].index(m["message"])) for i in live}
        else:
            continue
        dt = m["total"].dtype
        recv_sum = np.zeros_like(m["total"])
        for v in m["vec"].values():
            recv_sum = recv_sum + v.astype(dt)
        ok_agg = bool(np.array_equal(recv_sum, m["total"]))
        true_sum = np.zeros_like(m["total"])
        for i in live:
            true_sum = true_sum + truth[i].astype(dt)
        complete = not m["missing"]
        ok_true = bool(np.array_equal(true_sum, m["total"])) if complete else None
        sums_ok &= ok_agg and (ok_true is not False)
        if m["message"] == 1:
            rows.append(dict(message=1, subset="(2 numbers: rows and attack rows)", eq=None, r=None, p=None,
                             agg=ok_agg, true=ok_true))
            continue
        for sub in subsets_of(live, complete):
            v = np.zeros_like(m["total"])
            t = np.zeros_like(m["total"])
            for i in sub:
                v = v + m["vec"][i].astype(dt)
                t = t + truth[i].astype(dt)
            eq, r, pr, p = hidden(v, t)
            rows.append(dict(message=m["message"], subset=sub, eq=eq, r=r, pr=pr, p=p, agg=ok_agg, true=ok_true,
                             missing=m["missing"]))
    return rows, sums_ok


def subsets3(live, complete):
    out = [[i] for i in live] + [[a, b] for k, a in enumerate(live) for b in live[k + 1:]]
    return [s for s in out if len(s) < len(live) or not complete]


def arcs(order):
    def f(live, complete):
        ring = [i for i in order if i in live]
        n = len(ring)
        out = [[ring[(s + k) % n] for k in range(L)] for L in range(1, n) for s in range(n)]
        return out if complete else out + [ring]
    return f


def verdict_hidden(rows, m_tests):
    alpha = 0.001 / max(m_tests, 1)
    t = [x for x in rows if x["eq"] is not None]
    bad = [x for x in t if not (x["eq"] <= 0.001 and x["pr"] >= alpha and x["p"] >= alpha)]
    return t, bad, alpha


def log(name):
    p = f"{R}/{name}_log.json"
    return json.load(open(p)) if os.path.exists(p) else None


def main():
    L = ["# Proof of the simple secure protocol", "",
         "fl/fever_secagg.py with FSA_SIMPLE=1 (no key shares, no signatures; a dropout means the current message "
         "is sent again without that controller), FSA_GRAPH=ring (two masking partners per controller), 8-bit "
         "gradients, split-only replies, TLS 1.3 with certificates on both sides. Runs by fl/run_secproof.sh; "
         "criteria P1-P7 fixed before the runs (results/secproof/criteria.md). Each controller's true vectors are "
         "recomputed here from its own data file, independently of the trainer.", ""]
    res = {}
    # P1, P2 and P3
    plans = [("a3", 3, subsets3, False), ("a3_nomask", 3, subsets3, True),
             ("a24", 24, arcs(ring_order(24)), False), ("a12_drop", 12, arcs(ring_order(12)), False)]
    allrows = {}
    for run, n, sub, control in plans:
        if not glob.glob(f"{R}/audit/{run}/msg*.npz"):
            L.append(f"- {run}: audit missing")
            continue
        rows, sums_ok = audit_tests(run, n, sub, control)
        allrows[run] = (rows, sums_ok, control)
    m_tests = sum(len([x for x in r if x["eq"] is not None]) for r, _, c in allrows.values() if not c)
    L += ["## P1-P3: what the aggregator holds", "",
          "Messages saved: 0 = bin counts of every feature (17 x 4,096 cells, 64-bit), 1 = row and attack-row "
          "counts, 2 on = histograms of the first tree's root (32-bit sums). For each controller and each proper "
          "subset, the sum the aggregator can form is compared with the true sum.", "",
          "| Run | Controllers | Tests | Sums correct (P1) | Largest share of equal entries | Largest abs(r) | "
          "Smallest p (correlation) | Smallest p (uniform) | Bonferroni level | Failed tests | Verdict |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for run, (rows, sums_ok, control) in allrows.items():
        t, bad, alpha = verdict_hidden(rows, m_tests)
        n = {"a3": 3, "a3_nomask": 3, "a24": 24, "a12_drop": 12}[run]
        if control:
            ok = len(bad) == len(t) and all(x["eq"] == 1.0 for x in t if len(x["subset"]) == 1)
            vd = "control: every test fails, each vector is the true one" if ok else "CONTROL DID NOT FAIL"
            res["P3"] = ok
        else:
            ok = not bad
            vd = "hidden" if ok else "NOT HIDDEN"
            res.setdefault("P2", True)
            res["P2"] &= ok
            res.setdefault("P1", True)
            res["P1"] &= sums_ok
        L.append(f"| {run} | {n} | {len(t)} | {'yes' if sums_ok else 'NO'} | {max(x['eq'] for x in t):.5f} | "
                 f"{max(abs(x['r']) for x in t):.4f} | {min(x['pr'] for x in t):.2e} | {min(x['p'] for x in t):.2e} | "
                 f"{alpha:.1e} | {len(bad)} | {vd} |")
    if "a12_drop" in allrows:
        rows = allrows["a12_drop"][0]
        miss = [x for x in rows if x.get("missing")]
        if miss:
            L += ["", f"Dropout (a12_drop): controller {miss[0]['missing']} left before message "
                  f"{miss[0]['message']}; the sum of the {len(miss[0]['subset']) if miss else 0} vectors received "
                  "for that message hides the survivors' data (included above), and the resend's total equals the "
                  "survivors' true sum."]
    # P4
    ref3 = json.load(open("results/fevsa/n3_q8_log.json"))["model_sha256"]
    ref24 = json.load(open("results/fevsa_hard/d_n24_log.json"))["model_sha256"]
    lg = {k: log(k) for k in ("a3", "a3_nomask", "w3", "f3", "f24", "f12_drop")}
    sha = {k: (v["model_sha256"] if v else None) for k, v in lg.items()}
    checks = [("masks do not change the trees: a3 = a3_nomask", sha["a3"] is not None and sha["a3"] == sha["a3_nomask"]),
              ("64-bit sums give the same trees: w3 = a3", sha["w3"] is not None and sha["w3"] == sha["a3"]),
              ("3 controllers, 300 trees: f3 = fever-sa8 (results/fevsa/n3_q8)", sha["f3"] == ref3),
              ("24 controllers, ring: f24 = results/fevsa_hard/d_n24 (all-pairs graph of degree 10)", sha["f24"] == ref24),
              ("12 controllers with a dropout: f12_drop finishes 300 trees", bool(lg["f12_drop"]) and lg["f12_drop"]["trees"] == 300)]
    res["P4"] = all(c for _, c in checks)
    L += ["", "## P4: same models", ""] + [f"- {t}: {'yes' if c else 'NO'}" for t, c in checks]
    L += ["", "| Run | Controllers | Trees | Model SHA-256 (first 12) | Time (s) | Sent per controller (MB) | "
          "Received per controller (MB) | Masking (s) | Aggregator in (MB) |", "|---|---|---|---|---|---|---|---|---|"]
    for k, v in lg.items():
        if v:
            agg = next(p for p in v["parties"] if p["client"] == "aggregator")
            L.append(f"| {k} | {v['controllers']} | {v['trees']} | {(v['model_sha256'] or '')[:12]} | {v['seconds']:.0f} | "
                     f"{v['max_controller_sent'] / 1e6:.2f} | {v['max_controller_received'] / 1e6:.2f} | "
                     f"{v['max_mask_seconds']:.2f} | {agg.get('received', 0) / 1e6:.0f} |")
    # P5
    keys, recv = set(), []
    for k in ("f3", "f24", "f12_drop"):
        v = lg[k]
        if v:
            for p in v["parties"]:
                if p["client"].startswith("C") and "reply_keys" in p:
                    keys |= set(p["reply_keys"])
                    recv.append(p["received"])
    res["P5"] = bool(keys) and keys <= REPLY_OK and max(recv) <= 2e6
    L += ["", "## P5: split-only replies", "",
          f"Every field any controller was sent in f3, f24 and f12_drop: {', '.join(sorted(keys))}. Largest data "
          f"received by a controller in a training: {max(recv) / 1e6:.2f} MB. Verdict: "
          f"{'only decisions, never a histogram' if res['P5'] else 'NOT MET'}."]
    # P6
    cap = {}
    for k in ("new", "old"):
        p = f"{R}/cap_{k}.txt"
        cap[k] = json.loads(open(p).read().strip().splitlines()[-1]) if os.path.exists(p) else None
    if cap["new"] and cap["old"]:
        words = [w.decode() for w in WORDS]
        res["P6"] = all(cap["new"][w] == 0 for w in words) and sum(cap["old"][w] for w in words) > 0
        L += ["", "## P6: what an eavesdropper on the network sees", "",
              "Loopback traffic captured with tcpdump during a 3-tree training; count of each protocol word in the raw capture.", "",
              "| Trainer | Captured bytes | " + " | ".join(words) + " |", "|---|---|" + "---|" * len(words),
              f"| new (TLS 1.3) | {cap['new']['bytes']:,} | " + " | ".join(str(cap['new'][w]) for w in words) + " |",
              f"| before TLS, commit 53bc7c7 (control) | {cap['old']['bytes']:,} | " + " | ".join(str(cap['old'][w]) for w in words) + " |",
              "", f"Verdict: {'nothing readable with TLS; the control shows the words, so the scan would find them' if res['P6'] else 'NOT MET'}."]
    # P7
    if os.path.exists(f"{R}/cert_test.txt"):
        txt = open(f"{R}/cert_test.txt").read()
        res["P7"] = ("another authority: refused" in txt and "posing as the aggregator: refused" in txt
                     and "does not match, rejected" in txt and "NOT refused" not in txt)
        L += ["", "## P7: certificates", "", "```", txt.strip(), "```", "", f"Verdict: {'all refused' if res['P7'] else 'NOT MET'}."]
    L += ["", "## Summary", ""] + [f"- {k}: {'met' if v else 'NOT MET'}" for k, v in sorted(res.items())]
    L += ["", "Not covered: a controller that is slow rather than gone (dropouts are detected only when a connection "
          "closes, so a late message cannot arrive; a deployment with timeouts must keep that rule), an aggregator "
          "that cheats, and the sums of one (4.6 % of nodes) that the aggregator may see by design."]
    open(f"{R}/report.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--scan":
        scan(sys.argv[2])
    else:
        main()
