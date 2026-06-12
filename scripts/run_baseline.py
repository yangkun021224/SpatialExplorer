#!/usr/bin/env python
"""Independent baseline runner — no agent, paper-faithful hyperparameters.

The agent layer is on trial in the Nature Methods submission. Reviewers
will ask: does the LLM actually deliver paper performance, or does it
silently degrade tool output? This script answers that by running each
spatial-domain tool DIRECTLY (paper-default kwargs, no LLM in the loop)
against the same datasets and ground-truth labels the agent runs on.

Output format (per (dataset, tool) pair):
    outputs/baselines/<dataset>/<tool>/result.json
    {
        "dataset": str,
        "tool": str,
        "ari": float,
        "nmi": float,
        "pas": float,
        "n_clusters_target": int,
        "n_clusters_actual": int,
        "elapsed_sec": float,
        "seed": int,
        "gated_out": bool,         # True if max_spots/platform gating blocked the run
        "gating_reason": str|None, # populated when gated_out
        "error": str|None,
        "tool_version": str|None,
        "n_obs": int,
        "n_vars": int,
        "platform": str,
        "ground_truth_col": str,
    }

Reuses `run_agent._load_data` so GT injection, native_obs_cols, and
clean_obs logic are identical to the agent path. The only divergence
is what happens AFTER load — agent goes through PlannerAgent, baseline
goes straight to the tool's verified upstream API.
"""
from __future__ import annotations

import os

# Force non-interactive matplotlib backend BEFORE any other import.
# BANKSY's initialize_banksy implicitly creates matplotlib figures
# inside its preprocessing (despite plt_*=False kwargs disabling
# *display*), and WSL has no X server — Qt backend dumps core.
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import argparse
import json
import random
import sys
import time
import traceback
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO))
sys.path.insert(0, str(_REPO / "src"))

import matplotlib
matplotlib.use("Agg")

import numpy as np


# ── Determinism setup ────────────────────────────────────────────────
def _set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    try:
        import torch
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
    except ImportError:
        pass


# ── DLPFC n_clusters resolution (Br5595 group has 5, others 7) ──────
_DLPFC_5LAYER_SLICES = {"151669", "151670", "151671", "151672"}
_INVALID_GT_LABELS = {
    "", "nan", "na", "n/a", "none", "null",
    "unlabeled", "unassigned", "unknown",
}


def _valid_gt_mask(series):
    s = series.astype("string").str.strip().str.lower()
    return series.notna() & ~s.isin(_INVALID_GT_LABELS)


def _gt_n_classes(series) -> int:
    mask = _valid_gt_mask(series)
    if int(mask.sum()) == 0:
        return 0
    return int(series[mask].astype("string").str.strip().nunique(dropna=True))


def _resolve_n_clusters(
    dataset: str,
    adata,
    ground_truth_col: str | None = None,
) -> int:
    """Pick n_clusters from configured GT if available, else dataset hint."""
    if ground_truth_col and ground_truth_col in adata.obs.columns:
        n = _gt_n_classes(adata.obs[ground_truth_col])
        if n >= 2:
            return n

    gt_col = None
    for cand in (
        "ground_truth_layer", "ground_truth_region",
        "ground_truth_cell_type", "annotation", "Region", "original_clusters",
        "label", "tissue",
    ):
        if cand in adata.obs.columns:
            gt_col = cand
            break
    if gt_col is not None:
        n = _gt_n_classes(adata.obs[gt_col])
        if n >= 2:
            return n
    if dataset.startswith("dlpfc_"):
        sid = dataset.split("_", 1)[1]
        return 5 if sid in _DLPFC_5LAYER_SLICES else 7
    if dataset == "dlpfc":
        return 7
    if dataset == "mosta_e9.5":
        return 12
    if dataset == "mosta_e11.5":
        return 19
    if dataset == "mosta_e12.5":
        return 23
    if dataset == "mosta_e14.5":
        return 26
    if dataset in ("mosta_e16.5", "stereo_seq_mosta"):
        return 25
    if dataset.startswith("xenium_janesick_breast_rep"):
        return 20
    if dataset == "xenium_janesick_visium_paired":
        return 11
    return 7


