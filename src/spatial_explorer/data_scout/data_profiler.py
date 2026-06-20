"""DataProfiler: deterministic feature extraction from AnnData.

Produces a DataProfile dataclass summarizing a spatial transcriptomics dataset
for downstream TopologyClassifier (LLM) and ToolMatcher (Python rules).

No LLM calls. No writes to adata. Read-only analysis.
"""
from __future__ import annotations

import warnings
from typing import TYPE_CHECKING

import numpy as np

from spatial_explorer.data_scout.data_profile import (
    DataProfile,
    bin_scale,
    bin_sparsity,
)
from spatial_explorer.data_io.platform_aliases import canonical_platform
from spatial_explorer.ground_truth import ground_truth_n_classes

if TYPE_CHECKING:
    import anndata as ad


def _guess_species(var_names: list[str]) -> tuple[str, str]:
    """Heuristic species identification from gene name casing.

    Returns (species, confidence).
    - Mouse genes typically lowercase-first-letter (Xkr4, Gm1992, mt-Nd1)
    - Human genes typically all-uppercase (XKR4, MT-ND1)
    """
    if not var_names:
        return "unknown", "low"

    sample = var_names[: min(200, len(var_names))]

    # Ensembl gene IDs are ALL-UPPERCASE regardless of species, so the casing
    # heuristic below misreads them (ENSMUSG mouse genes look 'human'). Detect the
    # species-specific Ensembl prefix FIRST — this is the mouse-as-human miscall
    # that broke pathway GMT matching on iSTBench MERFISH (C9, 2026-06-18).
    ens_votes: dict[str, int] = {}
    for name in sample:
        u = str(name).upper()
        if u.startswith(("ENSMUSG", "ENSMUST")):
            ens_votes["mouse"] = ens_votes.get("mouse", 0) + 1
        elif u.startswith(("ENSG", "ENST")):
            ens_votes["human"] = ens_votes.get("human", 0) + 1
        elif u.startswith(("ENSRNOG", "ENSRNOT")):
            ens_votes["rat"] = ens_votes.get("rat", 0) + 1
    if ens_votes:
        top = max(ens_votes, key=ens_votes.get)
        if ens_votes[top] >= 20:
            return top, "high"

    upper_count = 0
    title_count = 0
    total = 0
    for name in sample:
        alpha = "".join(c for c in name if c.isalpha())
        if not alpha or len(alpha) < 2:
            continue
        total += 1
        if alpha.isupper():
            upper_count += 1
        elif alpha[0].isupper() and alpha[1:].islower():
            title_count += 1

    if total < 20:
        return "unknown", "low"

    upper_frac = upper_count / total
    title_frac = title_count / total

    if upper_frac > 0.7:
        return "human", "high"
    if title_frac > 0.7:
        return "mouse", "high"
    if upper_frac > title_frac:
        return "human", "medium"
    if title_frac > upper_frac:
        return "mouse", "medium"
    return "unknown", "low"


def _guess_platform(n_obs: int, bbox_w: float, bbox_h: float) -> tuple[str, str]:
    """Heuristic platform identification from spot count and spatial density."""
    bbox_max = max(bbox_w, bbox_h)
    if bbox_max <= 0:
        return "unknown", "low"

    if 500 <= n_obs <= 8000 and 2000 <= bbox_max <= 25000:
        return "visium", "high"

    if n_obs > 10000 and bbox_max < 2000:
        return "merfish", "medium"

    if n_obs > 15000 and bbox_max > 1000:
        return "slide_seq", "low"

    if n_obs > 50000:
        return "stereo_seq", "low"

    return "unknown", "low"


def _compute_spatial_signal_top20(
    adata: "ad.AnnData",
) -> tuple[float, float, float, dict[str, float], str]:
    """Compute Moran's I and return the top 20 by spatial signal strength.

    Strategy:
    1. Pick 200 HVG by dispersion (broad candidate pool)
    2. Compute Moran's I for all 200 genes
    3. Sort by Moran's I descending, take top 20
    4. Return (mean, max, min, top5_dict, status) of those top 20

    The status string (Phase 5.x P5X-2) lets the TopologyClassifier
    distinguish "genuinely aspatial dataset" (status='ok' + zeros) from
    "computation failed" (status starts with 'failed_') so downstream
    inference can fall back to scale/platform/species hints instead of
    referencing a fabricated zero Moran's I.
    """
    try:
        import scanpy as sc
        from spatial_explorer._compat import configure_dask_dataframe_backend

        configure_dask_dataframe_backend()
        import squidpy as sq
    except ImportError:
        warnings.warn("scanpy/squidpy not available, skipping Moran's I")
        return 0.0, 0.0, 0.0, {}, "failed_import"

    try:
        adata_copy = adata.copy()

        if "highly_variable" not in adata_copy.var.columns:
            max_x = float(adata_copy.X.max()) if hasattr(adata_copy.X, "max") else 0.0
            if max_x > 50:
                sc.pp.normalize_total(adata_copy, target_sum=1e4)
                sc.pp.log1p(adata_copy)
            sc.pp.highly_variable_genes(
                adata_copy,
                n_top_genes=2000,
                flavor="seurat_v3" if max_x > 50 else "seurat",
            )

        hvg_mask = adata_copy.var["highly_variable"].values
        hvg_genes = adata_copy.var_names[hvg_mask]

        if "dispersions_norm" in adata_copy.var.columns:
            disp = adata_copy.var.loc[hvg_genes, "dispersions_norm"].sort_values(
                ascending=False
            )
            candidate_genes = disp.head(200).index.tolist()
        else:
            candidate_genes = hvg_genes[:200].tolist()

        if not candidate_genes:
            return 0.0, 0.0, 0.0, {}, "ok"

        if "spatial_connectivities" not in adata_copy.obsp:
            sq.gr.spatial_neighbors(adata_copy, coord_type="generic")

        sq.gr.spatial_autocorr(
            adata_copy,
            mode="moran",
            genes=candidate_genes,
            n_perms=20,
            n_jobs=1,
        )

        moranI_df = adata_copy.uns["moranI"]
        if "I" not in moranI_df.columns:
            return 0.0, 0.0, 0.0, {}, "ok"

        I_series = moranI_df["I"].dropna().sort_values(ascending=False)
        top20 = I_series.head(20)

        if len(top20) == 0:
            return 0.0, 0.0, 0.0, {}, "ok"

        mean_I = float(top20.mean())
        max_I = float(top20.max())
        min_I = float(top20.min())
        top5_dict = {str(k): float(v) for k, v in top20.head(5).items()}

        return mean_I, max_I, min_I, top5_dict, "ok"

    except Exception as e:  # noqa: BLE001 — profiler must not break on bad data
        warnings.warn(
            f"Spatial signal computation failed: {type(e).__name__}: {e}"
        )
        return 0.0, 0.0, 0.0, {}, "failed_unknown"


