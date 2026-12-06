#!/bin/bash
# Light federated detectors, Part B (docs/light_prereg.md, section 4): seeds 4460-4462, one run at a
# time, by seed, then attack, then method. G2 (A2), Mimic (A4), Aware (E9P) x {fever-fl-ll,
# fever-light} = 18 runs at the final campaign's settings (T1B, tree3, benign scale 0.5, capacity
# 3,500, two attackers, 300 s). A second pass reruns once every run that failed or was invalid
# (matrix_e5.sh skips finished runs). Run names lt_T1B_<attack>_<method>_s<seed>. Needs the
# detector exported (python -m loftbench.light testbed) and the snapshot reinstalled
# (sudo bash testbed/root/install.sh).
#   bash testbed/campaign_light.sh
set -u
cd "$(dirname "$0")/.."
grep -q "^Approved by the user" docs/light_prereg.md || { echo "docs/light_prereg.md is not approved"; exit 1; }
grep -q "fever-light" /usr/local/sbin/loft-testbed || { echo "loft-testbed does not know fever-light; run install.sh"; exit 1; }
[ -f results/v21/exported/ens_config_light.json ] || { echo "ens_config_light.json missing; run the export"; exit 1; }
OUT=results/testbed_light
mkdir -p "$OUT"
METHODS="fever-fl-ll fever-light"

run() {   # attack seed
    while pgrep -x chrome >/dev/null || pgrep -x zoom >/dev/null; do sleep 60; done
    E5_TAG=lt E5_DUR=300 E5_DOM=T1B E5_TOPO=tree3 E5_BSCALE=0.5 E5_CAP="" \
        E5_VARS="$1" E5_DEFS="$METHODS" E5_SEEDS="$2" bash testbed/matrix_e5.sh
}

for pass in 1 2; do
    echo "## pass $pass start $(date '+%F %T')"
    for s in 4460 4461 4462; do
        for v in A2 A4 E9P; do
            run "$v" "$s" || exit 1
        done
    done
done
{ echo "# Light study reruns (runs invalid or failed once; a run listed twice is missing)"; echo
  ls ~/loft-runs/_failed 2>/dev/null | grep -E '^lt_T1B_' | sed 's/^/- /'; } > "$OUT/reruns.md"
python3 testbed/analyze_light.py > /dev/null
echo "## light study done $(date '+%F %T')"
