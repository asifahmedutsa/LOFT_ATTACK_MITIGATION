#!/bin/bash
# Time-to-protection study, testbed parts (docs/ttp_prereg.md, sections 3 and 4): Mimic (A4) x
# {fever-ttp-M0, -M30, -M60, -M120, -Mfull, -swap} x seeds 4450-4452 = 18 runs at the final campaign's
# settings (T1B, tree3, benign scale 0.5, capacity 3,500, two attackers, 300 s), one at a time, by seed,
# then method. A second pass reruns once every run that failed or was invalid (matrix_e5.sh skips
# finished runs). Run names tp_T1B_A4_<method>_s<seed>. Needs G0 passed (results/ttp/outcome.json), the
# detectors exported (python -m loftbench.ttp export) and the snapshot reinstalled
# (sudo bash testbed/root/install.sh).
#   bash testbed/campaign_ttp.sh
set -u
cd "$(dirname "$0")/.."
grep -q "^Approved by the user" docs/ttp_prereg.md || { echo "docs/ttp_prereg.md is not approved"; exit 1; }
grep -q '"G0": true' results/ttp/outcome.json || { echo "G0 did not pass; no testbed part"; exit 1; }
grep -q "fever-ttp-(M0|M30|M60|M120|Mfull|swap)" /usr/local/sbin/loft-testbed || { echo "loft-testbed does not know fever-ttp-swap; run install.sh"; exit 1; }
for m in M0 M30 M60 M120 Mfull; do
    [ -f results/v21/exported/ens_config_ttp_$m.json ] || { echo "ens_config_ttp_$m.json missing; run the export"; exit 1; }
done
OUT=results/testbed_ttp
mkdir -p "$OUT"
DEFS="fever-ttp-M0 fever-ttp-M30 fever-ttp-M60 fever-ttp-M120 fever-ttp-Mfull fever-ttp-swap"

for pass in 1 2; do
    echo "## pass $pass start $(date '+%F %T')"
    for s in 4450 4451 4452; do
        while pgrep -x chrome >/dev/null || pgrep -x zoom >/dev/null; do sleep 60; done
        E5_TAG=tp E5_DUR=300 E5_DOM=T1B E5_TOPO=tree3 E5_BSCALE=0.5 E5_CAP="" \
            E5_VARS="A4" E5_DEFS="$DEFS" E5_SEEDS="$s" bash testbed/matrix_e5.sh || exit 1
    done
done
{ echo "# Time-to-protection study reruns (runs invalid or failed once; a run listed twice is missing)"; echo
  ls ~/loft-runs/_failed 2>/dev/null | grep -E '^tp_T1B_' | sed 's/^/- /'; } > "$OUT/reruns.md"
python3 testbed/analyze_ttp.py > /dev/null
echo "## time-to-protection study done $(date '+%F %T')"
