from __future__ import annotations

import json
import subprocess
from pathlib import Path

from spatial_explorer.core5.cci_claim_audit import audit_cci_claim_readiness


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def test_cci_claim_readiness_audit_summarizes_non_claim_ready_runs(tmp_path):
    root = tmp_path
    truth = root / "data/derived/_audits/cell_communication_trials/table_s1_pathway_truth.v1.json"
    _write_json(
        truth,
        {
            "schema_version": "cell_communication_pathway_truth.v1",
            "sheet_name": "Table S1",
            "pathway_count": 2,
            "positive_count": 1,
            "pathways": [
                {"pathway_id": "hsa1", "description": "TGF-beta signaling", "is_positive": True},
                {"pathway_id": "hsa2", "description": "Glycolysis", "is_positive": False},
            ],
        },
    )
    outputs = root / "outputs/overnight_core8_20260604_2224"
    run = outputs / "cci_commot_table_s1_bounded"
    _write_json(
        run / "native_pathway_f1.v1.json",
        {
            "schema_version": "cell_communication_pathway_f1.v1",
            "truth_sheet_name": "Table S1",
            "pathway_truth_json": truth.relative_to(root).as_posix(),
            "prediction_csv": (run / "native_pathway_predictions.csv").relative_to(root).as_posix(),
            "prediction_evidence_level": "native_method_pathway_enrichment",
            "paper_aligned": False,
            "not_benchmark_method_output": True,
            "benchmark_claim_ready": False,
            "claim_gate": {
                "paper_aligned_input": False,
                "dataset_id_present": True,
                "method_config_present": False,
                "not_benchmark_method_output": True,
                "passed": False,
            },
            "n_truth_pathways": 2,
            "n_matched_truth_pathways": 2,
            "tp": 1,
            "fp": 0,
            "fn": 0,
            "tn": 1,
            "precision": 1.0,
            "recall": 1.0,
            "f1": 1.0,
        },
    )
    _write_json(
        run / "native_pathway_predictions.v1.json",
        {
            "schema_version": "cell_communication_native_pathway_prediction.v1",
            "pathway_truth_json": truth.relative_to(root).as_posix(),
            "benchmark_claim_ready": False,
            "paper_aligned": False,
            "dataset_id": "table_s1_test",
            "claim_gate": {
                "paper_aligned": False,
                "dataset_id_present": True,
                "method_config_present": False,
                "has_statistical_filter": False,
                "passed": False,
            },
            "selection_rule": "all_native_pathway_rows",
            "pvalue_column": None,
            "score_column": "score",
            "n_selected_lr_rows": 10,
            "n_pathway_predictions": 2,
            "n_predicted_positive": 1,
        },
    )
    _write_json(
        run / "cci_native_trial_summary.v1.json",
        {
            "schema_version": "cci_native_trial_summary.v1",
            "tool": "commot",
            "dataset_id": "table_s1_test",
            "benchmark_claim_ready": False,
            "f1": 1.0,
            "precision": 1.0,
            "recall": 1.0,
            "n_selected_lr_rows": 10,
            "n_predicted_positive": 1,
        },
    )

    audit = audit_cci_claim_readiness(root, outputs_root=outputs)

    assert audit["schema_version"] == "cell_communication_claim_readiness_audit.v1"
    assert audit["status"] == "not_claim_ready"
    assert audit["truth_tables"][0]["truth_table"] == "table_s1"
    assert audit["native_run_count"] == 1
    assert audit["native_claim_ready_run_count"] == 0
    assert audit["best_native_by_truth_table"][0]["f1"] == 1.0
    assert audit["tool_summary"][0]["tool"] == "commot"
    assert audit["claim_gate_failure_counts"]["missing_paper_aligned_true"] == 1
    assert audit["claim_gate_failure_counts"]["missing_paper_aligned_method_config"] == 1
    assert audit["claim_gate_failure_counts"]["marked_not_benchmark_method_output"] == 1


