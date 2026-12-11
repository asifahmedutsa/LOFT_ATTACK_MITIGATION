#!/bin/bash
# Control for testbed/campaign_trainpin.sh: as there, but a plain busy loop in place of the training, so
# that only the loss of one core is tested. Condition tlE: one shell busy loop under taskset -c 3 at normal
# priority, started 20 s after the run is launched (as the training was) and stopped when the run ends.
# FEVER with fever-sa8 under Mimic (A4) and Aware (E9P), seeds 4480-4482: 6 runs. The no-training runs of
# campaign_trainload.sh (tlA) are the baseline. A second pass reruns once every run that failed or was
# invalid. Decision rule in testbed/analyze_trainload.py, committed before the runs.
#   bash testbed/campaign_cpuload.sh
set -u
cd "$(dirname "$0")/.."
[ -f results/v21/exported/ens_config_sa8.json ] || { echo "ens_config_sa8.json missing"; exit 1; }
OUT=results/trainload

run() {   # attack seed
    local v=$1 s=$2 name="tlE_T1B_$1_fever-sa8_s$2" rc=0
    while pgrep -x chrome >/dev/null || pgrep -x zoom >/dev/null; do sleep 60; done
    [ -f "$HOME/loft-runs/$name/summary.txt" ] && return 0
    ( sleep 20; exec taskset -c 3 /bin/bash -c 'while :; do :; done' ) &
    local lp=$!
    E5_TAG=tlE E5_DUR=300 E5_DOM=T1B E5_TOPO=tree3 E5_BSCALE=0.5 E5_CAP="" \
        E5_VARS="$v" E5_DEFS="fever-sa8" E5_SEEDS="$s" bash testbed/matrix_e5.sh || rc=1
    kill "$lp" 2>/dev/null; wait "$lp" 2>/dev/null
    return $rc
}

for pass in 1 2; do
    echo "## pass $pass start $(date '+%F %T')"
    for s in 4480 4481 4482; do
        for v in A4 E9P; do
            run "$v" "$s" || exit 1
        done
    done
done
{ echo "# Training during an attack: reruns (runs invalid or failed once; a run listed twice is missing)"; echo
  ls ~/loft-runs/_failed 2>/dev/null | grep -E '^tl[ABCDE]_T1B_' | sed 's/^/- /'; } > "$OUT/reruns.md"
python3 testbed/analyze_trainload.py > /dev/null
echo "## cpuload study done $(date '+%F %T')"
