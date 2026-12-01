"""New-flow attackers against FEVER-K (docs/adaptive_prereg.md, sections 5-6): measures of the 18 runs
ad_T1B_<NF|NFX>_<method>_s<seed>, pass rules D1-D3, and what section 6 reports beside them. Writes
results/testbed_adaptive/runs.csv and report.md.

    python3 testbed/analyze_adaptive.py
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

RES = os.path.join(HERE, "..", "results")
OUT = os.path.join(RES, "testbed_adaptive")
SEEDS = (4400, 4401, 4402)
KA = "fever-fl-ll-ka"
ATTACKS = ["NF", "NFX"]
METHODS = ["none", FEVER, KA]
LABEL = {"none": "No defense", FEVER: "FEVER", KA: "FEVER-K"}
ATTACKER_MACS = ("00:00:00:00:01:05", "00:00:00:00:01:06")
ATTACKER_TRUTH = ("truth_d1h5.csv", "truth_d1h6.csv")


def run_dir(v, m, s):
    """The counted run under the campaign's validity rule as changed by amendment 1."""
    n = f"ad_T1B_{v}_{m}_s{s}"
    d = os.path.join(RUNS, n)
    if os.path.exists(os.path.join(d, "summary.txt")):
        return d
    for c in sorted(glob.glob(os.path.join(RUNS, "_failed", n + ".*"))):
        if rescuable(c, 300):
            os.system(f"python3 {HERE}/summarize_run.py '{c}' --capacity 3500 > '{c}/summary.txt'")
            return c
    return None


def flow_events(d, kind):
    """(t, src, dst, proto, sw) of the controller's flow-log rows of one event kind."""
    out = []
    with open(glob.glob(os.path.join(d, "controller_*_flows.csv"))[0]) as fh:
        for x in csv.DictReader(fh):
            if x["event"] == kind:
                out.append((float(x["t"]), x["src"], x["dst"], x["proto"], x["sw"]))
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


def pkts_per_entry_s(d):
    """The attackers' packets sent (one per flow, so the rows of their truth files) per entry-second
    they held on s11 (sum over the 1 s polls of their entries)."""
    sent = 0
    for f in ATTACKER_TRUTH:
        if not os.path.exists(os.path.join(d, f)):
            return None
        with open(os.path.join(d, f)) as fh:
            sent += sum(1 for _ in csv.DictReader(fh))
    held = 0.0
    with open(os.path.join(d, "switch_T1B_s11_macs.csv")) as fh:
        for x in csv.DictReader(fh):
            if x["mac"] in ATTACKER_MACS:
                held += float(x["entries"])
    return sent / held if held else None


rows, miss = [], []
for s in SEEDS:
    for v in ATTACKS:
        for m in METHODS:
            d = run_dir(v, m, s)
            if d is None:
                miss.append(f"{v} {LABEL[m]} seed {s}")
                continue
            r = summary(d) or {}
            hb = flow_events(d, "host_block")
            ch = flow_events(d, "crowd_host")
            rows.append(dict(attack=v, method=m, seed=s, dir=d, occ=r.get(OCC), harm=r.get("benign_harmed_pct"),
                             probe=r.get("probe_post_success_pct"), first_block=r.get("first_attack_block_s"),
                             attackers_blocked=len({(x[1], x[4]) for x in hb if x[1] in ATTACKER_MACS}),
                             benign_blocks=len({(x[1], x[4]) for x in hb if x[1] not in ATTACKER_MACS}),
                             k_at_block=";".join(x[2] for x in hb if x[2]),
                             crowd_mode_polls=len(ch),
                             crowd_mode_hosts=len({(x[1], x[4]) for x in ch}),
                             crowd_rules="/".join(sorted({x[3] for x in ch})),
                             deleted_per_min=r.get("benign_deleted_per_min"),
                             drop_pct=drop_pct(d), pkts_per_entry_s=pkts_per_entry_s(d)))

COLS = ["attack", "method", "seed", "occ", "harm", "probe", "first_block", "attackers_blocked", "benign_blocks",
        "k_at_block", "crowd_mode_polls", "crowd_mode_hosts", "crowd_rules", "deleted_per_min", "drop_pct",
        "pkts_per_entry_s"]
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "runs.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(COLS + ["run"])
    for r in rows:
        w.writerow([r[k] for k in COLS] + [os.path.basename(r["dir"])])


def sel(v, m):
    return [r for r in rows if r["attack"] == v and r["method"] == m]


def mv(rs, k):
    x = [float(r[k]) for r in rs if r[k] is not None and (num(r[k]) or isinstance(r[k], (int, float)))]
    return mean(x) if x else None


def f(x, d=2):
    return "–" if x is None else f"{x:.{d}f}"


