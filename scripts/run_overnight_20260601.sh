#!/usr/bin/env bash
set -u
set -o pipefail

ROOT="/mnt/f/resource/spatialexplorer_standalone"
PY="/home/indulge/envs/spatial-explorer/bin/python"
OUT="$ROOT/outputs/overnight_20260601"
LOGS="$OUT/logs"

mkdir -p "$LOGS" "$OUT/baselines" "$OUT/agent_sdd" "$OUT/agent_full"
cd "$ROOT" || exit 1

set +x
if [ -f .env.local ]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env.local
  set +a
fi

export PYTHONPATH=src
export QT_QPA_PLATFORM=offscreen
export MPLBACKEND=Agg
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=8
export OPENBLAS_NUM_THREADS=8
export MKL_NUM_THREADS=8
export NUMEXPR_NUM_THREADS=8

echo "[overnight] start $(date -Is)" | tee "$OUT/overnight.log"

run_logged() {
  local name="$1"
  shift
  local log="$LOGS/${name}.log"
  echo "[overnight] START $name $(date -Is)" | tee -a "$OUT/overnight.log"
  "$@" >"$log" 2>&1
  local rc=$?
  echo "[overnight] END   $name rc=$rc $(date -Is)" | tee -a "$OUT/overnight.log"
  return "$rc"
}

run_bg() {
  local name="$1"
  shift
  run_logged "$name" "$@" >&2 &
  RUN_BG_PID=$!
}

wait_batch() {
  local -a pids=("$@")
  local rc=0
  for pid in "${pids[@]}"; do
    if ! wait "$pid"; then
      rc=1
    fi
  done
  return "$rc"
}

summarize() {
  QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg PYTHONPATH=src \
    "$PY" scripts/summarize_overnight_20260601.py \
    >>"$LOGS/summary.log" 2>&1 || true
}

# 0) Guardrail tests: quick, deterministic, and catches the fix-step drift change.
run_logged tests_orchestrator \
  "$PY" -m pytest tests/test_orchestrator_replan.py -q || true

# 1) Baseline grid. Keep no-h5ad to avoid writing large label matrices.
baseline_jobs=()
for ds in \
  sdmbench_09_151673 \
  benchmarkst_mvc \
  benchmarkst_mhypo_0_04 \
  istbench_starmap
do
  for tool in graphst stagate banksy novae; do
    baseline_jobs+=("baseline_${ds}_${tool}:$ds:$tool")
  done
done

idx=0
while [ "$idx" -lt "${#baseline_jobs[@]}" ]; do
  pids=()
  for _ in 1 2; do
    [ "$idx" -ge "${#baseline_jobs[@]}" ] && break
    IFS=: read -r name ds tool <<<"${baseline_jobs[$idx]}"
    if [ -f "$OUT/baselines/$ds/$tool/result.json" ]; then
      echo "[overnight] SKIP  $name result exists" | tee -a "$OUT/overnight.log"
      idx=$((idx + 1))
      continue
    fi
    run_bg "$name" "$PY" -u scripts/run_baseline.py \
      --dataset "$ds" \
      --tool "$tool" \
      --seed 42 \
      --output-root "$OUT/baselines" \
      --no-h5ad
    pids+=("$RUN_BG_PID")
    idx=$((idx + 1))
  done
  wait_batch "${pids[@]}" || true
  summarize
done

# 2) SDD-only agent grid. This is the fastest way to test agent tool choice and metrics.
for ds in \
  sdmbench_09_151673 \
  benchmarkst_mvc \
  benchmarkst_mhypo_0_04 \
  istbench_starmap \
  istbench_dlpfc_sample1
do
  if [ -f "$OUT/agent_sdd/$ds/result.json" ]; then
    echo "[overnight] SKIP  agent_sdd_${ds} result exists" | tee -a "$OUT/overnight.log"
    continue
  fi
  run_logged "agent_sdd_${ds}" "$PY" -u run_agent.py \
    --dataset "$ds" \
    --user-goal "Detect spatial domains using the strongest verified spatial domain detection tools for this dataset. Produce new adata.obs domain columns and evaluate ARI, NMI, and PAS against the available ground truth. Do not perform downstream pathway analysis." \
    --output-dir "$OUT/agent_sdd/$ds" \
    --max-steps 1 \
    --direct-mode \
    --candidate-tool-count 5 || true
  summarize
done

# 3) Full workflows. Run sequentially to avoid GPU/RAM contention and easier diagnosis.
for ds in \
  istbench_dlpfc_sample1 \
  benchmarkst_mhypo_0_04 \
  sdmbench_09_151673 \
  benchmarkst_mvc \
  istbench_starmap
do
  if [ -f "$OUT/agent_full/$ds/result.json" ]; then
    echo "[overnight] SKIP  agent_full_${ds} result exists" | tee -a "$OUT/overnight.log"
    continue
  fi
  run_logged "agent_full_${ds}" "$PY" -u run_agent.py \
    --dataset "$ds" \
    --output-dir "$OUT/agent_full/$ds" \
    --max-steps 4 \
    --candidate-tool-count 5 || true
  summarize
done

summarize
echo "[overnight] done $(date -Is)" | tee -a "$OUT/overnight.log"