def _spatial_key(adata) -> str | None:
    for key in ("spatial", "X_spatial", "spatial_coords", "X_spatial_coords"):
        if key in adata.obsm:
            return key
    return None


def _batch_col(adata) -> str | None:
    for col in ("slices", "slice_id", "source_experiment", "Slice", "slice", "_batch", "batch"):
        if col in adata.obs.columns and adata.obs[col].nunique(dropna=False) > 1:
            return col
    return None


def _pas_score(coords, labels, k: int = 10) -> tuple[float | None, int, int]:
    import pandas as pd
    from sklearn.neighbors import NearestNeighbors

    coords = np.asarray(coords)
    labels = pd.Series(labels).astype("string").fillna("").astype(str).to_numpy()
    n = int(coords.shape[0])
    if n <= 1:
        return None, 0, n
    indices = NearestNeighbors(n_neighbors=min(k + 1, n)).fit(coords).kneighbors(
        return_distance=False
    )
    abnormal = 0
    evaluated = 0
    for i, row in enumerate(indices):
        neigh = row[row != i][:k]
        if len(neigh) == 0:
            continue
        evaluated += 1
        if int(np.sum(labels[neigh] != labels[i])) > (len(neigh) / 2):
            abnormal += 1
    if evaluated == 0:
        return None, 0, n
    return round(float(abnormal / evaluated), 6), abnormal, evaluated


def _compute_pas_metrics(adata, pred_col: str, *, k: int = 10) -> dict[str, Any]:
    spatial_key = _spatial_key(adata)
    if spatial_key is None or pred_col not in adata.obs.columns:
        return {}
    batch_col = _batch_col(adata)
    coords_all = adata.obsm[spatial_key]
    labels_all = adata.obs[pred_col]
    if batch_col is None:
        pas, abnormal, evaluated = _pas_score(coords_all, labels_all, k=k)
        return {
            "pas": pas,
            "pas_k": k,
            "pas_spatial_key": spatial_key,
            "pas_n_abnormal": abnormal,
            "pas_n_evaluated": evaluated,
        }
    by_slice: dict[str, float | None] = {}
    total_abnormal = 0
    total_evaluated = 0
    batch_values = adata.obs[batch_col].astype("string")
    for slice_id in batch_values.dropna().unique().tolist():
        mask = batch_values == slice_id
        pas, abnormal, evaluated = _pas_score(
            coords_all[mask.to_numpy()],
            labels_all[mask],
            k=k,
        )
        by_slice[str(slice_id)] = pas
        total_abnormal += abnormal
        total_evaluated += evaluated
    numeric = [value for value in by_slice.values() if value is not None]
    return {
        "pas": round(float(total_abnormal / total_evaluated), 6) if total_evaluated else None,
        "pas_k": k,
        "pas_spatial_key": spatial_key,
        "pas_batch_col": batch_col,
        "pas_n_slices": len(by_slice),
        "pas_macro_by_slice": round(float(sum(numeric) / len(numeric)), 6) if numeric else None,
        "pas_by_slice": by_slice,
        "pas_n_abnormal": total_abnormal,
        "pas_n_evaluated": total_evaluated,
    }


# ── Gating: tools.json hard_requirements + platform_compatibility ───
def _load_tool_meta(tool: str) -> dict:
    tools_path = _REPO / "src" / "spatial_explorer" / "tool_registry" / "tools.json"
    with open(tools_path) as f:
        reg = json.load(f)
    for td in reg["tools"]:
        if td["id"] == tool:
            return td
    raise KeyError(f"tool {tool!r} not in tools.json")


