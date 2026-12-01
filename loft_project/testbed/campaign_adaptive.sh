#!/bin/bash
# New-flow attackers against FEVER-K (docs/adaptive_prereg.md): gate G0b (one run, NF, no defense,
# seed 4399), then NF and NFX x {none, FEVER, FEVER-K} x seeds 4400-4402 = 18 runs, by seed, attack,
# then method, and a second pass that reruns once every run that failed or was invalid. Run names
# ad_T1B_<NF|NFX>_<method>_s<seed>. Needs the snapshot reinstalled with NF and NFX
# (sudo bash testbed/root/install.sh).
#   bash testbed/campaign_adaptive.sh
set -u
cd "$(dirname "$0")/.."
grep -q "^DRAFT" docs/adaptive_prereg.md && { echo "docs/adaptive_prereg.md is still a draft"; exit 1; }
grep -q "NFX?" /usr/local/sbin/loft-testbed || { echo "loft-testbed does not know NF and NFX; run install.sh"; exit 1; }
grep -q "^G0a: pass" results/adaptive_gate/report.md || { echo "gate G0a has not passed"; exit 1; }
OUT=results/testbed_adaptive
mkdir -p "$OUT"
RUNS="$HOME/loft-runs"
METHODS="none fever-fl-ll fever-fl-ll-ka"

run() {   # attack seed methods tag
    while pgrep -x chrome >/dev/null || pgrep -x zoom >/dev/null; do sleep 60; done
    E5_TAG=$4 E5_DUR=300 E5_DOM=T1B E5_TOPO=tree3 E5_BSCALE=0.5 E5_CAP=3500 \
        E5_VARS="$1" E5_DEFS="$3" E5_SEEDS="$2" bash testbed/matrix_e5.sh
}

measure() {   # run dir -> "<drop share %> <s11's largest poll> <h5's largest after 70 s> <h6's>"
    python3 - "$1" <<'EOF'
import csv, re, sys
d = sys.argv[1]
def cov(f):
    out = {}
    for line in open(f):
        x = re.match(r"(\S+)\s+.*total:\s*(\d+)", line)
        if x:
            out[x.group(1)] = int(x.group(2))
    return out
try:
    a, b = cov(f"{d}/ovs_coverage_before.txt"), cov(f"{d}/ovs_coverage_after.txt")
    q = b.get("rconn_queued", 0) - a.get("rconn_queued", 0)
    o = b.get("rconn_overflow", 0) - a.get("rconn_overflow", 0)
    p = 100.0 * o / (q + o) if q + o else 0.0
except Exception:
    p = 100.0
try:
    m = max(int(float(r["entries"])) for r in csv.DictReader(open(f"{d}/switch_T1B_s11.csv")))
except Exception:
    m = 0
h = {"00:00:00:00:01:05": 0, "00:00:00:00:01:06": 0}
try:
    for r in csv.DictReader(open(f"{d}/switch_T1B_s11_macs.csv")):
        if r["mac"] in h and float(r["t"]) >= 70:
            h[r["mac"]] = max(h[r["mac"]], int(float(r["entries"])))
except Exception:
    pass
print(f"{p:.1f}", m, *h.values())
EOF
}

if ! grep -q "^G0b: pass" "$OUT/gate.txt" 2>/dev/null; then
    d="$RUNS/adsel_T1B_NF_none_s4399"
    run NF 4399 none adsel || exit 1
    [ -f "$d/summary.txt" ] || run NF 4399 none adsel || exit 1
    [ -f "$d/summary.txt" ] || { echo "G0b: run failed twice" | tee "$OUT/gate.txt"; exit 1; }
    read -r p m h5 h6 <<< "$(measure "$d")"
    ok=$(python3 -c "print('pass' if $p <= 10 and $m >= 2450 and min($h5, $h6) >= 900 else 'fail')")
    { echo "G0b run adsel_T1B_NF_none_s4399: controller messages dropped $p % (rule: <= 10), s11 largest poll $m"
      echo "entries (rule: >= 2,450, rho of 3,500), attackers' largest entries on s11 after 70 s: h5 $h5, h6 $h6 (rule: >= 900)"
      echo "G0b: $ok"; } | tee "$OUT/gate.txt"
    [ "$ok" = pass ] || { echo "## G0b failed; study stopped (docs/adaptive_prereg.md, section 3)"; exit 0; }
fi

for pass in 1 2; do
    echo "## pass $pass start $(date '+%F %T')"
    for s in 4400 4401 4402; do
        for v in NF NFX; do
            run "$v" "$s" "$METHODS" ad || exit 1
        done
    done
done
{ echo "# New-flow attacker study reruns (runs invalid or failed once; a run listed twice is missing)"; echo
  ls "$RUNS/_failed" 2>/dev/null | grep -E '^ad_T1B_' | sed 's/^/- /'; } > "$OUT/reruns.md"
python3 testbed/analyze_adaptive.py > /dev/null
echo "## new-flow attacker study done $(date '+%F %T')"
