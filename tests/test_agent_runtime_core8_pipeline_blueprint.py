from __future__ import annotations

from pathlib import Path

from spatial_explorer.agent_runtime.core8_pipeline_blueprint import (
    CORE8_PIPELINE_BLUEPRINT_SCHEMA_VERSION,
    Core8PipelineResources,
    build_core8_pipeline_blueprint,
    build_core8_pipeline_steps,
)
from spatial_explorer.agent_runtime.taxonomy import CORE8_FUNCTIONS
from spatial_explorer.runtime_tool_ids import runtime_tool_id
from spatial_explorer.data_scout.dataset_intake import (
    DatasetIntakeResources,
    build_dataset_intake_contract,
)
from spatial_explorer.data_scout.data_profile import DataProfile


def _profile(*, spatial: bool = True, reference: bool = False) -> DataProfile:
    return DataProfile(
        n_obs=1500,
        n_vars=6000,
        zero_ratio=0.9,
        median_umi=2800.0,
        spatial_bbox_width=1200.0 if spatial else 0.0,
        spatial_bbox_height=900.0 if spatial else 0.0,
        spot_density=0.001 if spatial else 0.0,
        platform_guess="visium" if spatial else "unknown",
        platform_confidence="high" if spatial else "low",
        morans_I_top20_mean=0.25 if spatial else 0.0,
        morans_I_top20_max=0.55 if spatial else 0.0,
        morans_I_top20_min=0.07 if spatial else 0.0,
        morans_I_top5_genes={"G1": 0.55} if spatial else {},
        morans_computation_status="ok" if spatial else "failed_unknown",
        has_reference_scrna=reference,
        species_guess="human",
        species_confidence="medium",
        scale_bin="medium",
        sparsity_bin="medium",
        dataset_name="core8_unit_dataset",
    )


def test_core8_pipeline_blueprint_covers_all_functions_without_execution(tmp_path: Path):
    reference = tmp_path / "reference.h5ad"
    lr_db = tmp_path / "lr.tsv"
    gmt = tmp_path / "genesets.gmt"
    tf_list = tmp_path / "tfs.txt"
    for path in (reference, lr_db, gmt, tf_list):
        path.write_text("placeholder\n", encoding="utf-8")

    blueprint = build_core8_pipeline_blueprint(
        _profile(spatial=True, reference=True),
        Core8PipelineResources(
            reference_h5ad=reference,
            ligand_receptor_resource=lr_db,
            pathway_gmt=gmt,
            tf_list=tf_list,
        ),
        top_n=4,
    ).to_dict()

    assert blueprint["schema_version"] == CORE8_PIPELINE_BLUEPRINT_SCHEMA_VERSION
    assert blueprint["function_count"] == 8
    assert set(blueprint["functions"]) == set(CORE8_FUNCTIONS)
    assert blueprint["executes_tools"] is False
    assert blueprint["would_execute"] is False
    assert blueprint["status_counts"] == {"ready": 8}
    assert blueprint["recommended_order"] == list(CORE8_FUNCTIONS)

    qc = blueprint["functions"]["quality_control"]
    assert qc["depends_on"] == []
    assert qc["selected_tools"][0]["tool_id"] == "scrublet"
    assert qc["selected_tools"][0]["rank"] == 1

    sdd = blueprint["functions"]["spatial_domain_detection"]
    assert sdd["depends_on"] == ["quality_control"]
    assert [tool["tool_id"] for tool in sdd["selected_tools"][:2]] == ["graphst", "banksy"]

    cci = blueprint["functions"]["cell_communication"]
    assert "cell_type_annotation" in cci["depends_on"]
    assert cci["input_requirements"]["ligand_receptor_resource"] == "satisfied"

    grn = blueprint["functions"]["gene_regulatory_network"]
    assert grn["status"] == "ready"
    assert grn["input_requirements"]["tf_list"] == "satisfied"
    assert grn["selected_tools"][0]["tool_id"] in {"arboreto_grnboost2", "pyscenic"}
    assert all(tool["runtime_tool_id"] for tool in grn["selected_tools"])