L = ["# New-flow attackers against FEVER-K: testbed results", "",
     "docs/adaptive_prereg.md, sections 5-6. 300 s runs, T1B at benign scale 0.5, tree3, tables of 3,500 "
     "entries, seeds 4400-4402. Means over seeds; blocks and crowd-mode hosts are totals.", ""]
gate = os.path.join(OUT, "gate.txt")
if os.path.exists(gate):
    L += ["Gate G0b: " + " ".join(open(gate).read().split()), ""]
L += ["| Attack | Method | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker "
      "block (s) | Attackers blocked | Benign hosts blocked | Hosts in crowd mode | Crowd-mode rules | "
      "Benign deletes/min | Messages dropped % | Attack packets per entry-second |", "|" + "---|" * 14]
for v in ATTACKS:
    for m in METHODS:
        rs = sel(v, m)
        rules = "/".join(sorted({x for r in rs for x in r["crowd_rules"].split("/") if x})) or "–"
        L.append(f"| {v} | {LABEL[m]} | {len(rs)} | {f(mv(rs, 'occ'))} | {f(mv(rs, 'harm'), 3)} | "
                 f"{f(mv(rs, 'probe'), 1)} | {f(mv(rs, 'first_block'), 0)} | "
                 f"{sum(r['attackers_blocked'] for r in rs)} | {sum(r['benign_blocks'] for r in rs)} | "
                 f"{sum(r['crowd_mode_hosts'] for r in rs)} | {rules} | {f(mv(rs, 'deleted_per_min'))} | "
                 f"{f(mv(rs, 'drop_pct'), 1)} | {f(mv(rs, 'pkts_per_entry_s'), 3)} |")

kn, nn, fn = (mv(sel("NF", m), "occ") for m in (KA, "none", FEVER))
d1 = None not in (kn, nn) and kn <= 0.5 * nn
d2 = []
for v in ATTACKS:
    a, b = mv(sel(v, KA), "harm"), mv(sel(v, FEVER), "harm")
    d2.append((v, a, b, a is not None and b is not None and a <= b + 1.0))
kx, fx = mv(sel("NFX", KA), "occ"), mv(sel("NFX", FEVER), "occ")
d3 = None not in (kx, fx) and kx <= fx + 2.0
nfx_sel = [r for r in sel("NFX", FEVER) + sel("NFX", KA) if r["attackers_blocked"] or r["crowd_mode_hosts"]]
L += ["", "## Pass rules", "",
      f"- D1: under NF, FEVER-K's mean attack occupancy {f(kn)} % against no defense's {f(nn)} % "
      f"(at most half, {f(None if nn is None else 0.5 * nn)} %): {'pass' if d1 else 'fail'}."]
for v, a, b, ok in d2:
    L.append(f"- D2, {v}: FEVER-K's mean harm {f(a, 3)} % against FEVER's {f(b, 3)} % (at most 1.0 point "
             f"above): {'pass' if ok else 'fail'}.")
L.append(f"- D3: under NFX, FEVER-K's mean attack occupancy {f(kx)} % against FEVER's {f(fx)} % (at most 2 "
         f"points above): {'pass' if d3 else 'fail'}.")
if not nfx_sel:
    L.append("- No rule selected an NFX attacker in any FEVER or FEVER-K run (no block, no crowd mode), so "
             "D3 does not tell the two apart (section 6).")
L += ["", "Reported beside them (not tested):", "",
      f"- Under NF, FEVER-K's occupancy minus FEVER's: "
      f"{f(None if None in (kn, fn) else kn - fn)} points."]

L += ["", "## Blocks and crowd mode per run", ""]
for r in rows:
    if r["method"] == "none":
        continue
    for t, h, kh, _, sw in flow_events(r["dir"], "host_block"):
        L.append(f"- {r['attack']} {LABEL[r['method']]} seed {r['seed']}: {h} blocked on {sw} at {t:.0f} s"
                 + (f", K_h {kh}" if kh else ""))
    ch = flow_events(r["dir"], "crowd_host")
    for h, sw in sorted({(x[1], x[4]) for x in ch}):
        ts = [x[0] for x in ch if x[1] == h and x[4] == sw]
        ks = [int(x[2]) for x in ch if x[1] == h and x[4] == sw and x[2]]
        rl = sorted({x[3] for x in ch if x[1] == h and x[4] == sw})
        L.append(f"- {r['attack']} {LABEL[r['method']]} seed {r['seed']}: {h} in crowd mode on {sw}, {len(ts)} "
                 f"polls from {min(ts):.0f} s to {max(ts):.0f} s, K_h up to {max(ks) if ks else '–'}, "
                 f"rule {'/'.join(rl)}")
if miss:
    L += ["", "Missing runs: " + ", ".join(miss)]
open(os.path.join(OUT, "report.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
