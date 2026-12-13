#!/bin/bash
# Proof runs for the simple secure protocol (fl/fever_secagg.py with FSA_SIMPLE=1, FSA_GRAPH=ring, 8-bit
# gradients): what the aggregator receives (FSA_AUDIT), with masks off as the control; full trainings
# whose trees must equal earlier models; a dropout; 64-bit sums; certificate checks; and a packet capture
# of the new transport against the transport before TLS (commit 53bc7c7) as the control. Pass criteria in
# results/secproof/criteria.md and loftbench/secproof_eval.py, committed before these runs. One run at a
# time. The packet capture uses tcpdump through sudo on the loopback interface only.
cd "$(dirname "$0")/.." || exit 1
export PYTHONPATH=. FSA_OUT=results/secproof FSA_QBITS=8 FSA_SIMPLE=1 FSA_GRAPH=ring
R=results/secproof
PY=~/.venvs/loft/bin/python
mkdir -p $R/audit
run() { local name=$1; shift; [ -f "$R/${name}_log.json" ] && return
        echo "$(date +%T) $name $*"; env "$@" $PY fl/fever_secagg.py "$name" > "$R/${name}.out" 2>&1
        echo "$(date +%T) $name exit $?"; }
audit() { local name=$1; shift; mkdir -p "$R/audit/$name"; run "$name" FSA_AUDIT="$R/audit/$name" "$@"; }

# what the aggregator holds (3 trees each)
audit a3        FSA_TREES=3
audit a3_nomask FSA_TREES=3 FSA_NOMASK=1
audit a24       FSA_TREES=3 FSA_N=24
audit a12_drop  FSA_TREES=3 FSA_N=12 FSA_DROP=C2.1@2
run   w3        FSA_TREES=3 FSA_WIDE=1
# full trainings (300 trees)
run f3
run f24       FSA_N=24
run f12_drop  FSA_N=12 FSA_DROP=C2.1@900
# certificates
PYTHONPATH=fl $PY fl/test_secagg_certs.py > $R/cert_test.txt 2>&1
# packet capture: new transport, then the transport before TLS (control)
TMP=$(mktemp -d)
git show 53bc7c7:fl/fever_secagg.py > "$TMP/fever_secagg_old.py"
cap() { local name=$1 script=$2; shift 2
        sudo -n tcpdump -i lo -U -s 0 -w "$TMP/$name.pcap" tcp > /dev/null 2>&1 & local tp=$!
        sleep 2
        env "$@" PYTHONPATH=.:fl FSA_TREES=3 $PY "$script" "cap_$name" > "$R/cap_$name.out" 2>&1
        sleep 2; sudo -n kill -INT $tp; wait $tp 2>/dev/null
        sudo -n chown "$(id -u):$(id -g)" "$TMP/$name.pcap"
        $PY loftbench/secproof_eval.py --scan "$TMP/$name.pcap" > "$R/cap_$name.txt"; }
cap new fl/fever_secagg.py FSA_OUT=$TMP
cap old "$TMP/fever_secagg_old.py" FSA_OUT=$TMP FSA_SIMPLE=0 FSA_GRAPH=auto
rm -rf "$TMP"
PYTHONPATH=. $PY loftbench/secproof_eval.py
echo "$(date +%T) done"
