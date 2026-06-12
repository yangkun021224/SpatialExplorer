import pytest

from spatial_explorer.agent_runtime.taxonomy import (
    CORE8_FUNCTIONS,
    PRIMARY_RANKING_FUNCTIONS,
    canonical_function,
    registry_category_for_function,
    runtime_skill_for_function,
)


def test_canonical_function_normalizes_existing_runtime_and_registry_aliases():
    assert canonical_function("svg_detection") == "spatial_variable_genes"
    assert canonical_function("spatial_variable_genes") == "spatial_variable_genes"
    assert canonical_function("enrichment_analysis") == "pathway_enrichment"
    assert canonical_function("gene_network") == "gene_regulatory_network"
    assert canonical_function("regulatory_analysis") == "gene_regulatory_network"
    assert canonical_function("quality_control") == "quality_control"


def test_canonical_function_fails_closed_for_unknown_labels():
    with pytest.raises(ValueError, match="unknown Agent function"):
        canonical_function("made_up_function")


def test_core8_and_primary_ranking_function_sets_are_stable():
    assert CORE8_FUNCTIONS == (
        "quality_control",
        "spatial_domain_detection",
        "spatial_variable_genes",
        "cell_type_annotation",
        "deconvolution",
        "pathway_enrichment",
        "cell_communication",
        "gene_regulatory_network",
    )
    assert PRIMARY_RANKING_FUNCTIONS == (
        "spatial_domain_detection",
        "spatial_variable_genes",
        "cell_type_annotation",
        "deconvolution",
        "cell_communication",
    )


def test_runtime_and_registry_category_mappings_are_explicit():
    assert registry_category_for_function("spatial_variable_genes") == "svg_detection"
    assert registry_category_for_function("pathway_enrichment") == "enrichment_analysis"
    assert registry_category_for_function("gene_regulatory_network") == "gene_network"
    assert runtime_skill_for_function("svg_detection") == "spatial_variable_genes"
    assert runtime_skill_for_function("enrichment_analysis") == "pathway_enrichment"
