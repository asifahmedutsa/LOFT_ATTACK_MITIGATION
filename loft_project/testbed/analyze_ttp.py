"""Time-to-protection study, testbed parts (docs/ttp_prereg.md, sections 3 and 4): measures of the 18 runs
tp_T1B_A4_<method>_s<seed>, hypotheses T1-T3.
Writes results/testbed_ttp/runs.csv and report.md.

    python3 testbed/analyze_ttp.py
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
OUT = os.path.join(RES, "testbed_ttp")
SEEDS = (4450, 4451, 4452)
MODELS = ["M0", "M30", "M60", "M120", "Mfull"]
METHODS = [f"fever-ttp-{m}" for m in MODELS] + ["fever-ttp-swap"]
LABEL = {**{f"fever-ttp-{m}": m for m in MODELS}, "fever-ttp-swap": "M0, M60 loaded at 100 s"}
ATTACKER_MACS = {"00:00:00:00:01:05", "00:00:00:00:01:06"}
ATTACK_START, CAP = 50.0, 3500


def run_dir(m, s):
    """The counted run under the campaign's validity rule as changed by amendment 1."""
    n = f"tp_T1B_A4_{m}_s{s}"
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


def window_occ(d, lo, hi):
    """Attack entries over the capacity, averaged over the polls in [lo, hi) and the switches."""
    vals = []
    for f in sorted(glob.glob(os.path.join(d, "switch_*_s*_macs.csv"))):
        per = {}
        with open(f) as fh:
            for x in csv.DictReader(fh):
                t = float(x["t"])
                if lo <= t < hi:
                    per.setdefault(t, 0)
                    if x["mac"] in ATTACKER_MACS:
                        per[t] += int(x["entries"])
        vals += [100 * v / CAP for v in per.values()]
    return round(mean(vals), 2) if vals else None


rows, miss = [], []
for s in SEEDS:
    for m in METHODS:
        d = run_dir(m, s)
        if d is None:
            miss.append(f"{LABEL[m]} seed {s}")
            continue
        r = summary(d) or {}
        hb = flow_events(d, "host_block")
        att = sorted(x[0] for x in hb if x[1] in ATTACKER_MACS)
        loads = flow_events(d, "model_load")          # (t, cfile, load ms, ...)
        load_t = min((x[0] for x in loads), default=None)
        secs = r.get("seconds") if num(r.get("seconds")) else 300.0
        rows.append(dict(method=m, seed=s, dir=d, occ=r.get(OCC), harm=r.get("benign_harmed_pct"),
                         probe=r.get("probe_post_success_pct"), first_block=r.get("first_attack_block_s"),
                         first_block_abs=att[0] if att else None,
                         attackers_blocked=len({(x[1], x[4]) for x in hb if x[1] in ATTACKER_MACS}),
                         benign_blocks=len({(x[1], x[4]) for x in hb if x[1] not in ATTACKER_MACS}),
                         deleted_per_min=round(len(flow_events(d, "delete")) / (secs / 60), 2),
                         benign_deleted_per_min=r.get("benign_deleted_per_min"),
                         load_t=load_t, load_ms=max((float(x[2]) for x in loads), default=None),
                         loads=len(loads), occ_50_100=window_occ(d, ATTACK_START, 100.0),
                         occ_100_300=window_occ(d, 100.0, 300.0)))

COLS = ["method", "seed", "occ", "harm", "probe", "first_block", "first_block_abs", "attackers_blocked",
        "benign_blocks", "deleted_per_min", "benign_deleted_per_min", "load_t", "load_ms", "loads",
        "occ_50_100", "occ_100_300"]
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "runs.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(COLS + ["run"])
    for r in rows:
        w.writerow([r[k] for k in COLS] + [os.path.basename(r["dir"])])


def sel(m):
    return [r for r in rows if r["method"] == m]


