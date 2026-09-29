#!/usr/bin/env python
"""BANKSY baseline runner — paper-faithful, runs in `spatial-explorer` venv.

initialize_banksy + generate_banksy_matrix (lambda=0.8, max_m=1) + PCA20
+ leiden resolution sweep to land near n_clusters_target.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from _common import runner_main, ensure_log_normalized


def _banksy_gene_cap() -> int | None:
    """Most genes the lambda-0.8 runner hands BANKSY; None means every gene.

    BANKSY builds [X, neighbour mean, AGF] over every gene it is given and runs PCA on it. On a whole-
    transcriptome matrix (mosta_e105_cci: 8,494 x 22,385, dense) that alone took 16.5 GB and put the run past the
    machine's 30 GB guard. Above the cap it keeps the most variable genes (Seurat flavour, on the log-normalised
    data), as BANKSY's own examples do and as our Visium configuration (run_paper) does with 2,000. Adopted after
    the 2026-09-28 baseline by the owner's decision (post hoc); of the 19 run19 datasets only MOSTA has more genes
    than the cap and BANKSY in its pool. SE_BANKSY_MAX_GENES=0 gives every gene, the behaviour before.
    """
    raw = os.environ.get("SE_BANKSY_MAX_GENES", "2000").strip()
    cap = int(raw)
    return cap if cap > 0 else None


def _banksy_input(adata):
    """adata itself when it is within the cap, else a copy restricted to the cap's most variable genes."""
    cap = _banksy_gene_cap()
    if cap is None or adata.n_vars <= cap:
        return adata
    import scanpy as sc

    hv = sc.pp.highly_variable_genes(adata, n_top_genes=cap, flavor="seurat", inplace=False)
    sub = adata[:, hv["highly_variable"].to_numpy()].copy()
    print(f"[BANKSY] {adata.n_vars} genes > {cap}: using the {sub.n_vars} most variable (Seurat flavour)")
    return sub


def run(adata, n_clusters: int, seed: int):
    import numpy as np
    import pandas as pd
    from banksy.initialize_banksy import initialize_banksy
    from banksy.embed_banksy import generate_banksy_matrix
    from banksy.run_banksy import pca_umap, run_Leiden_partition

    ensure_log_normalized(adata)

    if "x" not in adata.obs.columns or "y" not in adata.obs.columns:
        coords = adata.obsm["spatial"]
        adata.obs["x"] = coords[:, 0]
        adata.obs["y"] = coords[:, 1]

    a = _banksy_input(adata)
    coord_keys = ("x", "y", "spatial")
    banksy_dict = initialize_banksy(
        a, coord_keys=coord_keys, num_neighbours=15,
        nbr_weight_decay="scaled_gaussian", max_m=1,
        plt_edge_hist=False, plt_nbr_weights=False,
        plt_agf_angles=False, plt_theta=False,
    )
    banksy_dict, mat = generate_banksy_matrix(
        a, banksy_dict, lambda_list=[0.8], max_m=1,
        plot_std=False, save_matrix=False, verbose=False,
    )
    print(f"[BANKSY] feature matrix shape: {mat.shape}")
    pca_umap(banksy_dict, pca_dims=[20], plt_remaining_var=False, add_umap=False)

    def _run_res(res):
        df, _ = run_Leiden_partition(
            banksy_dict, resolutions=[res], num_nn=50,
            num_iterations=-1, partition_seed=seed, match_labels=False,
        )
        lab = df.iloc[0]["labels"]
        arr = np.asarray(lab.dense if hasattr(lab, "dense") else lab)
        return arr, int(len(np.unique(arr)))

    sweep = []
    for res in [0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 0.7, 1.0]:
        arr, n = _run_res(res)
        print(f"[BANKSY] res={res}: {n} clusters")
        sweep.append((res, n, arr))
        if n == n_clusters:
            break
    sweep.sort(key=lambda t: abs(t[1] - n_clusters))
    best_res, best_n, best_lab = sweep[0]

    if abs(best_n - n_clusters) > 1:
        below = [t for t in sweep if t[1] < n_clusters]
        above = [t for t in sweep if t[1] > n_clusters]
        if below and above:
            lo = max(below, key=lambda t: t[1])[0]
            hi = min(above, key=lambda t: t[1])[0]
            for r in [round(float(x), 4) for x in np.linspace(lo, hi, 5)[1:-1]]:
                arr, n = _run_res(r)
                print(f"[BANKSY] refine res={r}: {n} clusters")
                if abs(n - n_clusters) < abs(best_n - n_clusters):
                    best_res, best_n, best_lab = r, n, arr
                if n == n_clusters:
                    break

    adata.obs["banksy_domains"] = pd.Series(
        best_lab.astype(str), index=adata.obs_names,
    ).astype("category")
    genes = "" if a is adata else f", {a.n_vars} HVGs"
    return "banksy_domains", f"BANKSY+leiden(res={best_res}{genes})"


