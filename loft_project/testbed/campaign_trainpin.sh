#!/bin/bash
# Training during an attack, training confined to one core: as testbed/campaign_trainload.sh, condition tlD
# only, the same hardened secure training (fl/fever_secagg.py, FSA_HARDEN=1, 8-bit, 3 controllers, 300
# trees) at normal priority under taskset -c 3, so all its processes and threads share core 3 and the
# controller and the emulated network keep at least cores 0-2. FEVER with fever-sa8 under Mimic (A4) and
# Aware (E9P), seeds 4480-4482: 6 runs. The no-training runs of campaign_trainload.sh (tlA) are the
# baseline. A second pass reruns once every run that failed or was invalid. Decision rule in
# testbed/analyze_trainload.py, committed before the runs.
#   bash testbed/campaign_trainpin.sh
set -u
cd "$(dirname "$0")/.."
[ -f results/v21/exported/ens_config_sa8.json ] || { echo "ens_config_sa8.json missing"; exit 1; }
OUT=results/trainload
mkdir -p "$OUT/train"

run() {   # attack seed
    local v=$1 s=$2 name="tlD_T1B_$1_fever-sa8_s$2"
    while pgrep -x chrome >/dev/null || pgrep -x zoom >/dev/null; do sleep 60; done
    [ -f "$HOME/loft-runs/$name/summary.txt" ] && return 0
    local tn="$name.$(date +%s)"
    ( sleep 20; PYTHONPATH=. FSA_OUT="$OUT/train" FSA_HARDEN=1 FSA_QBITS=8 \
        taskset -c 3 ~/.venvs/loft/bin/python fl/fever_secagg.py "$tn" > "$OUT/train/$tn.out" 2>&1 ) &
    local tp=$!
    E5_TAG=tlD E5_DUR=300 E5_DOM=T1B E5_TOPO=tree3 E5_BSCALE=0.5 E5_CAP="" \
        E5_VARS="$v" E5_DEFS="fever-sa8" E5_SEEDS="$s" bash testbed/matrix_e5.sh || return 1
    wait "$tp"
    return 0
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
  ls ~/loft-runs/_failed 2>/dev/null | grep -E '^tl[ABCD]_T1B_' | sed 's/^/- /'; } > "$OUT/reruns.md"
python3 testbed/analyze_trainload.py > /dev/null
echo "## trainpin study done $(date '+%F %T')"
