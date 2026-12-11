#!/bin/bash
# Training during an attack: FEVER with the secure-mode detector (fever-sa8) under Mimic (A4) and Aware
# (E9P), seeds 4480-4482, in three conditions: tlA no training; tlB a hardened secure training
# (fl/fever_secagg.py, FSA_HARDEN=1, 8-bit, 3 controllers, 300 trees) on the same machine, started 20 s
# after the run is launched, before the attack at 50 s, and lasting longer than the run; tlC the same
# training at nice 19. 18 runs at the final campaign's settings (T1B, tree3, benign scale 0.5, capacity
# 3,500, two attackers, 300 s), one at a time, by seed, then attack, then condition; the next run waits
# for the training to end. A second pass reruns once every run that failed or was invalid. Training logs
# in results/trainload/train. Decision rule in testbed/analyze_trainload.py, committed before the runs.
#   bash testbed/campaign_trainload.sh
set -u
cd "$(dirname "$0")/.."
[ -f results/v21/exported/ens_config_sa8.json ] || { echo "ens_config_sa8.json missing"; exit 1; }
OUT=results/trainload
mkdir -p "$OUT/train"

run() {   # condition attack seed
    local c=$1 v=$2 s=$3 name="$1_T1B_$2_fever-sa8_s$3" tp=""
    while pgrep -x chrome >/dev/null || pgrep -x zoom >/dev/null; do sleep 60; done
    [ -f "$HOME/loft-runs/$name/summary.txt" ] && return 0
    if [ "$c" != tlA ]; then
        local nice=0 tn="$name.$(date +%s)"; [ "$c" = tlC ] && nice=19
        ( sleep 20; PYTHONPATH=. FSA_OUT="$OUT/train" FSA_HARDEN=1 FSA_QBITS=8 \
            nice -n $nice ~/.venvs/loft/bin/python fl/fever_secagg.py "$tn" > "$OUT/train/$tn.out" 2>&1 ) &
        tp=$!
    fi
    E5_TAG=$c E5_DUR=300 E5_DOM=T1B E5_TOPO=tree3 E5_BSCALE=0.5 E5_CAP="" \
        E5_VARS="$v" E5_DEFS="fever-sa8" E5_SEEDS="$s" bash testbed/matrix_e5.sh || return 1
    [ -n "$tp" ] && wait "$tp"
    return 0
}

for pass in 1 2; do
    echo "## pass $pass start $(date '+%F %T')"
    for s in 4480 4481 4482; do
        for v in A4 E9P; do
            for c in tlA tlB tlC; do
                run "$c" "$v" "$s" || exit 1
            done
        done
    done
done
{ echo "# Training during an attack: reruns (runs invalid or failed once; a run listed twice is missing)"; echo
  ls ~/loft-runs/_failed 2>/dev/null | grep -E '^tl[ABC]_T1B_' | sed 's/^/- /'; } > "$OUT/reruns.md"
python3 testbed/analyze_trainload.py > /dev/null
echo "## trainload study done $(date '+%F %T')"
