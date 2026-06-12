"""Canonical function taxonomy for Agent runtime planning."""

from __future__ import annotations

CORE8_FUNCTIONS = (
    "quality_control",
    "spatial_domain_detection",
    "spatial_variable_genes",
    "cell_type_annotation",
    "deconvolution",
    "pathway_enrichment",
    "cell_communication",
    "gene_regulatory_network",
)

PRIMARY_RANKING_FUNCTIONS = (
    "spatial_domain_detection",
    "spatial_variable_genes",
    "cell_type_annotation",
    "deconvolution",
    "cell_communication",
)

_ALIASES = {
    "qc": "quality_control",
    "preprocessing": "quality_control",
    "quality_control": "quality_control",
    "spatial_domain": "spatial_domain_detection",
    "domain_detection": "spatial_domain_detection",
    "spatial_domain_detection": "spatial_domain_detection",
    "svg": "spatial_variable_genes",
    "svg_detection": "spatial_variable_genes",
    "spatial_variable_genes": "spatial_variable_genes",
    "spatially_variable_genes": "spatial_variable_genes",
    "cell_type": "cell_type_annotation",
    "celltype": "cell_type_annotation",
    "cell_type_annotation": "cell_type_annotation",
    "deconvolution": "deconvolution",
    "cell_communication": "cell_communication",
    "cell_cell_communication": "cell_communication",
    "cci": "cell_communication",
    "pathway": "pathway_enrichment",
    "pathway_enrichment": "pathway_enrichment",
    "enrichment_analysis": "pathway_enrichment",
    "grn": "gene_regulatory_network",
    "gene_network": "gene_regulatory_network",
    "regulatory_analysis": "gene_regulatory_network",
    "gene_regulatory_network": "gene_regulatory_network",
}

_REGISTRY_CATEGORY = {
    "quality_control": "quality_control",
    "spatial_domain_detection": "spatial_domain_detection",
    "spatial_variable_genes": "svg_detection",
    "cell_type_annotation": "cell_type_annotation",
    "deconvolution": "deconvolution",
    "pathway_enrichment": "enrichment_analysis",
    "cell_communication": "cell_communication",
    "gene_regulatory_network": "gene_network",
}


def _normalize_label(value: str) -> str:
    return str(value or "").strip().lower().replace("-", "_").replace(" ", "_")


def canonical_function(value: str) -> str:
    """Return the canonical Core8 function name for a runtime/registry alias."""

    key = _normalize_label(value)
    try:
        return _ALIASES[key]
    except KeyError as exc:
        raise ValueError(f"unknown Agent function: {value!r}") from exc


def registry_category_for_function(value: str) -> str:
    """Return the preferred tools.json registry category for a function."""

    return _REGISTRY_CATEGORY[canonical_function(value)]


def runtime_skill_for_function(value: str) -> str:
    """Return the Planner/Orchestrator runtime skill category."""

    return canonical_function(value)
