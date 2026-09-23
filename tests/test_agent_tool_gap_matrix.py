from __future__ import annotations

import json
import subprocess
from pathlib import Path

from scripts.build_agent_tool_gap_matrix import build_agent_tool_gap_matrix


def _write_json(path: Path, payload: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def _rows_by_key(matrix: dict) -> dict[tuple[str, str], dict]:
    return {(row["function"], row["tool"]): row for row in matrix["rows"]}


def test_agent_tool_gap_matrix_tracks_agent_metric_and_route_gaps(tmp_path):
    _write_json(
        tmp_path / "docs/core5_environment_status.json",
        [
            {"status": "ready", "function": "SVG", "name": "SPARK-X"},
            {"status": "ready", "function": "Cell_Communication", "name": "SpaCCI"},
            {"status": "ready", "function": "QC/SVG", "name": "squidpy"},
        ],
    )
    _write_json(
        tmp_path / "docs/new_function_environment_status.json",
        {
            "python_modules": {"GRN": {"celloracle": True}},
            "r_packages": {"Deconvolution": {"CARD": True}},
        },
    )
    _write_json(
        tmp_path / "outputs/overnight_core8_20260604_2224/run/core8_result_contract.v1.json",
        {
            "schema_version": "core8_result_contract.v1",
            "status": "passed",
            "results": [
                {"function": "spatial_variable_genes", "tool": "moran_i", "status": "passed"},
                {"function": "cell_communication", "tool": "spatial_contact_proxy_fallback", "status": "passed"},
                {"function": "gene_regulatory_network", "tool": "arboreto_grnboost2", "status": "passed"},
            ],
        },
    )
    _write_json(
        tmp_path / "data/derived/_audits/svg_expansion_evidence_20260604/svg_expansion_evidence.v1.json",
        {
            "schema_version": "svg_expansion_evidence.v1",
            "by_method": {"sparkx": {"mean_aupr": 0.99}},
            "runs": [{"method": "moran_i", "status": "completed"}],
        },
    )
    _write_json(
        tmp_path / "data/derived/_audits/cell_communication_trials/cci_claim_readiness_audit.v1.json",
        {
            "schema_version": "cell_communication_claim_readiness_audit.v1",
            "tool_summary": [{"tool": "SpaCCI"}, {"tool": "CellPhoneDB"}],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    assert matrix["summary"]["function_count"] == 8
    assert rows[("spatial_variable_genes", "moran_i")]["status"] == "agent_connected_with_metric_evidence"
    assert rows[("spatial_variable_genes", "sparkx")]["status"] == "standalone_metric_needs_agent_route"
    assert rows[("cell_communication", "spacci")]["status"] == "standalone_metric_needs_agent_route"
    assert rows[("cell_communication", "cellphonedb")]["status"] == "standalone_metric_needs_agent_route"
    assert rows[("cell_communication", "spatial_contact_proxy_fallback")]["agent_connected"] is False
    assert rows[("gene_regulatory_network", "celloracle")]["status"] == "blocked_or_environment_only"
    assert rows[("deconvolution", "card")]["status"] == "blocked_or_environment_only"
    assert rows[("spatial_variable_genes", "squidpy")]["status"] == "blocked_or_environment_only"
    assert "support package" in rows[("spatial_variable_genes", "squidpy")]["reason"]


def test_agent_tool_gap_matrix_counts_direct_sdd_tools(tmp_path):
    _write_json(
        tmp_path / "outputs/contract_direct_sdd_smoke_test/result.json",
        {
            "accuracy": {
                "mean_ari": 0.5,
                "results": [
                    {"column": "graphst_domains", "ari": 0.5},
                    {"column": "banksy_domains", "ari": 0.4},
                ],
            },
            "report": {
                "step_results": [
                    {
                        "status": "completed",
                        "selected_tools": ["GraphST", "BANKSY", "BASS"],
                    }
                ]
            },
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    assert rows[("spatial_domain_detection", "graphst")]["agent_connected"] is True
    assert rows[("spatial_domain_detection", "graphst")]["metric_evidence_available"] is True
    assert rows[("spatial_domain_detection", "banksy")]["status"] == "agent_connected_with_metric_evidence"
    assert rows[("spatial_domain_detection", "bass")]["agent_connected"] is False
    assert rows[("spatial_domain_detection", "bass")]["status"] == "blocked_or_environment_only"
    assert "selected_tools alone is not evidence" in rows[("spatial_domain_detection", "bass")]["reason"]
    assert "isolated r_spatial loading can import BASS" in rows[("spatial_domain_detection", "bass")]["reason"]
    assert "real retained bass_domains artifact" in rows[("spatial_domain_detection", "bass")]["reason"]


def test_agent_tool_gap_matrix_uses_full_sdd_registry_scope(tmp_path):
    matrix = build_agent_tool_gap_matrix(tmp_path)
    function_rows = [row for row in matrix["rows"] if row["function"] == "spatial_domain_detection"]
    tools = {row["tool"] for row in function_rows}

    expected = {
        "adept",
        "banksy",
        "bass",
        "bayesspace",
        "bayestme",
        "ccst",
        "const",
        "deepst",
        "graphst",
        "mender",
        "nicheformer",
        "novae",
        "precast",
        "sedr",
        "spaceflow",
        "spacel",
        "spagcn",
        "spatialmgcn",
        "spatialpca",
        "stagate",
        "stlearn",
    }
    assert tools == expected


def test_agent_tool_gap_matrix_uses_canonical_qc_registry_scope(tmp_path):
    matrix = build_agent_tool_gap_matrix(tmp_path)
    function_rows = [row for row in matrix["rows"] if row["function"] == "quality_control"]
    tools = {row["tool"] for row in function_rows}

    assert tools == {
        "cellbender",
        "dropletutils",
        "scdblfinder",
        "scrublet",
        "singlecelltk",
        "soupx",
    }
    assert "scanpy" not in tools
    assert "squidpy" not in tools
    assert "seurat" not in tools
    assert "giotto" not in tools
    assert "spatialexperiment" not in tools


def test_agent_tool_gap_matrix_uses_grn_source_archive_tool_scope(tmp_path):
    _write_json(
        tmp_path / "docs/new_function_environment_status.json",
        {
            "python_modules": {
                "GRN": {"ctxcore": True, "dask": True, "distributed": True}
            }
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    function_rows = [row for row in matrix["rows"] if row["function"] == "gene_regulatory_network"]
    tools = {row["tool"] for row in function_rows}

    assert tools == {
        "arboreto",
        "celloracle",
        "dictys",
        "genie3",
        "pyscenic",
        "scenicplus",
        "scing",
        "scripro",
    }
    assert "ctxcore" not in tools
    assert "dask" not in tools
    assert "distributed" not in tools


def test_agent_tool_gap_matrix_tracks_blocked_grn_agent_route_separately(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/grn_scripro/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "blocked",
            "function": "gene_regulatory_network",
            "tool": "scripro",
            "blocked_by_resources": True,
            "blocked_by_runtime_dependencies": True,
            "blocked_by_benchmark_test_resource": False,
            "required_to_execute_tool": True,
            "required_resources_are_benchmark_only": False,
            "blocker_category": "tool_runtime_reference_dependency_missing",
            "blocker_reason": "missing SCRIPro runtime references",
            "required_resources": [{"name": "hg38_scripro.h5"}],
            "metrics": {
                "n_edges": 0,
                "metrics_claim": "agent_route_blocked_no_algorithm_output",
            },
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)
    row = rows[("gene_regulatory_network", "scripro")]

    assert row["agent_connected"] is False
    assert row["agent_route_blocked"] is True
    assert row["status"] == "agent_route_blocked_by_runtime_requirements"
    assert "SCRIPro" in row["reason"]
    assert "coexpression fallback" in row["reason"]
    assert row["agent_blocked_evidence"] == [
        "outputs/overnight_agent_tool_integration_20260605/grn_scripro"
    ]


def test_agent_tool_gap_matrix_counts_grn_lightcheck_contract_and_overrides_old_blocker(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/grn_dictys_blocked/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "blocked",
            "function": "gene_regulatory_network",
            "tool": "dictys",
            "blocked_by_resources": True,
            "metrics": {"n_edges": 0, "metrics_claim": "agent_route_blocked_no_algorithm_output"},
        },
    )
    _write_json(
        tmp_path / "outputs/grn_agent_lightcheck_20260607_dictys/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "gene_regulatory_network",
            "tool": "dictys",
            "evidence_type": "agent_direct_template",
            "result_json": "csv/grn_adapter_bridge/dictys/grn_result.v1.json",
            "result_csv": "csv/grn_adapter_bridge/dictys/grn_edges.v1.csv",
            "metrics": {
                "n_edges": 152,
                "n_tfs_used": 8,
                "n_genes_used": 20,
                "metrics_claim": "route_schema_evidence_only",
            },
            "warnings": [
                "bounded Dictys network reconstruct stage; no full Dictys chromatin footprint/HOMER/binlinking pipeline"
            ],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)
    row = rows[("gene_regulatory_network", "dictys")]

    assert row["agent_connected"] is True
    assert row["agent_route_blocked"] is False
    assert row["status"] == "agent_connected_route_schema_evidence"
    assert "grn_result.v1 route/schema evidence" in row["reason"]
    assert row["agent_evidence"] == ["outputs/grn_agent_lightcheck_20260607_dictys"]
    assert row["agent_blocked_evidence"] == []


def test_agent_tool_gap_matrix_counts_soupx_qc_agent_contract(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/qc_soupx/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "quality_control",
            "tool": "soupx",
            "evidence_type": "agent_direct_template",
            "result_json": "csv/qc_adapter_bridge/soupx/qc_soupx_adjusted_counts.v1.json",
            "result_csv": "csv/qc_adapter_bridge/soupx/qc_soupx_adjusted_counts.v1.csv",
            "metrics": {
                "n_obs": 20,
                "n_vars": 12,
                "contamination_fraction": 0.05,
                "total_count_reduction_fraction": 0.03,
            },
            "warnings": [
                "bounded SoupX route with fixed contamination fraction; not a paper-level ambient RNA benchmark"
            ],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    row = rows[("quality_control", "soupx")]
    assert row["agent_connected"] is True
    assert row["metric_evidence_available"] is True
    assert row["status"] == "agent_connected_with_metric_evidence"


def test_agent_tool_gap_matrix_marks_bayestme_sdd_semantic_mismatch_as_blocked(tmp_path):
    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    bayestme = rows[("spatial_domain_detection", "bayestme")]

    assert bayestme["status"] == "blocked_or_environment_only"
    assert "deconvolution" in bayestme["reason"]
    assert "spatial transcriptional program" in bayestme["reason"]
    assert "not be counted as canonical SDD Agent evidence" in bayestme["reason"]


def test_agent_tool_gap_matrix_collects_new_sdd_contract_batch_outputs(tmp_path):
    _write_json(
        tmp_path / "outputs/sdd_agent_contract_batch_20260607/novae_mvc_tiny/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "spatial_domain_detection",
            "tool": "novae",
            "metrics": {
                "domain_column": "novae_domains",
                "n_domains": 3,
            },
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    assert rows[("spatial_domain_detection", "novae")]["agent_connected"] is True
    assert rows[("spatial_domain_detection", "novae")]["metric_evidence_available"] is True
    assert rows[("spatial_domain_detection", "novae")]["status"] == "agent_connected_with_metric_evidence"


def test_agent_tool_gap_matrix_tracks_blocked_sdd_contract_batch_outputs(tmp_path):
    _write_json(
        tmp_path / "outputs/sdd_agent_contract_batch_20260607/nicheformer_mvc_blocked_checkpoint/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "blocked",
            "function": "spatial_domain_detection",
            "tool": "nicheformer",
            "blocked_by_resources": True,
            "blocker_category": "tool_runtime_checkpoint_missing",
            "blocker_reason": "missing Nicheformer checkpoint",
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    row = rows[("spatial_domain_detection", "nicheformer")]
    assert row["agent_connected"] is False
    assert row["agent_route_blocked"] is True
    assert row["status"] == "agent_route_blocked_by_runtime_requirements"
    assert "published pretrained checkpoint" in row["reason"]
    assert "SE_NICHEFORMER_CHECKPOINT" in row["reason"]
    assert row["agent_blocked_evidence"] == [
        "outputs/sdd_agent_contract_batch_20260607/nicheformer_mvc_blocked_checkpoint"
    ]


def test_agent_tool_gap_matrix_does_not_count_sdd_contract_when_result_method_is_tool_fallback(tmp_path):
    _write_json(
        tmp_path / "outputs/sdd_agent_contract_batch_20260606/nicheformer_mvc_tiny/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "spatial_domain_detection",
            "tool": "nicheformer",
            "result_json": "nicheformer_result.json",
            "metrics": {
                "domain_column": "nicheformer_domains",
                "n_domains": 7,
                "ari": 0.0643,
                "nmi": 0.2071,
                "pas": 0.941667,
            },
        },
    )
    _write_json(
        tmp_path / "outputs/sdd_agent_contract_batch_20260606/nicheformer_mvc_tiny/nicheformer_result.json",
        {
            "tool": "nicheformer",
            "method": "Nicheformer-fallback(PCA+KMeans,k=7)",
            "ari": 0.0643,
            "nmi": 0.2071,
            "pas": 0.941667,
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    row = rows[("spatial_domain_detection", "nicheformer")]
    assert row["agent_connected"] is False
    assert row["proxy_or_fallback_detected"] is True
    assert row["metric_evidence_available"] is False
    assert row["status"] == "proxy_or_fallback_not_counted"


def test_agent_tool_gap_matrix_prefers_nicheformer_checkpoint_blocker_over_old_fallback(tmp_path):
    _write_json(
        tmp_path / "outputs/sdd_agent_contract_batch_20260606/nicheformer_mvc_tiny/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "spatial_domain_detection",
            "tool": "nicheformer",
            "result_json": "nicheformer_result.json",
            "metrics": {"domain_column": "nicheformer_domains", "n_domains": 7},
        },
    )
    _write_json(
        tmp_path / "outputs/sdd_agent_contract_batch_20260606/nicheformer_mvc_tiny/nicheformer_result.json",
        {
            "tool": "nicheformer",
            "method": "Nicheformer-fallback(PCA+KMeans,k=7)",
        },
    )
    _write_json(
        tmp_path / "outputs/sdd_agent_contract_batch_20260607/nicheformer_mvc_blocked_checkpoint/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "blocked",
            "function": "spatial_domain_detection",
            "tool": "nicheformer",
            "blocked_by_resources": True,
            "blocker_category": "tool_runtime_checkpoint_missing",
            "blocker_reason": "missing Nicheformer checkpoint",
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    row = _rows_by_key(matrix)[("spatial_domain_detection", "nicheformer")]

    assert row["agent_connected"] is False
    assert row["agent_route_blocked"] is True
    assert row["proxy_or_fallback_detected"] is True
    assert row["status"] == "agent_route_blocked_by_runtime_requirements"
    assert "Nicheformer-fallback" in row["reason"]
    assert row["agent_evidence"] == [
        "outputs/sdd_agent_contract_batch_20260606/nicheformer_mvc_tiny"
    ]
    assert row["agent_blocked_evidence"] == [
        "outputs/sdd_agent_contract_batch_20260607/nicheformer_mvc_blocked_checkpoint"
    ]


def test_agent_tool_gap_matrix_marks_resource_and_dependency_rows_as_blocked_not_route_gaps(tmp_path):
    _write_json(
        tmp_path / "docs/core5_environment_status.json",
        [
            {"status": "ready", "function": "QC/SVG", "name": "squidpy"},
            {"status": "ready", "function": "SVG", "name": "SpatialExperiment"},
            {"status": "ready", "function": "Pathway", "name": "msigdbr"},
        ],
    )
    _write_json(
        tmp_path / "docs/new_function_environment_status.json",
        {
            "python_modules": {
                "GRN": {"ctxcore": True, "dask": True, "distributed": True}
            }
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    expected = [
        ("spatial_variable_genes", "squidpy"),
        ("spatial_variable_genes", "spatialexperiment"),
        ("pathway_enrichment", "msigdbr"),
    ]
    for key in expected:
        assert rows[key]["status"] == "blocked_or_environment_only"
    assert "data container/resource" in rows[("spatial_variable_genes", "spatialexperiment")]["reason"]
    assert "gene-set resource" in rows[("pathway_enrichment", "msigdbr")]["reason"]
    assert ("gene_regulatory_network", "ctxcore") not in rows
    assert ("gene_regulatory_network", "dask") not in rows
    assert ("gene_regulatory_network", "distributed") not in rows


def test_agent_tool_gap_matrix_explains_deconvolution_framework_rows(tmp_path):
    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    giotto = rows[("deconvolution", "giotto")]
    scvi = rows[("deconvolution", "scvi")]

    assert giotto["status"] == "blocked_or_environment_only"
    assert "broad spatial framework/support row" in giotto["reason"]
    assert "counted under `spatialdwls`" in giotto["reason"]
    assert "separate deconvolution route" in giotto["reason"]

    assert scvi["status"] == "blocked_or_environment_only"
    assert "broad framework/support row" in scvi["reason"]
    assert "counted under `destvi`" in scvi["reason"]
    assert "separate deconvolution route" in scvi["reason"]
    assert "scored method rows" in giotto["reason"]
    assert "scored method rows" in scvi["reason"]


def test_agent_tool_gap_matrix_explains_azimuth_and_celltrek_blockers(tmp_path):
    _write_json(
        tmp_path / "docs/new_function_environment_status.json",
        {
            "r_packages": {
                "Cell_Type_Annotation": {
                    "Azimuth": True,
                    "CellTrek": True,
                }
            }
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    azimuth = rows[("cell_type_annotation", "azimuth")]
    assert azimuth["status"] == "blocked_or_environment_only"
    assert "ref.Rds/idx.annoy" in azimuth["reason"]
    assert "AzimuthData" in azimuth["reason"]
    assert "must not be counted again as Azimuth" in azimuth["reason"]

    celltrek = rows[("cell_type_annotation", "celltrek")]
    assert celltrek["status"] == "blocked_or_environment_only"
    assert "spatial charting/mapping workflow" in celltrek["reason"]
    assert "dedicated scRNA-to-ST coordinate contract" in celltrek["reason"]


def test_agent_tool_gap_matrix_counts_retained_celltrek_coordinate_contract(tmp_path):
    contract_dir = tmp_path / "outputs/overnight_celltrek_agent_20260607_retina_dv1_bounded"
    result_dir = contract_dir / "csv/cell_type_adapter_bridge/celltrek"
    _write_json(
        result_dir / "celltrek_cell_type_result.v1.json",
        {
            "schema_version": "cell_type_annotation_result.v1",
            "tool": "celltrek",
            "mode": "celltrek_scrna_to_spatial_coordinate_mapping_from_distance",
            "n_cells_predicted": 236,
            "n_reference_cells": 120,
            "n_spatial_locations": 80,
            "n_genes_used": 120,
            "output_csv": str(result_dir / "celltrek_predictions.csv"),
            "mapped_coordinates_csv": str(result_dir / "celltrek_mapped_coordinates.csv"),
            "warnings": [
                "CellTrek maps scRNA-seq cells back to ST coordinates; this is not ordinary ST spot label transfer."
            ],
        },
    )
    _write_json(
        contract_dir / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_type_annotation",
            "tool": "celltrek",
            "result_json": "csv/cell_type_adapter_bridge/celltrek/celltrek_cell_type_result.v1.json",
            "result_csv": "csv/cell_type_adapter_bridge/celltrek/celltrek_predictions.csv",
            "metrics": {
                "mode": "celltrek_scrna_to_spatial_coordinate_mapping_from_distance",
                "n_cells_predicted": 236,
                "n_reference_cells": 120,
                "n_spatial_locations": 80,
                "n_genes_used": 120,
                "mapped_coordinates_csv": "csv/cell_type_adapter_bridge/celltrek/celltrek_mapped_coordinates.csv",
                "metrics_claim": "bounded_celltrek_coordinate_mapping_evidence",
                "benchmark_claim_ready": False,
                "leaderboard_claim_ready": False,
            },
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)
    row = rows[("cell_type_annotation", "celltrek")]

    assert row["agent_connected"] is True
    assert row["status"] == "agent_connected_coordinate_mapping_evidence"
    assert "coordinate-mapping evidence" in row["reason"]
    assert "not ST spot label-transfer Accuracy/Macro F1" in row["reason"]
    assert "overnight_celltrek_agent_20260607_retina_dv1_bounded" in row["agent_evidence"][0]


def test_agent_tool_gap_matrix_explains_qc_cellbender_checkpoint_blocker(tmp_path):
    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    cellbender = rows[("quality_control", "cellbender")]

    assert cellbender["status"] == "blocked_or_environment_only"
    assert "raw 10x h5 inputs are available" in cellbender["reason"]
    assert "CellBender 0.3.0" in cellbender["reason"]
    assert "checkpoint" in cellbender["reason"]
    assert "Ordinary h5ad QC must not be counted as CellBender" in cellbender["reason"]


def test_agent_tool_gap_matrix_explains_grn_multiomic_blockers(tmp_path):
    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    dictys = rows[("gene_regulatory_network", "dictys")]
    scenicplus = rows[("gene_regulatory_network", "scenicplus")]

    assert dictys["status"] == "blocked_or_environment_only"
    assert "no retained bounded Dictys network-reconstruct Agent contract" in dictys["reason"]
    assert "scATAC-seq/chromatin" in dictys["reason"]
    assert "must not be claimed" in dictys["reason"]

    assert scenicplus["status"] == "blocked_or_environment_only"
    assert "multiomic scRNA/scATAC" in scenicplus["reason"]
    assert "motif/ranking" in scenicplus["reason"]
    assert "import smoke" in scenicplus["reason"]


def test_agent_tool_gap_matrix_counts_retained_scenicplus_contract(tmp_path):
    contract_dir = tmp_path / "outputs/grn_agent_lightcheck_20260607_scenicplus_fresh_executable"
    result_dir = contract_dir / "csv/grn_adapter_bridge/scenicplus"
    result_csv = result_dir / "grn_edges.v1.csv"
    result_csv.parent.mkdir(parents=True, exist_ok=True)
    result_csv.write_text(
        "regulator,target,importance\nTF1,G1,0.8\nTF2,G2,0.3\n",
        encoding="utf-8",
    )
    _write_json(
        result_dir / "grn_result.v1.json",
        {
            "schema_version": "grn_result.v1",
            "tool": "scenicplus",
            "benchmark_scope": "bounded_scenicplus_tf_to_gene_stage_no_full_enhancer_cistrome_pipeline",
            "blocked_by_resources": False,
            "n_edges": 2,
            "n_tfs_used": 2,
            "n_genes_used": 4,
            "output_csv": str(result_csv),
        },
    )
    _write_json(
        contract_dir / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "gene_regulatory_network",
            "tool": "scenicplus",
            "result_json": "csv/grn_adapter_bridge/scenicplus/grn_result.v1.json",
            "result_csv": "csv/grn_adapter_bridge/scenicplus/grn_edges.v1.csv",
            "benchmark_claim_ready": False,
            "leaderboard_claim_ready": False,
            "metrics": {
                "n_edges": 2,
                "n_tfs_used": 2,
                "n_genes_used": 4,
                "metrics_claim": "route_schema_evidence_only",
            },
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    scenicplus = _rows_by_key(matrix)[("gene_regulatory_network", "scenicplus")]

    assert scenicplus["agent_connected"] is True
    assert scenicplus["agent_route_blocked"] is False
    assert scenicplus["status"] == "agent_connected_route_schema_evidence"
    assert "grn_result.v1 route/schema evidence" in scenicplus["reason"]
    assert "no motif/prior-network leaderboard metric" in scenicplus["reason"]
    assert scenicplus["agent_evidence"] == [
        "outputs/grn_agent_lightcheck_20260607_scenicplus_fresh_executable"
    ]
    assert "bounded TF-target/eRegulon Agent route" in scenicplus["catalog_note"]


def test_agent_tool_gap_matrix_normalizes_spacci_contract_tool_name(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/spacci/core8_result_contract.v1.json",
        {
            "schema_version": "core8_result_contract.v1",
            "status": "passed",
            "results": [
                {"function": "cell_communication", "tool": "spacci_global_pvalue", "status": "passed"},
            ],
        },
    )
    _write_json(
        tmp_path / "data/derived/_audits/cell_communication_trials/cci_claim_readiness_audit.v1.json",
        {
            "schema_version": "cell_communication_claim_readiness_audit.v1",
            "tool_summary": [{"tool": "SpaCCI"}],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    assert ("cell_communication", "spacci_global_pvalue") not in rows
    assert rows[("cell_communication", "spacci")]["agent_connected"] is True
    assert rows[("cell_communication", "spacci")]["status"] == "agent_connected_with_metric_evidence"


def test_agent_tool_gap_matrix_counts_single_function_agent_contract(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/celltype_rctd/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_type_annotation",
            "tool": "rctd",
            "evidence_type": "agent_direct_template",
            "result_json": "csv/cell_type_adapter_bridge/rctd/rctd_cell_type_result.v1.json",
            "result_csv": "csv/cell_type_adapter_bridge/rctd/rctd_predictions.csv",
            "metrics": {"n_cells_predicted": 10},
            "warnings": [
                "single-function Agent direct template evidence; not a full Core8 chained contract"
            ],
        },
    )
    _write_json(
        tmp_path / "outputs/overnight_core8_20260604_2224/cell_type_recommended_v1_all15_summary.v1.json",
        {
            "schema_version": "cell_type_annotation_batch_summary.v1",
            "by_tool_mean_accuracy": [{"tool": "rctd", "accuracy": 0.7}],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    assert rows[("cell_type_annotation", "rctd")]["agent_connected"] is True
    assert rows[("cell_type_annotation", "rctd")]["status"] == "agent_connected_with_metric_evidence"


def test_agent_tool_gap_matrix_counts_cellnest_single_function_agent_contract(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/cci_cellnest/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_communication",
            "tool": "cellnest",
            "evidence_type": "agent_direct_template",
            "result_json": "csv/cell_communication_adapter_bridge/cellnest/cci_result.v1.json",
            "result_csv": "csv/cell_communication_adapter_bridge/cellnest/cellnest_result.v1.csv",
            "metrics": {
                "mode": "cellnest_bounded_attention",
                "n_candidate_interactions": 3,
                "metrics_claim": "route_schema_evidence_only",
            },
            "warnings": [
                "bounded CellNEST Agent direct-template evidence; not a full CellNEST benchmark or CCI leaderboard claim"
            ],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    assert rows[("cell_communication", "cellnest")]["agent_connected"] is True
    assert rows[("cell_communication", "cellnest")]["status"] == "agent_connected_needs_metric_table"
    assert "retained bounded Agent route" in rows[("cell_communication", "cellnest")]["catalog_note"]
    assert "no retained Agent route" not in rows[("cell_communication", "cellnest")]["catalog_note"]


def test_agent_tool_gap_matrix_counts_cellnest_bounded_route_schema_metric_evidence(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/cci_cellnest/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_communication",
            "tool": "cellnest",
            "evidence_type": "agent_direct_template",
            "metrics": {"mode": "cellnest_bounded_attention"},
        },
    )
    _write_json(
        tmp_path / "data/derived/_audits/cell_communication_trials/cellnest_bounded_metric_evidence.v1.json",
        {
            "schema_version": "cellnest_bounded_metric_evidence.v1",
            "tool": "cellnest",
            "evidence_level": "bounded_route_schema_metric_table",
            "benchmark_claim_ready": False,
            "leaderboard_claim_ready": False,
            "metrics_claim": "route_schema_evidence_only",
            "route_metrics": {"n_cells": 24, "n_genes": 48, "n_candidate_interactions": 40},
            "schema_metrics": {"n_result_rows": 40, "has_score": True, "has_pvalue": False},
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    assert rows[("cell_communication", "cellnest")]["agent_connected"] is True
    assert rows[("cell_communication", "cellnest")]["metric_evidence_available"] is True
    assert rows[("cell_communication", "cellnest")]["status"] == "agent_connected_with_metric_evidence"
    assert rows[("cell_communication", "cellnest")]["metric_evidence"] == [
        "data/derived/_audits/cell_communication_trials/cellnest_bounded_metric_evidence.v1.json"
    ]
    assert "bounded metric/contract evidence" in rows[("cell_communication", "cellnest")]["reason"]
    assert "not a paper-aligned leaderboard claim" in rows[("cell_communication", "cellnest")]["reason"]


def test_agent_tool_gap_matrix_counts_bass_single_function_agent_contract_metrics(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/sdd_bass/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "spatial_domain_detection",
            "tool": "bass",
            "evidence_type": "agent_direct_template",
            "result_json": "bass_result.json",
            "result_h5ad": "baseline_bass/labels.h5ad",
            "metrics": {
                "domain_column": "bass_domains",
                "n_domains": 7,
                "ari": 0.3379,
                "nmi": 0.5348,
                "pas": 0.2375,
                "metrics_claim": "bounded_real_bass_route_metric_evidence",
            },
            "warnings": [
                "bounded BASS execution is route/output-contract evidence"
            ],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    row = rows[("spatial_domain_detection", "bass")]
    assert row["agent_connected"] is True
    assert row["metric_evidence_available"] is True
    assert row["status"] == "agent_connected_with_metric_evidence"
    assert "still not counted" not in row["catalog_note"]


def test_agent_tool_gap_matrix_counts_explicit_stagate_sdd_metric_evidence(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_core8_20260604_2224/stagate/core8_result_contract.v1.json",
        {
            "schema_version": "core8_result_contract.v1",
            "status": "passed",
            "results": [
                {"function": "spatial_domain_detection", "tool": "stagate_domains", "status": "passed"},
            ],
        },
    )
    _write_json(
        tmp_path / "data/derived/_audits/sdd_trials/stagate_sdd_metric_evidence.v1.json",
        {
            "schema_version": "stagate_sdd_metric_evidence.v1",
            "function": "spatial_domain_detection",
            "tool": "stagate",
            "source_tool": "stagate_domains",
            "evidence_level": "bounded_retained_agent_output_metric_table",
            "benchmark_claim_ready": False,
            "not_full_sdd_leaderboard": True,
            "metrics": {
                "domain_column": "stagate_domains",
                "truth_column": "region",
                "ari": 0.0338,
                "nmi": 0.071,
                "pas": 0.35,
                "metrics_claim": "bounded_retained_stagate_route_metric_evidence",
            },
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    row = rows[("spatial_domain_detection", "stagate")]
    assert row["agent_connected"] is True
    assert row["metric_evidence_available"] is True
    assert row["status"] == "agent_connected_with_metric_evidence"
    assert row["metric_evidence"] == ["data/derived/_audits/sdd_trials/stagate_sdd_metric_evidence.v1.json"]
    assert "bounded metric/contract evidence" in row["reason"]
    assert "not a paper-aligned leaderboard claim" in row["reason"]


def test_agent_tool_gap_matrix_does_not_count_stagate_from_selected_tools_only(tmp_path):
    _write_json(
        tmp_path / "outputs/contract_direct_sdd_smoke_test/result.json",
        {
            "accuracy": {
                "results": [
                    {"column": "graphst_domains", "ari": 0.5},
                ],
            },
            "report": {
                "step_results": [
                    {"status": "completed", "selected_tools": ["GraphST", "STAGATE"]},
                ],
            },
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    assert rows[("spatial_domain_detection", "stagate")]["metric_evidence_available"] is False
    assert rows[("spatial_domain_detection", "stagate")]["status"] == "environment_ready_needs_agent_route"


def test_agent_tool_gap_matrix_counts_stdeconvolve_agent_contract_with_topic_caveat(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/deconv_stdeconvolve/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "deconvolution",
            "tool": "stdeconvolve",
            "evidence_type": "agent_direct_template",
            "result_json": "csv/deconvolution_adapter_bridge/stdeconvolve/deconvolution_result.v1.json",
            "result_csv": "csv/deconvolution_adapter_bridge/stdeconvolve/deconvolution_result.v1.csv",
            "metrics": {
                "mode": "reference_free_lda_topics",
                "n_spots": 80,
                "n_cell_types": 4,
                "metrics_claim": "blocked_without_verified_ground_truth_composition",
            },
            "warnings": [
                "STdeconvolve outputs latent LDA topics; topic_* columns are not named biological cell types without downstream annotation"
            ],
        },
    )
    _write_json(
        tmp_path / "data/derived/_audits/deconvolution_trials/deconvolution_adapter_evidence.v1.json",
        {
            "schema_version": "deconvolution_adapter_evidence.v1",
            "tools": [{"tool": "STdeconvolve"}],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    row = rows[("deconvolution", "stdeconvolve")]
    assert row["agent_connected"] is True
    assert row["metric_evidence_available"] is True
    assert row["status"] == "agent_connected_with_metric_evidence"
    assert "reference-free" in row["catalog_note"]
    assert "not named biological cell types" in row["catalog_note"]


def test_agent_tool_gap_matrix_counts_retained_deconvolution_prediction_contract_with_caveat(tmp_path):
    _write_json(
        tmp_path
        / "outputs/overnight_agent_tool_integration_20260605/deconv_spicemix/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "deconvolution",
            "tool": "spicemix",
            "evidence_type": "agent_direct_template",
            "result_json": "csv/deconvolution_adapter_bridge/spicemix/deconvolution_result.v1.json",
            "result_csv": "csv/deconvolution_adapter_bridge/spicemix/deconvolution_result.v1.csv",
            "metrics": {
                "mode": "retained_prediction_contract",
                "n_spots": 71,
                "n_cell_types": 6,
                "metrics_claim": "blocked_without_verified_ground_truth_composition",
            },
            "warnings": [
                "retained prediction CSV route: validates and normalizes an existing prediction table; does not execute the original algorithm",
                "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
            ],
        },
    )
    _write_json(
        tmp_path / "data/derived/_audits/deconvolution_trials/deconvolution_adapter_evidence.v1.json",
        {
            "schema_version": "deconvolution_adapter_evidence.v1",
            "tools": [{"tool": "SpiceMix"}],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    row = rows[("deconvolution", "spicemix")]
    assert row["agent_connected"] is True
    assert row["metric_evidence_available"] is True
    assert row["status"] == "agent_connected_with_metric_evidence"
    assert "retained prediction CSV" in row["catalog_note"]
    assert "does not execute the original algorithm" in row["catalog_note"]
    assert "supplemental spatialDWLS seqFISH+ spot-level GT" in row["catalog_note"]
    assert "real JSD/RMSE" in row["catalog_note"]
    assert "Out_cell_ratio_1x.csv" in row["catalog_note"]
    assert "simMERFISH_20.RDS/gtSpotTopics remain absent" in row["catalog_note"]


def test_agent_tool_gap_matrix_counts_seqfish_spatialdwls_gt_metrics(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/deconv_spicemix/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "deconvolution",
            "tool": "spicemix",
            "evidence_type": "agent_direct_template",
            "metrics": {
                "mode": "retained_prediction_contract",
                "n_spots": 71,
                "n_cell_types": 6,
            },
        },
    )
    _write_json(
        tmp_path / "data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json",
        {
            "schema_version": "deconvolution_seqfish_spatialdwls_gt_metrics.v1",
            "results": [
                {
                    "method": "SpiceMix",
                    "alignment": "ordinal_loc_order_fallback",
                    "JSD_median": 0.241,
                    "total_RMSE": 0.190,
                }
            ],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    row = rows[("deconvolution", "spicemix")]
    assert row["agent_connected"] is True
    assert row["metric_evidence_available"] is True
    assert row["metric_evidence"] == [
        "data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json"
    ]


def test_agent_tool_gap_matrix_counts_cell_type_agent_contract_metrics(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/celltype_scanpy/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_type_annotation",
            "tool": "scanpy",
            "evidence_type": "agent_direct_template",
            "result_json": "csv/cell_type_adapter_bridge/scanpy/scanpy_cell_type_result.v1.json",
            "result_csv": "csv/cell_type_adapter_bridge/scanpy/scanpy_predictions.csv",
            "metrics": {
                "n_cells_predicted": 10,
                "n_joined_cells": 10,
                "accuracy": 0.4,
                "macro_f1": 0.3,
            },
            "warnings": [
                "single-function Agent direct template evidence; not a full Core8 chained contract"
            ],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    assert rows[("cell_type_annotation", "scanpy")]["agent_connected"] is True
    assert rows[("cell_type_annotation", "scanpy")]["metric_evidence_available"] is True
    assert rows[("cell_type_annotation", "scanpy")]["status"] == "agent_connected_with_metric_evidence"


def test_agent_tool_gap_matrix_counts_sctype_agent_contract_with_marker_database_caveat(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/celltype_sctype/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_type_annotation",
            "tool": "sctype",
            "evidence_type": "agent_direct_template",
            "result_json": "csv/cell_type_adapter_bridge/sctype/sctype_cell_type_result.v1.json",
            "result_csv": "csv/cell_type_adapter_bridge/sctype/sctype_predictions.csv",
            "metrics": {
                "n_cells_predicted": 10,
                "n_joined_cells": 10,
                "accuracy": 0.0,
                "macro_f1": 0.0,
                "weighted_f1": 0.0,
            },
            "warnings": [
                "single-function Agent direct template evidence; not a full Core8 chained contract"
            ],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    row = rows[("cell_type_annotation", "sctype")]
    assert row["agent_connected"] is True
    assert row["metric_evidence_available"] is True
    assert row["status"] == "agent_connected_with_metric_evidence"
    assert "marker-database scoring" in row["catalog_note"]
    assert "not a reference-atlas label-transfer benchmark" in row["catalog_note"]


def test_agent_tool_gap_matrix_counts_celldex_agent_contract_with_reference_provider_caveat(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/celltype_celldex/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_type_annotation",
            "tool": "celldex",
            "evidence_type": "agent_direct_template",
            "result_json": "csv/cell_type_adapter_bridge/celldex/celldex_cell_type_result.v1.json",
            "result_csv": "csv/cell_type_adapter_bridge/celldex/celldex_predictions.csv",
            "metrics": {
                "mode": "celldex_reference_provider_singler",
                "n_cells_predicted": 10,
                "n_joined_cells": 10,
                "accuracy": 0.0,
                "macro_f1": 0.0,
                "weighted_f1": 0.0,
            },
            "warnings": [
                "Celldex is a reference provider, not a standalone annotation algorithm; this route uses SingleR with a Celldex reference."
            ],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    row = rows[("cell_type_annotation", "celldex")]
    assert row["agent_connected"] is True
    assert row["metric_evidence_available"] is True
    assert row["status"] == "agent_connected_with_metric_evidence"
    assert "reference-provider" in row["catalog_note"]
    assert "not a standalone annotation algorithm" in row["catalog_note"]


def test_agent_tool_gap_matrix_counts_spatialanno_agent_contract_with_marker_derived_caveat(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/celltype_spatialanno/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_type_annotation",
            "tool": "spatialanno",
            "evidence_type": "agent_direct_template",
            "result_json": "csv/cell_type_adapter_bridge/spatialanno/spatialanno_cell_type_result.v1.json",
            "result_csv": "csv/cell_type_adapter_bridge/spatialanno/spatialanno_predictions.csv",
            "metrics": {
                "n_cells_predicted": 10,
                "n_joined_cells": 10,
                "accuracy": 0.2,
                "macro_f1": 0.1,
            },
            "warnings": [
                "SpatialAnno marker-derived route evidence; not reference-atlas transfer"
            ],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    row = rows[("cell_type_annotation", "spatialanno")]
    assert row["agent_connected"] is True
    assert row["metric_evidence_available"] is True
    assert row["status"] == "agent_connected_with_metric_evidence"
    assert "marker-derived" in row["catalog_note"]
    assert "not a reference-atlas label-transfer benchmark" in row["catalog_note"]


def test_agent_tool_gap_matrix_counts_seurat_cell_type_agent_contract_metrics(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/celltype_seurat/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_type_annotation",
            "tool": "seurat",
            "evidence_type": "agent_direct_template",
            "result_json": "csv/cell_type_adapter_bridge/seurat/seurat_cell_type_result.v1.json",
            "result_csv": "csv/cell_type_adapter_bridge/seurat/seurat_predictions.csv",
            "metrics": {
                "n_cells_predicted": 10,
                "n_joined_cells": 10,
                "accuracy": 0.5,
                "macro_f1": 0.4,
            },
            "warnings": [
                "single-function Agent direct template evidence; not a full Core8 chained contract"
            ],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    assert rows[("cell_type_annotation", "seurat")]["agent_connected"] is True
    assert rows[("cell_type_annotation", "seurat")]["metric_evidence_available"] is True
    assert rows[("cell_type_annotation", "seurat")]["status"] == "agent_connected_with_metric_evidence"


def test_agent_tool_gap_matrix_counts_svg_single_function_agent_contract(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/svg_spark/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "spatial_variable_genes",
            "tool": "spark",
            "evidence_type": "agent_direct_template",
            "result_json": "csv/svg_adapter_bridge/spark/spark_svg_result.v1.json",
            "result_csv": "csv/svg_adapter_bridge/spark/spark.csv",
            "metrics": {"n_genes_ranked": 10},
            "warnings": [
                "single-function Agent direct template evidence; not a full Core8 chained contract"
            ],
        },
    )
    _write_json(
        tmp_path / "data/derived/_audits/svg_expansion_evidence_20260604/svg_expansion_evidence.v1.json",
        {
            "schema_version": "svg_expansion_evidence.v1",
            "by_method": {"spark": {"mean_aupr": 0.4}},
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    assert rows[("spatial_variable_genes", "spark")]["agent_connected"] is True
    assert rows[("spatial_variable_genes", "spark")]["status"] == "agent_connected_with_metric_evidence"
    assert "no retained Agent route" not in rows[("spatial_variable_genes", "spark")]["catalog_note"]


def test_agent_tool_gap_matrix_counts_commot_lr_coexpression_metric_evidence(tmp_path):
    _write_json(
        tmp_path / "outputs/core8_combined_bridge_smoke_script_20260604/core8_result_contract.v1.json",
        {
            "schema_version": "core8_result_contract.v1",
            "status": "passed",
            "results": [
                {
                    "function": "cell_communication",
                    "tool": "commot_import_plus_lr_coexpression_smoke",
                    "status": "passed",
                }
            ],
        },
    )
    _write_json(
        tmp_path
        / "data/derived/_audits/cell_communication_trials/commot_lr_coexpression_metric_evidence.v1.json",
        {
            "schema_version": "commot_lr_coexpression_metric_evidence.v1",
            "tool": "commot_lr_coexpression",
            "benchmark_claim_ready": False,
            "metrics": {
                "f1": 0.5,
                "precision": 1.0,
                "recall": 1 / 3,
            },
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    row = rows[("cell_communication", "commot_lr_coexpression")]
    assert row["agent_connected"] is True
    assert row["metric_evidence_available"] is True
    assert row["status"] == "agent_connected_with_metric_evidence"
    assert row["metric_evidence"] == [
        "data/derived/_audits/cell_communication_trials/commot_lr_coexpression_metric_evidence.v1.json"
    ]


def test_agent_tool_gap_matrix_counts_deconvolution_single_function_agent_contract(tmp_path):
    _write_json(
        tmp_path / "outputs/overnight_agent_tool_integration_20260605/deconv_card/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "deconvolution",
            "tool": "card",
            "evidence_type": "agent_direct_template",
            "result_json": "csv/deconvolution_adapter_bridge/card/deconvolution_result.v1.json",
            "result_csv": "csv/deconvolution_adapter_bridge/card/deconvolution_result.v1.csv",
            "metrics": {"n_spots": 10, "n_cell_types": 2},
            "warnings": [
                "single-function Agent direct template evidence; not a full Core8 chained contract"
            ],
        },
    )
    _write_json(
        tmp_path / "data/derived/_audits/deconvolution_trials/deconvolution_adapter_evidence.v1.json",
        {
            "schema_version": "deconvolution_adapter_evidence.v1",
            "tools": [{"tool": "CARD", "n_spots": 10, "n_cell_types": 2}],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    assert rows[("deconvolution", "card")]["agent_connected"] is True
    assert rows[("deconvolution", "card")]["status"] == "agent_connected_with_metric_evidence"


def test_agent_tool_gap_matrix_counts_spatialdecon_agent_contract(tmp_path):
    _write_json(
        tmp_path
        / "outputs/overnight_agent_tool_integration_20260605/deconv_spatialdecon/agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "deconvolution",
            "tool": "spatialdecon",
            "evidence_type": "agent_direct_template",
            "result_json": "csv/deconvolution_adapter_bridge/spatialdecon/deconvolution_result.v1.json",
            "result_csv": "csv/deconvolution_adapter_bridge/spatialdecon/deconvolution_result.v1.csv",
            "metrics": {"n_spots": 10, "n_cell_types": 2},
            "warnings": [
                "single-function Agent direct template evidence; not a full Core8 chained contract"
            ],
        },
    )
    _write_json(
        tmp_path / "data/derived/_audits/deconvolution_trials/deconvolution_adapter_evidence.v1.json",
        {
            "schema_version": "deconvolution_adapter_evidence.v1",
            "tools": [{"tool": "SpatialDecon", "n_spots": 10, "n_cell_types": 2}],
        },
    )

    matrix = build_agent_tool_gap_matrix(tmp_path)
    rows = _rows_by_key(matrix)

    assert rows[("deconvolution", "spatialdecon")]["agent_connected"] is True
    assert rows[("deconvolution", "spatialdecon")]["status"] == "agent_connected_with_metric_evidence"


def test_agent_tool_gap_matrix_script_writes_json_markdown_and_csv(tmp_path):
    out_json = tmp_path / "gap.json"
    out_md = tmp_path / "gap.md"
    out_csv = tmp_path / "gap.csv"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_agent_tool_gap_matrix.py",
            "--root",
            ".",
            "--out-json",
            out_json.as_posix(),
            "--out-md",
            out_md.as_posix(),
            "--out-csv",
            out_csv.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    markdown = out_md.read_text(encoding="utf-8")
    csv_text = out_csv.read_text(encoding="utf-8")

    assert payload["schema_version"] == "agent_tool_gap_matrix.v1"
    assert payload["summary"]["function_count"] == 8
    assert "Agent Tool Gap Matrix" in markdown
    assert "tool rows" in markdown.lower()
    assert "function,tool,environment_ready_or_catalogued" in csv_text
    assert "tools=" in completed.stdout
