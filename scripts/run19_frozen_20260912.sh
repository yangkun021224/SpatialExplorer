#!/usr/bin/env bash
# The full 19-dataset baseline, executed from tag freeze-merge-20260912.
#
# What this run establishes is a NEW baseline, not a reproduction of run19
# (2026-06-25). The same DLPFC section gives 0.6477 here and gave 0.6333 there;
# what was frozen is the code and the configuration, never the numbers.
#
# Order puts the four already-probed datasets LAST: everything unverified runs
# first, so a path-specific break surfaces early rather than eight hours in.
#
# Serial, because one section peaks near 26 GB on a 58 GB machine. A failure
# does not stop the rest -- a broken dataset still leaves evidence about the
# other eighteen. Each writes its own directory, log, and .DONE/.FAILED flag,
# so the run is resumable by deleting the flag and re-running.

set -u
ROOT=/mnt/f/Resource/SpatialExplorer_Standalone
OUT="$ROOT/outputs/run19_frozen_20260912"
PY="$HOME/envs/spatial-explorer/bin/python"
mkdir -p "$OUT"

# 11 not yet run against this code, then the 4 probed, in a fixed written order.
DATASETS=(
  dlpfc151507_visium dlpfc151508_visium dlpfc151509_visium dlpfc151510_visium
  dlpfc151669_visium dlpfc151670_visium dlpfc151671_visium dlpfc151672_visium
  dlpfc151674_visium dlpfc151675_visium dlpfc151676_visium
  her2st_f1 celltype_merfish_hypothalamic mosta_e105_cci
  dlpfc151673_visium
  celltype_merfish_retina starmap_benchmarkst seqfish_plus_deconv ipmn_hg1_cci
)

echo "RUN19_FROZEN start $(date -Is)  tag=freeze-merge-20260912  commit=$(git -C "$ROOT" rev-parse --short HEAD)" \
    | tee -a "$OUT/_run19.log"

for ds in "${DATASETS[@]}"; do
    if [ -f "$OUT/$ds.DONE" ]; then
        echo "=== $ds : already done, skipped ===" | tee -a "$OUT/_run19.log"
        continue
    fi
    echo "=== $ds : started $(date -Is) ===" | tee -a "$OUT/_run19.log"
    start=$(date +%s)
    "$PY" "$ROOT/run_agent.py" --dataset "$ds" --core8-pipeline --benchmark \
        --output-dir "$OUT/$ds" > "$OUT/$ds.log" 2>&1
    rc=$?
    echo "=== $ds : rc=$rc  $(( $(date +%s) - start ))s ===" | tee -a "$OUT/_run19.log"
    if [ $rc -eq 0 ]; then touch "$OUT/$ds.DONE"; else touch "$OUT/$ds.FAILED"; fi
done

n_done=$(ls "$OUT"/*.DONE 2>/dev/null | wc -l)
n_fail=$(ls "$OUT"/*.FAILED 2>/dev/null | wc -l)
echo "RUN19_ALL_DONE $(date -Is)  done=$n_done failed=$n_fail" | tee -a "$OUT/_run19.log"
touch "$OUT/_ALL_DONE.flag"
