"""Keep-alive block condition (docs/keepalive_prereg.md, sections 6-7): measures of the 84 runs
ka_T1B_<traffic>_<method>_s<seed>, pass rules K1 (crowds) and K2 (attacks), and what section 7 reports
beside them. Writes results/testbed_keepalive/runs.csv and report.md.

    python3 testbed/analyze_keepalive.py
"""
import csv
import glob
import json
import os
import re
from statistics import mean

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "analyze_final.py")
_code = open(SRC).read()
exec(compile(_code[:_code.index("\ndef sign_p")], SRC, "exec"))   # RUNS, summary, num, FEVER, OCC
exec(compile(_code[_code.index("\ndef suspended"):_code.index("\ndef collect")], SRC, "exec"))   # rescuable
F2 = os.path.join(HERE, "analyze_flash2.py")
_code = open(F2).read()
CAP = 2000                               # crowd runs; rule() reads it
CROWD_MAC = "00:00:00:00:01:03"          # d1h3 (testbed/traffic_driver.py CROWD_HOST)
VOL_X = json.load(open(os.path.join(HERE, "..", "results", "v21", "exported", "ens_config_fl_ll.json")))[
    "block"]["vol_x"]["T1B"]
exec(compile(_code[_code.index("\ndef entries"):_code.index("\nrows, miss")], F2, "exec"))  # entries, blocks, crowds, rule

RES = os.path.join(HERE, "..", "results")
OUT = os.path.join(RES, "testbed_keepalive")
SEEDS = (4300, 4301, 4302)
KA = "fever-fl-ll-ka"
CROWDS = [("F2", "F2"), ("F2H", "F2H"), ("F2R", "RH")]
CROWD_M = ["none", FEVER, KA, "ftop"]
ATTACKS = [("A2", "G2"), ("A5", "Spoof"), ("A7", "Pulse"), ("A4", "Mimic"), ("E9P", "Aware"), ("A6", "Slow"),
           ("EVX", "EVX"), ("DIL", "DIL")]
ATT_M = [FEVER, KA]
LABEL = {"none": "No defense", FEVER: "FEVER", KA: "FEVER-K", "ftop": "FTOP"}
ATTACKER_MACS = {"00:00:00:00:01:05", "00:00:00:00:01:06"}


def run_dir(v, m, s, cap):
    """The counted run under the campaign's validity rule as changed by amendment 1."""
    n = f"ka_T1B_{v}_{m}_s{s}"
    d = os.path.join(RUNS, n)
    if os.path.exists(os.path.join(d, "summary.txt")):
        return d
    for c in sorted(glob.glob(os.path.join(RUNS, "_failed", n + ".*"))):
        if rescuable(c, 300):
            os.system(f"python3 {HERE}/summarize_run.py '{c}' --capacity {cap} > '{c}/summary.txt'")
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


rows, miss = [], []
for s in SEEDS:
    for v, name in CROWDS:
        for m in CROWD_M:
            d = run_dir(v, m, s, CAP)
            if d is None:
                miss.append(f"{name} {LABEL[m]} seed {s}")
                continue
            r = summary(d, window=False) or {}
            hb = [x for x in flow_events(d, "host_block")]
            rows.append(dict(part="crowd", traffic=name, method=m, seed=s, dir=d,
                             harm=r.get("benign_harmed_pct"), occ=None,
                             benign_blocks=len({(x[1], x[4]) for x in hb}),
                             crowd_blocked=int(any(x[1] == CROWD_MAC for x in hb)),
                             first_block=min((x[0] for x in hb), default=None),
                             k_at_block=";".join(x[2] for x in hb if x[2]),
                             crowd_mode_polls=len(flow_events(d, "crowd_host")),
                             crowd_mode_hosts=len({(x[1], x[4]) for x in flow_events(d, "crowd_host")}),
                             deleted_per_min=r.get("benign_deleted_per_min"),
                             probe=r.get("probe_post_success_pct")))
    for v, name in ATTACKS:
        for m in ATT_M:
            d = run_dir(v, m, s, 3500)
            if d is None:
                miss.append(f"{name} {LABEL[m]} seed {s}")
                continue
            r = summary(d) or {}
            hb = flow_events(d, "host_block")
            ch = flow_events(d, "crowd_host")
            rows.append(dict(part="attack", traffic=name, method=m, seed=s, dir=d,
                             harm=r.get("benign_harmed_pct"), occ=r.get(OCC),
                             benign_blocks=len({(x[1], x[4]) for x in hb if x[1] not in ATTACKER_MACS}),
                             crowd_blocked=None,
                             first_block=r.get("first_attack_block_s"),
                             k_at_block=";".join(x[2] for x in hb if x[2]),
                             crowd_mode_polls=len(ch),
                             crowd_mode_hosts=len({(x[1], x[4]) for x in ch}),
                             deleted_per_min=r.get("benign_deleted_per_min"),
                             probe=r.get("probe_post_success_pct")))

COLS = ["part", "traffic", "method", "seed", "harm", "occ", "benign_blocks", "crowd_blocked", "first_block",
        "k_at_block", "crowd_mode_polls", "crowd_mode_hosts", "deleted_per_min", "probe"]
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "runs.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(COLS + ["run"])
    for r in rows:
        w.writerow([r[k] for k in COLS] + [os.path.basename(r["dir"])])


def sel(part, traffic, m):
    return [r for r in rows if r["part"] == part and r["traffic"] == traffic and r["method"] == m]


