"""MENDER baseline runner.

Env: mender_env (py3.9 + CPU-only)

MENDER (Yuan 2024, Nat Comms) needs a `ct` column with categorical cell
types. For DLPFC where GT is layer-only, we generate a leiden clustering
on log-normalized expression as proxy cell-type, per the MENDER tutorial
"unsupervised" workflow.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ensure_log_normalized, runner_main


def run(adata, n_clusters: int, seed: int):
    import scanpy as sc
    import MENDER

    ensure_log_normalized(adata)

    if "clust_annot" in adata.obs.columns:
        adata.obs["ct"] = adata.obs["clust_annot"].astype(str).astype("category")
        ct_source = "clust_annot"
    elif "cell_type" in adata.obs.columns:
        adata.obs["ct"] = adata.obs["cell_type"].astype(str).astype("category")
        ct_source = "cell_type"
    else:
        # Proxy "cell type": leiden on PCA (MENDER unsupervised mode)
        sc.pp.highly_variable_genes(adata, n_top_genes=2000, flavor="seurat")
        sc.pp.pca(adata, n_comps=30, random_state=seed)
        sc.pp.neighbors(adata, n_neighbors=15, random_state=seed)
        sc.tl.leiden(adata, resolution=0.5, key_added="ct", random_state=seed)
        adata.obs["ct"] = adata.obs["ct"].astype("category")
        ct_source = "leiden_proxy"

    batch_source = None
    for candidate in ("slice_id", "source_experiment", "Slice", "slice", "batch"):
        if candidate in adata.obs.columns and adata.obs[candidate].nunique(dropna=False) > 1:
            batch_source = candidate
            break
    if batch_source is None:
        adata.obs["_batch"] = "0"
    else:
        adata.obs["_batch"] = adata.obs[batch_source].astype(str)
    adata.obs["_batch"] = adata.obs["_batch"].astype("category")

    mender = MENDER.MENDER(adata, batch_obs="_batch", ct_obs="ct",
                          verbose=0, random_seed=seed)
    mender.prepare()
    mender.set_MENDER_para(nn_mode="ring", nn_para=6, n_scales=6)
    mender.run_representation_mp(mp=8)
    # `target_k` controls leiden resolution; sweep if first try collapses.
    best_labels, best_diff, best_n = None, 1e9, 0
    for tk in [n_clusters, -1, -0.5, -0.1, -0.05, -0.01, -0.001, 1.0, 2.0]:
        try:
            mender.run_clustering_normal(target_k=tk)
        except Exception as e:
            print(f"[MENDER] target_k={tk} failed: {e}")
            continue
        lab = mender.adata_MENDER.obs["MENDER"].astype(str).values
        n = len(set(lab))
        diff = abs(n - n_clusters)
        if diff < best_diff:
            best_diff, best_n, best_labels = diff, n, lab.copy()
        if n == n_clusters:
            break
    if best_labels is None:
        raise RuntimeError("MENDER produced no valid clustering")
    labels = best_labels
    print(f"[MENDER] best n_clusters={best_n}, target={n_clusters}")
    # MENDER's concatenate adds "-<batch_idx>" suffix; strip it for reindex
    import pandas as pd
    out_names = mender.adata_MENDER.obs_names
    if all(n.endswith("-0") for n in out_names[:10]):
        # Strip trailing "-0" added by AnnData.concatenate with single batch
        stripped = [n[:-2] for n in out_names]
        s = pd.Series(labels, index=stripped)
    else:
        s = pd.Series(labels, index=out_names)
    s = s.reindex(adata.obs_names).fillna("unassigned")
    print(f"[MENDER] reindex hit rate: {(s != 'unassigned').sum()}/{len(s)}")
    adata.obs["mender_domains"] = s.astype("category")
    return "mender_domains", f"MENDER+{ct_source}+batch={batch_source or 'single'}(k={n_clusters})"


if __name__ == "__main__":
    try:
        import MENDER
        version = getattr(MENDER, "__version__", None)
    except Exception:
        version = None
    runner_main("mender", run, tool_version=version)
