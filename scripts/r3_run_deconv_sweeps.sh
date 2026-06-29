#!/bin/bash
# R3 — canonical driver: SpatialBenchmarking deconv within-dataset config sweeps (serial, checkpointed),
# then the scorecard. prep (GT proportions from uns['density']) + DSTG smoke/paper per dataset.
# Output -> outputs/r3_calibration/sweeps/deconv/sb_<dataset>/. Frozen src/ untouched; GT only scores.
# Usage: bash scripts/r3_run_deconv_sweeps.sh [dataset10 dataset11 ...]
set -u
cd "$(dirname "$0")/.."
export PYTHONPATH=src
PY=${SPATIAL_EXPLORER_PYTHON:-/home/indulge/envs/spatial-explorer/bin/python3}
SB=data/datasets/Deconvolution/SpatialBenchmarking/SimualtedSpatalData
DATASETS="${*:-dataset10 dataset11 dataset12 dataset13 dataset14}"

for ds in $DATASETS; do
  D=$SB/$ds
  [ -f "$D/Spatial.h5ad" ] || { echo "SKIP $ds (not extracted)"; continue; }
  [ -f "$D/gt_proportions.csv" ] || "$PY" scripts/r3_prep_spatialbenchmarking.py "$D"
  echo "=== deconv sweep sb_$ds ==="
  "$PY" scripts/r3_deconv_sweep.py --name "sb_$ds" \
    --spatial "$D/Spatial.h5ad" --reference "$D/scRNA.h5ad" \
    --gt "$D/gt_proportions.csv" --label celltype_final
done

"$PY" scripts/r3_calibration_scorecard.py
