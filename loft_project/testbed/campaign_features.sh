#!/bin/bash
# Feature study, Part B (docs/features_prereg.md, section 5): seeds 4420-4422, one run at a time, by
# seed, then attack, then method. G2 (A2), Mimic (A4), Aware (E9P) x {fever-fl-ll, fever-fx-nosrc,
# fever-fx-ddos} = 27 runs at the final campaign's settings (T1B, tree3, benign scale 0.5, capacity
# 3,500, two attackers, 300 s). A second pass reruns once every run that failed or was invalid
# (matrix_e5.sh skips finished runs). Run names fx_T1B_<attack>_<method>_s<seed>. Needs the
# detectors exported (python -m loftbench.feature_study export) and the snapshot reinstalled with
# the two methods (sudo bash testbed/root/install.sh).
#   bash testbed/campaign_features.sh
set -u
cd "$(dirname "$0")/.."
grep -q "^Approved by the user" docs/features_prereg.md || { echo "docs/features_prereg.md is not approved"; exit 1; }
grep -q "fever-fx-ddos" /usr/local/sbin/loft-testbed || { echo "loft-testbed does not know fever-fx-ddos; run install.sh"; exit 1; }
for k in nosrc ddos; do
    [ -f results/v21/exported/ens_config_fx_$k.json ] || { echo "ens_config_fx_$k.json missing; run the export"; exit 1; }
done
OUT=results/testbed_features
mkdir -p "$OUT"
METHODS="fever-fl-ll fever-fx-nosrc fever-fx-ddos"

run() {   # attack seed
    while pgrep -x chrome >/dev/null || pgrep -x zoom >/dev/null; do sleep 60; done
    E5_TAG=fx E5_DUR=300 E5_DOM=T1B E5_TOPO=tree3 E5_BSCALE=0.5 E5_CAP="" \
        E5_VARS="$1" E5_DEFS="$METHODS" E5_SEEDS="$2" bash testbed/matrix_e5.sh
}

for pass in 1 2; do
    echo "## pass $pass start $(date '+%F %T')"
    for s in 4420 4421 4422; do
        for v in A2 A4 E9P; do
            run "$v" "$s" || exit 1
        done
    done
done
{ echo "# Feature study reruns (runs invalid or failed once; a run listed twice is missing)"; echo
  ls ~/loft-runs/_failed 2>/dev/null | grep -E '^fx_T1B_' | sed 's/^/- /'; } > "$OUT/reruns.md"
python3 testbed/analyze_features.py > /dev/null
echo "## feature study done $(date '+%F %T')"
