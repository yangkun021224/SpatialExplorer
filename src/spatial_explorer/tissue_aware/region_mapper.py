"""Map VLM-identified tissue regions to spatial transcriptomics spots.

Strategy:
1. Spatial-aware clustering of spots (leiden on spatial neighbor graph)
2. Positional heuristic matching between clusters and VLM regions
3. Assign morphology_region labels to adata.obs

This is coarse-grained region assignment (Visium 55um resolution),
not pixel-level segmentation.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import scanpy as sc

from spatial_explorer._compat import configure_dask_dataframe_backend

configure_dask_dataframe_backend()

import squidpy as sq
from anndata import AnnData


class RegionMapper:
    """Map morphological regions to spot-level labels in AnnData."""

    def __init__(self, n_clusters: int = 7):
        """
        Args:
            n_clusters: Target number of spatial clusters. Used to tune
                leiden resolution. Default 7 (e.g. DLPFC 6 layers + WM).
        """
        self.n_clusters = n_clusters

    def map_regions(
        self,
        adata: AnnData,
        morphology_result: dict,
        method: str = "leiden_spatial",
    ) -> None:
        """Map morphological regions to adata.obs['morphology_region'].

        Modifies adata in-place:
        - adata.obs['spatial_cluster']: spatial leiden cluster labels
        - adata.obs['morphology_region']: matched region names

        Args:
            adata: AnnData with obsm['spatial'].
            morphology_result: Output from TissueMorphologyAnalyzer.analyze_tissue().
            method: Clustering method. Currently only "leiden_spatial".
        """
        if "spatial" not in adata.obsm:
            raise ValueError("adata.obsm['spatial'] required for region mapping")

        regions = morphology_result.get("regions", [])
        if not regions:
            raise ValueError("morphology_result has no regions")

        # Step 1: preprocess if needed
        self._ensure_preprocessed(adata)

        # Step 2: spatial clustering
        self._spatial_cluster(adata)

        # Step 3: match clusters to regions by spatial position
        self._match_clusters_to_regions(adata, regions)

    def _ensure_preprocessed(self, adata: AnnData) -> None:
        """Run minimal preprocessing if not already done."""
        if "log1p" not in adata.uns:
            sc.pp.normalize_total(adata, target_sum=1e4)
            sc.pp.log1p(adata)
        if "highly_variable" not in adata.var.columns:
            try:
                sc.pp.highly_variable_genes(adata, n_top_genes=2000, flavor="seurat_v3",
                                            subset=False)
            except (ImportError, ModuleNotFoundError):
                # seurat_v3 needs skmisc; fall back to seurat
                sc.pp.highly_variable_genes(adata, n_top_genes=2000, subset=False)
        if "X_pca" not in adata.obsm:
            # Work on HVG subset for PCA
            adata_hvg = adata[:, adata.var.highly_variable].copy()
            sc.pp.scale(adata_hvg, max_value=10)
            sc.pp.pca(adata_hvg, n_comps=30)
            adata.obsm["X_pca"] = adata_hvg.obsm["X_pca"]

    def _spatial_cluster(self, adata: AnnData) -> None:
        """Run spatial-aware leiden clustering."""
        # Build spatial neighbor graph
        sq.gr.spatial_neighbors(adata, n_neighs=6)

        # Also build expression-based neighbors for joint clustering
        sc.pp.neighbors(adata, use_rep="X_pca", n_neighbors=15, key_added="expr_neighbors")

        # Use spatial graph for leiden (captures tissue architecture)
        # Tune resolution to approximate target n_clusters
        resolution = self.n_clusters * 0.15  # heuristic
        sc.tl.leiden(adata, resolution=resolution, key_added="spatial_cluster",
                     neighbors_key="spatial_neighbors")

        # If cluster count is way off, adjust once
        actual = adata.obs["spatial_cluster"].nunique()
        if actual < self.n_clusters - 2:
            resolution *= 1.5
            sc.tl.leiden(adata, resolution=resolution, key_added="spatial_cluster",
                         neighbors_key="spatial_neighbors")
        elif actual > self.n_clusters + 3:
            resolution *= 0.6
            sc.tl.leiden(adata, resolution=resolution, key_added="spatial_cluster",
                         neighbors_key="spatial_neighbors")

    def _match_clusters_to_regions(
        self, adata: AnnData, regions: list[dict],
    ) -> None:
        """Match spatial clusters to VLM regions by position ordering.

        Heuristic: sort clusters by their mean spatial Y coordinate
        (top-to-bottom in tissue), then assign region names in order
        of estimated_area_fraction (largest regions first get matched
        to the most distinct clusters).

        This is a simple positional heuristic. For production use,
        LLM-based semantic matching would be more robust.
        """
        coords = adata.obsm["spatial"]
        clusters = adata.obs["spatial_cluster"].astype(str)
        unique_clusters = sorted(clusters.unique(), key=lambda c: int(c) if c.isdigit() else c)

        # Compute mean Y position per cluster (Y increases downward in image coords)
        cluster_y = {}
        for c in unique_clusters:
            mask = clusters == c
            cluster_y[c] = coords[mask, 1].mean()

        # Sort clusters by Y position (top to bottom)
        sorted_clusters = sorted(unique_clusters, key=lambda c: cluster_y[c])

        # Sort regions by area fraction (descending) then assign
        sorted_regions = sorted(regions, key=lambda r: r.get("estimated_area_fraction", 0),
                                reverse=True)

        # Build mapping: assign region names to clusters
        mapping = {}
        n_regions = len(sorted_regions)
        n_clusters = len(sorted_clusters)

        if n_clusters <= n_regions:
            # Fewer clusters than regions: assign 1:1 by position
            for i, c in enumerate(sorted_clusters):
                mapping[c] = sorted_regions[i]["name"]
        else:
            # More clusters than regions: distribute evenly
            step = n_clusters / n_regions
            for i, region in enumerate(sorted_regions):
                start = int(i * step)
                end = int((i + 1) * step)
                for j in range(start, min(end, n_clusters)):
                    mapping[sorted_clusters[j]] = region["name"]
            # Catch any unmapped
            for c in sorted_clusters:
                if c not in mapping:
                    mapping[c] = sorted_regions[-1]["name"]

        adata.obs["morphology_region"] = clusters.map(mapping).astype("category")

    def visualize_mapping(
        self, adata: AnnData, save_path: str | None = None,
    ) -> None:
        """Visualize spatial cluster and morphology region assignments."""
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, axes = plt.subplots(1, 2, figsize=(16, 7))

        sc.pl.spatial(adata, color="spatial_cluster", ax=axes[0], show=False,
                      title="Spatial Clusters (Leiden)")
        sc.pl.spatial(adata, color="morphology_region", ax=axes[1], show=False,
                      title="Morphology Regions (VLM-mapped)")

        plt.tight_layout()
        if save_path:
            from pathlib import Path
            Path(save_path).parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(save_path, dpi=150, bbox_inches="tight")
        plt.close(fig)
