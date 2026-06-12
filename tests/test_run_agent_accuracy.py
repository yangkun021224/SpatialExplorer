"""Accuracy-column filtering for run_agent output scans."""
from __future__ import annotations

import json


def test_accuracy_scan_keeps_only_spatial_domain_like_new_columns():
    import run_agent

    original_cols = {"Region", "barcode", "slices", "original_domain"}

    assert run_agent._is_agent_column("graphst_domains", 7, original_cols)
    assert run_agent._is_agent_column("stagate_domains", 7, original_cols)
    assert run_agent._is_agent_column("leiden_spatial", 7, original_cols)
    assert run_agent._is_agent_column("spatial_leiden", 7, original_cols)

    assert not run_agent._is_agent_column(
        "celltypist_predicted_labels", 74, original_cols
    )
    assert not run_agent._is_agent_column("celltypist_majority", 5, original_cols)
    assert not run_agent._is_agent_column("slice_batch", 3, original_cols)
    assert not run_agent._is_agent_column("leiden_harmony", 4, original_cols)
    assert not run_agent._is_agent_column("marker_score_labels", 5, original_cols)


def test_run_parser_accepts_tool_selection_report_path():
    import run_agent

    parser = run_agent._build_top_parser()
    args = parser.parse_args([
        "run",
        "--tool-selection-report",
        "docs/tool_strategy/tool_selection_report_dry_run_real_sdmbench_09_151673.json",
    ])

    assert args.tool_selection_report.endswith("sdmbench_09_151673.json")


def test_run_result_postprocess_attaches_result_arbitration():
    import run_agent

    result = {
        "metadata": {"dataset": "toy_dataset", "output_dir": "outputs/toy"},
        "report": {
            "column_persistence_audit": {
                "diffs": [
                    {
                        "added": ["banksy_domains"],
                        "removed": [],
                        "step_idx": 1,
                        "step_name": "Spatial Domain Detection",
                    }
                ],
                "warnings": [],
            }
        },
        "accuracy": {
            "agent_produced_domains": True,
            "ground_truth_col": "label",
            "results": [
                {
                    "source": "adata_cache.h5ad",
                    "column": "banksy_domains",
                    "n_domains": 6,
                    "ari": 0.5,
                    "nmi": 0.6,
                    "pas": 0.02,
                }
            ],
        },
    }

    run_agent._attach_result_arbitration(result, source_result_path="outputs/toy/result.json")

    arbitration = result["result_arbitration"]
    assert arbitration["schema_version"] == "result_arbitration_report.v1"
    assert arbitration["selected_primary"]["column"] == "banksy_domains"
    assert arbitration["source_result_path"] == "outputs/toy/result.json"


def test_run_result_postprocess_attaches_core8_evidence_summary(tmp_path):
    import run_agent

    contract = {
        "schema_version": "core8_result_contract.v1",
        "source_dir": tmp_path.as_posix(),
        "status": "passed",
        "results": [
            {
                "function": "gene_regulatory_network",
                "tool": "arboreto_grnboost2",
                "status": "passed",
                "metrics": {"n_edges": 123, "n_genes_used": 20},
                "result_json": "grn_result.v1.json",
            }
        ],
        "warnings": [],
    }
    (tmp_path / "core8_result_contract.v1.json").write_text(
        json.dumps(contract),
        encoding="utf-8",
    )
    result = {"report": {}}

    run_agent._attach_core8_evidence_summary(result, output_dir=tmp_path.as_posix())

    summary = result["report"]["core8_evidence_summary"]
    assert summary["schema_version"] == "core8_evidence_summary.v1"
    assert summary["functions"][0]["key_metrics"]["n_edges"] == 123
