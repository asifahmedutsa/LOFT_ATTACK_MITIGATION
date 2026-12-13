#!/bin/bash
# ALFO, the adaptive low-rate overflow attack (docs/alfo_plan.md): modes AF (FIFO), AL (LRU) and AR (Random),
# each with its own controller eviction rule (--ctl-evict), one attacker, 700 s runs with the attack from
# 150 s, against no defense and FEVER with the secure-mode detector (fever-sa), seeds 4500-4502: 18 runs, by
# seed, mode, then method, after one load check (AL, no defense, seed 4499, not a result). A second pass
# reruns once every run that failed or was invalid. Run names alf_T1B_<AF|AL|AR>_<method>_s<seed>.
# Decision rule in docs/alfo_plan.md and testbed/analyze_alfo.py, committed before the runs.
#   bash testbed/campaign_alfo.sh
set -u
cd "$(dirname "$0")/.."
OUT=results/alfo
mkdir -p "$OUT"
METHODS="none fever-sa"
declare -A RULE=([AF]=fifo [AL]=lru [AR]=random)

run() {   # mode seed methods tag
    while pgrep -x chrome >/dev/null || pgrep -x zoom >/dev/null; do sleep 60; done
    E5_TAG=$4 E5_DUR=700 E5_ASTART=150 E5_DOM=T1B E5_TOPO=tree3 E5_BSCALE=0.5 E5_CAP=3500 \
        E5_EXTRA="--attackers 1 --ctl-evict ${RULE[$1]}" \
        E5_VARS="$1" E5_DEFS="$3" E5_SEEDS="$2" bash testbed/matrix_e5.sh
}

echo "## load check start $(date '+%F %T')"
[ -f "$HOME/loft-runs/alfsel_T1B_AL_none_s4499/summary.txt" ] || run AL 4499 none alfsel
for pass in 1 2; do
    echo "## pass $pass start $(date '+%F %T')"
    for s in 4500 4501 4502; do
        for v in AF AL AR; do
            for m in $METHODS; do
                [ -f "$HOME/loft-runs/alf_T1B_${v}_${m}_s${s}/summary.txt" ] && continue
                run "$v" "$s" "$m" alf || exit 1
            done
        done
    done
done
{ echo "# ALFO: reruns (runs invalid or failed once; a run listed twice is missing)"; echo
  ls ~/loft-runs/_failed 2>/dev/null | grep -E '^alf(sel)?_T1B_' | sed 's/^/- /'; } > "$OUT/reruns.md"
python3 testbed/analyze_alfo.py > /dev/null
echo "## alfo study done $(date '+%F %T')"
