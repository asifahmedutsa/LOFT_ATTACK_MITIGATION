"""ALFO, the adaptive low-rate overflow attack (testbed/campaign_alfo.sh, docs/alfo_plan.md): measures of
the runs alf_T1B_<AF|AL|AR>_<method>_s<seed> and the decision rule, fixed before the runs, for FEVER with the
secure-mode detector (fever-sa) against no defense: F1 the attacker blocked in all three runs (time reported,
no limit); F2 mean attack occupancy at most half of no defense's; F3 no benign host blocked and mean harm at
most no defense's plus 0.5 points. Writes results/alfo/runs.csv and report.md.

    python3 testbed/analyze_alfo.py
"""
import csv
import glob
import os
from statistics import mean

HERE = os.path.dirname(os.path.abspath(__file__))
FLOOD = os.path.join(HERE, "analyze_flood.py")
_fl = open(FLOOD).read()
exec(compile(_fl[:_fl.index("\ndef run_dir")], FLOOD, "exec"))   # RUNS, summary, num, OCC, rescuable, ATTACKER_MAC
exec(compile(_fl[_fl.index("\ndef flow_events"):_fl.index("\ndef achieved_rate")], FLOOD, "exec"))   # flow_events, drop_pct
exec(compile(_fl[_fl.index("\ndef controller_load"):_fl.index("\ndef measures")], FLOOD, "exec"))
exec(compile(_fl[_fl.index("\ndef f(x"):_fl.index("\ndef main")], FLOOD, "exec"))   # f, mv

OUT = os.path.join(HERE, "..", "results", "alfo")
SEEDS = (4500, 4501, 4502)
START = 150
MODES = [("AF", "ALFO FIFO mode, FIFO eviction"), ("AL", "ALFO LRU mode, LRU eviction"),
         ("AR", "ALFO Random mode, random eviction")]
METHODS = ["none", "fever-sa"]
LABEL = {"none": "No defense", "fever-sa": "FEVER, secure-mode detector"}


def run_dir(name):
    """The counted run under the campaign's validity rule as changed by amendment 1."""
    d = os.path.join(RUNS, name)
    if os.path.exists(os.path.join(d, "summary.txt")):
        return d
    for c in sorted(glob.glob(os.path.join(RUNS, "_failed", name + ".*"))):
        if rescuable(c, 700):
            os.system(f"python3 {HERE}/summarize_run.py '{c}' --capacity 3500 --attack-start {START} "
                      f"> '{c}/summary.txt'")
            return c
    return None


def sent_rate(d):
    """The attacker's packets per second over its schedule, stretched by the driver's lag."""
    p = os.path.join(d, "truth_d1h5_sent.txt")
    if not os.path.exists(p):
        return None
    x = open(p).read().split()
    v = dict(zip(x[::2], map(float, x[1::2])))
    return v["packets"] / max(v["schedule_span_s"] + max(v["lag_s"], 0.0), 1e-9)


def ctl_evictions(d):
    """Controller evictions after the attack starts: all, and of benign entries (not in h5's truth)."""
    att = set()
    p = os.path.join(d, "truth_d1h5.csv")
    if os.path.exists(p):
        att = {(r["src"], r["dst"], r["proto"], r["sport"], r["dport"]) for r in csv.DictReader(open(p))}
    n = nb = 0
    with open(glob.glob(os.path.join(d, "controller_*_flows.csv"))[0]) as fh:
        for x in csv.DictReader(fh):
            if x["event"] == "ctl_evict" and float(x["t"]) >= START:
                n += 1
                nb += (x["src"], x["dst"], x["proto"], x["sport"], x["dport"]) not in att
    return n, nb


def alfo_summary(d):
    """summary() over the traffic of a 700 s run, with attack occupancy from the attack's start (150 s)."""
    r = summary(d, 700, window=False)
    w = traffic_window(d, 700)
    if r is None or w is None:
        return {}
    r.update(occupancy_window(d, w[1], START))
    sh = [r.get(f"attack_share_avg_pct_s1{i}") for i in (1, 2, 3)]
    r[OCC] = mean(sh) if all(isinstance(x, float) for x in sh) else None
    return r


def measures(d):
    r = alfo_summary(d)
    hb = flow_events(d, "host_block")
    att = [t for t, s, _ in hb if s == ATTACKER_MAC]
    n_ev, n_evb = ctl_evictions(d)
    return dict(occ=r.get(OCC), harm=r.get("benign_harmed_pct"), probe=r.get("probe_post_success_pct"),
                first_block=r.get("first_attack_block_s"),
                attacker_blocked=bool(att) or r.get("first_attack_block_s") not in (None, "none"),
                benign_blocks=len({(s, sw) for _, s, sw in hb if s != ATTACKER_MAC}),
                ctl_evict=n_ev, ctl_evict_benign=n_evb, drop=drop_pct(d), pps=sent_rate(d),
                **controller_load(d))


