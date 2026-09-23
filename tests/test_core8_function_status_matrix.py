from __future__ import annotations

from _artifacts import requires_artifacts

import json
import subprocess
from pathlib import Path

from spatial_explorer.core8_function_status import build_core8_function_status_matrix


@requires_artifacts('docs/OVERNIGHT_CORE8_SUMMARY_20260605.md', 'outputs/overnight_agent_tool_integration_20260605')
def test_core8_function_status_matrix_distinguishes_smoke_from_benchmark_evidence():
    matrix = build_core8_function_status_matrix(Path("."))

    assert matrix["schema_version"] == "core8_function_status_matrix.v1"
    assert matrix["summary"]["function_count"] == 8
    assert matrix["summary"]["minimal_bridge_smoke_passed_count"] == 8
    assert matrix["summary"]["full_benchmark_ready_count"] == 5
    assert (
        matrix["summary"]["full_benchmark_ready_count_label"]
        == "bounded_or_narrow_claim_ready_function_specific_evidence_not_full_leaderboard"
    )
    assert matrix["reporting_guardrails"]["core8_evidence_summary_report_payload_consumed"] is True
    assert matrix["reporting_guardrails"]["retained_core8_arbitration_files"] == 45
    assert matrix["reporting_guardrails"]["retained_core8_arbitration_missing_or_invalid_labels"] == 0
    assert matrix["reporting_guardrails"]["retained_core8_arbitration_label_counts"]["bridge_smoke"] == 347
    assert "blocked" in matrix["reporting_guardrails"]["allowed_evidence_labels"]
    assert matrix["environment_isolation"]["sdd_legacy_environment"]["compression_policy"] == (
        "compress_later_only_after_separate_audit"
    )

    rows = {row["function"]: row for row in matrix["functions"]}
    assert rows["quality_control"]["evidence_label"] == "bridge_smoke"
    assert rows["spatial_domain_detection"]["benchmark_status"] == "representative_benchmark_available"
    assert rows["spatial_domain_detection"]["evidence_label"] == "bridge_smoke"
    assert rows["spatial_domain_detection"]["primary_metrics"] == ["ARI", "NMI", "PAS"]
    assert "graphst_domains" in rows["spatial_domain_detection"]["connected_or_smoked_tools"]
    assert "adept" in rows["spatial_domain_detection"]["connected_or_smoked_tools"]
    assert "bass" in rows["spatial_domain_detection"]["connected_or_smoked_tools"]
    assert rows["spatial_domain_detection"]["best_metric_summary"]["stagate_bounded_metric"]["ari"] == 0.0338
    assert rows["spatial_domain_detection"]["best_metric_summary"]["stagate_bounded_metric"]["nmi"] == 0.071
    assert rows["spatial_domain_detection"]["best_metric_summary"]["stagate_bounded_metric"]["pas"] == 0.35
    assert rows["spatial_domain_detection"]["best_metric_summary"]["stagate_bounded_metric_claim_ready"] is False
    assert "data/derived/_audits/sdd_trials/stagate_sdd_metric_evidence.v1.json" in rows["spatial_domain_detection"]["evidence_artifacts"]

    assert rows["spatial_variable_genes"]["benchmark_status"] == "bounded_full50_benchmark_available"
    assert rows["spatial_variable_genes"]["best_current_tool"] == "sparkx"
    assert rows["spatial_variable_genes"]["best_metric_summary"]["mean_aupr"] > 0.99
    assert rows["spatial_variable_genes"]["best_metric_summary"]["datasets"] == 50
    assert rows["spatial_variable_genes"]["best_metric_summary"]["nnsvg_full49_status"] in {"running", "completed"}
    assert "spatialde" in rows["spatial_variable_genes"]["connected_or_smoked_tools"]
    assert "somde" in rows["spatial_variable_genes"]["connected_or_smoked_tools"]
    assert "scgco" in rows["spatial_variable_genes"]["connected_or_smoked_tools"]
    assert rows["spatial_variable_genes"]["best_metric_summary"]["spatialde_single_dataset_aupr"] > 0.98
    assert rows["spatial_variable_genes"]["best_metric_summary"]["spatialde_partial_completed_count"] == 2
    assert rows["spatial_variable_genes"]["best_metric_summary"]["spatialde_partial_requested_count"] == 5
    assert "docs/OVERNIGHT_CORE8_SUMMARY_20260605.md" in rows["spatial_variable_genes"]["evidence_artifacts"]
    assert "full50 bounded" in rows["spatial_variable_genes"]["next_gap"]

    assert rows["cell_type_annotation"]["benchmark_status"] == "bounded_benchmark_available"
    assert "scanpy" in rows["cell_type_annotation"]["connected_or_smoked_tools"]
    assert (
        "outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_scanpy_retina_dv1_20260606/agent_function_result_contract.v1.json"
        in rows["cell_type_annotation"]["evidence_artifacts"]
    )
    assert "seurat" in rows["cell_type_annotation"]["connected_or_smoked_tools"]
    assert (
        "outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_seurat_retina_dv1_20260606/agent_function_result_contract.v1.json"
        in rows["cell_type_annotation"]["evidence_artifacts"]
    )
    assert "sctype" in rows["cell_type_annotation"]["connected_or_smoked_tools"]
    assert (
        "outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_sctype_retina_dv1_20260606/agent_function_result_contract.v1.json"
        in rows["cell_type_annotation"]["evidence_artifacts"]
    )
    assert "celldex" in rows["cell_type_annotation"]["connected_or_smoked_tools"]
    assert (
        "outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_celldex_retina_dv1_20260606/agent_function_result_contract.v1.json"
        in rows["cell_type_annotation"]["evidence_artifacts"]
    )
    assert "spatialanno" in rows["cell_type_annotation"]["connected_or_smoked_tools"]
    assert (
        "outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_spatialanno_retina_dv1_20260606_retained2/agent_function_result_contract.v1.json"
        in rows["cell_type_annotation"]["evidence_artifacts"]
    )
    assert rows["cell_type_annotation"]["best_current_tool"] in {
        "singler/rctd/scanvi_by_dataset",
        "singler/scanvi_by_metric",
        "seurat",
    }
    if "completed_all15_runs" in rows["cell_type_annotation"]["best_metric_summary"]:
        assert rows["cell_type_annotation"]["best_metric_summary"]["all15_best_by_mean_accuracy"] == "singler"
        assert rows["cell_type_annotation"]["best_metric_summary"]["all15_best_by_mean_macro_f1"] == "scanvi"
        assert rows["cell_type_annotation"]["best_metric_summary"]["completed_all15_runs"] == 90
        assert rows["cell_type_annotation"]["best_metric_summary"]["scanpy_retina_dv1_accuracy"] == 0.5125
        assert rows["cell_type_annotation"]["best_metric_summary"]["seurat_retina_dv1_accuracy"] == 0.5875
        assert rows["cell_type_annotation"]["best_metric_summary"]["sctype_retina_dv1_accuracy"] == 0.0
        assert rows["cell_type_annotation"]["best_metric_summary"]["sctype_retina_dv1_mode"] == "marker_database_scoring"
        assert rows["cell_type_annotation"]["best_metric_summary"]["celldex_retina_dv1_accuracy"] == 0.0
        assert (
            rows["cell_type_annotation"]["best_metric_summary"]["celldex_retina_dv1_mode"]
            == "celldex_reference_provider_singler"
        )
        assert rows["cell_type_annotation"]["best_metric_summary"]["spatialanno_retina_dv1_accuracy"] == 0.3875
        assert rows["cell_type_annotation"]["best_metric_summary"]["spatialanno_retina_dv1_macro_f1"] == 0.09309309309309309
        assert (
            rows["cell_type_annotation"]["best_metric_summary"]["spatialanno_retina_dv1_mode"]
            == "marker_derived_annotation"
        )
    else:
        assert rows["cell_type_annotation"]["best_metric_summary"]["cross_slice_best_by_mean_accuracy"] == "singler"
        assert rows["cell_type_annotation"]["best_metric_summary"]["completed_cross_slice_runs"] == 24
    assert "Celldex is a reference provider" in rows["cell_type_annotation"]["next_gap"]

    assert rows["pathway_enrichment"]["benchmark_status"] == "bounded_biological_recovery_available_not_leaderboard"
    assert rows["pathway_enrichment"]["best_metric_summary"]["run"] == "go_bp_prerank"
    assert rows["pathway_enrichment"]["best_metric_summary"]["recovered_count"] == 2
    assert "myelination" in rows["pathway_enrichment"]["best_metric_summary"]["recovered_themes"]
    assert "not_direct_dataset_leaderboard" in rows["pathway_enrichment"]["blocking_reason"]

    assert rows["deconvolution"]["benchmark_status"] == "bounded_seqfish_metric_available_merfish_blocked"
    assert "rctd" in rows["deconvolution"]["connected_or_smoked_tools"]
    assert "spatialdecon" in rows["deconvolution"]["connected_or_smoked_tools"]
    assert "destvi" in rows["deconvolution"]["connected_or_smoked_tools"]
    assert "cell2location" in rows["deconvolution"]["connected_or_smoked_tools"]
    assert "stdeconvolve" in rows["deconvolution"]["connected_or_smoked_tools"]
    assert "spicemix" in rows["deconvolution"]["connected_or_smoked_tools"]
    assert "stereoscope" in rows["deconvolution"]["connected_or_smoked_tools"]
    assert "stride" in rows["deconvolution"]["connected_or_smoked_tools"]
    assert "nmfreg" in rows["deconvolution"]["connected_or_smoked_tools"]
    assert "dstg" in rows["deconvolution"]["connected_or_smoked_tools"]
    assert "berglund" in rows["deconvolution"]["connected_or_smoked_tools"]
    assert "sd2" in rows["deconvolution"]["connected_or_smoked_tools"]
    assert "retained prediction CSV" in rows["deconvolution"]["blocking_reason"]
    assert "does not execute the original algorithm" in rows["deconvolution"]["blocking_reason"]
    assert "supplemental spatialDWLS seqFISH+ spot-level GT" in rows["deconvolution"]["blocking_reason"]
    assert "MERFISH remains blocked" in rows["deconvolution"]["blocking_reason"]
    assert "docs/DECONVOLUTION_GT_AUDIT.md" in rows["deconvolution"]["evidence_artifacts"]
    assert "data/derived/_audits/deconvolution_trials/deconvolution_paper_metrics.v1.json" in rows["deconvolution"]["evidence_artifacts"]
    assert (
        "data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json"
        in rows["deconvolution"]["evidence_artifacts"]
    )
    assert (
        "outputs/overnight_core8_20260604_2224/deconvolution_gt_deep_reaudit_20260605/DECONVOLUTION_GT_DEEP_REAUDIT_20260605.md"
        in rows["deconvolution"]["evidence_artifacts"]
    )
    assert (
        "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_spatialdecon_bc_tiny_20260606_fullgenes/agent_function_result_contract.v1.json"
        in rows["deconvolution"]["evidence_artifacts"]
    )
    assert (
        "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_destvi_bc_tiny_20260606/agent_function_result_contract.v1.json"
        in rows["deconvolution"]["evidence_artifacts"]
    )
    assert (
        "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_cell2location_bc_tiny_20260606/agent_function_result_contract.v1.json"
        in rows["deconvolution"]["evidence_artifacts"]
    )
    assert (
        "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_stdeconvolve_bc_tiny_20260606_spotid/agent_function_result_contract.v1.json"
        in rows["deconvolution"]["evidence_artifacts"]
    )
    assert (
        "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_spicemix_seqfish10000_retained_20260606/agent_function_result_contract.v1.json"
        in rows["deconvolution"]["evidence_artifacts"]
    )
    assert rows["deconvolution"]["best_metric_summary"]["figure_3a_seqfish_by_jsd"]["method"] == "RCTD"
    assert rows["deconvolution"]["best_metric_summary"]["seqfish_metric_ready"] is True
    assert (
        rows["deconvolution"]["best_metric_summary"]["seqfish_supplemental_spatialdwls_gt"][
            "coordinate_aligned_tool_count"
        ]
        == 9
    )
    assert (
        rows["deconvolution"]["best_metric_summary"]["seqfish_supplemental_spatialdwls_gt"][
            "best_by_jsd_coordinate_aligned"
        ]["method"]
        == "SpatialDWLS"
    )
    assert rows["deconvolution"]["download_hints"][0]["required_file"] == "Out_cell_ratio_1x.csv"

    assert (
        rows["cell_communication"]["benchmark_status"]
        == "paper_aligned_benchmark_claim_available_plus_bounded_proxy_metric"
    )
    assert rows["cell_communication"]["best_metric_summary"]["n_truth_tables"] == 4
    assert rows["cell_communication"]["best_metric_summary"]["claim_ready"] is True
    assert rows["cell_communication"]["best_metric_summary"]["native_claim_ready_run_count"] == 8
    assert rows["cell_communication"]["best_metric_summary"]["best_claim_ready_by_truth_table"][0]["truth_table"] == "table_s2"
    assert rows["cell_communication"]["best_current_tool"] == "spacci"
    assert "spacci" in rows["cell_communication"]["connected_or_smoked_tools"]
    assert "cellnest" in rows["cell_communication"]["connected_or_smoked_tools"]
    assert (
        "outputs/overnight_agent_tool_integration_20260605/agent_function_cci_cellnest_bounded_20260606/agent_function_result_contract.v1.json"
        in rows["cell_communication"]["evidence_artifacts"]
    )
    assert (
        rows["cell_communication"]["best_metric_summary"]["single_function_agent_contracts"]["cellnest"][
            "metrics_claim"
        ]
        == "route_schema_evidence_only"
    )
    assert rows["cell_communication"]["best_metric_summary"]["core8_wt3_native_selected_count"] == 8
    assert rows["cell_communication"]["best_metric_summary"]["core8_wt4_native_selected_count"] == 8
    assert rows["cell_communication"]["best_metric_summary"]["core8_derived_validated_run_count"] == 6
    assert rows["cell_communication"]["best_metric_summary"]["core8_derived_repaired_proxy_blocked_count"] == 4
    assert rows["cell_communication"]["best_metric_summary"]["core8_native_derived_validated_run_count"] == 6
    assert rows["cell_communication"]["best_metric_summary"]["core8_retina_native_auto_selected_count"] == 8
    assert rows["cell_communication"]["best_metric_summary"]["core8_retina_native_auto_blocked_count"] == 0
    assert rows["cell_communication"]["best_metric_summary"]["core8_retina_native_auto_species"] == "mouse"
    assert rows["cell_communication"]["best_metric_summary"]["core8_retina_native_auto_interactions"] == 2
    assert (
        rows["cell_communication"]["best_metric_summary"]["commot_lr_coexpression_metric"]["f1"]
        == 0.7586206896551725
    )
    assert (
        rows["cell_communication"]["best_metric_summary"]["cellnest_bounded_metric_route_metrics"][
            "n_candidate_interactions"
        ]
        == 40
    )
    assert (
        rows["cell_communication"]["best_metric_summary"]["cellnest_bounded_metric_schema_metrics"][
            "n_result_rows"
        ]
        == 40
    )
    assert rows["cell_communication"]["best_metric_summary"]["cellnest_bounded_metric_claim_ready"] is False
    assert (
        rows["cell_communication"]["best_metric_summary"]["cellnest_bounded_metric_leaderboard_claim_ready"]
        is False
    )
    assert (
        "data/derived/_audits/cell_communication_trials/cellnest_bounded_metric_evidence.v1.json"
        in rows["cell_communication"]["evidence_artifacts"]
    )
    assert (
        rows["cell_communication"]["best_metric_summary"]["wide_bounded_sensitivity_claim_ready"]
        is False
    )
    assert (
        rows["cell_communication"]["best_metric_summary"]["wide_bounded_best_by_truth_table"]["Table S1"]["f1"]
        == 0.4347826086956522
    )
    assert "commot_lr_coexpression has bounded proxy metric evidence" in rows["cell_communication"]["next_gap"]

    assert rows["quality_control"]["benchmark_status"] == "bounded_downstream_stability_available"
    assert rows["quality_control"]["best_metric_summary"]["stable_or_improved_ari"] is True
    if "extra_run_count" in rows["quality_control"]["best_metric_summary"]:
        assert rows["quality_control"]["best_metric_summary"]["extra_run_count"] == 5
        assert rows["quality_control"]["best_metric_summary"]["extra_limitation_run_count"] == 1
    assert rows["gene_regulatory_network"]["benchmark_status"] == "interpretation_contract_only"
    assert rows["gene_regulatory_network"]["connected_or_smoked_tools"] == [
        "arboreto_grnboost2",
        "genie3",
        "pyscenic_grnboost2",
        "celloracle",
        "scing",
        "dictys",
        "scripro",
    ]
    assert (
        rows["gene_regulatory_network"]["best_current_tool"]
        == "arboreto_grnboost2/genie3/pyscenic_grnboost2/celloracle/scing/dictys/scripro_interpretation_contracts"
    )
    assert rows["gene_regulatory_network"]["best_metric_summary"]["standalone_genie3_hypothalamic_slice10_edges"] == 2862
    assert rows["gene_regulatory_network"]["best_metric_summary"]["genie3_cross_input_completed_count"] == 5
    assert rows["gene_regulatory_network"]["best_metric_summary"]["genie3_cross_input_failed_count"] == 0
    assert rows["gene_regulatory_network"]["best_metric_summary"]["pyscenic_grnboost2_hypothalamic_edges"] == 2857
    assert rows["gene_regulatory_network"]["best_metric_summary"]["breast_pyscenic_bridge_selected_count"] == 8
    assert rows["gene_regulatory_network"]["best_metric_summary"]["breast_pyscenic_bridge_blocked_count"] == 0
    assert rows["gene_regulatory_network"]["best_metric_summary"]["breast_genie3_bridge_selected_count"] == 8
    assert rows["gene_regulatory_network"]["best_metric_summary"]["breast_genie3_bridge_blocked_count"] == 0
    assert rows["gene_regulatory_network"]["best_metric_summary"]["retina_genie3_bridge_selected_count"] == 8
    assert rows["gene_regulatory_network"]["best_metric_summary"]["retina_genie3_bridge_blocked_count"] == 0
    assert rows["gene_regulatory_network"]["best_metric_summary"]["retina_native_auto_genie3_bridge_selected_count"] == 8
    assert rows["gene_regulatory_network"]["best_metric_summary"]["retina_native_auto_genie3_bridge_blocked_count"] == 0
    assert "not validated GRN leaderboard" in rows["gene_regulatory_network"]["blocking_reason"]
    assert "bounded network-reconstruct" in rows["gene_regulatory_network"]["blocking_reason"]
    assert "SCRIPro is bounded RNA/LISA" in rows["gene_regulatory_network"]["blocking_reason"]
    assert "SCENIC+" in rows["gene_regulatory_network"]["next_gap"]


