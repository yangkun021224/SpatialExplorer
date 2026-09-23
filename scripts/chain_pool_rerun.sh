#!/usr/bin/env bash
# Same slice, same command as the blind run, one variable changed: the pool fix
# is now in. Isolates what reaching the derivation plus lifting the cap of 2 is
# worth, against blind_verify_20260913's 0.5728.
set -u
cd /mnt/f/Resource/SpatialExplorer_Standalone || exit 1
PY=$HOME/envs/spatial-explorer/bin/python
echo "[pool] start $(date -Is)"
"$PY" run_agent.py --dataset dlpfc151673_visium --core8-pipeline --benchmark \
      --treat-unlabeled --output-dir "/mnt/f/Resource/SpatialExplorer_Standalone/outputs/pool_fixed_20260913/dlpfc151673_visium"
echo "[pool] run exited rc=$? at $(date -Is)"
"$PY" scripts/score_blind_run.py --truth-from "/mnt/f/Resource/SpatialExplorer_Standalone/data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample3/original_data/151673.h5ad" "/mnt/f/Resource/SpatialExplorer_Standalone/outputs/pool_fixed_20260913/dlpfc151673_visium"
