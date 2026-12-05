"""Baseline gaps study (docs/baselines_pf_prereg.md): Part C (reproduction in DMS-BTT's setting, R1),
the FEVER check, and Part D (P1-P3: FEVER against the six -pf baselines, as H1-H3 of the final
campaign: one-sided exact sign tests over seed-paired runs, a tie counts against FEVER, Holm over the
18 tests, and a hypothesis is supported only if no single attack contradicts it by more than 0.1 point
of harm, 2 points of occupancy or 5 points of probe success). FEVER's runs are the final campaign's.
Writes results/testbed_baselines_pf/runs.csv, tests.csv and report.md.

    python3 testbed/analyze_pf.py
"""
import csv
import glob
import os
from statistics import mean

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "analyze_final.py")
_code = open(SRC).read()
exec(compile(_code[:_code.index("\ndef collect")], SRC, "exec"))   # summary, num, OCC, sign_p, holm, rescuable

OUT = os.path.join(HERE, "..", "results", "testbed_baselines_pf")
PF = ["ftmaster-pf", "ftop-pf", "ftodefender-pf", "flora-pf", "dms-btt-pf", "rdefender-pf"]
CAMP = {"ftmaster-pf": "ftmaster", "ftop-pf": "ftop", "ftodefender-pf": "ftodefender", "flora-pf": "flora",
        "dms-btt-pf": "dms-btt-h1", "rdefender-pf": "rdefender"}
ATT = ["A2", "A5", "A7", "A4", "E9P"]
NM = {"A2": "G2", "A5": "Spoof", "A7": "Pulse", "A4": "Mimic", "E9P": "Aware"}
SEEDS = [4160, 4161, 4162]
PAPER = {"none": (60.43, 15.0), "ftop-pf": (19.82, 10.0), "dms-btt-pf": (5.25, 5.0)}   # Table 6; R1 tolerance
KEYS = ["benign_harmed_pct", OCC, "probe_post_success_pct", "first_attack_block_s", "benign_deleted_per_min",
        "attack_share_avg_pct_s11"]


def run_dir(name, dur):
    d = os.path.join(RUNS, name)
    if os.path.exists(os.path.join(d, "summary.txt")):
        return d
    for c in sorted(glob.glob(os.path.join(RUNS, "_failed", name + ".*"))):
        if rescuable(c, dur):
            os.system(f"python3 {HERE}/summarize_run.py '{c}' > '{c}/summary.txt'")
            return c
    return None


def get(name, dur=300):
    d = run_dir(name, dur)
    return (d, summary(d, dur) or {}) if d else (None, None)


def val(r, k):
    v = r.get(k) if r else None
    return float(v) if v is not None and num(v) else None


rows, miss = [], []
# Part C
for m in ("none", "ftop-pf", "dms-btt-pf"):
    for s in (4440, 4441, 4442):
        d, r = get(f"pfc_T1B_A2_{m}_s{s}", 600)
        if d is None:
            miss.append(f"Part C {m} seed {s}")
            continue
        row = dict(part="C", attack="A2", method=m, seed=s, run=os.path.basename(d),
                   **{k: val(r, k) for k in KEYS})
        # The dumbbell has one monitored switch, logged by the controller itself, so its Pa
        # column carries no switch suffix.
        if row["attack_share_avg_pct_s11"] is None:
            row["attack_share_avg_pct_s11"] = val(r, "attack_share_avg_pct")
        rows.append(row)
# FEVER check
chk = {}
for v in ("A2", "A4"):
    d, r = get(f"pfk_T1B_{v}_fever-fl-ll_s4160")
    _, c = get(f"fin_T1B_{v}_fever-fl-ll_s4160")
    chk[v] = (val(r, OCC), val(c, OCC))
    if d is None:
        miss.append(f"FEVER check {v}")
    else:
        rows.append(dict(part="check", attack=v, method="fever-fl-ll", seed=4160, run=os.path.basename(d),
                         **{k: val(r, k) for k in KEYS}))
# Part D, and FEVER's and each campaign baseline's runs on the same seeds
for s in SEEDS:
    for v in ATT:
        for m in PF + [FEVER] + list(CAMP.values()):
            tag = "pfd" if m in PF else "fin"
            d, r = get(f"{tag}_T1B_{v}_{m}_s{s}")
            if d is None:
                if m in PF:
                    miss.append(f"Part D {NM[v]} {m} seed {s}")
                continue
            rows.append(dict(part="D" if m in PF else "campaign", attack=v, method=m, seed=s,
                             run=os.path.basename(d), **{k: val(r, k) for k in KEYS}))

