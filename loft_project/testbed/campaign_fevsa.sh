#!/bin/bash
# Secure-aggregation detector on the testbed (results/fevsa/testbed_export.json): seeds 4470-4472, one run
# at a time, by seed, then attack, then method. G2 (A2), Mimic (A4), Aware (E9P) x {fever-fl-ll, fever-sa,
# fever-sa8} = 27 runs at the final campaign's settings (T1B, tree3, benign scale 0.5, capacity 3,500, two
# attackers, 300 s). A second pass reruns once every run that failed or was invalid (matrix_e5.sh skips
# finished runs). Run names sa_T1B_<attack>_<method>_s<seed>. Needs the detectors exported
# (python -m loftbench.fevsa_testbed) and the snapshot reinstalled (sudo bash testbed/root/install.sh).
#   bash testbed/campaign_fevsa.sh
# Addition after the first result (FSA_MORE=1): Mimic and Aware at seeds 4473-4475 (18 runs), analysed
# pooled over 4470-4475 in results/testbed_fevsa/six_seeds.
#   FSA_MORE=1 bash testbed/campaign_fevsa.sh
set -u
cd "$(dirname "$0")/.."
grep -q "fever-sa8" /usr/local/sbin/loft-testbed || { echo "loft-testbed does not know fever-sa8; run install.sh"; exit 1; }
for f in ens_config_sa.json ens_config_sa8.json; do
    [ -f "results/v21/exported/$f" ] || { echo "$f missing; run the export"; exit 1; }
done
OUT=results/testbed_fevsa
mkdir -p "$OUT"
METHODS="fever-fl-ll fever-sa fever-sa8"
SEEDS="4470 4471 4472"; VARS="A2 A4 E9P"
[ "${FSA_MORE:-0}" = 1 ] && { SEEDS="4473 4474 4475"; VARS="A4 E9P"; }

run() {   # attack seed
    while pgrep -x chrome >/dev/null || pgrep -x zoom >/dev/null; do sleep 60; done
    E5_TAG=sa E5_DUR=300 E5_DOM=T1B E5_TOPO=tree3 E5_BSCALE=0.5 E5_CAP="" \
        E5_VARS="$1" E5_DEFS="$METHODS" E5_SEEDS="$2" bash testbed/matrix_e5.sh
}

for pass in 1 2; do
    echo "## pass $pass start $(date '+%F %T')"
    for s in $SEEDS; do
        for v in $VARS; do
            run "$v" "$s" || exit 1
        done
    done
done
{ echo "# Secure-aggregation detector reruns (runs invalid or failed once; a run listed twice is missing)"; echo
  ls ~/loft-runs/_failed 2>/dev/null | grep -E '^sa_T1B_' | sed 's/^/- /'; } > "$OUT/reruns.md"
python3 testbed/analyze_fevsa.py > /dev/null
[ "${FSA_MORE:-0}" = 1 ] && FSA_MORE=1 python3 testbed/analyze_fevsa.py > /dev/null
echo "## fevsa testbed study done $(date '+%F %T')"