def test_core8_pipeline_blueprint_blocks_and_proxies_from_missing_inputs(tmp_path: Path):
    blueprint = build_core8_pipeline_blueprint(
        _profile(spatial=True, reference=False),
        Core8PipelineResources(),
        top_n=3,
    ).to_dict()

    assert blueprint["status_counts"] == {
        "blocked": 3,
        "proxy": 1,
        "ready": 4,
    }
    assert blueprint["functions"]["quality_control"]["status"] == "ready"
    assert blueprint["functions"]["spatial_domain_detection"]["status"] == "ready"
    assert blueprint["functions"]["spatial_variable_genes"]["status"] == "ready"
    assert blueprint["functions"]["cell_type_annotation"]["status"] == "blocked"
    assert "reference" in blueprint["functions"]["cell_type_annotation"]["blocked_reasons"][0].lower()
    assert blueprint["functions"]["deconvolution"]["status"] == "blocked"
    assert blueprint["functions"]["pathway_enrichment"]["status"] == "ready"
    assert blueprint["functions"]["cell_communication"]["status"] == "proxy"
    assert blueprint["functions"]["gene_regulatory_network"]["status"] == "blocked"

    assert blueprint["recommended_order"] == [
        "quality_control",
        "spatial_domain_detection",
        "spatial_variable_genes",
        "pathway_enrichment",
        "cell_communication",
    ]
    assert blueprint["blocked_functions"] == [
        "cell_type_annotation",
        "deconvolution",
        "gene_regulatory_network",
    ]
    assert any("proxy" in warning.lower() for warning in blueprint["warnings"])


def test_core8_pipeline_blueprint_blocks_spatial_functions_without_coordinates():
    blueprint = build_core8_pipeline_blueprint(
        _profile(spatial=False, reference=False),
        Core8PipelineResources(),
        top_n=2,
    ).to_dict()

    assert blueprint["capabilities"]["spatial_coordinates"] is False
    assert blueprint["functions"]["spatial_domain_detection"]["status"] == "blocked"
    assert blueprint["functions"]["spatial_variable_genes"]["status"] == "blocked"
    assert blueprint["functions"]["cell_communication"]["status"] == "blocked"
    assert blueprint["recommended_order"] == ["quality_control", "pathway_enrichment"]
    assert blueprint["functions"]["pathway_enrichment"]["status"] == "proxy"


def test_core8_pipeline_blueprint_blocks_expression_dependent_functions_without_matrix():
    profile = {
        "dataset_name": "coordinates_only",
        "n_obs": 0,
        "n_vars": 0,
        "spatial_bbox_width": 100.0,
        "spatial_bbox_height": 100.0,
        "platform_guess": "visium",
        "has_reference_scrna": False,
    }

    blueprint = build_core8_pipeline_blueprint(
        profile,
        Core8PipelineResources(),
        top_n=2,
    ).to_dict()

    assert blueprint["capabilities"]["expression_matrix"] is False
    assert blueprint["functions"]["quality_control"]["status"] == "blocked"
    assert blueprint["functions"]["spatial_domain_detection"]["status"] == "blocked"
    assert blueprint["functions"]["spatial_variable_genes"]["status"] == "blocked"
    assert blueprint["functions"]["pathway_enrichment"]["status"] == "blocked"
    assert blueprint["functions"]["cell_communication"]["status"] == "blocked"
    assert "expression matrix" in " ".join(
        blueprint["functions"]["spatial_domain_detection"]["blocked_reasons"]
    ).lower()
    assert "expression matrix" in " ".join(
        blueprint["functions"]["cell_communication"]["blocked_reasons"]
    ).lower()
    assert "expression matrix" in " ".join(
        blueprint["functions"]["pathway_enrichment"]["blocked_reasons"]
    ).lower()


def test_core8_pipeline_blueprint_exports_planner_steps(tmp_path: Path):
    reference = tmp_path / "reference.h5ad"
    lr_db = tmp_path / "lr.tsv"
    gmt = tmp_path / "genesets.gmt"
    tf_list = tmp_path / "tfs.txt"
    for path in (reference, lr_db, gmt, tf_list):
        path.write_text("placeholder\n", encoding="utf-8")
    blueprint = build_core8_pipeline_blueprint(
        _profile(spatial=True, reference=True),
        Core8PipelineResources(
            reference_h5ad=reference,
            ligand_receptor_resource=lr_db,
            pathway_gmt=gmt,
            tf_list=tf_list,
        ),
        top_n=2,
    )

    steps = build_core8_pipeline_steps(blueprint)

    assert [step.skill_category for step in steps] == list(CORE8_FUNCTIONS)
    assert steps[0].scale_name == "quality_control"
    assert steps[0].depends_on == ""
    assert steps[1].depends_on == "quality_control"
    assert steps[4].depends_on == "quality_control,cell_type_annotation"
    assert steps[6].depends_on == "quality_control,spatial_domain_detection,cell_type_annotation"
    # pyscenic left the candidates on 2026-09-24: it ran only the GRNBoost2 step (tool_pool_review_20260924.md)
    assert steps[7].selected_tools == ["arboreto_grnboost2", "genie3"]
    assert "core8_pipeline_route=" in steps[7].prompt_context
    assert "status=ready" in steps[7].prompt_context