def _check_gating(tool: str, n_obs: int, platform: str) -> tuple[bool, str | None]:
    """Return (gated_out, reason). True → skip the run.

    Hard gates: min_spots / max_spots from tools.json hard_requirements
    (these are the bounds the upstream tool truly cannot handle).

    Note: ``platform_compatibility`` is a *scoring* factor in the agent's
    tool_selector (0.0 contribution if mismatch), NOT a hard gate — Novae
    on stereo_seq scores low but still runs. The baseline preserves that
    semantics so we measure raw tool capability, not selector policy.
    """
    meta = _load_tool_meta(tool)
    feat = meta.get("data_feature_match", {})
    hard = feat.get("hard_requirements", {})

    max_spots = hard.get("max_spots")
    if max_spots is not None and n_obs > max_spots:
        return True, f"n_obs={n_obs} > max_spots={max_spots}"

    min_spots = hard.get("min_spots")
    if min_spots is not None and n_obs < min_spots:
        return True, f"n_obs={n_obs} < min_spots={min_spots}"

    plats = feat.get("platform_compatibility", [])
    if plats and platform not in plats:
        print(f"[baseline] WARN: platform {platform!r} not in tools.json "
              f"platform_compatibility={plats} — running anyway (soft gate)")

    return False, None


_DATASET_N_OBS_HINTS = {
    # Janesick et al. 2023 Xenium breast cancer technical replicates.
    # These hints let hard tool gates produce a skipped result even when the
    # raw dataset is not present in the local checkout.
    "xenium_janesick_breast_rep1": 167780,
    "xenium_janesick_breast_rep2": 118752,
}


# ── Per-tool runners ─────────────────────────────────────────────────
# Each runner returns the canonical column name it wrote into adata.obs.

def _ensure_log_normalized(adata) -> None:
    import scanpy as sc
    from scipy.sparse import issparse

    x = adata.X
    mx = float(x.data.max() if issparse(x) and x.nnz else (x.max() if not issparse(x) else 0))
    if mx > 30:
        if adata.raw is None:
            adata.raw = adata.copy()
        sc.pp.normalize_total(adata, target_sum=1e4)
        sc.pp.log1p(adata)


def _looks_like_raw_counts(x) -> bool:
    """Heuristic: integer-valued non-negative array → likely raw counts."""
    from scipy.sparse import issparse
    if issparse(x):
        if x.nnz == 0:
            return True
        sample = x.data[: min(10000, x.nnz)]
    else:
        flat = np.asarray(x).ravel()
        if flat.size == 0:
            return True
        sample = flat[: min(10000, flat.size)]
    sample = np.asarray(sample)
    if (sample < 0).any():
        return False
    return bool(np.all(np.abs(sample - np.round(sample)) < 1e-6))


def _nonnegative_high_range(x) -> bool:
    """Return True for non-negative matrices that are unlikely to be log1p data."""
    from scipy.sparse import issparse
    if issparse(x):
        data = x.data
        if data.size == 0:
            return True
        mn = float(data.min())
        mx = float(data.max())
    else:
        arr = np.asarray(x)
        if arr.size == 0:
            return True
        mn = float(np.nanmin(arr))
        mx = float(np.nanmax(arr))
    return bool(mn >= 0 and mx > 30)


def _ensure_raw_counts(adata):
    """Return a NEW adata with raw counts in .X (does not mutate caller)."""
    from scipy.sparse import issparse

    if adata.raw is not None:
        out = adata.raw.to_adata()
        out.obsm = adata.obsm.copy()
        out.uns = adata.uns.copy()
        return out
    for layer_name in (
        "counts", "count", "raw_counts", "raw_count", "umi", "umis",
        "UMI", "UMIs", "Count", "Counts",
    ):
        if layer_name in adata.layers:
            candidate = adata.layers[layer_name]
            if _looks_like_raw_counts(candidate):
                out = adata.copy()
                out.X = candidate.copy()
                return out
    if _looks_like_raw_counts(adata.X):
        return adata.copy()
    if _nonnegative_high_range(adata.X):
        print(
            "[baseline] WARNING: no integer raw count layer; using non-negative "
            "high-range X as pseudo-counts"
        )
        return adata.copy()
    out = adata.copy()
    if issparse(out.X):
        out.X.data = np.expm1(out.X.data)
    else:
        out.X = np.expm1(out.X)
    print("[baseline] WARNING: no raw counts available; using expm1 approximation")
    return out


def _matrix_max(x) -> float:
    from scipy.sparse import issparse
    if issparse(x):
        return float(x.data.max() if x.nnz else 0)
    return float(np.asarray(x).max())


