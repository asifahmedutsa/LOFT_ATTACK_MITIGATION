#!/bin/bash
# The secure trainer after the transport change (TLS 1.3 with certificates on both sides, a fixed message
# format instead of pickle, a nonce per direction for key shares): the attack tests and full trainings of
# fl/run_fevsa_hard.sh, plus a default-protocol dropout (key shares are used) and regional aggregators,
# one run at a time; results in results/fevsa_tls. Each full training must give the trees of the same
# setting before the change (results/fevsa_hard, results/fevsa).
cd "$(dirname "$0")/.." || exit 1
export PYTHONPATH=. FSA_OUT=results/fevsa_tls
PY=~/.venvs/loft/bin/python
run() { local name=$1; shift; [ -f "results/fevsa_tls/${name}_log.json" ] && return
        echo "$(date +%T) $name $*"; env "$@" $PY fl/fever_secagg.py "$name" > "results/fevsa_tls/${name}.out" 2>&1
        echo "$(date +%T) $name exit $?"; }
mkdir -p results/fevsa_tls
for h in 0 1; do
    run att_isolate_h$h      FSA_QBITS=8 FSA_HARDEN=$h FSA_TREES=3 FSA_ATTACK=isolate@2
    run att_inconsistent_h$h FSA_QBITS=8 FSA_HARDEN=$h FSA_TREES=3 FSA_ATTACK=inconsistent@2
    run att_keyswap_h$h      FSA_QBITS=8 FSA_HARDEN=$h FSA_TREES=3 FSA_ATTACK=keyswap@0
done
run h_n3        FSA_QBITS=8 FSA_HARDEN=1
run h_n12_drop  FSA_QBITS=8 FSA_HARDEN=1 FSA_N=12 FSA_DROP=C2.1@900
run h_n24       FSA_QBITS=8 FSA_HARDEN=1 FSA_N=24
run d_n24       FSA_QBITS=8 FSA_HARDEN=0 FSA_N=24
run n12_drop    FSA_QBITS=0 FSA_HARDEN=0 FSA_N=12 FSA_DROP=C2.1@900
run n24_reg4    FSA_QBITS=0 FSA_HARDEN=0 FSA_N=24 FSA_REGIONS=4
echo "$(date +%T) done"
