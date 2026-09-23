from __future__ import annotations

from _artifacts import requires_artifacts

import json
import subprocess
from pathlib import Path

from scripts.build_core7_real_data_smoke_summary import build_core7_real_data_smoke_summary


def _write_json(path: Path, payload: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def test_core7_real_data_smoke_summary_counts_contract_and_pathway_runs(tmp_path):
    root = tmp_path
    smoke_root = root / "outputs" / "core7_smoke"
    _write_json(
        smoke_root / "quality_control" / "scrublet" / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "function": "quality_control",
            "tool": "scrublet",
            "status": "passed",
            "metrics": {"n_scored_cells": 80},
            "result_json": "csv/qc_adapter_bridge/scrublet/qc_scrublet_doublets.v1.json",
            "result_csv": "csv/qc_adapter_bridge/scrublet/qc_scrublet_doublets.v1.csv",
        },
    )
    _write_json(
        smoke_root / "pathway_enrichment" / "gseapy" / "pathway_dual_result.v1.json",
        {
            "schema_version": "pathway_dual_result.v1",
            "tool": "gseapy_prerank_plus_ora",
            "prerank": {"status": "completed", "n_terms": 3},
            "ora": {"status": "completed", "n_terms": 2},
        },
    )

    summary = build_core7_real_data_smoke_summary(root, smoke_root=smoke_root)

    assert summary["schema_version"] == "core7_real_data_smoke_summary.v1"
    assert summary["summary"]["run_count"] == 2
    assert summary["summary"]["agent_contract_passed_count"] == 1
    assert summary["summary"]["pathway_trial_completed_count"] == 1
    assert summary["summary"]["function_count"] == 2

    rows = {(row["function"], row["tool"]): row for row in summary["rows"]}
    assert rows[("quality_control", "scrublet")]["status"] == "passed"
    assert rows[("quality_control", "scrublet")]["evidence_type"] == "agent_function_contract"
    assert rows[("quality_control", "scrublet")]["metrics_excerpt"]["n_scored_cells"] == 80
    assert rows[("pathway_enrichment", "gseapy")]["evidence_type"] == "pathway_contract_trial"
    assert rows[("pathway_enrichment", "gseapy")]["status"] == "completed"
    assert rows[("pathway_enrichment", "gseapy")]["metrics_excerpt"]["prerank_status"] == "completed"


def test_core7_real_data_smoke_summary_collects_all_pathway_result_shapes(tmp_path):
    root = tmp_path
    smoke_root = root / "outputs" / "core7_smoke"
    payloads = {
        "aucell": {
            "schema_version": "pathway_aucell_result.v1",
            "tool": "aucell",
            "activity_csv": "activity.csv",
            "n_activity_pathways": 2,
        },
        "clusterprofiler": {
            "schema_version": "pathway_clusterprofiler_gsea_result.v1",
            "tool": "clusterprofiler_gsea",
            "prerank_csv": "prerank.csv",
            "n_prerank_pathways": 2,
        },
        "decoupler": {
            "schema_version": "pathway_decoupler_ora_result.v1",
            "tool": "decoupler_ora",
            "ora_csv": "ora.csv",
            "n_ora_pathways": 2,
        },
        "fgsea": {
            "schema_version": "pathway_fgsea_result.v1",
            "tool": "fgsea_prerank",
            "prerank_csv": "fgsea.csv",
            "n_prerank_pathways": 2,
        },
        "gseapy": {
            "schema_version": "pathway_dual_result.v1",
            "tool": "gseapy_prerank_plus_ora",
            "prerank_csv": "prerank.csv",
            "ora_csv": "ora.csv",
            "n_prerank_pathways": 2,
            "n_ora_pathways": 2,
        },
        "gsva": {
            "schema_version": "pathway_gsva_result.v1",
            "tool": "gsva_ssgsea",
            "activity_csv": "gsva.csv",
            "n_activity_pathways": 2,
        },
    }
    for tool, payload in payloads.items():
        result_name = {
            "aucell": "pathway_aucell_result.v1.json",
            "clusterprofiler": "pathway_clusterprofiler_gsea_result.v1.json",
            "decoupler": "pathway_decoupler_ora_result.v1.json",
            "fgsea": "pathway_fgsea_result.v1.json",
            "gseapy": "pathway_dual_result.v1.json",
            "gsva": "pathway_gsva_result.v1.json",
        }[tool]
        _write_json(smoke_root / "pathway_enrichment" / tool / result_name, payload)

    summary = build_core7_real_data_smoke_summary(root, smoke_root=smoke_root)

    assert summary["summary"]["run_count"] == 6
    assert summary["summary"]["pathway_trial_completed_count"] == 6
    rows = {(row["function"], row["tool"]): row for row in summary["rows"]}
    assert rows[("pathway_enrichment", "aucell")]["status"] == "completed"
    assert rows[("pathway_enrichment", "clusterprofiler")]["status"] == "completed"
    assert rows[("pathway_enrichment", "decoupler")]["status"] == "completed"
    assert rows[("pathway_enrichment", "fgsea")]["status"] == "completed"
    assert rows[("pathway_enrichment", "gseapy")]["status"] == "completed"
    assert rows[("pathway_enrichment", "gsva")]["status"] == "completed"


