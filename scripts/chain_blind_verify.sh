#!/usr/bin/env bash
# Wait for the K-hat probe to finish, then run the blind verification.
# Strictly sequential: a single section peaks near 26 GB and this machine has 58,
# so overlapping the two would risk an OOM that kills both.
set -u
ROOT=/mnt/f/Resource/SpatialExplorer_Standalone
PY=$HOME/envs/spatial-explorer/bin/python
PROBE_PID=${1:?probe pid required}
OUT=$ROOT/outputs/blind_verify_20260912/dlpfc151673_visium
SRC=$ROOT/data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample3/original_data/151673.h5ad

echo "[chain] waiting on probe pid $PROBE_PID ..."
while kill -0 "$PROBE_PID" 2>/dev/null; do sleep 30; done
echo "[chain] probe exited at $(date -Is); K-hat table:"
cat "$ROOT/outputs/khat_probe.log"

mkdir -p "$OUT"
echo "[chain] launching blind run at $(date -Is)"
cd "$ROOT" || exit 1
# Identical to the consensus_verify invocation except for --treat-unlabeled, so
# the only thing that differs is where K comes from.
"$PY" run_agent.py --dataset dlpfc151673_visium --core8-pipeline --benchmark \
      --treat-unlabeled --output-dir "$OUT"
rc=$?
echo "[chain] run exited rc=$rc at $(date -Is)"

echo "[chain] scoring offline against the source file (truth enters only here)"
"$PY" scripts/score_blind_run.py --truth-from "$SRC" "$OUT"
