#!/bin/bash
# Runs of fl/fever_secagg.py (300 trees unless noted), one at a time; results in results/fevsa.
cd "$(dirname "$0")/.." || exit 1
export PYTHONPATH=. FSA_OUT=results/fevsa
PY=~/.venvs/loft/bin/python
run() { local name=$1; shift; [ -f "results/fevsa/${name}_log.json" ] && return
        echo "$(date +%T) $name $*"; env "$@" $PY fl/fever_secagg.py "$name" > "results/fevsa/${name}.out" 2>&1
        echo "$(date +%T) $name exit $?"; }
mkdir -p results/fevsa
run n3_none   FSA_SUB=0 FSA_USED=0          # split-only replies only
run n3_sub    FSA_USED=0                    # + subtraction
run n3_all                                  # + used bins
run n3_q8     FSA_QBITS=8
run n3_q3     FSA_QBITS=3
run n24_all   FSA_N=24                      # sparse graph, degree 10
run n24_full  FSA_N=24 FSA_GRAPH=full       # all pairs
run n24_reg4  FSA_N=24 FSA_REGIONS=4
run n12_drop  FSA_N=12 FSA_DROP=C2.1@900    # leaves in the middle of training
run n3_inc20  FSA_INIT=results/fevsa/n3_all.json FSA_TREES=20
echo "$(date +%T) done"