def run_graphst(adata, n_clusters: int, seed: int):
    import scanpy as sc
    import torch
    from GraphST import GraphST
    from GraphST.utils import clustering

    _ensure_log_normalized(adata)  # populates adata.raw with counts if X was raw
    adata_gst = _ensure_raw_counts(adata)
    print(f"[GraphST] raw-counts max={_matrix_max(adata_gst.X):.1f}")
    sc.pp.filter_genes(adata_gst, min_cells=50)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[GraphST] device={device}, n_obs={adata_gst.n_obs}, n_vars={adata_gst.n_vars}, n_clusters={n_clusters}")
    model = GraphST.GraphST(adata=adata_gst, device=device, random_seed=seed)
    adata_gst = model.train()

    method_used = "mclust"
    try:
        # GraphST paper protocol: PCA(20) on emb → Mclust(EEE,K) → refine_label(radius=50)
        # The packaged clustering(method='mclust') uses rpy2 which is broken in our venv;
        # we replicate the same sequence via the r_spatial subprocess bridge.
        from sklearn.decomposition import PCA
        from GraphST.utils import refine_label
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "baselines" / "runners"))
        from _common import mclust_via_subprocess  # type: ignore
        pca = PCA(n_components=20, random_state=42)
        adata_gst.obsm["emb_pca"] = pca.fit_transform(adata_gst.obsm["emb"].copy())
        labels_series = mclust_via_subprocess(
            adata_gst.obsm["emb_pca"],
            list(adata_gst.obs_names),
            n_clusters=n_clusters,
            seed=seed,
            model_name="EEE",
        )
        adata_gst.obs["domain"] = labels_series.astype(str).values
        adata_gst.obs["domain"] = refine_label(adata_gst, radius=50, key="domain")
    except Exception as e:
        print(f"[GraphST] mclust failed ({type(e).__name__}: {e}); falling back to leiden")
        clustering(adata_gst, n_clusters=n_clusters, radius=50,
                   method="leiden", refinement=True)
        method_used = "leiden"

    import pandas as pd
    labels = pd.Series(
        adata_gst.obs["domain"].astype(str).values,
        index=adata_gst.obs_names,
    ).reindex(adata.obs_names).fillna("unassigned").astype("category")
    adata.obs["graphst_domains"] = labels
    return "graphst_domains", f"GraphST+{method_used}"


