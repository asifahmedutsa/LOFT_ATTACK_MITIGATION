#!/bin/bash
# Hardened secure aggregation (fl/fever_secagg.py, FSA_HARDEN=1), 8-bit gradients as in fever-sa8, one run
# at a time; results in results/fevsa_hard. Attack tests (3 trees) against the default and the hardened
# protocol, then full trainings: 3 controllers (trees must equal results/fevsa/n3_q8), 12 with a dropout,
# and 24 hardened and default (cost of the consistency round).
cd "$(dirname "$0")/.." || exit 1
export PYTHONPATH=. FSA_OUT=results/fevsa_hard FSA_QBITS=8
PY=~/.venvs/loft/bin/python
run() { local name=$1; shift; [ -f "results/fevsa_hard/${name}_log.json" ] && return
        echo "$(date +%T) $name $*"; env "$@" $PY fl/fever_secagg.py "$name" > "results/fevsa_hard/${name}.out" 2>&1
        echo "$(date +%T) $name exit $?"; }
mkdir -p results/fevsa_hard
for h in 0 1; do
    run att_isolate_h$h      FSA_HARDEN=$h FSA_TREES=3 FSA_ATTACK=isolate@2
    run att_inconsistent_h$h FSA_HARDEN=$h FSA_TREES=3 FSA_ATTACK=inconsistent@2
    run att_keyswap_h$h      FSA_HARDEN=$h FSA_TREES=3 FSA_ATTACK=keyswap@0
done
run h_n3       FSA_HARDEN=1
run h_n12_drop FSA_HARDEN=1 FSA_N=12 FSA_DROP=C2.1@900
run h_n24      FSA_HARDEN=1 FSA_N=24
run d_n24      FSA_HARDEN=0 FSA_N=24
echo "$(date +%T) done"
