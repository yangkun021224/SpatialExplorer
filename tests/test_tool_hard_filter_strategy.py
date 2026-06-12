from scripts.validate_tool_hard_filters import (
    SyntheticProfile,
    evaluate_matrix_hard_filters,
)


def test_visium_expression_profile_keeps_sdd_and_blocks_missing_optional_inputs():
    profile = SyntheticProfile(
        name="visium_expression_no_image_no_reference",
        has_spatial_coordinates=True,
        has_expression_matrix=True,
        has_image=False,
        has_he_image=False,
        has_reference_scrna=False,
        has_cell_type_labels=False,
        has_batch_labels=False,
        has_multi_slice=False,
        has_molecule_coordinates=False,
        has_cancer_context=False,
        has_velocity_layers=False,
        has_prior_network=False,
        has_genomic_positions=False,
        has_histology_tiles=False,
    )

    report = evaluate_matrix_hard_filters(profile)

    assert report["summary"]["eligible_by_category"]["spatial_domain_detection"] > 0
    assert report["blocked_by_requirement"]["requires_image"] > 0
    assert report["blocked_by_requirement"]["requires_reference_scrna"] > 0
    assert report["blocked_by_requirement"]["requires_velocity_layers"] > 0
    assert report["blocked_by_requirement"]["requires_cancer_context"] > 0


def test_no_spatial_coordinates_blocks_spatial_structure_primary_tools():
    profile = SyntheticProfile(
        name="expression_without_spatial_coordinates",
        has_spatial_coordinates=False,
        has_expression_matrix=True,
    )

    report = evaluate_matrix_hard_filters(profile)

    assert report["summary"]["eligible_by_category"].get("spatial_domain_detection", 0) == 0
    assert report["summary"]["eligible_by_category"].get("svg_detection", 0) == 0
    assert report["blocked_by_requirement"]["requires_spatial_coordinates"] > 0


def test_manual_review_specialized_tools_are_not_auto_eligible():
    profile = SyntheticProfile(
        name="visium_expression_no_specialized_evidence",
        has_spatial_coordinates=True,
        has_expression_matrix=True,
    )

    report = evaluate_matrix_hard_filters(profile)

    auto = report["summary"]["auto_eligible_by_category"]
    assert auto.get("deep_learning", 0) == 0
    assert auto.get("trajectory_analysis", 0) == 0
    assert auto.get("gene_network", 0) == 0
    assert auto.get("regulatory_analysis", 0) == 0
    assert auto.get("cnv_analysis", 0) == 0
    assert auto.get("wsi_analysis", 0) == 0
    assert report["manual_review_eligible_by_category"]["deep_learning"] > 0
