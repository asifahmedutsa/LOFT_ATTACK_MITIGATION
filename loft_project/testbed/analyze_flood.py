"""High-rate floods of new flows (testbed/campaign_flood.sh, docs/flood_plan.md): measures of the runs
fl_T1B_<LA|ALA|HA>_<method>_s<seed> and the decision rule, fixed before the runs, for FEVER (fever-fl-ll)
and fever-sa against no defense: F1 the attacker blocked in all three runs, mean first block at most
30 s after the attack starts; F2 mean attack occupancy at most half of no defense's; F3 no benign host blocked and mean harm at
most no defense's plus 0.5 points. Writes results/flood/runs.csv and report.md.

    python3 testbed/analyze_flood.py
"""
import csv
import glob
import os
import re
from statistics import mean

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "analyze_final.py")
_code = open(SRC).read()
exec(compile(_code[:_code.index("\ndef sign_p")], SRC, "exec"))   # RUNS, summary, num, FEVER, OCC
exec(compile(_code[_code.index("\ndef suspended"):_code.index("\ndef collect")], SRC, "exec"))   # rescuable

OUT = os.path.join(HERE, "..", "results", "flood")
SEEDS = (4490, 4491, 4492)
ATTACKS = [("LA", "LA, 300 new flows/s", 300), ("ALA", "ALA, 306 new flows/s, benign sizes", 306),
           ("HA", "HA, 2,000 new flows/s", 2000)]
METHODS = ["none", "fever-fl-ll", "fever-sa", "rdefender"]
LABEL = {"none": "No defense", "fever-fl-ll": "FEVER", "fever-sa": "FEVER, secure-mode detector",
         "rdefender": "rDefender"}
TESTED = ("fever-fl-ll", "fever-sa")
ATTACKER_MAC = "00:00:00:00:01:05"


def run_dir(name):
    """The counted run under the campaign's validity rule as changed by amendment 1."""
    d = os.path.join(RUNS, name)
    if os.path.exists(os.path.join(d, "summary.txt")):
        return d
    for c in sorted(glob.glob(os.path.join(RUNS, "_failed", name + ".*"))):
        if rescuable(c, 300):
            os.system(f"python3 {HERE}/summarize_run.py '{c}' --capacity 3500 > '{c}/summary.txt'")
            return c
    return None


def flow_events(d, kind):
    out = []
    with open(glob.glob(os.path.join(d, "controller_*_flows.csv"))[0]) as fh:
        for x in csv.DictReader(fh):
            if x["event"] == kind:
                out.append((float(x["t"]), x["src"], x["sw"]))
    return out


def drop_pct(d):
    """Share of the switches' controller messages that Open vSwitch dropped (rconn_overflow)."""
    def cov(f):
        out = {}
        for line in open(f):
            x = re.match(r"(\S+)\s+.*total:\s*(\d+)", line)
            if x:
                out[x.group(1)] = int(x.group(2))
        return out
    try:
        a, b = cov(os.path.join(d, "ovs_coverage_before.txt")), cov(os.path.join(d, "ovs_coverage_after.txt"))
    except FileNotFoundError:
        return None
    q = b.get("rconn_queued", 0) - a.get("rconn_queued", 0)
    o = b.get("rconn_overflow", 0) - a.get("rconn_overflow", 0)
    return 100.0 * o / (q + o) if q + o else 0.0


def achieved_rate(d):
    """The attacker's new flows per second while it was sending (rows of its truth file)."""
    p = os.path.join(d, "truth_d1h5.csv")
    if not os.path.exists(p):
        return None
    ts = [float(r["t_first"]) for r in csv.DictReader(open(p)) if r.get("label") == "1"]
    if len(ts) < 2:
        return None
    return len(ts) / max(max(ts) - min(ts), 1e-9)


def controller_load(d):
    with open(os.path.join(d, "controller_T1B.csv")) as fh:
        xs = list(csv.DictReader(fh))
    return dict(backlog=mean(float(x["event_backlog"]) for x in xs), samples=len(xs))


def measures(d):
    r = summary(d) or {}
    hb = flow_events(d, "host_block")
    src = flow_events(d, "src_drop")
    att = [t for t, s, _ in hb if s == ATTACKER_MAC]
    dm = re.search(r"decision_ms\s+mean (\S+), max (\S+)", open(os.path.join(d, "summary.txt")).read())
    return dict(occ=r.get(OCC), harm=r.get("benign_harmed_pct"), probe=r.get("probe_post_success_pct"),
                first_block=r.get("first_attack_block_s"),
                attacker_blocked=bool(att) or r.get("first_attack_block_s") not in (None, "none"),
                benign_blocks=len({(s, sw) for _, s, sw in hb if s != ATTACKER_MAC}),
                src_drops=len(src), drop=drop_pct(d), rate=achieved_rate(d),
                dec_mean=float(dm.group(1)) if dm else None, **controller_load(d))