def test_core8_pipeline_steps_use_runtime_adapter_ids(tmp_path: Path):
    reference = tmp_path / "reference.h5ad"
    lr_db = tmp_path / "lr.tsv"
    gmt = tmp_path / "genesets.gmt"
    tf_list = tmp_path / "tfs.txt"
    for path in (reference, lr_db, gmt, tf_list):
        path.write_text("placeholder\n", encoding="utf-8")
    blueprint = build_core8_pipeline_blueprint(
        _profile(spatial=True, reference=True),
        Core8PipelineResources(
            reference_h5ad=reference,
            ligand_receptor_resource=lr_db,
            pathway_gmt=gmt,
            tf_list=tf_list,
        ),
        top_n=4,
    )

    steps = {
        step.skill_category: step
        for step in build_core8_pipeline_steps(blueprint)
    }

    assert steps["pathway_enrichment"].selected_tools == [
        "gseapy_dual",
        "decoupler_ora",
        "clusterprofiler_gsea",
        "fgsea",
    ]
    assert steps["gene_regulatory_network"].selected_tools == [
        "arboreto_grnboost2",
        "genie3",
        "celloracle",
        "scripro",
    ]
    assert "tool_id=gseapy->runtime_tool_id=gseapy_dual" in steps[
        "pathway_enrichment"
    ].prompt_context


def test_core8_pipeline_blueprint_matches_dataset_intake_statuses(tmp_path: Path):
    tf_list = tmp_path / "tfs.txt"
    tf_list.write_text("TF1\n", encoding="utf-8")
    profile = _profile(spatial=True, reference=False)

    blueprint = build_core8_pipeline_blueprint(
        profile,
        Core8PipelineResources(tf_list=tf_list),
        top_n=3,
    ).to_dict()
    intake = build_dataset_intake_contract(
        profile,
        DatasetIntakeResources(tf_list=tf_list),
    ).to_dict()

    assert blueprint["recommended_order"] == intake["recommended_order"]
    assert blueprint["blocked_functions"] == intake["blocked_functions"]
    for function in CORE8_FUNCTIONS:
        assert (
            blueprint["functions"][function]["status"]
            == intake["functions"][function]["status"]
        )


def test_core8_pipeline_non_ranking_tools_are_agent_connected_tools(tmp_path: Path):
    reference = tmp_path / "reference.h5ad"
    lr_db = tmp_path / "lr.tsv"
    gmt = tmp_path / "genesets.gmt"
    tf_list = tmp_path / "tfs.txt"
    for path in (reference, lr_db, gmt, tf_list):
        path.write_text("placeholder\n", encoding="utf-8")
    blueprint = build_core8_pipeline_blueprint(
        _profile(spatial=True, reference=True),
        Core8PipelineResources(
            reference_h5ad=reference,
            ligand_receptor_resource=lr_db,
            pathway_gmt=gmt,
            tf_list=tf_list,
        ),
        top_n=6,
    ).to_dict()

    allowed = {
        "quality_control": {
            "cellbender",
            "dropletutils",
            "scdblfinder",
            "scrublet",
            "singlecelltk",
            "soupx",
        },
        "pathway_enrichment": {
            "aucell",
            "clusterprofiler",
            "decoupler",
            "fgsea",
            "gseapy",
            "gsva",
        },
        "gene_regulatory_network": {
            "arboreto",
            "arboreto_grnboost2",
            "celloracle",
            "dictys",
            "genie3",
            "pyscenic",
            "scenicplus",
            "scing",
            "scripro",
        },
    }
    for function, allowed_tools in allowed.items():
        selected = {
            tool["tool_id"]
            for tool in blueprint["functions"][function]["selected_tools"]
        }
        assert selected <= allowed_tools
    assert "msigdbr" not in {
        tool["tool_id"]
        for tool in blueprint["functions"]["pathway_enrichment"]["selected_tools"]
    }


def test_core8_pipeline_selected_tools_include_runtime_adapter_ids(tmp_path: Path):
    reference = tmp_path / "reference.h5ad"
    lr_db = tmp_path / "lr.tsv"
    gmt = tmp_path / "genesets.gmt"
    tf_list = tmp_path / "tfs.txt"
    for path in (reference, lr_db, gmt, tf_list):
        path.write_text("placeholder\n", encoding="utf-8")
    blueprint = build_core8_pipeline_blueprint(
        _profile(spatial=True, reference=True),
        Core8PipelineResources(
            reference_h5ad=reference,
            ligand_receptor_resource=lr_db,
            pathway_gmt=gmt,
            tf_list=tf_list,
        ),
        top_n=4,
    ).to_dict()

    pathway_tools = {
        tool["tool_id"]: tool["runtime_tool_id"]
        for tool in blueprint["functions"]["pathway_enrichment"]["selected_tools"]
    }
    grn_tools = {
        tool["tool_id"]: tool["runtime_tool_id"]
        for tool in blueprint["functions"]["gene_regulatory_network"]["selected_tools"]
    }

    assert pathway_tools["gseapy"] == "gseapy_dual"
    assert pathway_tools["clusterprofiler"] == "clusterprofiler_gsea"
    assert pathway_tools["decoupler"] == "decoupler_ora"
    assert grn_tools["arboreto_grnboost2"] == "arboreto_grnboost2"
    assert "pyscenic" not in grn_tools        # no longer a candidate; the alias still resolves:
    assert runtime_tool_id("pyscenic") == "pyscenic_grnboost2"


