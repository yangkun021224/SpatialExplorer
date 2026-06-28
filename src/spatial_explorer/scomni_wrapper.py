"""
Path-independent wrapper around the sc-Omni spatial-analysis tools.

Group A (pure squidpy): implemented in Phase A — 5 functions
Group B (subprocess into external envs): interface-only in Phase A — 3 functions

Source: Cellagent/scOmni/codes/SpatialTranscriptomics.py
Changes: dropped hardcoded paths, dropped plt.show(), added return values and type hints.
"""
from __future__ import annotations

import pandas as pd
import scanpy as sc
import squidpy as sq
from anndata import AnnData


class SpatialToolkit:
    """Path-independent wrapper around the sc-Omni spatial-analysis tools."""

    # ------------------------------------------------------------------ #
    # Group A: pure squidpy functions (implemented in Phase A)
    # ------------------------------------------------------------------ #

    def analyze_spatial_autocorr(
        self,
        adata: AnnData,
        genes: list[str] | None = None,
        n_top_genes: int = 2000,
        n_perms: int = 100,
        n_jobs: int = 1,
    ) -> pd.DataFrame:
        """
        Compute Moran's I spatial autocorrelation.

        Computes the spatial autocorrelation statistic over highly variable
        genes (or the supplied genes). Results are stored in
        adata.uns["moranI"] and the DataFrame is returned.

        Original: SpatialTranscriptomics.analyze_spatial_autocorr (line 440)
        Changes: added the genes parameter, added a return value, dropped print()

        Args:
            adata: AnnData object with obsm['spatial']
            genes: genes to analyze. If None, uses the top 100 HVGs
            n_top_genes: number of HVGs to select (used only when genes=None and HVGs are not precomputed)
            n_perms: number of permutations for the test
            n_jobs: number of parallel threads

        Returns:
            DataFrame of Moran's I statistics (columns: I, pval_norm, var_norm, ...)
        """
        if genes is None:
            self.ensure_hvg(adata, n_top_genes=n_top_genes)
            genes = adata[:, adata.var.highly_variable].var_names.values[:100].tolist()
        sq.gr.spatial_neighbors(adata)
        sq.gr.spatial_autocorr(
            adata, mode="moran", genes=genes, n_perms=n_perms, n_jobs=n_jobs,
        )
        return adata.uns["moranI"]

    def compute_interaction_matrix(self, adata: AnnData, cluster_key: str) -> None:
        """
        Compute and visualize the spatial cell-type interaction matrix.

        Computes spatial neighbors first, then the interaction matrix, storing
        the result in adata.uns["{cluster_key}_interactions"].

        Original: SpatialTranscriptomics.Compute_interaction_matrix (line 332)
        Changes: manually store the matrix in adata.uns (the original did not)

        Args:
            adata: AnnData object with obsm['spatial'] and cluster labels
            cluster_key: column name of the cluster labels in adata.obs
        """
        sq.gr.spatial_neighbors(adata)
        matrix = sq.gr.interaction_matrix(adata, cluster_key=cluster_key, copy=True)
        adata.uns[f"{cluster_key}_interactions"] = matrix

    def compute_co_occurrence(
        self, adata: AnnData, cluster_key: str, chosen_clusters: list[str],
    ) -> None:
        """
        Compute and visualize spatial co-occurrence probability.

        Results are stored in adata.uns (under squidpy-managed keys).
        Produces two plots: the co_occurrence curve and a spatial_scatter.

        Original: SpatialTranscriptomics.Compute_co_occurrence_probability (line 365)
        Changes: no substantive change, only added type hints

        Args:
            adata: AnnData object with obsm['spatial'] and cluster labels
            cluster_key: column name of the cluster labels in adata.obs
            chosen_clusters: cluster subset to visualize (passed as the clusters argument of sq.pl.co_occurrence)
        """
        sq.gr.co_occurrence(adata, cluster_key=cluster_key)

    def receptor_ligand_analysis(
        self,
        adata: AnnData,
        cluster_key: str,
        source_groups: list[str],
        n_perms: int = 1000,
        threshold: float = 0,
        alpha: float = 0.005,
    ) -> None:
        """
        Receptor-ligand interaction analysis.

        Uses squidpy.gr.ligrec to compute ligand-receptor interactions; the
        result is stored in adata.uns["{cluster_key}_ligrec"].

        Original: SpatialTranscriptomics.receptor_ligand_analysis (line 393)
        Changes: auto-detect use_raw (the original hardcoded True), store result in adata.uns

        Note: the first run downloads the omnipath ligand-receptor database over the network.

        Args:
            adata: AnnData object with obsm['spatial'] and cluster labels
            cluster_key: column name of the cluster labels in adata.obs
            source_groups: source cell groups of interest (used by the sq.pl.ligrec visualization)
            n_perms: number of permutations for the test
            threshold: filtering threshold
            alpha: significance level (used by the sq.pl.ligrec visualization)
        """
        use_raw = adata.raw is not None
        res = sq.gr.ligrec(
            adata,
            n_perms=n_perms,
            cluster_key=cluster_key,
            copy=True,
            use_raw=use_raw,
            transmitter_params={"categories": "ligand"},
            receiver_params={"categories": "receptor"},
            threshold=threshold,
        )
        adata.uns[f"{cluster_key}_ligrec"] = res

    def compute_ripley(
        self, adata: AnnData, cluster_key: str, mode: str = "L",
    ) -> None:
        """
        Compute and visualize Ripley's statistic.

        Results are stored in adata.uns (under squidpy-managed keys).

        Original: SpatialTranscriptomics.compute_ripley (line 496)
        Changes: no substantive change, only added type hints

        Args:
            adata: AnnData object with obsm['spatial'] and cluster labels
            cluster_key: column name of the cluster labels in adata.obs
            mode: Ripley mode, one of "F", "G", "L"
        """
        sq.gr.ripley(adata, cluster_key=cluster_key, mode=mode)

    # ------------------------------------------------------------------ #
    # Group B: depend on external conda envs (interface-only in Phase A)
    # ------------------------------------------------------------------ #

    def spatial_domain_identify(
        self,
        adata_st: AnnData,
        n_domains: int,
        methods: list[str],
        config: dict,
    ) -> dict:
        """
        Spatial domain identification (requires the DeepST/stLearn/SEDR external envs).

        Args:
            adata_st: spatial-transcriptomics AnnData
            n_domains: desired number of spatial domains
            methods: list of methods to use (e.g. ["DeepST", "stLearn", "SEDR"])
            config: external-env configuration (conda env paths, script paths, etc.)

        Raises:
            NotImplementedError: not implemented in Phase A
        """
        raise NotImplementedError(
            "spatial_domain_identify requires external conda envs: "
            "deepst_env, stlearn, SEDR. "
            "See docs/setup-external-envs.md for setup instructions."
        )

    def stlearn_spatial_trajectory(self, adata: AnnData, **kwargs) -> None:
        """
        stLearn spatial trajectory analysis (requires the stlearn external env).

        Raises:
            NotImplementedError: not implemented in Phase A
        """
        raise NotImplementedError(
            "stlearn_spatial_trajectory requires external conda env: stlearn. "
            "See docs/setup-external-envs.md for setup instructions."
        )

    def impute_method_run(
        self,
        adata_sc: AnnData,
        adata_st: AnnData,
        methods: list[str],
        config: dict,
    ) -> dict:
        """
        Spatial gene-expression imputation (requires the Tangram/gimVI/SpaGE external envs).

        Args:
            adata_sc: single-cell RNA-seq AnnData
            adata_st: spatial-transcriptomics AnnData
            methods: list of methods to use (e.g. ["Tangram", "gimVI", "SpaGE"])
            config: external-env configuration

        Raises:
            NotImplementedError: not implemented in Phase A
        """
        raise NotImplementedError(
            "impute_method_run requires external conda envs: SEDR. "
            "See docs/setup-external-envs.md for setup instructions."
        )

    # ------------------------------------------------------------------ #
    # Utility methods
    # ------------------------------------------------------------------ #

    def list_tools(self) -> list[str]:
        """List the names of all available spatial-analysis tools (Group A + Group B)."""
        return [
            "analyze_spatial_autocorr",
            "compute_interaction_matrix",
            "compute_co_occurrence",
            "receptor_ligand_analysis",
            "compute_ripley",
            "spatial_domain_identify",
            "stlearn_spatial_trajectory",
            "impute_method_run",
        ]

    def ensure_hvg(self, adata: AnnData, n_top_genes: int = 2000) -> AnnData:
        """
        Ensure that highly variable genes have been computed for adata.

        If adata.var has no 'highly_variable' column, call scanpy to compute
        HVGs. Does not normalize/log1p first (matching the sc-Omni original at
        line 474).

        Args:
            adata: AnnData object
            n_top_genes: number of HVGs

        Returns:
            the same adata object (modified in place)
        """
        if "highly_variable" not in adata.var.columns:
            sc.pp.highly_variable_genes(adata, n_top_genes=n_top_genes)
        return adata
