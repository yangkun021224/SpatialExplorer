#!/usr/bin/env bash
# Three runs of one slice, identical but for SPATIAL_EXPLORER_TOOL_SEED.
#
# With the tools seeded, a repeat at the SAME seed should be bit-identical, and
# the spread ACROSS seeds is the instability that made stagate swing 0.26 and
# confounded every A/B this session. Serial: one slice peaks near 26 GB.
set -u
cd /mnt/f/Resource/SpatialExplorer_Standalone || exit 1
PY=$HOME/envs/spatial-explorer/bin/python
ROOT=$PWD/outputs/seed_variance_20260913
SRC=$PWD/data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample3/original_data/151673.h5ad

for SEED in 0 1 2; do
  OUT="$ROOT/seed$SEED/dlpfc151673_visium"
  if [ -f "$ROOT/seed$SEED.DONE" ]; then echo "[seed$SEED] SKIP (DONE)"; continue; fi
  mkdir -p "$OUT"
  echo "[seed$SEED] start $(date -Is)"
  SPATIAL_EXPLORER_TOOL_SEED=$SEED "$PY" run_agent.py \
      --dataset dlpfc151673_visium --core8-pipeline --benchmark \
      --treat-unlabeled --output-dir "$OUT"
  rc=$?
  echo "[seed$SEED] rc=$rc $(date -Is)"
  [ $rc -eq 0 ] && echo "rc=0" > "$ROOT/seed$SEED.DONE"
  "$PY" scripts/score_blind_run.py --truth-from "$SRC" "$OUT" 2>&1 | grep -E "_domains|truth:"
done
echo "[seeds] ALL DONE $(date -Is)"