def run_paper(adata, n_clusters: int, seed: int):
    """BANKSY as its paper ran the 12 DLPFC Visium sections (Singhal et al., Nat Genet 2024, Methods; prereg
    sdd_v3_deploy_pool_20260925, correction 3): counts scaled to the median library size (no log), 2,000 highly
    variable genes, lambda 0.2 (the authors' setting for Visium v1/v2 domain finding), k_geom 18 for the hexagonal
    grid, AGF (max_m 1), 20 PCs, and a Leiden resolution in 0.1-1.5 that gives the annotated layer count."""
    import numpy as np
    import pandas as pd
    from banksy.initialize_banksy import initialize_banksy
    from banksy.embed_banksy import generate_banksy_matrix
    from banksy.run_banksy import pca_umap, run_Leiden_partition
    from banksy_utils.filter_utils import filter_hvg, normalize_total
    from _common import ensure_raw_counts

    a = ensure_raw_counts(adata)
    normalize_total(a)                                             # sc.pp.normalize_total: median library size
    a, _ = filter_hvg(a, n_top_genes=2000, flavor="seurat")        # chosen on a log1p copy; values stay unlogged
    a = a.copy()
    coords = a.obsm["spatial"]
    a.obs["x"], a.obs["y"] = coords[:, 0], coords[:, 1]
    banksy_dict = initialize_banksy(
        a, coord_keys=("x", "y", "spatial"), num_neighbours=18,
        nbr_weight_decay="scaled_gaussian", max_m=1,
        plt_edge_hist=False, plt_nbr_weights=False, plt_agf_angles=False, plt_theta=False,
    )
    banksy_dict, mat = generate_banksy_matrix(
        a, banksy_dict, lambda_list=[0.2], max_m=1, plot_std=False, save_matrix=False, verbose=False,
    )
    print(f"[BANKSY paper] feature matrix shape: {mat.shape}")
    pca_umap(banksy_dict, pca_dims=[20], plt_remaining_var=False, add_umap=False)

    def _run_res(res):
        df, _ = run_Leiden_partition(banksy_dict, resolutions=[res], num_nn=50, num_iterations=-1,
                                     partition_seed=seed, match_labels=False)
        lab = df.iloc[0]["labels"]
        arr = np.asarray(lab.dense if hasattr(lab, "dense") else lab)
        return arr, int(len(np.unique(arr)))

    sweep = []
    for res in [round(0.1 * i, 1) for i in range(1, 16)]:          # 0.1 .. 1.5, as in the paper
        arr, n = _run_res(res)
        print(f"[BANKSY paper] res={res}: {n} clusters")
        sweep.append((res, n, arr))
        if n == n_clusters:
            break
    sweep.sort(key=lambda t: (abs(t[1] - n_clusters), t[0]))
    best_res, best_n, best_lab = sweep[0]
    if best_n != n_clusters:                                        # narrow the step between the bracketing pair
        below = [t for t in sweep if t[1] < n_clusters]
        above = [t for t in sweep if t[1] > n_clusters]
        if below and above:
            lo = max(below, key=lambda t: (t[1], t[0]))[0]
            hi = min(above, key=lambda t: (t[1], -t[0]))[0]
            for r in [round(float(x), 4) for x in np.linspace(min(lo, hi), max(lo, hi), 6)[1:-1]]:
                arr, n = _run_res(r)
                print(f"[BANKSY paper] refine res={r}: {n} clusters")
                if abs(n - n_clusters) < abs(best_n - n_clusters):
                    best_res, best_n, best_lab = r, n, arr
                if n == n_clusters:
                    break
    adata.obs["banksy_domains"] = pd.Series(best_lab.astype(str), index=adata.obs_names).astype("category")
    return "banksy_domains", f"BANKSY(paper DLPFC config)+leiden(res={best_res})"


if __name__ == "__main__":
    try:
        import banksy
        ver = getattr(banksy, "__version__", None)
    except Exception:
        ver = None
    runner_main("banksy", run, tool_version=ver)
