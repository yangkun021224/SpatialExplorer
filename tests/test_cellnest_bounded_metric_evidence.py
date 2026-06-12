import csv
import json
import subprocess
from pathlib import Path

from scripts.build_cellnest_bounded_metric_evidence import (
    build_cellnest_bounded_metric_evidence,
    write_cellnest_bounded_metric_evidence,
)


def _write_json(path: Path, payload: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def _write_csv(path: Path, rows: list[dict[str, object]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_build_cellnest_bounded_metric_evidence_preserves_route_schema_boundary(tmp_path):
    run_dir = tmp_path / "outputs/overnight_agent_tool_integration_20260605/cellnest"
    _write_json(
        run_dir / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_communication",
            "tool": "cellnest",
            "subset_shape": [2, 3],
            "result_json": "csv/cellnest/cci_result.v1.json",
            "result_csv": "csv/cellnest/cellnest_result.v1.csv",
            "metrics": {
                "mode": "cellnest_bounded_attention",
                "n_cells": 2,
                "n_genes": 3,
                "n_candidate_interactions": 2,
                "metrics_claim": "route_schema_evidence_only",
            },
            "warnings": ["not a CCI leaderboard claim"],
        },
    )
    _write_json(
        run_dir / "csv/cellnest/cci_result.v1.json",
        {
            "schema_version": "cell_communication_result.v1",
            "tool": "cellnest",
            "mode": "cellnest_bounded_attention",
            "n_cells": 2,
            "n_genes": 3,
            "n_raw_edges": 5,
            "n_candidate_interactions": 2,
            "num_epoch": 1,
            "top_interactions": [{"interaction_name": "L1_R1"}],
        },
    )
    _write_csv(
        run_dir / "csv/cellnest/cellnest_result.v1.csv",
        [
            {
                "ligand": "L1",
                "receptor": "R1",
                "interaction_name": "L1_R1",
                "pathway": "CellNEST",
                "score": 0.5,
                "attention_score": 0.5,
                "from_cell": "c1",
                "to_cell": "c2",
                "method_output_level": "cellnest_bounded_attention",
            },
            {
                "ligand": "L2",
                "receptor": "R2",
                "interaction_name": "L2_R2",
                "pathway": "CellNEST",
                "score": 0.25,
                "attention_score": 0.25,
                "from_cell": "c2",
                "to_cell": "c1",
                "method_output_level": "cellnest_bounded_attention",
            },
        ],
    )

    payload = build_cellnest_bounded_metric_evidence(
        contract_json=run_dir / "agent_function_result_contract.v1.json",
        agent_evidence=run_dir.as_posix(),
    )

    assert payload["schema_version"] == "cellnest_bounded_metric_evidence.v1"
    assert payload["tool"] == "cellnest"
    assert payload["evidence_level"] == "bounded_route_schema_metric_table"
    assert payload["benchmark_claim_ready"] is False
    assert payload["leaderboard_claim_ready"] is False
    assert payload["not_full_cellnest_ensemble"] is True
    assert payload["metrics_claim"] == "route_schema_evidence_only"
    assert payload["route_metrics"]["n_cells"] == 2
    assert payload["route_metrics"]["n_genes"] == 3
    assert payload["route_metrics"]["n_raw_edges"] == 5
    assert payload["schema_metrics"]["n_result_rows"] == 2
    assert payload["schema_metrics"]["has_score"] is True
    assert payload["schema_metrics"]["has_attention_score"] is True
    assert payload["schema_metrics"]["has_pvalue"] is False
    assert payload["schema_metrics"]["has_qvalue"] is False
    assert payload["score_summary"]["score_max"] == 0.5
    assert payload["score_summary"]["score_mean"] == 0.375
    assert "not benchmark/leaderboard claim-ready" in payload["claim_boundary"]


def test_write_cellnest_bounded_metric_evidence_outputs_json_and_md(tmp_path):
    payload = {
        "schema_version": "cellnest_bounded_metric_evidence.v1",
        "tool": "cellnest",
        "evidence_level": "bounded_route_schema_metric_table",
        "benchmark_claim_ready": False,
        "leaderboard_claim_ready": False,
        "paper_aligned": False,
        "not_full_cellnest_ensemble": True,
        "metrics_claim": "route_schema_evidence_only",
        "route_metrics": {"n_cells": 2, "n_genes": 3, "n_raw_edges": 5, "n_candidate_interactions": 2},
        "schema_metrics": {
            "n_result_rows": 2,
            "n_unique_interactions": 2,
            "n_unique_cell_pairs": 2,
            "has_score": True,
            "has_attention_score": True,
            "has_pvalue": False,
            "has_qvalue": False,
        },
        "score_summary": {"score_min": 0.25, "score_max": 0.5, "score_mean": 0.375},
        "source_files": {},
        "claim_boundary": "CellNEST bounded route/schema metric evidence; not benchmark/leaderboard claim-ready.",
        "warnings": ["route/schema only"],
    }

    json_path, md_path = write_cellnest_bounded_metric_evidence(
        payload,
        out_json=tmp_path / "evidence.json",
        out_md=tmp_path / "evidence.md",
    )

    assert json_path.exists()
    assert md_path.exists()
    markdown = md_path.read_text(encoding="utf-8")
    assert "CellNEST Bounded Route/Schema Metric Evidence" in markdown
    assert "benchmark claim-ready: `false`" in markdown
    assert "leaderboard claim-ready: `false`" in markdown
    assert "| n_result_rows | `2` |" in markdown


def test_build_cellnest_bounded_metric_evidence_cli(tmp_path):
    run_dir = tmp_path / "outputs/cellnest"
    out_json = tmp_path / "cellnest_evidence.json"
    out_md = tmp_path / "cellnest_evidence.md"
    _write_json(
        run_dir / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_communication",
            "tool": "cellnest",
            "result_json": "cci_result.v1.json",
            "result_csv": "cellnest_result.v1.csv",
            "metrics": {"mode": "cellnest_bounded_attention"},
        },
    )
    _write_json(
        run_dir / "cci_result.v1.json",
        {
            "schema_version": "cell_communication_result.v1",
            "tool": "cellnest",
            "mode": "cellnest_bounded_attention",
            "n_cells": 1,
            "n_genes": 2,
            "n_raw_edges": 1,
            "n_candidate_interactions": 1,
            "num_epoch": 1,
        },
    )
    _write_csv(
        run_dir / "cellnest_result.v1.csv",
        [
            {
                "ligand": "L",
                "receptor": "R",
                "interaction_name": "L_R",
                "pathway": "CellNEST",
                "score": 0.75,
                "attention_score": 0.75,
                "from_cell": "c1",
                "to_cell": "c1",
                "method_output_level": "cellnest_bounded_attention",
            }
        ],
    )

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_cellnest_bounded_metric_evidence.py",
            "--contract-json",
            (run_dir / "agent_function_result_contract.v1.json").as_posix(),
            "--out-json",
            out_json.as_posix(),
            "--out-md",
            out_md.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "benchmark_claim_ready=False" in completed.stdout
    assert json.loads(out_json.read_text(encoding="utf-8"))["schema_metrics"]["n_result_rows"] == 1
    assert out_md.exists()
