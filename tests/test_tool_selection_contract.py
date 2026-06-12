import pytest

from spatial_explorer.tool_registry.tool_selection_contract import (
    ToolSelectionContract,
    ToolSelectionContractError,
)


def _minimal_report():
    return {
        "schema_version": "tool_selection_report.dry_run.v1",
        "dataset_id": "mini",
        "data_profile": {"dataset_id": "mini", "platform_guess": "visium"},
        "capability_matrix_rows": 139,
        "task_requests": ["spatial_domain_detection", "svg_detection"],
        "function_reports": [
            {
                "function": "spatial_domain_detection",
                "status": "ready",
                "candidate_tools": [
                    {
                        "tool_id": "graphst",
                        "rank": 1,
                        "selector_score": 11.64,
                        "confidence": "dry_run",
                        "expected_output_contract": "adata.obs['graphst_domains']",
                        "rationale": ["input requirements satisfied"],
                        "risks": ["low"],
                    },
                    {
                        "tool_id": "banksy",
                        "rank": 2,
                        "selector_score": 10.98,
                        "confidence": "dry_run",
                        "expected_output_contract": "adata.obs['banksy_domains']",
                        "rationale": ["input requirements satisfied"],
                        "risks": ["low"],
                    },
                ],
                "manual_review_tools": [],
                "blocked_tools": [],
                "warnings": [],
            },
            {
                "function": "svg_detection",
                "status": "blocked",
                "candidate_tools": [],
                "manual_review_tools": [],
                "blocked_tools": [{"tool_id": "spagcn", "reasons": ["requires_image"]}],
                "warnings": [],
            },
        ],
        "global_warnings": [],
    }


def test_contract_parses_ready_candidates_and_top_tool_ids():
    contract = ToolSelectionContract.from_dict(_minimal_report())

    assert contract.dataset_id == "mini"
    assert contract.schema_version == "tool_selection_report.dry_run.v1"
    assert contract.top_tool_ids("spatial_domain_detection", limit=2) == [
        "graphst",
        "banksy",
    ]
    sdd = contract.function("spatial_domain_detection")
    assert sdd.status == "ready"
    assert sdd.candidates[0].expected_output_contract == "adata.obs['graphst_domains']"


def test_contract_rejects_unknown_schema_version():
    report = _minimal_report()
    report["schema_version"] = "tool_selection_report.future.v9"

    with pytest.raises(ToolSelectionContractError, match="schema_version"):
        ToolSelectionContract.from_dict(report)


def test_contract_exports_scout_like_recommendations_for_planner_context():
    contract = ToolSelectionContract.from_dict(_minimal_report())

    recs = contract.to_scout_recommendations()

    assert set(recs) == {"spatial_domain_detection"}
    assert recs["spatial_domain_detection"][0]["tool_id"] == "graphst"
    assert recs["spatial_domain_detection"][0]["score"] == 11.64
    assert recs["spatial_domain_detection"][0]["source"] == "tool_selection_report"


def test_contract_prompt_summary_is_compact_and_explains_blocked_functions():
    contract = ToolSelectionContract.from_dict(_minimal_report())

    summary = contract.summary_for_planner(max_candidates=2)

    assert "dataset=mini" in summary
    assert "spatial_domain_detection: ready -> graphst(11.64), banksy(10.98)" in summary
    assert "svg_detection: blocked -> no auto candidates" in summary


def test_contract_reads_legacy_svg_report_through_core8_function_alias():
    report = _minimal_report()
    report["function_reports"][1] = {
        "function": "svg_detection",
        "status": "ready",
        "candidate_tools": [
            {
                "tool_id": "sparkx",
                "rank": 1,
                "selector_score": 9.0,
                "confidence": "dry_run",
                "expected_output_contract": "csv/spatial_variable_genes.csv",
            }
        ],
        "manual_review_tools": [],
        "blocked_tools": [],
        "warnings": [],
    }
    contract = ToolSelectionContract.from_dict(report)

    assert contract.top_tool_ids("spatial_variable_genes", limit=1) == ["sparkx"]
    assert contract.top_runtime_tool_ids("spatial_variable_genes", limit=1) == [
        "sparkx"
    ]


