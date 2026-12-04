"""Feature study, Part B (docs/features_prereg.md, section 5): measures of the 27 runs
fx_T1B_<A2|A4|E9P>_<method>_s<seed>, hypothesis T1, and the pairs reported beside it.
Writes results/testbed_features/runs.csv and report.md.

    python3 testbed/analyze_features.py
"""
import csv
import glob
import os
from statistics import mean

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "analyze_final.py")
_code = open(SRC).read()
exec(compile(_code[:_code.index("\ndef sign_p")], SRC, "exec"))   # RUNS, summary, num, FEVER, OCC
exec(compile(_code[_code.index("\ndef suspended"):_code.index("\ndef collect")], SRC, "exec"))   # rescuable

RES = os.path.join(HERE, "..", "results")
OUT = os.path.join(RES, "testbed_features")
SEEDS = (4420, 4421, 4422)
ATTACKS = [("A2", "G2"), ("A4", "Mimic"), ("E9P", "Aware")]
NOSRC, DDOS = "fever-fx-nosrc", "fever-fx-ddos"
METHODS = [FEVER, NOSRC, DDOS]
LABEL = {FEVER: "FEVER (all 17)", NOSRC: "No source features", DDOS: "DDoS flow features"}
ATTACKER_MACS = {"00:00:00:00:01:05", "00:00:00:00:01:06"}


def run_dir(v, m, s):
    """The counted run under the campaign's validity rule as changed by amendment 1."""
    n = f"fx_T1B_{v}_{m}_s{s}"
    d = os.path.join(RUNS, n)
    if os.path.exists(os.path.join(d, "summary.txt")):
        return d
    for c in sorted(glob.glob(os.path.join(RUNS, "_failed", n + ".*"))):
        if rescuable(c, 300):
            os.system(f"python3 {HERE}/summarize_run.py '{c}' > '{c}/summary.txt'")
            return c
    return None


def flow_events(d, kind):
    out = []
    with open(glob.glob(os.path.join(d, "controller_*_flows.csv"))[0]) as fh:
        for x in csv.DictReader(fh):
            if x["event"] == kind:
                out.append((float(x["t"]), x["src"], x["dst"], x["proto"], x["sw"]))
    return out


rows, miss = [], []
for s in SEEDS:
    for v, _ in ATTACKS:
        for m in METHODS:
            d = run_dir(v, m, s)
            if d is None:
                miss.append(f"{v} {LABEL[m]} seed {s}")
                continue
            r = summary(d) or {}
            hb = flow_events(d, "host_block")
            secs = r.get("seconds") if num(r.get("seconds")) else 300.0
            rows.append(dict(attack=v, method=m, seed=s, dir=d, occ=r.get(OCC), harm=r.get("benign_harmed_pct"),
                             probe=r.get("probe_post_success_pct"), first_block=r.get("first_attack_block_s"),
                             attackers_blocked=len({(x[1], x[4]) for x in hb if x[1] in ATTACKER_MACS}),
                             benign_blocks=len({(x[1], x[4]) for x in hb if x[1] not in ATTACKER_MACS}),
                             deleted_per_min=round(len(flow_events(d, "delete")) / (secs / 60), 2),
                             benign_deleted_per_min=r.get("benign_deleted_per_min")))

COLS = ["attack", "method", "seed", "occ", "harm", "probe", "first_block", "attackers_blocked", "benign_blocks",
        "deleted_per_min", "benign_deleted_per_min"]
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


L = ["# Which features FEVER's detector needs: testbed results (Part B)", "",
     "docs/features_prereg.md, section 5. 300 s runs, T1B at benign scale 0.5, tree3, two attackers, tables of "
     "3,500 entries, seeds 4420-4422. FEVER's response with three detectors. Means over seeds; blocks are totals.",
     "",
     "| Attack | Detector | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker block (s) "
     "| Attacker blocks | Benign hosts blocked | Entries deleted/min | Benign entries deleted/min |",
     "|" + "---|" * 11]
for v, name in ATTACKS:
    for m in METHODS:
        rs = sel(v, m)
        L.append(f"| {name} | {LABEL[m]} | {len(rs)} | {f(mv(rs, 'occ'))} | {f(mv(rs, 'harm'), 3)} | "
                 f"{f(mv(rs, 'probe'), 1)} | {f(mv(rs, 'first_block'), 0)} | "
                 f"{sum(r['attackers_blocked'] for r in rs)} | {sum(r['benign_blocks'] for r in rs)} | "
                 f"{f(mv(rs, 'deleted_per_min'), 1)} | {f(mv(rs, 'benign_deleted_per_min'))} |")
a, b = mv(sel("A4", DDOS), "occ"), mv(sel("A4", FEVER), "occ")
L += ["", "## Hypothesis", ""]
if a is None or b is None:
    L.append("- T1: not decidable (runs missing).")
else:
    L.append(f"- T1: under Mimic, the DDoS-feature detector's mean attack occupancy {a:.2f} % against FEVER's "
             f"{b:.2f} % (at least 3 points above): {'supported' if a >= b + 3 else 'not supported'}.")
L += ["", "Reported beside it (not tested): every other detector and attack pair in the table."]
if miss:
    L += ["", "Missing runs: " + "; ".join(miss) + "."]
open(os.path.join(OUT, "report.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