def main():
    os.makedirs(OUT, exist_ok=True)
    rows, miss = [], []
    for s in SEEDS:
        for v, _ in MODES:
            for m in METHODS:
                d = run_dir(f"alf_T1B_{v}_{m}_s{s}")
                if d is None:
                    miss.append(f"{v} {LABEL[m]} seed {s}")
                    continue
                rows.append(dict(mode=v, method=m, seed=s, dir=os.path.basename(d), **measures(d)))
    cols = ["mode", "method", "seed", "occ", "harm", "probe", "first_block", "attacker_blocked", "benign_blocks",
            "ctl_evict", "ctl_evict_benign", "drop", "pps", "backlog", "samples", "dir"]
    with open(os.path.join(OUT, "runs.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for r in rows:
            w.writerow([r[c] for c in cols])

    def sel(v, m):
        return [r for r in rows if r["mode"] == v and r["method"] == m]

    L = ["# ALFO, the adaptive low-rate overflow attack: testbed results", "",
         "testbed/campaign_alfo.sh, docs/alfo_plan.md. 700 s runs, T1B at benign scale 0.5, tree3, tables of 3,500 "
         f"entries, one attacker (h5) from {START} s, seeds 4500-4502. Means over seeds; blocks and evictions are totals.", ""]
    sel_d = os.path.join(RUNS, "alfsel_T1B_AL_none_s4499")
    if os.path.exists(os.path.join(sel_d, "summary.txt")):
        r = measures(sel_d)
        L += [f"Load check (AL, no defense, seed 4499, not a result): controller messages dropped {f(r['drop'], 1)} %, "
              f"attacker's packets {f(r['pps'], 0)} per second, new-connection success {f(r['probe'], 1)} %.", ""]
    L += ["| Mode | Method | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker block "
          "(s after start) | Attacker blocked (runs) | Benign hosts blocked | Controller evictions (benign) | "
          "Messages dropped % | Attacker's packets/s | Controller backlog |", "|" + "---|" * 13]
    for v, name in MODES:
        for m in METHODS:
            rs = sel(v, m)
            L.append(f"| {name} | {LABEL[m]} | {len(rs)} | {f(mv(rs, 'occ'))} | {f(mv(rs, 'harm'), 3)} | "
                     f"{f(mv(rs, 'probe'), 1)} | {f(mv(rs, 'first_block'), 0)} | {sum(r['attacker_blocked'] for r in rs)} | "
                     f"{sum(r['benign_blocks'] for r in rs)} | {sum(r['ctl_evict'] for r in rs)} "
                     f"({sum(r['ctl_evict_benign'] for r in rs)}) | {f(mv(rs, 'drop'), 1)} | {f(mv(rs, 'pps'), 0)} | "
                     f"{f(mv(rs, 'backlog'), 0)} |")
    L += ["", "## Decision rule (fixed before the runs)", ""]
    for v, name in MODES:
        base = sel(v, "none")
        rs = sel(v, "fever-sa")
        if len(rs) < len(SEEDS) or len(base) < len(SEEDS):
            L.append(f"- {LABEL['fever-sa']}, {name}: not decidable (runs missing).")
            continue
        f1 = all(r["attacker_blocked"] for r in rs)
        fb = ", ".join(str(r["first_block"]) for r in rs)
        a, b = mv(rs, "occ"), mv(base, "occ")
        f2 = a <= 0.5 * b
        bb = sum(r["benign_blocks"] for r in rs)
        ha, hb = mv(rs, "harm"), mv(base, "harm")
        f3 = bb == 0 and ha <= hb + 0.5
        L.append(f"- {LABEL['fever-sa']}, {name}: F1 blocked in {sum(r['attacker_blocked'] for r in rs)}/3 runs "
                 f"(first block {fb} s after the start): {'yes' if f1 else 'no'}; F2 occupancy {a:.2f} % against "
                 f"{b:.2f} % (at most half): {'yes' if f2 else 'no'}; F3 {bb} benign hosts blocked, harm {ha:.3f} % "
                 f"against {hb:.3f} % (at most +0.5): {'yes' if f3 else 'no'}; "
                 f"{'stops the attack' if f1 and f2 and f3 else 'does not stop the attack'}.")
    if miss:
        L += ["", "Missing runs: " + "; ".join(miss) + "."]
    open(os.path.join(OUT, "report.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
