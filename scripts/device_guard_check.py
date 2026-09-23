#!/usr/bin/env python3
"""Did a matrix cell computed under the old harness get the device it asked for?

Five runners (adept, ccst, const, spaceflow, spacel) set CUDA_VISIBLE_DEVICES=""
at module import because their pinned torch has no sm_89 kernels for this GPU.
`matrix_cell.py` used to `import torch` before importing the runner, in order to
record the device -- which initialises CUDA in the process and turns that
assignment into a no-op. Two tools crashed because of it. The other three ran,
and a cell that ran is the dangerous case: nothing in it says which device
produced the numbers.

This re-runs restart seed 0 under the FIXED import order and compares the labels
point-for-point with the ones already stored. Identical means the old cell is
the same measurement and may stand; different means it was computed under a
device the runner had refused, and the cell has to go.

    python scripts/device_guard_check.py --dataset celltype_merfish_retina --tool spaceflow

Truth is never loaded here. The comparison is partition against partition.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "baselines" / "runners"))
sys.path.insert(0, str(ROOT / "scripts"))

SEED = 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--tool", required=True)
    ap.add_argument("--rep", type=int, default=0)
    ap.add_argument("--run-dir", default="outputs/run20_trace_st_20260913")
    ap.add_argument("--save-labels", default=None,
                    help="write this run's labels to a .npy, so two fixed-path "
                         "runs can be compared with each other. A tool that "
                         "does not reproduce ITSELF under a fixed seed is a "
                         "different problem from a device guard being defeated, "
                         "and the two have to be told apart.")
    args = ap.parse_args()

    cell_dir = ROOT / "outputs/tool_dataset_matrix" / args.dataset / args.tool / f"rep{args.rep}"
    npz_path = cell_dir / "labels.npz"
    if not npz_path.is_file():
        print(f"no stored labels at {npz_path}")
        return 2

    import numpy as np
    import anndata as ad

    z = np.load(npz_path, allow_pickle=True)
    key = f"restart_{SEED}"
    if key not in z:
        print(f"stored cell has no {key}; restarts present: {list(z.keys())}")
        return 2
    stored = np.asarray(z[key], dtype=object)
    stored_obs = np.asarray(z["obs_names"], dtype=object)

    # Same load, same drop, same k as matrix_cell.
    import matrix_cell as mc   # safe: it no longer imports torch at module level
    cache = ROOT / args.run_dir / args.dataset / "data" / "adata_cache.h5ad"
    adata = ad.read_h5ad(str(cache))
    stale = [c for c in adata.obs.columns if c.endswith("_domains")]
    if stale:
        adata.obs.drop(columns=stale, inplace=True)
    truth = mc._truth_col(adata.obs)
    tv = adata.obs[truth]
    k = int(tv[tv.notna() & (tv.astype(str) != "nan")].nunique())

    # --- the ONLY difference from the old path: the runner is imported first,
    #     so its CUDA_VISIBLE_DEVICES assignment happens before torch loads ---
    import importlib
    runner = importlib.import_module(f"{args.tool}_runner")
    from _common import set_seed

    print(f"CUDA_VISIBLE_DEVICES after runner import = "
          f"{os.environ.get('CUDA_VISIBLE_DEVICES')!r}")
    t = sys.modules.get("torch")
    if t is not None:
        print(f"torch loaded at import time; cuda.is_available() = {t.cuda.is_available()}")

    set_seed(SEED)
    t0 = time.time()
    work = adata.copy()
    pred_col, method = runner.run(work, k, SEED)
    elapsed = round(time.time() - t0, 1)
    fresh = work.obs[pred_col].astype(str).to_numpy()

    t = sys.modules.get("torch")
    device_used = ("no_torch" if t is None
                   else ("cuda" if t.cuda.is_available() else "cpu"))

    fresh_obs = np.asarray(list(map(str, work.obs_names)), dtype=object)
    if not np.array_equal(fresh_obs, stored_obs):
        print("obs_names differ between the stored cell and this run; "
              "not comparable")
        return 2

    if args.save_labels:
        np.save(args.save_labels, fresh.astype(object), allow_pickle=True)
        print(f"fresh labels saved to {args.save_labels}")

    identical = bool(np.array_equal(fresh.astype(object), stored))
    from sklearn.metrics import adjusted_rand_score
    agree = float(adjusted_rand_score(stored.astype(str), fresh))

    old = json.loads((cell_dir / "cell.json").read_text())
    old_r0 = next((r for r in old.get("restarts", []) if r.get("seed") == SEED), {})

    print(f"\ntool={args.tool} dataset={args.dataset} seed={SEED}")
    print(f"  device_used (this run, fixed order) : {device_used}")
    print(f"  method  old={old_r0.get('method')!r}  new={method!r}")
    print(f"  elapsed old={old_r0.get('elapsed_sec')}s  new={elapsed}s")
    print(f"  labels identical point-for-point    : {identical}")
    print(f"  ARI(old, new)                       : {agree:.6f}")
    print(f"\nVERDICT: {'SAME measurement -- stored cell may stand' if identical else 'DIFFERENT -- stored cell was computed under the wrong device guard and must be discarded'}")
    return 0 if identical else 1


if __name__ == "__main__":
    sys.exit(main())