@requires_artifacts('docs/OVERNIGHT_CORE8_SUMMARY_20260605.md', 'outputs/overnight_agent_tool_integration_20260605')
def test_core8_function_status_matrix_script_writes_json_and_markdown(tmp_path):
    out_json = tmp_path / "core8_function_status_matrix.json"
    out_md = tmp_path / "core8_function_status_matrix.md"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_core8_function_status_matrix.py",
            "--root",
            ".",
            "--out-json",
            out_json.as_posix(),
            "--out-md",
            out_md.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    markdown = out_md.read_text(encoding="utf-8")
    assert "functions=8 smoke_passed=8" in completed.stdout
    assert payload["schema_version"] == "core8_function_status_matrix.v1"
    assert "Core8 Function Status Matrix" in markdown
    assert "bounded or narrow claim-ready function-specific evidence" in markdown
    assert "not the source of truth for current Agent/tool route coverage" in markdown
    assert "Reporting Guardrails" in markdown
    assert "evidence labels" in markdown
    assert "evidence label" in markdown
    assert "compress_later_only_after_separate_audit" in markdown


def test_core8_function_status_matrix_prefers_current_cci_claim_audit(tmp_path):
    contract_dir = tmp_path / "outputs/core8_combined_bridge_smoke_script_20260604"
    contract_dir.mkdir(parents=True)
    functions = [
        "quality_control",
        "spatial_domain_detection",
        "spatial_variable_genes",
        "cell_type_annotation",
        "deconvolution",
        "pathway_enrichment",
        "cell_communication",
        "gene_regulatory_network",
    ]
    (contract_dir / "core8_result_contract.v1.json").write_text(
        json.dumps(
            {
                "schema_version": "core8_result_contract.v1",
                "status": "passed",
                "results": [
                    {"function": function, "status": "passed", "tool": f"{function}_tool"}
                    for function in functions
                ],
            }
        ),
        encoding="utf-8",
    )
    (contract_dir / "core8_result_arbitration.v1.json").write_text(
        json.dumps(
            {
                "selected_count": 8,
                "blocked_count": 0,
                "evidence_label_counts": {"bridge_smoke": 8},
                "selected_results": [
                    {
                        "function": function,
                        "tool": f"{function}_tool",
                        "arbitration_status": "primary_limited",
                        "evidence_label": "bridge_smoke",
                    }
                    for function in functions
                ],
            }
        ),
        encoding="utf-8",
    )
    overnight_dir = tmp_path / "outputs/overnight_core8_20260604_2224"
    overnight_dir.mkdir(parents=True)
    (overnight_dir / "overnight_core8_summary.v1.json").write_text(
        json.dumps(
            {
                "cci_native_commot_bounded": {
                    "results": [
                        {
                            "truth_table": "table_s2",
                            "tool": "commot",
                            "f1": 0.18,
                            "summary_json": "old_commot_summary.json",
                        }
                    ]
                },
                "core8_report_consumption_20260605_1220": {"status": "completed"},
                "core8_arbitration_evidence_labels_20260605_1226": {
                    "allowed_labels": ["benchmark", "bounded_benchmark", "bridge_smoke", "proxy", "blocked"],
                    "retained_artifacts_rewritten": {
                        "core8_result_arbitration_files": 1,
                        "label_counts": {"bridge_smoke": 8},
                        "missing_or_invalid_labels": 0,
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    audit_path = tmp_path / "data/derived/_audits/cell_communication_trials/cci_claim_readiness_audit.v1.json"
    audit_path.parent.mkdir(parents=True)
    audit_path.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_claim_readiness_audit.v1",
                "status": "ready_for_benchmark_claim",
                "native_run_count": 82,
                "native_claim_ready_run_count": 8,
                "proxy_run_count": 2,
                "best_native_by_truth_table": [
                    {
                        "truth_table": "table_s2",
                        "tool": "spacci",
                        "run_id": "outputs/overnight_core8_20260604_2224/cci_dlpfc151507_spacci",
                        "f1": 0.4,
                        "precision": 1.0,
                        "recall": 0.25,
                        "benchmark_claim_ready": True,
                        "claim_gate_failures": [],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    lr_metric = tmp_path / "data/derived/_audits/cell_communication_trials/commot_lr_coexpression_metric_evidence.v1.json"
    lr_metric.write_text(
        json.dumps(
            {
                "schema_version": "commot_lr_coexpression_metric_evidence.v1",
                "tool": "commot_lr_coexpression",
                "benchmark_claim_ready": False,
                "metrics": {"f1": 0.75, "precision": 1.0, "recall": 0.6},
            }
        ),
        encoding="utf-8",
    )

    rows = {
        row["function"]: row
        for row in build_core8_function_status_matrix(tmp_path)["functions"]
    }

    cci = rows["cell_communication"]
    assert cci["benchmark_status"] == "paper_aligned_benchmark_claim_available_plus_bounded_proxy_metric"
    assert cci["best_current_tool"] == "spacci"
    assert cci["best_metric_summary"]["claim_ready"] is True
    assert cci["best_metric_summary"]["native_claim_ready_run_count"] == 8
    assert cci["best_metric_summary"]["best_claim_ready_by_truth_table"][0]["f1"] == 0.4
    assert cci["best_metric_summary"]["commot_lr_coexpression_metric"]["f1"] == 0.75
