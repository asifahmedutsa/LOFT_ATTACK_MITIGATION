#!/bin/bash
# Keep-alive block condition (docs/keepalive_prereg.md, section 6): seeds 4300-4302, one run at a time,
# by seed. Crowds F2, F2H and RH (variant F2R) at tables of 2,000 entries x {none, FEVER, FEVER-K, FTOP}
# = 36 runs; attacks G2, Spoof, Pulse, Mimic, Aware, Slow, EVX, DIL at 3,500 entries x {FEVER, FEVER-K}
# = 48 runs. A second pass reruns once every run that failed or was invalid (matrix_e5.sh skips
# finished runs). Run names ka_T1B_<traffic>_<method>_s<seed>. Needs the snapshot reinstalled with
# fever-fl-ll-ka (sudo bash testbed/root/install.sh).
#   bash testbed/campaign_keepalive.sh
set -u
cd "$(dirname "$0")/.."
grep -q "^DRAFT" docs/keepalive_prereg.md && { echo "docs/keepalive_prereg.md is still a draft"; exit 1; }
grep -q "fever-fl-ll-ka" /usr/local/sbin/loft-testbed || { echo "loft-testbed does not know fever-fl-ll-ka; run install.sh"; exit 1; }
OUT=results/testbed_keepalive
mkdir -p "$OUT"
K=$(cat results/testbed_flash2/selected_k.txt)
[ "$K" = 2 ] || { echo "round 2's selected k is $K, not 2"; exit 1; }
CROWD_M="none fever-fl-ll fever-fl-ll-ka ftop"
ATT_M="fever-fl-ll fever-fl-ll-ka"

run() {   # traffic seed methods capacity
    while pgrep -x chrome >/dev/null || pgrep -x zoom >/dev/null; do sleep 60; done
    E5_TAG=ka E5_DUR=300 E5_DOM=T1B E5_TOPO=tree3 E5_BSCALE=0.5 E5_CAP="$4" \
        E5_VARS="$1" E5_DEFS="$3" E5_SEEDS="$2" bash testbed/matrix_e5.sh
}

for pass in 1 2; do
    echo "## pass $pass start $(date '+%F %T')"
    for s in 4300 4301 4302; do
        for v in "F$K" "F${K}H" "F${K}R"; do
            run "$v" "$s" "$CROWD_M" 2000 || exit 1
        done
        for v in A2 A5 A7 A4 E9P A6 EVX DIL; do
            run "$v" "$s" "$ATT_M" "" || exit 1
        done
    done
done
{ echo "# Keep-alive study reruns (runs invalid or failed once; a run listed twice is missing)"; echo
  ls ~/loft-runs/_failed 2>/dev/null | grep -E '^ka_T1B_' | sed 's/^/- /'; } > "$OUT/reruns.md"
python3 testbed/analyze_keepalive.py > /dev/null
echo "## keep-alive study done $(date '+%F %T')"
