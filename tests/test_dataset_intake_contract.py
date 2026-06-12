from __future__ import annotations

from pathlib import Path

from spatial_explorer.data_scout.data_profile import DataProfile
from spatial_explorer.data_scout.dataset_intake import (
    DatasetIntakeResources,
    build_core8_plan_steps,
    build_dataset_intake_contract,
)


def _profile(*, spatial: bool = True, reference: bool = False) -> DataProfile:
    return DataProfile(
        n_obs=1200,
        n_vars=5000,
        zero_ratio=0.9,
        median_umi=3000.0,
        spatial_bbox_width=1000.0 if spatial else 0.0,
        spatial_bbox_height=900.0 if spatial else 0.0,
        spot_density=0.001 if spatial else 0.0,
        platform_guess="visium" if spatial else "unknown",
        platform_confidence="high" if spatial else "low",
        morans_I_top20_mean=0.2 if spatial else 0.0,
        morans_I_top20_max=0.5 if spatial else 0.0,
        morans_I_top20_min=0.05 if spatial else 0.0,
        morans_I_top5_genes={"G1": 0.5} if spatial else {},
        morans_computation_status="ok" if spatial else "failed_unknown",
        has_reference_scrna=reference,
        species_guess="human",
        species_confidence="medium",
        scale_bin="medium",
        sparsity_bin="medium",
        dataset_name="unit_dataset",
    )


def test_intake_contract_marks_core8_readiness_from_profile_and_resources(tmp_path):
    reference = tmp_path / "reference.h5ad"
    cci_csv = tmp_path / "cci.csv"
    gmt = tmp_path / "genesets.gmt"
    tf_list = tmp_path / "tfs.txt"
    for path in (reference, cci_csv, gmt, tf_list):
        path.write_text("placeholder\n", encoding="utf-8")

    contract = build_dataset_intake_contract(
        _profile(spatial=True, reference=True),
        DatasetIntakeResources(
            reference_h5ad=reference,
            cci_expression_csv=cci_csv,
            pathway_gmt=gmt,
            tf_list=tf_list,
        ),
    )

    assert contract.schema_version == "dataset_intake_contract.v1"
    assert contract.capabilities["spatial_coordinates"] is True
    assert contract.functions["spatial_domain_detection"].status == "ready"
    assert contract.functions["cell_type_annotation"].status == "ready"
    assert contract.functions["deconvolution"].status == "ready"
    assert contract.functions["cell_communication"].route == "lr_coexpression_adapter"
    assert contract.functions["gene_regulatory_network"].status == "ready"
    assert contract.recommended_order == [
        "quality_control",
        "spatial_domain_detection",
        "spatial_variable_genes",
        "cell_type_annotation",
        "deconvolution",
        "pathway_enrichment",
        "cell_communication",
        "gene_regulatory_network",
    ]


def test_intake_contract_blocks_reference_dependent_functions_without_reference(tmp_path):
    tf_list = tmp_path / "tfs.txt"
    tf_list.write_text("TF1\n", encoding="utf-8")

    contract = build_dataset_intake_contract(
        _profile(spatial=True, reference=False),
        DatasetIntakeResources(tf_list=tf_list),
    )

    assert contract.functions["quality_control"].status == "ready"
    assert contract.functions["cell_type_annotation"].status == "blocked"
    assert "reference" in contract.functions["cell_type_annotation"].reason.lower()
    assert contract.functions["deconvolution"].status == "blocked"
    assert contract.functions["cell_communication"].status == "proxy"
    assert contract.functions["cell_communication"].route == "spatial_contact_proxy"


def test_core8_plan_steps_follow_ready_and_proxy_dependency_order(tmp_path):
    reference = tmp_path / "reference.h5ad"
    cci_csv = tmp_path / "cci.csv"
    tf_list = tmp_path / "tfs.txt"
    for path in (reference, cci_csv, tf_list):
        path.write_text("placeholder\n", encoding="utf-8")
    contract = build_dataset_intake_contract(
        _profile(spatial=True, reference=True),
        DatasetIntakeResources(reference_h5ad=reference, cci_expression_csv=cci_csv, tf_list=tf_list),
    )

    steps = build_core8_plan_steps(contract)

    categories = [step.skill_category for step in steps]
    assert categories == contract.recommended_order
    assert steps[0].depends_on == ""
    assert steps[1].depends_on == "quality_control"
    assert steps[5].depends_on == "spatial_variable_genes"
    assert steps[6].selected_tools[0] == "commot_lr_coexpression"
    assert steps[7].selected_tools[0] == "arboreto_grnboost2"
