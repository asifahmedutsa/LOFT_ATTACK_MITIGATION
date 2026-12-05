#!/bin/bash
# Baseline gaps study (docs/baselines_pf_prereg.md), one run at a time:
#   Part C: DMS-BTT's setting (dumbbell, bigFlows at 300 packets/s per benign host, tables of 3,500,
#           600 s, G2) for none, ftop-pf and dms-btt-pf, seeds 4440-4442: 9 runs, names pfc_T1B_A2_*.
#   FEVER check: fever-fl-ll on G2 and Mimic, seed 4160, at the final campaign's settings: 2 runs, pfk_*.
#   Part D: the final campaign's T1B settings (tree3, benign scale 0.5, capacity 3,500, two attackers,
#           300 s), G2, Spoof, Pulse, Mimic and Aware x the six -pf versions x seeds 4160-4162:
#           90 runs, names pfd_T1B_<attack>_<method>_s<seed>, by seed, then attack, then method.
# A second pass reruns once every run that failed or was invalid (matrix_e5.sh skips finished runs).
# Needs the -pf files (python -m loftbench.baselines_pf train) and the snapshot reinstalled.
#   bash testbed/campaign_pf.sh
set -u
cd "$(dirname "$0")/.."
grep -q "^Approved by the user" docs/baselines_pf_prereg.md || { echo "docs/baselines_pf_prereg.md is not approved"; exit 1; }
grep -q "rdefender-pf" /usr/local/sbin/loft-testbed || { echo "loft-testbed does not know the -pf names; run install.sh"; exit 1; }
[ -f results/v21/exported/pf_T1B/ftod_config_T1B_s11.json ] || { echo "pf_T1B files missing; run the training"; exit 1; }
OUT=results/testbed_baselines_pf
mkdir -p "$OUT"
PF="ftmaster-pf ftop-pf ftodefender-pf flora-pf dms-btt-pf rdefender-pf"

wait_apps() { while pgrep -x chrome >/dev/null || pgrep -x zoom >/dev/null; do sleep 60; done; }

for pass in 1 2; do
    echo "## pass $pass start $(date '+%F %T')"
    for s in 4440 4441 4442; do
        wait_apps
        E5_TAG=pfc E5_DUR=600 E5_DOM=T1B E5_TOPO=dumbbell E5_BSCALE="" E5_CAP="" \
            E5_VARS="A2" E5_DEFS="none ftop-pf dms-btt-pf" E5_SEEDS="$s" bash testbed/matrix_e5.sh || exit 1
    done
    wait_apps
    E5_TAG=pfk E5_DUR=300 E5_DOM=T1B E5_TOPO=tree3 E5_BSCALE=0.5 E5_CAP="" \
        E5_VARS="A2 A4" E5_DEFS="fever-fl-ll" E5_SEEDS="4160" bash testbed/matrix_e5.sh || exit 1
    for s in 4160 4161 4162; do
        for v in A2 A5 A7 A4 E9P; do
            wait_apps
            E5_TAG=pfd E5_DUR=300 E5_DOM=T1B E5_TOPO=tree3 E5_BSCALE=0.5 E5_CAP="" \
                E5_VARS="$v" E5_DEFS="$PF" E5_SEEDS="$s" bash testbed/matrix_e5.sh || exit 1
        done
    done
done
{ echo "# Baseline gaps study reruns (runs invalid or failed once; a run listed twice is missing)"; echo
  ls ~/loft-runs/_failed 2>/dev/null | grep -E '^pf[cdk]_T1B_' | sed 's/^/- /'; } > "$OUT/reruns.md"
python3 testbed/analyze_pf.py > /dev/null
echo "## baseline gaps study done $(date '+%F %T')"
