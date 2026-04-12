"""Spatial consistency validation for Agent findings.

CellVoyager: finding → interpret → next
SpatialExplorer: finding → spatial validation → confirm/flag low-confidence → next

Validates that Agent discoveries are spatially consistent using:
1. Moran's I spatial autocorrelation
2. Region-specific enrichment against morphology labels
"""
from __future__ import annotations

import numpy as np


class SpatialValidator:
    """Validate spatial consistency of Agent findings."""

    def __init__(self, significance_threshold: float = 0.05):
        self.significance_threshold = significance_threshold

    def validate_spatial_gene(self, adata, gene_name: str) -> dict:
        """Validate whether a gene is truly spatially variable via Moran's I.

        Returns dict with morans_I, pvalue, is_spatially_variable, interpretation.
        """
        import squidpy as sq

        if "spatial_connectivities" not in adata.obsp:
            sq.gr.spatial_neighbors(adata, n_neighs=6)

        if gene_name not in adata.var_names:
            return {
                "gene": gene_name,
                "morans_I": None,
                "pvalue": None,
                "is_spatially_variable": False,
                "interpretation": f"Gene {gene_name} not found in dataset",
            }

        sq.gr.spatial_autocorr(adata, genes=[gene_name], mode="moran")

        morans_i = float(adata.uns["moranI"].loc[gene_name, "I"])
        pval = float(adata.uns["moranI"].loc[gene_name, "pval_norm"])

        is_sv = pval < self.significance_threshold

        if is_sv and morans_i > 0.3:
            interp = (
                f"{gene_name} shows strong positive spatial autocorrelation "
                f"(I={morans_i:.3f}, p={pval:.2e})"
            )
        elif is_sv:
            interp = (
                f"{gene_name} shows weak but significant spatial pattern "
                f"(I={morans_i:.3f}, p={pval:.2e})"
            )
        else:
            interp = (
                f"{gene_name} does NOT show significant spatial variability "
                f"(I={morans_i:.3f}, p={pval:.2e})"
            )

        return {
            "gene": gene_name,
            "morans_I": morans_i,
            "pvalue": pval,
            "is_spatially_variable": is_sv,
            "interpretation": interp,
        }

    def validate_region_enrichment(
        self, adata, gene_name: str,
        region_column: str = "morphology_region",
    ) -> dict:
        """Validate whether a gene is enriched in a specific morphology region.

        Returns dict with enriched_in, fold_change, is_region_specific.
        """
        if gene_name not in adata.var_names:
            return {
                "gene": gene_name,
                "enriched_in": None,
                "fold_change": None,
                "is_region_specific": False,
            }

        if region_column not in adata.obs.columns:
            return {
                "gene": gene_name,
                "enriched_in": None,
                "fold_change": None,
                "is_region_specific": False,
            }

        # Extract expression, handle sparse
        expr = adata[:, gene_name].X
        if hasattr(expr, "toarray"):
            expr = expr.toarray().flatten()
        else:
            expr = np.asarray(expr).flatten()

        global_mean = float(np.mean(expr))
        if global_mean == 0:
            return {
                "gene": gene_name,
                "enriched_in": None,
                "fold_change": 0.0,
                "is_region_specific": False,
            }

        # Mean expression per region
        regions = adata.obs[region_column]
        best_region = None
        best_mean = 0.0
        for region in regions.unique():
            mask = (regions == region).values
            region_mean = float(np.mean(expr[mask]))
            if region_mean > best_mean:
                best_mean = region_mean
                best_region = region

        fold_change = best_mean / global_mean if global_mean > 0 else 0.0

        return {
            "gene": gene_name,
            "enriched_in": str(best_region) if best_region else None,
            "fold_change": round(fold_change, 2),
            "is_region_specific": fold_change > 1.5,
        }

    def validate_findings_batch(
        self, adata, findings: list[dict],
    ) -> list[dict]:
        """Batch-validate a list of findings.

        Each finding dict should have at least {"description": str, "genes": [str]}.
        """
        results = []
        for f in findings:
            genes = f.get("genes", [])
            gene_validations = [
                self.validate_spatial_gene(adata, g) for g in genes
            ]

            n_valid = sum(
                1 for gv in gene_validations if gv["is_spatially_variable"]
            )
            results.append({
                "description": f.get("description", ""),
                "gene_validations": gene_validations,
                "n_genes_validated": n_valid,
                "n_genes_total": len(genes),
                "overall_valid": n_valid > len(genes) * 0.5 if genes else False,
            })
        return results