os.makedirs(OUT, exist_ok=True)
cols = ["part", "attack", "method", "seed"] + KEYS + ["run"]
with open(os.path.join(OUT, "runs.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(cols)
    for r in rows:
        w.writerow([r[c] for c in cols])


def pick(part, v, m, s, k):
    for r in rows:
        if r["part"] == part and r["attack"] == v and r["method"] == m and r["seed"] == s:
            return r[k]
    return None


def mv(part, v, m, k, seeds):
    x = [pick(part, v, m, s, k) for s in seeds]
    x = [a for a in x if a is not None]
    return mean(x) if x else None


MARGIN = {"benign_harmed_pct": 0.1, OCC: 2.0, "probe_post_success_pct": 5.0}
tests = []
for h, key in (("P1", "benign_harmed_pct"), ("P2", OCC), ("P3", "probe_post_success_pct")):
    for m in PF:
        pr = [(v, s, pick("campaign", v, FEVER, s, key), pick("D", v, m, s, key)) for v in ATT for s in SEEDS]
        pr = [p for p in pr if p[2] is not None and p[3] is not None]
        win = [f > c - 5.0 if key == "probe_post_success_pct" else f < c for _, _, f, c in pr]
        contra = []
        for v in ATT:
            ps = [p for p in pr if p[0] == v]
            if ps:
                fm, cm = mean(p[2] for p in ps), mean(p[3] for p in ps)
                if ((cm - fm) if key == "probe_post_success_pct" else (fm - cm)) > MARGIN[key]:
                    contra.append(NM[v])
        tests.append(dict(hypothesis=h, measure=key, comparator=m, n=len(pr), wins=sum(win),
                          fever_mean=mean(p[2] for p in pr) if pr else None,
                          comp_mean=mean(p[3] for p in pr) if pr else None,
                          p=sign_p(sum(win), len(pr)), contradicting=", ".join(contra)))
for t, a in zip(tests, holm([t["p"] for t in tests])):
    t["p_holm"] = a
    t["supported"] = a < 0.05 and not t["contradicting"]
with open(os.path.join(OUT, "tests.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(tests[0]))
    w.writeheader()
    w.writerows(tests)


def f(x, d=2):
    return "-" if x is None else f"{x:.{d}f}"


L = ["# Closing the gaps in the baseline reimplementations: testbed results", "",
     "docs/baselines_pf_prereg.md. Means over seeds. Percent unless stated.", "",
     "## Part C: reproduction in DMS-BTT's setting", "",
     "Dumbbell, bigFlows at 300 packets/s per benign host, tables of 3,500, 600 s runs, G2, seeds 4440-4442. "
     "Pa: the attack entries' share of the monitored switch's table, averaged over the run "
     "(attack_share_avg_pct_s11).", "",
     "| Method | Runs | Pa (ours) | Pa (DMS-BTT, Table 6) | Within | R1 |", "|---|---|---|---|---|---|"]
for m, (paper, tol) in PAPER.items():
    x = [pick("C", "A2", m, s, "attack_share_avg_pct_s11") for s in (4440, 4441, 4442)]
    x = [a for a in x if a is not None]
    a = mean(x) if x else None
    ok = a is not None and abs(a - paper) <= tol
    L.append(f"| {m} | {len(x)} | {f(a)} | {paper:.2f} | {tol:.0f} points | "
             f"{'reproduced' if ok else ('not decidable' if a is None else 'not reproduced')} |")
L += ["", "## FEVER check", ""]
for v, (a, b) in chk.items():
    ok = a is not None and b is not None and abs(a - b) <= 1.0
    L.append(f"- {NM[v]}, seed 4160: occupancy {f(a)} % now, {f(b)} % in the final campaign: "
             f"{'within 1 point' if ok else 'NOT within 1 point'}.")
L += ["", "## Part D: FEVER against the paper-faithful baselines (P1-P3)", "",
      "| Hypothesis | Comparator | Pairs | Wins | FEVER mean | Comparator mean | p (Holm) | Contradicting attacks | "
      "Supported |", "|---|---|---|---|---|---|---|---|---|"]
for t in tests:
    L.append(f"| {t['hypothesis']} | {t['comparator']} | {t['n']} | {t['wins']} | {f(t['fever_mean'], 3)} | "
             f"{f(t['comp_mean'], 3)} | {t['p_holm']:.4f} | {t['contradicting'] or '-'} | "
             f"{'yes' if t['supported'] else 'no'} |")
L += ["", "## Per attack: each -pf version beside its campaign version and FEVER (reported, not tested)", "",
      "| Attack | Baseline | Occupancy: -pf / campaign | Harm: -pf / campaign | New-connection success: -pf / "
      "campaign | Benign deleted per min: -pf / campaign |", "|---|---|---|---|---|---|"]
for v in ATT:
    L.append(f"| {NM[v]} | FEVER | {f(mv('campaign', v, FEVER, OCC, SEEDS))} | "
             f"{f(mv('campaign', v, FEVER, 'benign_harmed_pct', SEEDS), 3)} | "
             f"{f(mv('campaign', v, FEVER, 'probe_post_success_pct', SEEDS), 1)} | "
             f"{f(mv('campaign', v, FEVER, 'benign_deleted_per_min', SEEDS))} |")
    for m in PF:
        c = CAMP[m]
        L.append(f"| {NM[v]} | {m} | {f(mv('D', v, m, OCC, SEEDS))} / {f(mv('campaign', v, c, OCC, SEEDS))} | "
                 f"{f(mv('D', v, m, 'benign_harmed_pct', SEEDS), 3)} / "
                 f"{f(mv('campaign', v, c, 'benign_harmed_pct', SEEDS), 3)} | "
                 f"{f(mv('D', v, m, 'probe_post_success_pct', SEEDS), 1)} / "
                 f"{f(mv('campaign', v, c, 'probe_post_success_pct', SEEDS), 1)} | "
                 f"{f(mv('D', v, m, 'benign_deleted_per_min', SEEDS))} / "
                 f"{f(mv('campaign', v, c, 'benign_deleted_per_min', SEEDS))} |")
if miss:
    L += ["", "Missing runs: " + "; ".join(miss) + "."]
open(os.path.join(OUT, "report.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