def f(x, n=2):
    return "–" if x is None else f"{x:.{n}f}"


def mv(rs, k):
    xs = [float(r[k]) for r in rs if r.get(k) is not None and num(r[k])]
    return mean(xs) if xs else None


def main():
    os.makedirs(OUT, exist_ok=True)
    rows, miss = [], []
    for s in SEEDS:
        for v, _, _ in ATTACKS:
            for m in METHODS:
                d = run_dir(f"fl_T1B_{v}_{m}_s{s}")
                if d is None:
                    miss.append(f"{v} {LABEL[m]} seed {s}")
                    continue
                rows.append(dict(attack=v, method=m, seed=s, dir=os.path.basename(d), **measures(d)))
    cols = ["attack", "method", "seed", "occ", "harm", "probe", "first_block", "attacker_blocked", "benign_blocks",
            "src_drops", "drop", "rate", "dec_mean", "backlog", "samples", "dir"]
    with open(os.path.join(OUT, "runs.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for r in rows:
            w.writerow([r[c] for c in cols])

    def sel(v, m):
        return [r for r in rows if r["attack"] == v and r["method"] == m]

    L = ["# High-rate floods of new flows: testbed results", "",
         "testbed/campaign_flood.sh, docs/flood_plan.md. 300 s runs, T1B at benign scale 0.5, tree3, tables of 3,500 "
         "entries, one attacker (h5) from 50 s, seeds 4490-4492. Means over seeds; blocks are totals.", ""]
    sel_d = os.path.join(RUNS, "flsel_T1B_HA_none_s4489")
    if os.path.exists(os.path.join(sel_d, "summary.txt")):
        r = measures(sel_d)
        L += [f"Load check (HA, no defense, seed 4489, not a result): controller messages dropped {f(r['drop'], 1)} %, "
              f"attacker's rate {f(r['rate'], 0)} new flows/s, new-connection success {f(r['probe'], 1)} %.", ""]
    L += ["| Attack | Method | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker block (s after start) | "
          "Attacker blocked (runs) | Benign hosts blocked | Messages dropped % | Attacker's rate (flows/s) | "
          "Controller backlog | Decision ms |", "|" + "---|" * 13]
    for v, name, _ in ATTACKS:
        for m in METHODS:
            rs = sel(v, m)
            L.append(f"| {name} | {LABEL[m]} | {len(rs)} | {f(mv(rs, 'occ'))} | {f(mv(rs, 'harm'), 3)} | "
                     f"{f(mv(rs, 'probe'), 1)} | {f(mv(rs, 'first_block'), 0)} | {sum(r['attacker_blocked'] for r in rs)} | "
                     f"{sum(r['benign_blocks'] for r in rs)} | {f(mv(rs, 'drop'), 1)} | {f(mv(rs, 'rate'), 0)} | "
                     f"{f(mv(rs, 'backlog'), 0)} | {f(mv(rs, 'dec_mean'), 1)} |")
    L += ["", "## Decision rule (fixed before the runs)", ""]
    for v, name, target in ATTACKS:
        base = sel(v, "none")
        rate = mv(base, "rate")
        if rate is not None and rate < 0.8 * target:
            L.append(f"- {name}: the attacker reached {rate:.0f} new flows/s without a defense (below 80 % of "
                     f"{target}); the attack is reported at that rate.")
        for m in TESTED:
            rs = sel(v, m)
            if len(rs) < len(SEEDS) or len(base) < len(SEEDS):
                L.append(f"- {LABEL[m]}, {name}: not decidable (runs missing).")
                continue
            fb = [r["first_block"] for r in rs]
            f1 = all(r["attacker_blocked"] for r in rs) and all(num(x) for x in fb) and mean(float(x) for x in fb) <= 30
            a, b = mv(rs, "occ"), mv(base, "occ")
            f2 = a <= 0.5 * b
            bb = sum(r["benign_blocks"] for r in rs)
            ha, hb = mv(rs, "harm"), mv(base, "harm")
            f3 = bb == 0 and ha <= hb + 0.5
            L.append(f"- {LABEL[m]}, {name}: F1 blocked in {sum(r['attacker_blocked'] for r in rs)}/3 runs, mean first "
                     f"block {f(mv(rs, 'first_block'), 0)} s after the start (at most 30): {'yes' if f1 else 'no'}; F2 occupancy "
                     f"{a:.2f} % against {b:.2f} % (at most half): {'yes' if f2 else 'no'}; F3 {bb} benign hosts "
                     f"blocked, harm {ha:.3f} % against {hb:.3f} % (at most +0.5): {'yes' if f3 else 'no'}; "
                     f"{'stops the attack' if f1 and f2 and f3 else 'does not stop the attack'}.")
    if miss:
        L += ["", "Missing runs: " + "; ".join(miss) + "."]
    open(os.path.join(OUT, "report.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