def run_stagate(adata, n_clusters: int, seed: int):
    import scanpy as sc
    import torch
    import STAGATE_pyG

    # STAGATE paper protocol (per the official DLPFC tutorial):
    #   1. Select 3000 HVGs via seurat_v3 on RAW counts
    #   2. normalize_total(1e4) + log1p
    #   3. Cal_Spatial_Net + train_STAGATE
    #   4. Mclust(EEE, G=K) on STAGATE embedding
    # We must do HVG BEFORE log-normalization because seurat_v3 expects raw counts.
    adata_st = _ensure_raw_counts(adata)
    try:
        sc.pp.highly_variable_genes(adata_st, n_top_genes=3000, flavor="seurat_v3")
    except Exception as e:
        print(f"[STAGATE] HVG (seurat_v3 on raw) failed ({type(e).__name__}: {e}); using all genes")
    sc.pp.normalize_total(adata_st, target_sum=1e4)
    sc.pp.log1p(adata_st)

    is_visium = "spatial" in adata.uns and any(
        isinstance(v, dict) and "images" in v
        for v in adata.uns.get("spatial", {}).values()
    )
    if is_visium:
        STAGATE_pyG.Cal_Spatial_Net(adata_st, rad_cutoff=150, model="Radius", verbose=True)
        mean_deg = float(adata_st.uns["Spatial_Net"].shape[0]) / float(adata_st.n_obs)
        if mean_deg < 3:
            STAGATE_pyG.Cal_Spatial_Net(adata_st, rad_cutoff=200, model="Radius", verbose=True)
    else:
        STAGATE_pyG.Cal_Spatial_Net(adata_st, k_cutoff=6, model="KNN", verbose=True)
    STAGATE_pyG.Stats_Spatial_Net(adata_st)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[STAGATE] device={device}, n_obs={adata_st.n_obs}, n_vars={adata_st.n_vars}, n_clusters={n_clusters}")
    adata_st = STAGATE_pyG.train_STAGATE(
        adata_st, hidden_dims=[512, 30], n_epochs=1000, lr=0.001,
        key_added="STAGATE", random_seed=seed, device=device, verbose=True,
    )

    method_used = "mclust"
    try:
        # STAGATE paper protocol: Mclust(modelNames="EEE", G=K) on the STAGATE embedding.
        # The packaged STAGATE_pyG.mclust_R uses rpy2 which is broken in our venv;
        # we use the r_spatial subprocess bridge instead.
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "baselines" / "runners"))
        from _common import mclust_via_subprocess  # type: ignore
        labels_series = mclust_via_subprocess(
            adata_st.obsm["STAGATE"],
            list(adata_st.obs_names),
            n_clusters=n_clusters,
            seed=seed,
            model_name="EEE",
        )
        labels = labels_series.astype(str)
    except Exception as e:
        print(f"[STAGATE] mclust failed ({type(e).__name__}: {e}); falling back to leiden")
        sc.pp.neighbors(adata_st, use_rep="STAGATE", n_neighbors=15)
        best, best_diff = None, None
        for res in [0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 0.7, 1.0]:
            sc.tl.leiden(adata_st, resolution=res, key_added="_tmp")
            n = adata_st.obs["_tmp"].nunique()
            diff = abs(n - n_clusters)
            if best_diff is None or diff < best_diff:
                best, best_diff = adata_st.obs["_tmp"].copy(), diff
            if n == n_clusters:
                break
        labels = best
        method_used = "leiden"

    import pandas as pd
    adata.obs["stagate_domains"] = (
        pd.Series(labels.astype(str).values, index=adata_st.obs_names)
        .reindex(adata.obs_names).fillna("unassigned").astype("category")
    )
    return "stagate_domains", f"STAGATE+{method_used}"