def mv(rs, k):
    x = [float(r[k]) for r in rs if num(r[k]) or isinstance(r[k], int)]
    return mean(x) if x else None


def f(x, d=2):
    return "–" if x is None else f"{x:.{d}f}"


L = ["# Keep-alive block condition: testbed results", "",
     "docs/keepalive_prereg.md, sections 6-7. 300 s runs, T1B at benign scale 0.5, tree3, seeds 4300-4302. "
     "Means over seeds.", "",
     "## Crowds (tables of 2,000 entries)", "",
     "| Crowd | Method | Runs | Harm % | Runs with a benign block | Benign hosts blocked | Hosts in crowd mode | "
     "Benign deletes/min | New-connection success % |", "|" + "---|" * 9]
for _, name in CROWDS:
    for m in CROWD_M:
        rs = sel("crowd", name, m)
        L.append(f"| {name} | {LABEL[m]} | {len(rs)} | {f(mv(rs, 'harm'), 3)} | "
                 f"{sum(r['benign_blocks'] > 0 for r in rs)} | {sum(r['benign_blocks'] for r in rs)} | "
                 f"{sum(r['crowd_mode_hosts'] for r in rs)} | {f(mv(rs, 'deleted_per_min'))} | {f(mv(rs, 'probe'), 1)} |")

k1_runs = [r for r in rows if r["part"] == "crowd" and r["method"] == KA]
k1a = all(r["benign_blocks"] == 0 for r in k1_runs) and len(k1_runs) == 9
k1b = []
for _, name in CROWDS:
    a, b = mv(sel("crowd", name, KA), "harm"), mv(sel("crowd", name, "none"), "harm")
    k1b.append((name, a, b, a is not None and b is not None and a <= b + 1.0))
k1 = k1a and all(x[3] for x in k1b)
L += ["", "## K1", "",
      f"- FEVER-K blocked no benign host in its {len(k1_runs)} crowd runs (9 planned): {'yes' if k1a else 'no'}."]
for name, a, b, ok in k1b:
    L.append(f"- {name}: FEVER-K's mean harm {f(a, 3)} % against no defense's {f(b, 3)} % "
             f"(at most 1.0 point above): {'pass' if ok else 'fail'}.")
L.append(f"- K1: {'pass' if k1 else 'fail'}.")

L += ["", "## Attacks (tables of 3,500 entries)", "",
      "| Attack | Method | Runs | Attack occupancy % | Harm % | First attacker block (s) | Benign hosts blocked | "
      "Hosts in crowd mode | K_h at blocks | Benign deletes/min |", "|" + "---|" * 10]
k2 = []
for _, name in ATTACKS:
    for m in ATT_M:
        rs = sel("attack", name, m)
        L.append(f"| {name} | {LABEL[m]} | {len(rs)} | {f(mv(rs, 'occ'))} | {f(mv(rs, 'harm'), 3)} | "
                 f"{f(mv(rs, 'first_block'), 0)} | {sum(r['benign_blocks'] for r in rs)} | "
                 f"{sum(r['crowd_mode_hosts'] for r in rs)} | "
                 f"{' '.join(r['k_at_block'] for r in rs if r['k_at_block']) or '–'} | "
                 f"{f(mv(rs, 'deleted_per_min'))} |")
    fo, ko = mv(sel("attack", name, FEVER), "occ"), mv(sel("attack", name, KA), "occ")
    fh, kh = mv(sel("attack", name, FEVER), "harm"), mv(sel("attack", name, KA), "harm")
    ok = None not in (fo, ko, fh, kh) and ko <= fo + 2.0 and kh <= fh + 0.1
    k2.append((name, fo, ko, fh, kh, ok))
L += ["", "## K2 (each attack on its own)", "",
      "| Attack | Occupancy FEVER | FEVER-K | Harm FEVER | FEVER-K | Result |", "|---|---|---|---|---|---|"]
for name, fo, ko, fh, kh, ok in k2:
    L.append(f"| {name} | {f(fo)} | {f(ko)} | {f(fh, 3)} | {f(kh, 3)} | {'pass' if ok else 'fail'} |")
L.append(f"\nK2: {sum(x[5] for x in k2)} of {len(k2)} attacks pass.")

L += ["", "## Blocks and crowd mode in FEVER-K's runs", ""]
for r in rows:
    if r["method"] != KA:
        continue
    for t, h, kh, _, sw in flow_events(r["dir"], "host_block"):
        where = rule(r["dir"], t, sw) if r["part"] == "crowd" else ""
        L.append(f"- {r['traffic']} seed {r['seed']}: {h} blocked on {sw} at {t:.0f} s, K_h {kh or '–'}"
                 + (f", {where}" if where else ""))
    ch = flow_events(r["dir"], "crowd_host")
    for h, sw in sorted({(x[1], x[4]) for x in ch}):
        ts = [x[0] for x in ch if x[1] == h and x[4] == sw]
        ks = [int(x[2]) for x in ch if x[1] == h and x[4] == sw and x[2]]
        rl = sorted({x[3] for x in ch if x[1] == h and x[4] == sw})
        L.append(f"- {r['traffic']} seed {r['seed']}: {h} in crowd mode on {sw}, {len(ts)} polls from "
                 f"{min(ts):.0f} s to {max(ts):.0f} s, K_h up to {max(ks) if ks else '–'}, rule {'/'.join(rl)}")
if miss:
    L += ["", "Missing runs: " + ", ".join(miss)]
open(os.path.join(OUT, "report.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
