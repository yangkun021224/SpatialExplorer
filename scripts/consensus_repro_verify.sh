#!/usr/bin/env bash
# The decisive test: two identical full runs, then ARI between their consensus
# columns. The offline probe said pooling takes stagate's own reproducibility
# from 0.72 to 0.94; this asks what it does to the thing the pipeline hands over.
# --no-predict-visual: a label-level check does not need the figures.
set -u
cd /mnt/f/Resource/SpatialExplorer_Standalone || exit 1
PY=$HOME/envs/spatial-explorer/bin/python
ROOT=$PWD/outputs/consensus_repro_20260913
SRC=$PWD/data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample3/original_data/151673.h5ad

for R in a b; do
  OUT="$ROOT/run$R/dlpfc151673_visium"
  [ -f "$ROOT/run$R.DONE" ] && { echo "[run$R] SKIP (DONE)"; continue; }
  mkdir -p "$OUT"
  echo "[run$R] start $(date -Is)"
  SPATIAL_EXPLORER_TOOL_SEED=0 "$PY" run_agent.py \
      --dataset dlpfc151673_visium --core8-pipeline --benchmark \
      --treat-unlabeled --no-predict-visual --output-dir "$OUT"
  rc=$?; echo "[run$R] rc=$rc $(date -Is)"
  [ $rc -eq 0 ] && echo rc=0 > "$ROOT/run$R.DONE"
  "$PY" scripts/score_blind_run.py --truth-from "$SRC" "$OUT" 2>&1 | grep -E "_domains|truth:"
done

echo "[verify] consensus reproducibility, partition-level (labels are arbitrary):"
"$PY" - "$ROOT/runa/dlpfc151673_visium" "$ROOT/runb/dlpfc151673_visium" <<'PYEOF'
import sys, warnings
warnings.filterwarnings("ignore")
import h5py, numpy as np
from sklearn.metrics import adjusted_rand_score as ari

def cols(p):
    with h5py.File(f"{p}/data/adata_cache.h5ad") as f:
        return {k: (f["obs"][k]["codes"][:] if isinstance(f["obs"][k], h5py.Group)
                    else f["obs"][k][:]) for k in f["obs"] if k.endswith("_domains")}

a, b = cols(sys.argv[1]), cols(sys.argv[2])
print(f"  {'column':<20}{'ARI(a,b)':>10}{'n_dom a/b':>12}")
for c in sorted(set(a) & set(b)):
    print(f"  {c:<20}{ari(a[c], b[c]):>10.4f}{f'{len(set(a[c]))}/{len(set(b[c]))}':>12}")
cons = "consensus_domains"
if cons in a and cons in b:
    v = ari(a[cons], b[cons])
    print(f"\n  consensus reproducibility {v:.4f} — was 0.6521 before pooling")
    print(f"  {'PASS' if v >= 0.90 else 'STILL BELOW 0.90'}")
PYEOF
echo "[verify] DONE $(date -Is)"