class DataProfiler:
    """Extracts structured DataProfile from AnnData.

    Usage::

        profiler = DataProfiler()
        profile = profiler.profile(adata, dataset_name="mouse_brain")
        print(profile.to_dict())
    """

    def profile(
        self,
        adata: "ad.AnnData",
        dataset_name: str | None = None,
        ground_truth_col: str | None = None,
        has_he_image: bool = False,
        has_reference_scrna: bool = False,
    ) -> DataProfile:
        """Extract a DataProfile from an AnnData object."""
        n_obs, n_vars = adata.shape

        X = adata.X
        if hasattr(X, "nnz"):
            total_entries = X.shape[0] * X.shape[1]
            zero_ratio = 1.0 - (X.nnz / total_entries) if total_entries > 0 else 0.0
        else:
            zero_ratio = float((np.asarray(X) == 0).sum() / X.size) if X.size > 0 else 0.0
        zero_ratio = min(max(zero_ratio, 0.0), 1.0)

        if hasattr(X, "sum"):
            counts = np.asarray(X.sum(axis=1)).ravel()
        else:
            counts = X.sum(axis=1)
        median_umi = float(np.median(counts)) if len(counts) > 0 else 0.0

        if "spatial" in adata.obsm:
            coords = np.asarray(adata.obsm["spatial"])
            bbox_w = float(coords[:, 0].max() - coords[:, 0].min())
            bbox_h = float(coords[:, 1].max() - coords[:, 1].min())
            spot_density = n_obs / (bbox_w * bbox_h) if bbox_w * bbox_h > 0 else 0.0
        else:
            bbox_w = bbox_h = spot_density = 0.0

        platform_guess, platform_conf = _guess_platform(n_obs, bbox_w, bbox_h)

        # Phase 6 Q0-1: prefer loader-provided platform from spatial_metadata
        spatial_meta = adata.uns.get("spatial_metadata") if hasattr(adata, "uns") else None
        if isinstance(spatial_meta, dict) and spatial_meta.get("platform"):
            platform_guess = canonical_platform(spatial_meta["platform"])
            platform_conf = "definitive"
            # Also read has_he from spatial_metadata if available
            if "has_he" in spatial_meta:
                has_he_image = bool(spatial_meta["has_he"])

        species_guess, species_conf = _guess_species(list(adata.var_names))

        has_gt = False
        gt_col = None
        gt_n_classes = None
        suggested_n_classes = None
        if ground_truth_col and ground_truth_col in adata.obs.columns:
            has_gt = True
            gt_col = ground_truth_col
            gt_series = adata.obs[ground_truth_col]
            gt_n_classes = ground_truth_n_classes(gt_series)
        if not gt_n_classes:
            # 16.11: genuinely unlabeled (no usable GT) -> estimate the domain count K
            # BLINDLY (silhouette over KMeans on the expression PCA), so downstream
            # clustering still targets a principled K without leaking ground truth.
            try:
                from spatial_explorer.ground_truth import estimate_k_blind
                suggested_n_classes = estimate_k_blind(adata).get("k")
            except Exception:
                suggested_n_classes = None

        moran_mean, moran_max, moran_min, top5, moran_status = (
            _compute_spatial_signal_top20(adata)
        )

        scale = bin_scale(n_obs)
        sparsity = bin_sparsity(zero_ratio)

        return DataProfile(
            n_obs=n_obs,
            n_vars=n_vars,
            zero_ratio=zero_ratio,
            median_umi=median_umi,
            spatial_bbox_width=bbox_w,
            spatial_bbox_height=bbox_h,
            spot_density=spot_density,
            platform_guess=platform_guess,
            platform_confidence=platform_conf,
            morans_I_top20_mean=moran_mean,
            morans_I_top20_max=moran_max,
            morans_I_top20_min=moran_min,
            morans_I_top5_genes=top5,
            morans_computation_status=moran_status,
            has_he_image=has_he_image,
            has_reference_scrna=has_reference_scrna,
            has_ground_truth=has_gt,
            ground_truth_col=gt_col,
            ground_truth_n_classes=gt_n_classes,
            suggested_n_classes=suggested_n_classes,
            species_guess=species_guess,
            species_confidence=species_conf,
            scale_bin=scale,
            sparsity_bin=sparsity,
            dataset_name=dataset_name,
        )
