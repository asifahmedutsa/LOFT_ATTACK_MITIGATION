"""Light federated detectors, Part B (docs/light_prereg.md, section 4): measures of the 18 runs
lt_T1B_<A2|A4|E9P>_<method>_s<seed>, hypotheses T1 and T2. Writes results/testbed_light/runs.csv and
report.md.

    python3 testbed/analyze_light.py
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
OUT = os.path.join(RES, "testbed_light")
SEEDS = (4460, 4461, 4462)
ATTACKS = [("A2", "G2"), ("A4", "Mimic"), ("E9P", "Aware")]
LIGHT = "fever-light"
METHODS = [FEVER, LIGHT]
LABEL = {FEVER: "FEVER (300 trees)", LIGHT: "fever-light (XXS, 30 trees)"}
ATTACKER_MACS = {"00:00:00:00:01:05", "00:00:00:00:01:06"}


def run_dir(v, m, s):
    """The counted run under the campaign's validity rule as changed by amendment 1."""
    n = f"lt_T1B_{v}_{m}_s{s}"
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
            dm = re.search(r"decision_ms\s+mean (\S+), max (\S+)", open(os.path.join(d, "summary.txt")).read())
            rows.append(dict(attack=v, method=m, seed=s, dir=d, occ=r.get(OCC), harm=r.get("benign_harmed_pct"),
                             probe=r.get("probe_post_success_pct"), first_block=r.get("first_attack_block_s"),
                             attackers_blocked=len({(x[1], x[4]) for x in hb if x[1] in ATTACKER_MACS}),
                             benign_blocks=len({(x[1], x[4]) for x in hb if x[1] not in ATTACKER_MACS}),
                             deleted_per_min=round(len(flow_events(d, "delete")) / (secs / 60), 2),
                             benign_deleted_per_min=r.get("benign_deleted_per_min"), rss=r.get("ctrl_rss_mb"),
                             dec_mean=float(dm.group(1)) if dm else None, dec_max=float(dm.group(2)) if dm else None))

COLS = ["attack", "method", "seed", "occ", "harm", "probe", "first_block", "attackers_blocked", "benign_blocks",
        "deleted_per_min", "benign_deleted_per_min", "rss", "dec_mean", "dec_max"]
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


L = ["# Light federated detectors: testbed results (Part B)", "",
     "docs/light_prereg.md, section 4. 300 s runs, T1B at benign scale 0.5, tree3, two attackers, tables of "
     "3,500 entries, seeds 4460-4462. FEVER's response with FEVER's detector and with the light XXS detector. "
     "Means over seeds; blocks are totals.",
     "",
     "| Attack | Detector | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker block (s) "
     "| Attacker blocks | Benign hosts blocked | Entries deleted/min | Benign entries deleted/min "
     "| Controller memory (MB) | Decision ms (mean / max) |",
     "|" + "---|" * 13]
for v, name in ATTACKS:
    for m in METHODS:
        rs = sel(v, m)
        L.append(f"| {name} | {LABEL[m]} | {len(rs)} | {f(mv(rs, 'occ'))} | {f(mv(rs, 'harm'), 3)} | "
                 f"{f(mv(rs, 'probe'), 1)} | {f(mv(rs, 'first_block'), 0)} | "
                 f"{sum(r['attackers_blocked'] for r in rs)} | {sum(r['benign_blocks'] for r in rs)} | "
                 f"{f(mv(rs, 'deleted_per_min'), 1)} | {f(mv(rs, 'benign_deleted_per_min'))} | "
                 f"{f(mv(rs, 'rss'), 1)} | {f(mv(rs, 'dec_mean'), 1)} / {f(max([r['dec_max'] for r in rs if r['dec_max'] is not None], default=None), 0)} |")
L += ["", "## Hypotheses", ""]
t1 = []
for v, name in ATTACKS:
    a, b = mv(sel(v, LIGHT), "occ"), mv(sel(v, FEVER), "occ")
    if a is None or b is None:
        t1.append(None)
        L.append(f"- T1, {name}: not decidable (runs missing).")
        continue
    t1.append(abs(a - b) <= 2)
    L.append(f"- T1, {name}: fever-light's mean attack occupancy {a:.2f} % against FEVER's {b:.2f} % "
             f"(within 2 points): {'yes' if t1[-1] else 'no'}.")
L.append(f"- T1: {'supported' if all(x is True for x in t1) else 'not decidable' if None in t1 else 'not supported'}.")
lr, fr = [r for r in rows if r["method"] == LIGHT], [r for r in rows if r["method"] == FEVER]
hl, hf, bb = mv(lr, "harm"), mv(fr, "harm"), sum(r["benign_blocks"] for r in lr)
if hl is None or hf is None:
    L.append("- T2: not decidable (runs missing).")
else:
    L.append(f"- T2: fever-light blocked {bb} benign hosts; mean harm {hl:.3f} % against FEVER's {hf:.3f} % "
             f"(no benign block and at most FEVER's + 0.05): "
             f"{'supported' if bb == 0 and hl <= hf + 0.05 else 'not supported'}.")
L += ["", "Reported beside them (not tested): every other measure in the table."]
if miss:
    L += ["", "Missing runs: " + "; ".join(miss) + "."]
open(os.path.join(OUT, "report.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
