#!/bin/bash
# High-rate floods of new flows (docs/flood_plan.md): LA, ALA and HA (rDefender's attacks), one attacker,
# against no defense, FEVER (fever-fl-ll), FEVER with the secure-mode detector (fever-sa) and rDefender,
# seeds 4490-4492: 36 runs, by seed, attack, then method, after one load check (HA, no defense, seed
# 4489, not a result). A second pass reruns once every run that failed or was invalid. Run names
# fl_T1B_<LA|ALA|HA>_<method>_s<seed>. Decision rule in docs/flood_plan.md and testbed/analyze_flood.py,
# committed before the runs.
#   bash testbed/campaign_flood.sh
set -u
cd "$(dirname "$0")/.."
OUT=results/flood
mkdir -p "$OUT"
METHODS="none fever-fl-ll fever-sa rdefender"

run() {   # attack seed methods tag
    while pgrep -x chrome >/dev/null || pgrep -x zoom >/dev/null; do sleep 60; done
    E5_TAG=$4 E5_DUR=300 E5_DOM=T1B E5_TOPO=tree3 E5_BSCALE=0.5 E5_CAP=3500 E5_EXTRA="--attackers 1" \
        E5_VARS="$1" E5_DEFS="$3" E5_SEEDS="$2" bash testbed/matrix_e5.sh
}

echo "## load check start $(date '+%F %T')"
[ -f "$HOME/loft-runs/flsel_T1B_HA_none_s4489/summary.txt" ] || run HA 4489 none flsel
for pass in 1 2; do
    echo "## pass $pass start $(date '+%F %T')"
    for s in 4490 4491 4492; do
        for v in LA ALA HA; do
            for m in $METHODS; do
                [ -f "$HOME/loft-runs/fl_T1B_${v}_${m}_s${s}/summary.txt" ] && continue
                run "$v" "$s" "$m" fl || exit 1
            done
        done
    done
done
{ echo "# Floods: reruns (runs invalid or failed once; a run listed twice is missing)"; echo
  ls ~/loft-runs/_failed 2>/dev/null | grep -E '^fl(sel)?_T1B_' | sed 's/^/- /'; } > "$OUT/reruns.md"
python3 testbed/analyze_flood.py > /dev/null
echo "## flood study done $(date '+%F %T')"
