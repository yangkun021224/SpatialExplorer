import json

from scripts.build_core_function_tool_selection_report import build_report
from spatial_explorer.tool_registry import ToolSelectionContract


def test_build_core_function_tool_selection_report_is_contract_compatible(tmp_path):
    svg = tmp_path / "svg.json"
    svg.write_text(
        json.dumps(
            {
                "methods": {
                    "sparkx": {"n_completed": 5, "n_results": 5, "n_failed": 0, "mean_aupr": 0.99, "mean_kendall": 0.7},
                    "spanve": {"n_completed": 5, "n_results": 5, "n_failed": 0, "mean_aupr": 0.90, "mean_kendall": 0.4},
                }
            }
        ),
        encoding="utf-8",
    )
    cell = tmp_path / "cell.json"
    cell.write_text(
        json.dumps(
            {
                "tool_summary": {
                    "singler": {"n_completed": 2, "mean_accuracy": 0.8, "mean_macro_f1": 0.4, "total_joined_cells": 10},
                    "scanvi": {"n_completed": 2, "mean_accuracy": 0.7, "mean_macro_f1": 0.5, "total_joined_cells": 10},
                }
            }
        ),
        encoding="utf-8",
    )
    qc = tmp_path / "qc.json"
    qc.write_text(
        json.dumps({"tool": "scrublet", "metrics": {"n_scored_cells": 100, "predicted_doublet_rate": 0.01}}),
        encoding="utf-8",
    )
    pathway = tmp_path / "pathway.json"
    pathway.write_text(
        json.dumps({"n_prerank_pathways": 32, "n_ora_pathways": 32, "top20_overlap": ["A", "B"]}),
        encoding="utf-8",
    )
    cci = tmp_path / "cci.json"
    cci.write_text(
        json.dumps({"f1": 0.5, "precision": 1.0, "recall": 0.33, "tp": 2, "fp": 0, "fn": 4}),
        encoding="utf-8",
    )
    grn = tmp_path / "grn.json"
    grn.write_text(
        json.dumps({"tool": "arboreto_grnboost2", "n_edges": 1000, "n_regulators": 10, "n_targets": 100}),
        encoding="utf-8",
    )
    deconv = tmp_path / "deconv.json"
    deconv.write_text(
        json.dumps(
            {
                "tools": [
                    {"tool": "Tangram", "n_spots": 71, "n_cell_types": 6, "row_sum_median": 1.0},
                    {"tool": "CARD", "n_spots": 71, "n_cell_types": 6, "row_sum_median": 1.0},
                ]
            }
        ),
        encoding="utf-8",
    )

    out = build_report(
        dataset_id="demo",
        svg_evidence=svg,
        cell_type_evidence=cell,
        qc_evidence=qc,
        pathway_evidence=pathway,
        cell_communication_evidence=cci,
        grn_evidence=grn,
        deconvolution_evidence=deconv,
        out_json=tmp_path / "report.json",
    )
    contract = ToolSelectionContract.from_path(out)
    payload = json.loads(out.read_text(encoding="utf-8"))
    by_function = {row["function"]: row for row in payload["function_reports"]}

    assert contract.top_tool_ids("svg_detection", limit=1) == ["sparkx"]
    assert contract.top_tool_ids("cell_type_annotation", limit=1) == ["singler"]
    assert contract.top_tool_ids("quality_control", limit=1) == ["scrublet"]
    assert contract.top_tool_ids("pathway_enrichment", limit=1) == ["gseapy"]
    assert contract.top_tool_ids("cell_communication", limit=1) == ["commot_lr_coexpression"]
    assert contract.top_tool_ids("gene_regulatory_network", limit=1) == ["arboreto_grnboost2"]
    assert contract.top_tool_ids("deconvolution", limit=1)
    assert by_function["pathway_enrichment"]["candidate_tools"][0]["runtime_tool_id"] == "gseapy_dual"
    assert by_function["deconvolution"]["candidate_tools"][0]["runtime_tool_id"]
    assert "svg_detection: ready -> sparkx" in contract.summary_for_planner()


def test_real_core_function_tool_selection_report_v2_is_consumable():
    report = "data/derived/_audits/core_function_tool_selection_report_20260603/tool_selection_report_core_functions.v2.json"
    contract = ToolSelectionContract.from_path(report)
    recs = contract.to_scout_recommendations()

    assert recs["svg_detection"][0]["tool_id"] == "sparkx"
    assert recs["cell_type_annotation"][0]["tool_id"] == "rctd"
    assert recs["quality_control"][0]["tool_id"] == "scrublet"
    assert recs["pathway_enrichment"][0]["tool_id"] == "gseapy"
    assert recs["cell_communication"][0]["tool_id"] == "commot_lr_coexpression"
    assert recs["gene_regulatory_network"][0]["tool_id"] == "arboreto_grnboost2"
    assert "deconvolution" in recs
