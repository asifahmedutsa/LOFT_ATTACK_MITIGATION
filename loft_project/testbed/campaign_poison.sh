#!/bin/bash
# Poisoning study, testbed part (docs/poisoning_prereg.md, section 7): Mimic (A4) x {fever-fl-ll,
# fever-fl-pois} x seeds 4430-4432 = 6 runs at the final campaign's settings (T1B, tree3, benign scale
# 0.5, capacity 3,500, two attackers, 300 s), one at a time, by seed, then method. A second pass reruns
# once every run that failed or was invalid (matrix_e5.sh skips finished runs). Run names
# pz_T1B_A4_<method>_s<seed>. Needs G0 passed (results/poisoning/outcome.json), the P1 detector exported
# (python -m loftbench.poisoning export) and the snapshot reinstalled (sudo bash testbed/root/install.sh).
#   bash testbed/campaign_poison.sh
set -u
cd "$(dirname "$0")/.."
grep -q "^Approved by the user" docs/poisoning_prereg.md || { echo "docs/poisoning_prereg.md is not approved"; exit 1; }
grep -q '"G0": true' results/poisoning/outcome.json || { echo "G0 did not pass; no testbed part"; exit 1; }
grep -q "fever-fl-pois" /usr/local/sbin/loft-testbed || { echo "loft-testbed does not know fever-fl-pois; run install.sh"; exit 1; }
[ -f results/v21/exported/ens_config_fl_pois.json ] || { echo "ens_config_fl_pois.json missing; run the export"; exit 1; }
OUT=results/testbed_poison
mkdir -p "$OUT"

for pass in 1 2; do
    echo "## pass $pass start $(date '+%F %T')"
    for s in 4430 4431 4432; do
        while pgrep -x chrome >/dev/null || pgrep -x zoom >/dev/null; do sleep 60; done
        E5_TAG=pz E5_DUR=300 E5_DOM=T1B E5_TOPO=tree3 E5_BSCALE=0.5 E5_CAP="" \
            E5_VARS="A4" E5_DEFS="fever-fl-ll fever-fl-pois" E5_SEEDS="$s" bash testbed/matrix_e5.sh || exit 1
    done
done
{ echo "# Poisoning study reruns (runs invalid or failed once; a run listed twice is missing)"; echo
  ls ~/loft-runs/_failed 2>/dev/null | grep -E '^pz_T1B_' | sed 's/^/- /'; } > "$OUT/reruns.md"
python3 testbed/analyze_poison.py > /dev/null
echo "## poisoning study done $(date '+%F %T')"
