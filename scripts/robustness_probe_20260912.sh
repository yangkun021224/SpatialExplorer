#!/usr/bin/env bash
# Four datasets, one per distinct code path, before committing to the full 19.
#
# The twelve DLPFC sections exercise one path. These four are the others, and one
# of them is the only way to see a merged feature work at all: tau's applicability
# domain stays silent in-domain by design, so DLPFC can never show it firing.
# retina and ipmn are the datasets tau was explicitly NOT fitted on.
#
#   celltype_merfish_retina  cell-type path (STAMapper x5) + tau OUT of domain
#   starmap_benchmarkst      a different platform pool (banksy, not graphst)
#   seqfish_plus_deconv      deconvolution path (DSTG x N)
#   ipmn_hg1_cci             cell-cell interaction path + tau OUT of domain
#
# Serial, because a single section peaks around 26 GB on a 58 GB machine.
# Each section writes its own directory and log; a failure does not stop the rest,
# so one broken path still yields evidence about the other three.

set -u
ROOT=/mnt/f/Resource/SpatialExplorer_Standalone
OUT="$ROOT/outputs/robustness_probe_20260912"
PY="$HOME/envs/spatial-explorer/bin/python"
mkdir -p "$OUT"

DATASETS=(celltype_merfish_retina starmap_benchmarkst seqfish_plus_deconv ipmn_hg1_cci)

for ds in "${DATASETS[@]}"; do
    echo "=== $ds : started $(date -Is) ===" | tee -a "$OUT/_probe.log"
    start=$(date +%s)
    "$PY" "$ROOT/run_agent.py" --dataset "$ds" --core8-pipeline --benchmark \
        --output-dir "$OUT/$ds" > "$OUT/$ds.log" 2>&1
    rc=$?
    echo "=== $ds : rc=$rc  $(( $(date +%s) - start ))s ===" | tee -a "$OUT/_probe.log"
    if [ $rc -eq 0 ]; then touch "$OUT/$ds.DONE"; else touch "$OUT/$ds.FAILED"; fi
done

echo "PROBE_ALL_DONE $(date -Is)" | tee -a "$OUT/_probe.log"
touch "$OUT/_ALL_DONE.flag"
