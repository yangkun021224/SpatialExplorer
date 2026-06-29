#!/bin/bash
# R3 — canonical driver: regenerate ALL cell_type within-dataset config sweeps (serial, checkpointed),
# then the scorecard. Output -> outputs/r3_calibration/sweeps/cell_type/<name>/ + scorecard.{json,md}.
# Idempotent (checkpoints on stamapper_predictions.csv). Frozen src/ untouched; GT only scores.
set -u
cd "$(dirname "$0")/.."
export PYTHONPATH=src
PY=${SPATIAL_EXPLORER_PYTHON:-/home/indulge/envs/spatial-explorer/bin/python3}
CTA=data/datasets/Cell_Type_Annotation/data
DERIV=data/derived/cell_type_annotation_trial_assets

sweep () { "$PY" scripts/r3_celltype_sweep.py --name "$1" --ref "$2" --query "$3" --label celltype; }

# 3 tissues + 2 replicate slices = 5 datasets
sweep hypo           "$CTA/MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad" "$CTA/MERFISH_hypothalamic/spatial/MERFISH_hypothalamic_1_20k.h5ad"
sweep retina         "$CTA/MERFISH_retina/scRNA/mouse_LD_P60.h5ad"          "$CTA/MERFISH_retina/spatial/DV1.h5ad"
sweep starmap_cortex "$CTA/STARmap_cortex/scRNA/VISP_ss2.h5ad"              "$CTA/STARmap_cortex/spatial/20180505_BY3_1kgenes.h5ad"
sweep retina_dv2     "$CTA/MERFISH_retina/scRNA/mouse_LD_P60.h5ad"          "$DERIV/MERFISH_retina/spatial/DV2.h5ad"
sweep hypo_s10       "$CTA/MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad" "$DERIV/MERFISH_hypothalamic/spatial/MERFISH_hypothalamic_10.h5ad"

"$PY" scripts/r3_calibration_scorecard.py