def test_contract_attaches_verified_core5_docker_execution_routes():
    report = _minimal_report()
    report["task_requests"] = [
        "cell_communication",
        "svg_detection",
        "deconvolution",
        "quality_control",
    ]
    report["function_reports"] = [
        {
            "function": "cell_communication",
            "status": "ready",
            "candidate_tools": [
                {
                    "tool_id": "commot",
                    "rank": 1,
                    "selector_score": 9.0,
                    "confidence": "dry_run",
                    "expected_output_contract": "csv/cell_communication.csv",
                }
            ],
        },
        {
            "function": "svg_detection",
            "status": "ready",
            "candidate_tools": [
                {
                    "tool_id": "spatialde",
                    "rank": 1,
                    "selector_score": 8.0,
                    "confidence": "dry_run",
                    "expected_output_contract": "csv/spatial_variable_genes.csv",
                }
            ],
        },
        {
            "function": "deconvolution",
            "status": "ready",
            "candidate_tools": [
                {
                    "tool_id": "card",
                    "rank": 1,
                    "selector_score": 7.0,
                    "confidence": "dry_run",
                    "expected_output_contract": "csv/cell_type_proportions.csv",
                }
            ],
        },
        {
            "function": "quality_control",
            "status": "ready",
            "candidate_tools": [
                {
                    "tool_id": "giotto",
                    "rank": 1,
                    "selector_score": 6.0,
                    "confidence": "dry_run",
                    "expected_output_contract": "csv/qc_summary.csv",
                }
            ],
        },
    ]

    recs = ToolSelectionContract.from_dict(report).to_scout_recommendations()

    assert recs["cell_communication"][0]["execution_route"] == {
        "type": "docker",
        "image": "spatialexplorer/core5-python:latest",
    }
    assert recs["svg_detection"][0]["execution_route"] == {
        "type": "docker",
        "image": "spatialexplorer/core5-python-legacy-svg:latest",
    }
    assert recs["deconvolution"][0]["execution_route"] == {
        "type": "docker",
        "image": "spatialexplorer/core5-r-apt:latest",
    }
    assert recs["quality_control"][0]["execution_route"] == {
        "type": "docker",
        "image": "spatialexplorer/core5-r-giotto:latest",
    }


def test_contract_exposes_runtime_tool_ids_without_changing_policy_tool_ids():
    report = _minimal_report()
    report["task_requests"] = ["pathway_enrichment", "gene_regulatory_network"]
    report["function_reports"] = [
        {
            "function": "pathway_enrichment",
            "status": "ready",
            "candidate_tools": [
                {
                    "tool_id": "gseapy",
                    "rank": 1,
                    "selector_score": 8.0,
                    "confidence": "dry_run",
                    "expected_output_contract": "pathway_dual_result.v1",
                },
                {
                    "tool_id": "clusterprofiler",
                    "runtime_tool_id": "clusterprofiler_gsea",
                    "rank": 2,
                    "selector_score": 7.0,
                    "confidence": "dry_run",
                    "expected_output_contract": "pathway_clusterprofiler_gsea_result.v1",
                },
            ],
        },
        {
            "function": "gene_regulatory_network",
            "status": "ready",
            "candidate_tools": [
                {
                    "tool_id": "pyscenic",
                    "rank": 1,
                    "selector_score": 9.0,
                    "confidence": "dry_run",
                    "expected_output_contract": "grn_result.v1",
                }
            ],
        },
    ]

    contract = ToolSelectionContract.from_dict(report)
    recs = contract.to_scout_recommendations()

    assert contract.top_tool_ids("pathway_enrichment", limit=2) == [
        "gseapy",
        "clusterprofiler",
    ]
    assert contract.top_runtime_tool_ids("pathway_enrichment", limit=2) == [
        "gseapy_dual",
        "clusterprofiler_gsea",
    ]
    assert contract.top_runtime_tool_ids("gene_regulatory_network", limit=1) == [
        "pyscenic_grnboost2"
    ]
    assert recs["pathway_enrichment"][0]["tool_id"] == "gseapy"
    assert recs["pathway_enrichment"][0]["runtime_tool_id"] == "gseapy_dual"
    assert "gseapy(8->gseapy_dual)" in contract.summary_for_planner()