def mv(rs, k):
    x = [float(r[k]) for r in rs if r[k] is not None and (num(r[k]) or isinstance(r[k], (int, float)))]
    return mean(x) if x else None


def f(x, d=2):
    return "–" if x is None else f"{x:.{d}f}"


L = ["# Time to protection: testbed results", "",
     "docs/ttp_prereg.md, sections 3 and 4. Mimic, 300 s runs, T1B at benign scale 0.5, tree3, two attackers, "
     "tables of 3,500 entries, attack from 50 s, seeds 4450-4452. FEVER's response with each detector. Means "
     "over seeds; blocks are totals. First attacker block: seconds after the attack starts. The two occupancy windows "
     "come from the per-switch MAC logs (over 50-300 s they give 4.69 % where the summary's measure gives 4.53 % "
     "on pz_T1B_A4_fever-fl-ll_s4430).", "",
     "| Detector | Runs | Attack occupancy % | Occupancy 50-100 s % | Occupancy 100-300 s % | Harm % | "
     "New-connection success % | First attacker block (s) | Attacker blocks | Benign hosts blocked | "
     "Entries deleted/min | Benign entries deleted/min |",
     "|" + "---|" * 12]
for m in METHODS:
    rs = sel(m)
    L.append(f"| {LABEL[m]} | {len(rs)} | {f(mv(rs, 'occ'))} | {f(mv(rs, 'occ_50_100'))} | "
             f"{f(mv(rs, 'occ_100_300'))} | {f(mv(rs, 'harm'), 3)} | {f(mv(rs, 'probe'), 1)} | "
             f"{f(mv(rs, 'first_block'), 0)} | {sum(r['attackers_blocked'] for r in rs)} | "
             f"{sum(r['benign_blocks'] for r in rs)} | {f(mv(rs, 'deleted_per_min'), 1)} | "
             f"{f(mv(rs, 'benign_deleted_per_min'))} |")
o = {m: mv(sel(f"fever-ttp-{m}"), "occ") for m in MODELS}
L += ["", "## Hypotheses", ""]
if o["M0"] is None or o["Mfull"] is None:
    L.append("- T1: not decidable (runs missing).")
else:
    L.append(f"- T1: M0's mean Mimic occupancy {o['M0']:.2f} % against Mfull's {o['Mfull']:.2f} % (at least 3 points "
             f"above): {'supported' if o['M0'] >= o['Mfull'] + 3 else 'not supported'}.")
if o["M60"] is None or o["Mfull"] is None:
    L.append("- T2: not decidable (runs missing).")
else:
    L.append(f"- T2: M60's mean Mimic occupancy {o['M60']:.2f} % against Mfull's {o['Mfull']:.2f} % (within 2 "
             f"points): {'supported' if abs(o['M60'] - o['Mfull']) <= 2 else 'not supported'}.")
sw = sel("fever-ttp-swap")
if len(sw) < len(SEEDS) or any(r["load_t"] is None for r in sw):
    L.append(f"- T3: not decidable ({len(sw)} of {len(SEEDS)} runs, loads logged in "
             f"{sum(r['load_t'] is not None for r in sw)}).")
else:
    gaps = [None if r["first_block_abs"] is None else r["first_block_abs"] - r["load_t"] for r in sw]
    ok = all(g is not None and g <= 60 for g in gaps)
    L.append("- T3: first attacker block after the load, per run: "
             + ", ".join("none" if g is None else f"{g:.1f} s" for g in gaps)
             + f" (each within 60 s): {'supported' if ok else 'not supported'}.")
    L.append(f"  Load at {', '.join(f'{r['load_t']:.1f}' for r in sw)} s; load time at most "
             f"{max(r['load_ms'] for r in sw):.0f} ms per switch.")
L += ["", "The other measures are reported beside them, not tested."]
if miss:
    L += ["", "Missing runs: " + "; ".join(miss) + "."]
open(os.path.join(OUT, "report.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