def run_banksy(adata, n_clusters: int, seed: int):
    import pandas as pd
    from banksy.initialize_banksy import initialize_banksy
    from banksy.embed_banksy import generate_banksy_matrix
    from banksy.run_banksy import pca_umap, run_Leiden_partition

    _ensure_log_normalized(adata)

    if "x" not in adata.obs.columns or "y" not in adata.obs.columns:
        coords = adata.obsm["spatial"]
        adata.obs["x"] = coords[:, 0]
        adata.obs["y"] = coords[:, 1]

    coord_keys = ("x", "y", "spatial")
    banksy_dict = initialize_banksy(
        adata, coord_keys=coord_keys, num_neighbours=15,
        nbr_weight_decay="scaled_gaussian", max_m=1,
        plt_edge_hist=False, plt_nbr_weights=False,
        plt_agf_angles=False, plt_theta=False,
    )
    banksy_dict, mat = generate_banksy_matrix(
        adata, banksy_dict, lambda_list=[0.8], max_m=1,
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
            lo, hi = max(below, key=lambda t: t[1])[0], min(above, key=lambda t: t[1])[0]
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
    return "banksy_domains", f"BANKSY+leiden(res={best_res})"


def run_novae(adata, n_clusters: int, seed: int):
    import torch
    import novae

    _ensure_log_normalized(adata)
    novae.spatial_neighbors(adata)

    primary, fallback = _novae_checkpoint_pair(adata)
    try:
        model = novae.Novae.from_pretrained(primary)
        ckpt = primary
    except Exception as e:
        print(f"[Novae] primary ckpt failed ({type(e).__name__}: {e}); "
              f"trying {fallback}")
        model = novae.Novae.from_pretrained(fallback)
        ckpt = fallback

    accelerator = "gpu" if torch.cuda.is_available() else "cpu"
    print(f"[Novae] accelerator={accelerator}, ckpt={ckpt}, n_domains={n_clusters}")
    model.compute_representations(adata, zero_shot=True, accelerator=accelerator)

    try:
        key = model.assign_domains(adata, n_domains=n_clusters)
    except Exception as e:
        print(f"[Novae] n_domains failed ({type(e).__name__}: {e}); falling back to level=7")
        key = model.assign_domains(adata, level=7)
    if key not in adata.obs.columns:
        raise RuntimeError(f"assign_domains key {key!r} not in obs")
    adata.obs["novae_domains"] = adata.obs[key].astype(str).astype("category")
    return "novae_domains", f"Novae+{ckpt}"


def _novae_checkpoint_pair(adata) -> tuple[str, str]:
    """Choose Novae checkpoint from dataset/platform metadata.

    P1 agent runs use the mouse checkpoint for mouse Xenium and MOSTA. The
    standalone baseline must make the same species choice, otherwise the
    baseline comparison is confounded by using a human checkpoint on mouse data.
    """
    uns = getattr(adata, "uns", {}) or {}
    dataset = str(uns.get("_spatial_explorer_dataset", "")).lower()
    platform = str(uns.get("_spatial_explorer_platform", "")).lower()
    text = f"{dataset} {platform}"
    mouse_tokens = (
        "mouse",
        "mosta",
        "stereo_seq",
        "benchmarkst_mhypo",
        "benchmarkst_mpfc",
        "benchmarkst_mvc",
    )
    if any(tok in text for tok in mouse_tokens):
        return "MICS-Lab/novae-mouse-0", "MICS-Lab/novae-human-0"
    return "MICS-Lab/novae-human-0", "MICS-Lab/novae-mouse-0"


_TOOLS = {
    "graphst": run_graphst,
    "stagate": run_stagate,
    "banksy": run_banksy,
    "novae": run_novae,
}


# ── Tool version detection ───────────────────────────────────────────
def _tool_version(tool: str) -> str | None:
    import importlib.metadata as md
    pkg_map = {
        "graphst": "GraphST",
        "stagate": "STAGATE-pyG",
        "banksy": "banksy",
        "novae": "novae",
    }
    try:
        return md.version(pkg_map[tool])
    except Exception:
        return None


# ── Main per-(dataset, tool) routine ─────────────────────────────────
def run_one(dataset: str, tool: str, seed: int = 42,
            output_root: Path | None = None,
            no_h5ad: bool = False) -> dict:
    if output_root is None:
        output_root = _REPO / "outputs" / "baselines"
    output_root = Path(output_root)
    out_dir = output_root / dataset / tool
    out_dir.mkdir(parents=True, exist_ok=True)

    from run_agent import _load_data, DATASETS

    ds = DATASETS.get(dataset)
    if ds is None:
        raise KeyError(f"dataset {dataset!r} not in DATASETS")
    platform = ds.get("platform", "visium")

    result: dict[str, Any] = {
        "dataset": dataset,
        "tool": tool,
        "platform": platform,
        "seed": seed,
        "gated_out": False,
        "gating_reason": None,
        "error": None,
        "tool_version": _tool_version(tool),
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }

    n_obs_hint = _DATASET_N_OBS_HINTS.get(dataset)
    if n_obs_hint is not None:
        gated, reason = _check_gating(tool, int(n_obs_hint), platform)
        if gated:
            result["n_obs"] = int(n_obs_hint)
            result["gated_out"] = True
            result["gating_reason"] = reason
            result["elapsed_sec"] = 0.0
            print(f"[baseline] SKIP {dataset}/{tool}: {reason}")
            _write_result(out_dir, result)
            return result

    _set_seed(seed)

    try:
        h5ad_path, _summary, adata, gt_col = _load_data(
            dataset, clean_obs=True, platform=None,
        )
    except Exception as e:
        result["error"] = f"_load_data failed: {type(e).__name__}: {e}"
        result["elapsed_sec"] = 0.0
        _write_result(out_dir, result)
        return result

    n_obs, n_vars = int(adata.n_obs), int(adata.n_vars)
    result["n_obs"], result["n_vars"] = n_obs, n_vars
    result["ground_truth_col"] = gt_col
    adata.uns["_spatial_explorer_dataset"] = dataset
    adata.uns["_spatial_explorer_platform"] = platform

    gated, reason = _check_gating(tool, n_obs, platform)
    if gated:
        result["gated_out"] = True
        result["gating_reason"] = reason
        result["elapsed_sec"] = 0.0
        print(f"[baseline] SKIP {dataset}/{tool}: {reason}")
        _write_result(out_dir, result)
        return result

    n_clusters = _resolve_n_clusters(dataset, adata, gt_col)
    result["n_clusters_target"] = n_clusters

    runner = _TOOLS[tool]
    t0 = time.time()
    try:
        col, method = runner(adata, n_clusters, seed)
        result["method"] = method
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"
        result["traceback"] = traceback.format_exc()
        result["elapsed_sec"] = round(time.time() - t0, 2)
        print(f"[baseline] FAIL {dataset}/{tool}: {result['error']}")
        _write_result(out_dir, result)
        return result

    result["elapsed_sec"] = round(time.time() - t0, 2)
    result["n_clusters_actual"] = int(adata.obs[col].nunique())

    spatial_meta = adata.uns.get("spatial_metadata", {}) or {}
    if ds.get("benchmark") == "iSTBench" or str(spatial_meta.get("benchmark", "")).lower() == "istbench":
        from spatial_explorer.istbench_metrics import compute_istbench_metrics

        result.update(
            compute_istbench_metrics(
                adata,
                col,
                gt_col=gt_col or "original_domain",
                slice_col=str(spatial_meta.get("slice_col", ds.get("slice_col", "slices"))),
                spatial_key=str(spatial_meta.get("spatial_key", ds.get("spatial_key", "spatial"))),
            )
        )
    else:
        if gt_col and gt_col in adata.obs.columns:
            from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score
            gt = adata.obs[gt_col]
            pred = adata.obs[col]
            pred_text = pred.astype("string").str.strip().str.lower()
            mask = _valid_gt_mask(gt) & pred.notna() & ~pred_text.isin({"", "nan"})
            if mask.sum() > 0:
                result["ari"] = round(float(adjusted_rand_score(
                    gt[mask].astype(str), pred[mask].astype(str)
                )), 4)
                result["nmi"] = round(float(normalized_mutual_info_score(
                    gt[mask].astype(str), pred[mask].astype(str)
                )), 4)
                result["n_gt_evaluated"] = int(mask.sum())
            else:
                result["ari"] = result["nmi"] = None
        else:
            result["ari"] = result["nmi"] = None
        result.update(_compute_pas_metrics(adata, col))

    if not no_h5ad:
        out_h5ad = out_dir / "labels.h5ad"
        try:
            adata.write_h5ad(str(out_h5ad))
            result["labels_h5ad"] = str(out_h5ad.resolve().relative_to(_REPO.resolve()))
        except Exception as e:
            result["h5ad_write_error"] = str(e)

    _write_result(out_dir, result)
    print(f"[baseline] DONE {dataset}/{tool}: ari={result.get('ari')}, "
          f"nmi={result.get('nmi')}, elapsed={result['elapsed_sec']}s")
    return result


def _write_result(out_dir: Path, result: dict) -> None:
    with open(out_dir / "result.json", "w") as f:
        json.dump(result, f, indent=2, default=str)


# ── CLI ──────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser(
        description="Run a spatial-domain tool directly (no agent) for baseline comparison."
    )
    ap.add_argument("--dataset", required=True,
                    help="dataset key from run_agent.DATASETS (e.g. dlpfc_151673)")
    ap.add_argument("--tool", required=True, choices=list(_TOOLS.keys()),
                    help="which baseline to run")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--output-root", default=None,
                    help="override outputs/baselines/ root")
    ap.add_argument("--no-h5ad", action="store_true",
                    help="skip writing labels.h5ad; result.json still contains metrics")
    args = ap.parse_args()

    out_root = Path(args.output_root) if args.output_root else None
    result = run_one(
        args.dataset,
        args.tool,
        seed=args.seed,
        output_root=out_root,
        no_h5ad=args.no_h5ad,
    )
    print(json.dumps({k: v for k, v in result.items() if k != "traceback"},
                     indent=2, default=str))


if __name__ == "__main__":
    main()