def test_core8_pipeline_selected_tools_carry_capability_audit(tmp_path: Path):
    reference = tmp_path / "reference.h5ad"
    lr_db = tmp_path / "lr.tsv"
    gmt = tmp_path / "genesets.gmt"
    tf_list = tmp_path / "tfs.txt"
    for path in (reference, lr_db, gmt, tf_list):
        path.write_text("placeholder\n", encoding="utf-8")
    blueprint = build_core8_pipeline_blueprint(
        _profile(spatial=True, reference=True),
        Core8PipelineResources(
            reference_h5ad=reference,
            ligand_receptor_resource=lr_db,
            pathway_gmt=gmt,
            tf_list=tf_list,
        ),
        top_n=4,
    ).to_dict()

    graphst = blueprint["functions"]["spatial_domain_detection"]["selected_tools"][0]
    assert graphst["selection_basis"] == "static_prior_with_capability_audit"
    assert graphst["capability_audit"]["registry_tool_found"] is True
    assert graphst["capability_audit"]["has_data_feature_match"] is True

    sparkx = blueprint["functions"]["spatial_variable_genes"]["selected_tools"][0]
    assert sparkx["tool_id"] == "sparkx"
    assert sparkx["capability_audit"]["registry_tool_found"] is True
    assert sparkx["capability_audit"]["registry_source"] == "runtime_overlay"
    assert sparkx["capability_audit"]["data_feature_match_ready_for_ranking"] is True
    assert "registry_tool_missing" not in sparkx["risks"]


def test_cci_route_contract_across_resource_availability(tmp_path: Path):
    """The route string is the gating->downstream contract that labels proxies.
    A regression in it silently mislabels how a function actually ran."""
    lr_db = tmp_path / "lr.tsv"
    lr_db.write_text("ligand\treceptor\n", encoding="utf-8")

    # LR resource present + spatial -> real ligand-receptor route (ready)
    ready = build_core8_pipeline_blueprint(
        _profile(spatial=True),
        Core8PipelineResources(ligand_receptor_resource=lr_db),
        top_n=2,
    ).to_dict()["functions"]["cell_communication"]
    assert ready["status"] == "ready"
    assert ready["route"] == "cci_ligand_receptor_agent_contract"

    # no LR but spatial present -> spatial-contact PROXY (clearly labelled)
    proxy = build_core8_pipeline_blueprint(
        _profile(spatial=True),
        Core8PipelineResources(),
        top_n=2,
    ).to_dict()["functions"]["cell_communication"]
    assert proxy["status"] == "proxy"
    assert proxy["route"] == "spatial_contact_proxy"
    assert any("proxy" in w.lower() for w in proxy["warnings"])

    # neither LR nor spatial -> blocked, route 'none'
    blocked = build_core8_pipeline_blueprint(
        _profile(spatial=False),
        Core8PipelineResources(),
        top_n=2,
    ).to_dict()["functions"]["cell_communication"]
    assert blocked["status"] == "blocked"
    assert blocked["route"] == "none"


def test_pathway_route_contract_across_resource_availability(tmp_path: Path):
    gmt = tmp_path / "genesets.gmt"
    gmt.write_text("HALLMARK\tdesc\tG1\tG2\n", encoding="utf-8")

    # spatial present -> ranks from SVG genes (ready)
    spatial = build_core8_pipeline_blueprint(
        _profile(spatial=True),
        Core8PipelineResources(),
        top_n=2,
    ).to_dict()["functions"]["pathway_enrichment"]
    assert spatial["status"] == "ready"
    assert spatial["route"] == "pathway_from_svg_gene_ranking"

    # no spatial, no gmt -> marker-fallback PROXY (honest warning, not paper evidence)
    proxy = build_core8_pipeline_blueprint(
        _profile(spatial=False),
        Core8PipelineResources(),
        top_n=2,
    ).to_dict()["functions"]["pathway_enrichment"]
    assert proxy["status"] == "proxy"
    assert proxy["route"] == "pathway_marker_fallback"
    assert any("proxy" in w.lower() for w in proxy["warnings"])

    # no spatial but a real gmt database -> ready (real resource), still marker route
    gmt_ready = build_core8_pipeline_blueprint(
        _profile(spatial=False),
        Core8PipelineResources(pathway_gmt=gmt),
        top_n=2,
    ).to_dict()["functions"]["pathway_enrichment"]
    assert gmt_ready["status"] == "ready"
    assert gmt_ready["route"] == "pathway_marker_fallback"
