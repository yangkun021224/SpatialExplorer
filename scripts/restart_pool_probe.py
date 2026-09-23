#!/usr/bin/env python3
"""Pooling the restarts against selecting one of them, judged on reproducibility.

Prereg six fixed the rule before this ran: adoption needs the pooled scheme to
reproduce better than the current best-of-5 AND to reach 0.90, with cluster count
== k as a degeneracy guard. ARI against the annotation is reported and does not
decide.

The template's restart loop keeps only the PAS-best. This runs the same loop with
the selection removed, so every restart's labels survive, twice, and compares the
two schemes on ARI between the two runs.
"""
from __future__ import annotations

import json
import os
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

CACHE = (ROOT / "outputs/seed_variance_20260913/seed0/dlpfc151673_visium"
              "/data/adata_cache.h5ad")
TRUTH = (ROOT / "data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample3"
              "/original_data/151673.h5ad")
K = 7          # this section's ladder centre in the bench harness
TOOL = "stagate"


def all_restarts(seed_env: int = 0) -> list:
    """Every restart's labels, with the PAS-best selection removed."""
    import anndata as ad
    import numpy as np
    import pandas as pd

    from baselines.runners._common import set_seed
    from baselines.runners.stagate_runner import run as run_stagate

    os.environ["SPATIAL_EXPLORER_TOOL_SEED"] = str(seed_env)
    import random as _r
    import torch
    _r.seed(seed_env); np.random.seed(seed_env); torch.manual_seed(seed_env)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed_env)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False

    base = ad.read_h5ad(CACHE)
    for c in list(base.obs.columns):
        if c.endswith("_domains"):
            del base.obs[c]

    out = []
    for s in (0, 1, 2, 3, 4):
        set_seed(s)
        a = base.copy()
        col, _ = run_stagate(a, n_clusters=K, seed=s)
        out.append(pd.Categorical(a.obs[col]).codes.copy())
        print(f"    restart seed={s} n_dom={len(set(out[-1]))}", flush=True)
    return out


def consensus(parts, k):
    import numpy as np
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import squareform

    n = len(parts[0])
    C = np.zeros((n, n), dtype=np.float32)
    for p in parts:
        C += (np.asarray(p)[:, None] == np.asarray(p)[None, :]).astype(np.float32)
    C /= len(parts)
    D = np.clip(1.0 - C, 0.0, 1.0)
    np.fill_diagonal(D, 0.0)
    return fcluster(linkage(squareform(D, checks=False), method="average"),
                    k, criterion="maxclust")


def main() -> int:
    import numpy as np
    from sklearn.metrics import adjusted_rand_score as ari

    print("run 1 of 2"); R1 = all_restarts()
    print("run 2 of 2"); R2 = all_restarts()

    # PAS is computed on coordinates + labels, exactly as the template does.
    import anndata as ad
    from spatial_explorer.ground_truth import compute_pas
    adata = ad.read_h5ad(CACHE)
    sp = np.asarray(adata.obsm["spatial"], float)[:, :2]

    def pas(lab):
        return float(compute_pas(np.asarray(lab).astype(str), sp).get("pas", 1.0))

    best1 = min(R1, key=pas)
    best2 = min(R2, key=pas)
    pool1, pool2 = consensus(R1, K), consensus(R2, K)

    import h5py
    with h5py.File(TRUTH) as f:
        n = f["obs"]["original_domain"]
        t = (n["codes"][:] if isinstance(n, h5py.Group) else n[:])

    rows = [
        ("best-of-5 (current)", ari(best1, best2), len(set(best1)), ari(t, best1)),
        ("pool-all-5 (proposed)", ari(pool1, pool2), len(set(pool1)), ari(t, pool1)),
    ]
    print(f"\n{'scheme':<24}{'ARI(run1,run2)':>16}{'n_clusters':>12}{'ARI vs truth':>14}")
    print("-" * 66)
    for name, rep, nk, acc in rows:
        print(f"{name:<24}{rep:>16.4f}{nk:>12}{acc:>14.4f}")

    rep_best, rep_pool = rows[0][1], rows[1][1]
    nk_pool = rows[1][2]
    verdict = (rep_pool > rep_best and rep_pool >= 0.90 and nk_pool == K)
    print(f"\nprereg six: pooled must beat {rep_best:.4f}, reach 0.90, and give k={K}")
    print(f"  -> {'ADOPT' if verdict else 'DO NOT ADOPT'}"
          f"  (beats={rep_pool>rep_best}, >=0.90={rep_pool>=0.90}, k ok={nk_pool==K})")
    print("\nARI against the annotation is reported above and did not enter this decision.")
    print("One section (dlpfc151673). The verdict holds for this section only.")

    out = ROOT / "outputs/restart_pool_probe.json"
    out.write_text(json.dumps(
        {"rows": [{"scheme": r[0], "reproducibility": r[1],
                   "n_clusters": int(r[2]), "ari_vs_truth": r[3]} for r in rows],
         "adopt": bool(verdict), "k": K, "section": "dlpfc151673"}, indent=2))
    print(f"written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
