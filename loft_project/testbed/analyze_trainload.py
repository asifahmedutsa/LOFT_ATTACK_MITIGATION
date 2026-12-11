"""Training during an attack (testbed/campaign_trainload.sh, campaign_trainpin.sh,
campaign_cpuload.sh): measures of the runs
tl<A|B|C|D|E>_T1B_<A4|E9P>_fever-sa8_s<seed> and of the trainings that ran beside them. Decision rule, fixed
before the runs, for each of tlB (training at normal priority) and tlC (training at nice 19) against tlA (no
training), and of tlD (normal priority, confined to core 3 by taskset; rule committed before its
runs) and of tlE (a busy loop on core 3 instead of the training, a control; rule committed before its
runs) against the same tlA: R1 mean attack occupancy within 2 points for Mimic and for Aware; R2 mean time to the first
attacker block at most 10 s later for Mimic and for Aware; R3 no benign host blocked. Writes
results/trainload/runs.csv and report.md.

    python3 testbed/analyze_trainload.py
"""
import csv
import json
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
OUT = os.path.join(RES, "trainload")
SEEDS = (4480, 4481, 4482)
ATTACKS = [("A4", "Mimic"), ("E9P", "Aware")]
CONDS = ["tlA", "tlB", "tlC", "tlD", "tlE"]
LABEL = {"tlA": "no training", "tlB": "training, normal priority", "tlC": "training, nice 19",
         "tlD": "training on one core", "tlE": "busy loop on one core (control)"}
ATTACKER_MACS = {"00:00:00:00:01:05", "00:00:00:00:01:06"}
REF_SHA = "4527bf841d426f78dea6c8144e4bb1b2277ea25543b4364ca125952de66179c6"   # fever-sa8 (results/fevsa/n3_q8)


def run_dir(v, c, s):
    """The counted run under the campaign's validity rule as changed by amendment 1."""
    n = f"{c}_T1B_{v}_fever-sa8_s{s}"
    d = os.path.join(RUNS, n)
    if os.path.exists(os.path.join(d, "summary.txt")):
        return d
    for x in sorted(glob.glob(os.path.join(RUNS, "_failed", n + ".*"))):
        if rescuable(x, 300):
            os.system(f"python3 {HERE}/summarize_run.py '{x}' > '{x}/summary.txt'")
            return x
    return None


def training(v, c, s):
    """The last training started beside this run: finished, seconds, same trees as fever-sa8."""
    logs = sorted(glob.glob(os.path.join(OUT, "train", f"{c}_T1B_{v}_fever-sa8_s{s}.*_log.json")))
    if not logs:
        return None
    lg = json.load(open(logs[-1]))
    return dict(trees=lg["trees"], seconds=lg["seconds"], same=lg["model_sha256"] == REF_SHA,
                exits=lg["exit_codes"])


def flow_events(d, kind):
    out = []
    with open(glob.glob(os.path.join(d, "controller_*_flows.csv"))[0]) as fh:
        for x in csv.DictReader(fh):
            if x["event"] == kind:
                out.append((float(x["t"]), x["src"], x["dst"], x["proto"], x["sw"]))
    return out


def controller_load(d):
    """Controller event backlog (mean over its 1 s samples), the number of samples and the peak table size."""
    with open(os.path.join(d, "controller_T1B.csv")) as fh:
        xs = list(csv.DictReader(fh))
    return dict(backlog=mean(float(x["event_backlog"]) for x in xs), samples=len(xs),
                peak_entries=max(int(x["entries"]) for x in xs))


rows, miss = [], []
for s in SEEDS:
    for v, _ in ATTACKS:
        for m in CONDS:
            d = run_dir(v, m, s)
            if d is None:
                miss.append(f"{v} {LABEL[m]} seed {s}")
                continue
            r = summary(d) or {}
            hb = flow_events(d, "host_block")
            secs = r.get("seconds") if num(r.get("seconds")) else 300.0
            dm = re.search(r"decision_ms\s+mean (\S+), max (\S+)", open(os.path.join(d, "summary.txt")).read())
            rows.append(dict(attack=v, method=m, seed=s, train=training(v, m, s), dir=d, occ=r.get(OCC), harm=r.get("benign_harmed_pct"),
                             probe=r.get("probe_post_success_pct"), first_block=r.get("first_attack_block_s"),
                             attackers_blocked=len({(x[1], x[4]) for x in hb if x[1] in ATTACKER_MACS}),
                             benign_blocks=len({(x[1], x[4]) for x in hb if x[1] not in ATTACKER_MACS}),
                             deleted_per_min=round(len(flow_events(d, "delete")) / (secs / 60), 2),
                             benign_deleted_per_min=r.get("benign_deleted_per_min"), rss=r.get("ctrl_rss_mb"),
                             dec_mean=float(dm.group(1)) if dm else None, dec_max=float(dm.group(2)) if dm else None,
                             **controller_load(d), probe_pre=r.get("probe_pre_success_pct")))

COLS = ["attack", "method", "seed", "occ", "harm", "probe", "first_block", "attackers_blocked", "benign_blocks",
        "deleted_per_min", "rss", "dec_mean", "dec_max", "backlog", "samples", "peak_entries", "probe_pre"]
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "runs.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(COLS + ["train_seconds", "train_same_trees", "run"])
    for r in rows:
        t = r["train"] or {}
        w.writerow([r[k] for k in COLS] + [t.get("seconds"), t.get("same"), os.path.basename(r["dir"])])