@requires_artifacts('outputs/overnight_20260609_fresh_full70')
def test_core7_real_data_smoke_summary_current_outputs():
    summary = build_core7_real_data_smoke_summary(
        Path("."),
        smoke_root=Path("outputs/overnight_20260609_fresh_full70"),
    )

    assert summary["summary"]["run_count"] == 70
    assert summary["summary"]["agent_contract_passed_count"] == 64
    assert summary["summary"]["pathway_trial_completed_count"] == 6

    rows = {(row["function"], row["tool"]): row for row in summary["rows"]}
    assert rows[("quality_control", "scrublet")]["status"] == "passed"
    assert rows[("spatial_variable_genes", "moran_i")]["metrics_excerpt"]["n_genes_ranked"] == 60
    assert rows[("cell_type_annotation", "scanpy")]["metrics_excerpt"]["accuracy"] == 0.55
    assert rows[("deconvolution", "spatialdwls")]["metrics_excerpt"]["n_spots"] == 30
    assert rows[("deconvolution", "nmfreg")]["metrics_excerpt"]["mode"] == "nmfreg_nmf_nnls_original"
    assert rows[("deconvolution", "nmfreg")]["metrics_excerpt"]["n_spots"] == 30
    assert rows[("deconvolution", "stereoscope")]["metrics_excerpt"]["mode"] == "stereoscope_original"
    assert rows[("deconvolution", "stereoscope")]["metrics_excerpt"]["n_spots"] == 30
    assert rows[("deconvolution", "stride")]["metrics_excerpt"]["mode"] == "stride_topic_model_original"
    assert rows[("deconvolution", "stride")]["metrics_excerpt"]["n_spots"] == 30
    assert rows[("cell_communication", "commot_lr_coexpression")]["metrics_excerpt"][
        "metrics_claim"
    ] == "route_schema_evidence_only"
    assert rows[("pathway_enrichment", "gseapy")]["evidence_type"] == "pathway_contract_trial"


@requires_artifacts('outputs/overnight_20260609_fresh_full70')
def test_core7_real_data_smoke_summary_script_writes_outputs(tmp_path):
    out_json = tmp_path / "summary.json"
    out_md = tmp_path / "summary.md"
    out_csv = tmp_path / "summary.csv"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_core7_real_data_smoke_summary.py",
            "--root",
            ".",
            "--smoke-root",
            "outputs/overnight_20260609_fresh_full70",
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
    assert "smoke_runs=70" in completed.stdout
    assert payload["summary"]["agent_contract_passed_count"] == 64
    assert "Core7 Real-Data Smoke Rerun Summary" in out_md.read_text(encoding="utf-8")
    assert "evidence_type" in out_csv.read_text(encoding="utf-8").splitlines()[0]