def test_cci_claim_readiness_audit_script_writes_json_and_markdown(tmp_path):
    root = tmp_path
    truth = root / "data/derived/_audits/cell_communication_trials/table_s1_pathway_truth.v1.json"
    _write_json(
        truth,
        {
            "schema_version": "cell_communication_pathway_truth.v1",
            "sheet_name": "Table S1",
            "pathway_count": 1,
            "positive_count": 1,
            "pathways": [
                {"pathway_id": "hsa1", "description": "TGF-beta signaling", "is_positive": True},
            ],
        },
    )
    outputs = root / "outputs/overnight_core8_20260604_2224"
    run = outputs / "cci_commot_table_s1_bounded"
    _write_json(
        run / "native_pathway_f1.v1.json",
        {
            "schema_version": "cell_communication_pathway_f1.v1",
            "truth_sheet_name": "Table S1",
            "pathway_truth_json": truth.relative_to(root).as_posix(),
            "prediction_evidence_level": "native_method_pathway_enrichment",
            "paper_aligned": False,
            "not_benchmark_method_output": True,
            "benchmark_claim_ready": False,
            "claim_gate": {"paper_aligned_input": False, "passed": False},
            "n_truth_pathways": 1,
            "n_matched_truth_pathways": 1,
            "tp": 1,
            "fp": 0,
            "fn": 0,
            "tn": 0,
            "precision": 1.0,
            "recall": 1.0,
            "f1": 1.0,
        },
    )
    _write_json(run / "cci_native_trial_summary.v1.json", {"tool": "commot"})
    out_json = root / "audit.json"
    out_md = root / "audit.md"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/audit_cci_claim_readiness.py",
            "--root",
            root.as_posix(),
            "--outputs-root",
            outputs.as_posix(),
            "--out-json",
            out_json.as_posix(),
            "--out-md",
            out_md.as_posix(),
        ],
        cwd=Path("."),
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    markdown = out_md.read_text(encoding="utf-8")
    assert "status=not_claim_ready native_runs=1 claim_ready=0" in completed.stdout
    assert payload["schema_version"] == "cell_communication_claim_readiness_audit.v1"
    assert "CCI Claim Readiness Audit" in markdown
    assert "Best Native/Bounded F1" in markdown


def test_cci_claim_readiness_audit_markdown_uses_claim_ready_next_actions(tmp_path):
    root = tmp_path
    truth = root / "data/derived/_audits/cell_communication_trials/table_s2_pathway_truth.v1.json"
    _write_json(
        truth,
        {
            "schema_version": "cell_communication_pathway_truth.v1",
            "sheet_name": "Table S2",
            "pathway_count": 1,
            "positive_count": 1,
            "pathways": [
                {"pathway_id": "hsa1", "description": "Glutamatergic synapse", "is_positive": True},
            ],
        },
    )
    outputs = root / "outputs/overnight_core8_20260604_2224"
    run = outputs / "cci_dlpfc151507_spacci_claim_ready"
    _write_json(
        run / "native_pathway_f1.v1.json",
        {
            "schema_version": "cell_communication_pathway_f1.v1",
            "truth_sheet_name": "Table S2",
            "pathway_truth_json": truth.relative_to(root).as_posix(),
            "prediction_evidence_level": "native_method_pathway_enrichment",
            "paper_aligned": True,
            "not_benchmark_method_output": False,
            "benchmark_claim_ready": True,
            "claim_gate": {
                "paper_aligned_input": True,
                "dataset_id_present": True,
                "method_config_present": True,
                "not_benchmark_method_output": False,
                "has_statistical_filter": True,
                "passed": True,
            },
            "n_truth_pathways": 1,
            "n_matched_truth_pathways": 1,
            "tp": 1,
            "fp": 0,
            "fn": 0,
            "tn": 0,
            "precision": 1.0,
            "recall": 1.0,
            "f1": 1.0,
        },
    )
    _write_json(
        run / "native_pathway_predictions.v1.json",
        {
            "schema_version": "cell_communication_native_pathway_prediction.v1",
            "pathway_truth_json": truth.relative_to(root).as_posix(),
            "benchmark_claim_ready": True,
            "paper_aligned": True,
            "dataset_id": "151507",
            "claim_gate": {
                "paper_aligned": True,
                "dataset_id_present": True,
                "method_config_present": True,
                "has_statistical_filter": True,
                "passed": True,
            },
            "selection_rule": "paper_aligned_pathway_significance",
            "pvalue_column": "pvalue",
            "score_column": "score",
            "n_selected_lr_rows": 1,
            "n_pathway_predictions": 1,
            "n_predicted_positive": 1,
        },
    )
    _write_json(
        run / "cci_native_trial_summary.v1.json",
        {
            "schema_version": "cci_native_trial_summary.v1",
            "tool": "spacci",
            "dataset_id": "151507",
            "benchmark_claim_ready": True,
            "paper_aligned": True,
            "f1": 1.0,
            "precision": 1.0,
            "recall": 1.0,
        },
    )

    audit = audit_cci_claim_readiness(root, outputs_root=outputs)
    actions = "\n".join(audit["next_required_actions"])

    assert audit["status"] == "ready_for_benchmark_claim"
    assert audit["native_claim_ready_run_count"] == 1
    assert "Treat only the listed claim-ready runs" in actions
    assert "Choose a Benchmarking-CCI dataset/truth table" not in actions