def sel(v, m):
    return [r for r in rows if r["attack"] == v and r["method"] == m]


def mv(rs, k):
    x = [float(r[k]) for r in rs if r[k] is not None and (num(r[k]) or isinstance(r[k], (int, float)))]
    return mean(x) if x else None


def f(x, d=2):
    return "–" if x is None else f"{x:.{d}f}"


L = ["# Training during an attack: testbed results", "",
     "testbed/campaign_trainload.sh. 300 s runs, T1B at benign scale 0.5, tree3, two attackers, tables of 3,500 "
     "entries, seeds 4480-4482, FEVER with the secure-mode detector (fever-sa8). In tlB and tlC a hardened secure "
     "training (3 controllers, 8-bit, 300 trees) ran on the same machine during the attack, at normal priority "
     "and at nice 19; in tlD at normal priority confined to one core (taskset -c 3); in tlE a busy loop on that core and no training, a control. Everything shares one 4-core machine, so this is a worst case. Means over seeds; blocks "
     "are totals.", "",
     "| Attack | Condition | Runs | Attack occupancy % | Harm % | New-connection success % | First attacker block (s, runs with a block) "
     "| Attacker blocks | Benign hosts blocked | Controller memory (MB) | Decision ms (mean / max) | Training (s) |",
     "|" + "---|" * 12]
for v, name in ATTACKS:
    for m in CONDS:
        rs = sel(v, m)
        ts = [r["train"]["seconds"] for r in rs if r["train"]]
        L.append(f"| {name} | {LABEL[m]} | {len(rs)} | {f(mv(rs, 'occ'))} | {f(mv(rs, 'harm'), 3)} | "
                 f"{f(mv(rs, 'probe'), 1)} | {f(mv(rs, 'first_block'), 0)} | "
                 f"{sum(r['attackers_blocked'] for r in rs)} | {sum(r['benign_blocks'] for r in rs)} | "
                 f"{f(mv(rs, 'rss'), 1)} | {f(mv(rs, 'dec_mean'), 1)} / "
                 f"{f(max([r['dec_max'] for r in rs if r['dec_max'] is not None], default=None), 0)} | "
                 f"{f(mean(ts), 0) if ts else '–'} |")
L += ["", "## Controller load", "",
      "| Attack | Condition | Event backlog (mean) | Controller samples (one per second when on time) | "
      "Peak entries counted by the controller | New-connection success before the attack % |", "|" + "---|" * 6]
for v, name in ATTACKS:
    for m in CONDS:
        rs = sel(v, m)
        L.append(f"| {name} | {LABEL[m]} | {f(mv(rs, 'backlog'), 0)} | {f(mv(rs, 'samples'), 0)} | "
                 f"{f(mv(rs, 'peak_entries'), 0)} | {f(mv(rs, 'probe_pre'), 1)} |")
tr = [r["train"] for r in rows if r["train"]]
L += ["", f"Trainings beside the runs: {len(tr)}; finished all 300 trees: {sum(t['trees'] == 300 for t in tr)}; "
      f"same trees as fever-sa8: {sum(t['same'] for t in tr)} (alone: 439 s).", "",
      "## Decision rule (fixed before the runs)", ""]
for m in ("tlB", "tlC", "tlD", "tlE"):
    ok = []
    for v, name in ATTACKS:
        rs, rb = sel(v, m), sel(v, "tlA")
        if len(rs) < len(SEEDS) or len(rb) < len(SEEDS):
            ok.append(None)
            L.append(f"- {LABEL[m]}, {name}: not decidable (runs missing).")
            continue
        a, b = mv(rs, "occ"), mv(rb, "occ")
        r1 = abs(a - b) <= 2
        L.append(f"- R1, {LABEL[m]}, {name}: occupancy {a:.2f} % against {b:.2f} % (within 2 points): "
                 f"{'yes' if r1 else 'no'}.")
        # a run in which no attacker was blocked within the run has no first block, so it is later than any
        never = sum(r["first_block"] is None for r in rs) + sum(r["first_block"] is None for r in rb)
        fa, fb = mv(rs, "first_block"), mv(rb, "first_block")
        r2 = never == 0 and fa - fb <= 10
        L.append(f"- R2, {LABEL[m]}, {name}: first block {f(fa, 0)} s against {f(fb, 0)} s"
                 + (f", no attacker blocked in {never} of {len(rs)} runs" if never else "")
                 + f" (at most 10 s later): {'yes' if r2 else 'no'}.")
        ok += [r1, r2]
    bb = sum(r["benign_blocks"] for r in rows if r["method"] == m)
    ok.append(bb == 0)
    L.append(f"- R3, {LABEL[m]}: {bb} benign hosts blocked: {'yes' if bb == 0 else 'no'}.")
    L.append(f"- {LABEL[m]}: {'does not weaken the defence' if all(x is True for x in ok) else 'not decidable' if None in ok else 'weakens the defence'}.")
if miss:
    L += ["", "Missing runs: " + "; ".join(miss) + "."]
open(os.path.join(OUT, "report.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
