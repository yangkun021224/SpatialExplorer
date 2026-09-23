#!/usr/bin/env bash
# Prereg five said three seeds answer the SPREAD but not whether the seeding
# FIX works -- that needs a repeat at the same seed. Chained here rather than
# left as a note, so it cannot be skipped and claimed later.
#
# Passes if every tool's labels are identical point-for-point to the seed-0 run,
# not merely if the ARIs match: two different partitions can score the same.
set -u
cd /mnt/f/Resource/SpatialExplorer_Standalone || exit 1
PY=$HOME/envs/spatial-explorer/bin/python
PROBE_PID=${1:?probe pid required}
A=$PWD/outputs/seed_variance_20260913/seed0/dlpfc151673_visium
B=$PWD/outputs/seed_variance_20260913/seed0_repeat/dlpfc151673_visium
SRC=$PWD/data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample3/original_data/151673.h5ad

echo "[repeat] waiting for the three-seed probe (pid $PROBE_PID)"
while kill -0 "$PROBE_PID" 2>/dev/null; do sleep 60; done
echo "[repeat] probe finished; starting the seed-0 repeat at $(date -Is)"
mkdir -p "$B"
# --no-predict-visual: a diagnostic needs the labels in adata_cache, not the
# figures. On seed 0 the analysis finished at 03:34 and the run at 03:46 -- 13
# of the 55 minutes went to the report and the image API. Deliverable runs keep
# them; this one does not.
SPATIAL_EXPLORER_TOOL_SEED=0 "$PY" run_agent.py \
    --dataset dlpfc151673_visium --core8-pipeline --benchmark \
    --treat-unlabeled --no-predict-visual --output-dir "$B"
echo "[repeat] run rc=$? at $(date -Is)"

"$PY" scripts/score_blind_run.py --truth-from "$SRC" "$B" 2>&1 | grep -E "_domains|truth:"

echo "[repeat] label-identity check (the actual question):"
"$PY" - "$A" "$B" <<'PYEOF'
import sys, warnings
warnings.filterwarnings("ignore")
import h5py, numpy as np

def cols(path):
    with h5py.File(f"{path}/data/adata_cache.h5ad", "r") as f:
        out = {}
        for k in f["obs"]:
            if not k.endswith("_domains"):
                continue
            n = f["obs"][k]
            out[k] = (n["codes"][:] if isinstance(n, h5py.Group) else n[:])
        return out

a, b = cols(sys.argv[1]), cols(sys.argv[2])
shared = sorted(set(a) & set(b))
if not shared:
    print("  NO SHARED DOMAIN COLUMNS -- cannot check"); raise SystemExit(1)
allsame = True
for c in shared:
    same = len(a[c]) == len(b[c]) and bool(np.array_equal(a[c], b[c]))
    frac = float(np.mean(a[c] == b[c])) if len(a[c]) == len(b[c]) else float("nan")
    allsame &= same
    print(f"  {c:<20} identical={'YES' if same else 'NO ':<3} agreement={frac:.4f}")
print(f"\n  SEEDING FIX {'CONFIRMED' if allsame else 'NOT CONFIRMED'}: "
      f"same seed {'reproduces every partition point-for-point' if allsame else 'does NOT reproduce'}")
PYEOF
echo "[repeat] DONE $(date -Is)"
