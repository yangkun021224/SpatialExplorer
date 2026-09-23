#!/usr/bin/env python
"""ADEPT baseline runner — runs in `legacy_pyg` conda env (torch 1.11 + PyG 2.0).

ADEPT (Hu lab, Vanderbilt). Graph attention autoencoder + mclust clustering.
Uses the minimal `train_ADEPT` path (no DE/imputation) → embedding in obsm['ade']
→ mclust via subprocess (matches GraphST/STAGATE pattern in this repo).

CUDA forced OFF: legacy_pyg torch 1.11 cu102 lacks sm_89 kernels (RTX 4090). See gotcha G7.

Invoke:
    conda run -n legacy_pyg python baselines/runners/adept_runner.py \
        --dataset dlpfc_151673 --seed 42 --out outputs/baselines/dlpfc_151673/adept
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = ""  # MUST be before torch import (sm_89 unsupported)
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# rpy2 (imported transitively by GAAE/ADEPT) auto-detects R_HOME=/usr/lib/R — an old
# SYSTEM R (< 4.0) — and fatally crashes on init ("no .Internal compareNumericVersion
# / unable to initialize the JIT"), which kills the whole process before our own
# mclust subprocess can run. Bind R_HOME to THIS env's r-base (legacy_pyg ships 4.2)
# so GAAE's internal rpy2-mclust initialises cleanly. Must be set before GAAE import.
os.environ["R_HOME"] = str(Path(sys.prefix) / "lib" / "R")

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
# ADEPT source (GAAE package)
_ADEPT_SRC = _HERE.parent / "tools_src" / "ADEPT-main"
sys.path.insert(0, str(_ADEPT_SRC))

from _common import runner_main, ensure_raw_counts, mclust_via_subprocess


def run(adata, n_clusters: int, seed: int):
    import scanpy as sc
    import numpy as np
    import pandas as pd
    import GAAE

    # ── Preprocess (ADEPT default: HVG 3000 on raw counts → normalize → log1p → scale) ──
    adata_p = ensure_raw_counts(adata)
    sc.pp.filter_genes(adata_p, min_cells=50)
    sc.pp.highly_variable_genes(adata_p, flavor="seurat_v3", n_top_genes=3000)
    sc.pp.normalize_total(adata_p, target_sum=1e4)
    sc.pp.log1p(adata_p)
    sc.pp.scale(adata_p, zero_center=False, max_value=10)

    # ── Spatial kNN graph ──
    GAAE.get_kNN(adata_p, rad_cutoff=None, k_cutoff=6, model="KNN")

    # ── Train ADEPT → embedding in obsm['ade'] (set in-place before its internal
    #    rpy2-mclust call, which we bypass — that call crashes in this env). ──
    try:
        n_epochs = int(os.getenv("SE_ADEPT_EPOCHS", "1000"))
    except ValueError:
        n_epochs = 1000
    n_epochs = max(1, n_epochs)

    print(
        f"[ADEPT] n_obs={adata_p.n_obs}, n_vars={adata_p.n_vars}, "
        f"K={n_clusters}, epochs={n_epochs}"
    )
    adata_p.obs["Ground Truth"] = "0"  # placeholder so ADEPT's internal ARI call doesn't KeyError early
    try:
        # device_id must be the STRING GAAE expects, not an int. Its line is
        #     device = torch.device('cuda:' + device_id if cuda_available else 'cpu')
        # which concatenates, so an int raises TypeError whenever a GPU is
        # present -- and GAAE has no "-1 means CPU" convention, that was this
        # caller's invention. The vendored default is '0'; use it, and let the
        # expression's own `else 'cpu'` handle a machine without a GPU.
        GAAE.train_ADEPT(
            adata_p, n_epochs=n_epochs, num_cluster=n_clusters, device_id="0",
        )
    except Exception as e:
        # The expected failure is ADEPT's internal rpy2 mclust, which happens
        # AFTER the embedding is written to obsm['ade']. This except clause used
        # to swallow every exception with that explanation, so a failure that
        # happened BEFORE the embedding existed was reported downstream as
        # "ADEPT produced no embedding" with the real cause discarded. Keep the
        # exception so the message below can name it.
        train_error = e
        print(f"[ADEPT] train_ADEPT raised {type(e).__name__}; "
              f"checking whether the embedding was written before it did",
              file=sys.stderr)
    else:
        train_error = None

    emb_key = next((k for k in ("ade", "ADEPT", "STAGATE", "test") if k in adata_p.obsm), None)
    if emb_key is None:
        if train_error is not None:
            raise RuntimeError(
                f"ADEPT produced no embedding (obsm keys = {list(adata_p.obsm)}); "
                f"train_ADEPT failed first with "
                f"{type(train_error).__name__}: {train_error}"
            ) from train_error
        raise RuntimeError(
            f"ADEPT produced no embedding and train_ADEPT did not raise; "
            f"obsm keys = {list(adata_p.obsm)}")
    if train_error is not None:
        print(f"[ADEPT] embedding '{emb_key}' present despite "
              f"{type(train_error).__name__}; proceeding with our own mclust",
              file=sys.stderr)
    emb = np.asarray(adata_p.obsm[emb_key], dtype=np.float64)
    adata_out = adata_p

    # ── mclust via subprocess (paper-faithful, EEE) ──
    method_used = "mclust"
    try:
        labels = mclust_via_subprocess(
            emb, list(adata_out.obs_names), n_clusters, seed, model_name="EEE",
        )
        labels = labels.astype(int).astype(str)
    except Exception as e:
        print(f"[ADEPT] mclust failed ({type(e).__name__}: {e}); KMeans fallback",
              file=sys.stderr)
        from sklearn.cluster import KMeans
        km = KMeans(n_clusters=n_clusters, random_state=seed, n_init=10).fit(emb)
        labels = pd.Series(km.labels_.astype(str), index=adata_out.obs_names)
        method_used = "kmeans"

    col = "adept_domains"
    adata.obs[col] = (
        pd.Series(labels.values, index=adata_out.obs_names)
        .reindex(adata.obs_names).fillna("unassigned").astype("category")
    )
    return col, f"ADEPT+{method_used}"


if __name__ == "__main__":
    try:
        import GAAE  # noqa
        ver = "ADEPT-main"
    except Exception:
        ver = None
    runner_main("adept", run, tool_version=ver)
