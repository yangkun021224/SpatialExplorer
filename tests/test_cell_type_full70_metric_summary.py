from __future__ import annotations

import csv
import json
import subprocess
from pathlib import Path

from scripts.build_cell_type_full70_metric_summary import build_cell_type_full70_metric_summary


def _write_metrics(root: Path, tool: str, accuracy: float, macro_f1: float, weighted_f1: float) -> None:
    out_dir = root / "cell_type_annotation" / tool
    out_dir.mkdir(parents=True)
    (out_dir / "agent_function_result_contract.v1.json").write_text(
        json.dumps(
            {
                "schema_version": "agent_function_result_contract.v1",
                "function": "cell_type_annotation",
                "tool": tool,
                "status": "passed",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (out_dir / f"{tool}_cell_type_metrics.v1.json").write_text(
        json.dumps(
            {
                "schema_version": "cell_type_annotation_metrics.v1",
                "tool": tool,
                "accuracy": accuracy,
                "macro_f1": macro_f1,
                "weighted_f1": weighted_f1,
                "n_joined_cells": 120,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def test_build_cell_type_full70_metric_summary_ranks_metric_jsons(tmp_path):
    _write_metrics(tmp_path, "rctd", 0.8, 0.5, 0.77)
    _write_metrics(tmp_path, "seurat", 0.68, 0.57, 0.69)

    payload = build_cell_type_full70_metric_summary(tmp_path)

    assert payload["schema_version"] == "cell_type_full70_metric_summary.v1"
    assert payload["summary"]["tool_count"] == 2
    assert payload["summary"]["best_by_accuracy"]["tool"] == "rctd"
    assert payload["summary"]["best_by_macro_f1"]["tool"] == "seurat"
    assert payload["rows"][0]["rank_by_accuracy"] == 1
    assert payload["claim_boundary"].startswith("Bounded real-data Agent")


def test_cell_type_full70_metric_summary_cli_writes_json_csv_md(tmp_path):
    _write_metrics(tmp_path, "rctd", 0.8, 0.5, 0.77)
    out_json = tmp_path / "summary.json"
    out_csv = tmp_path / "summary.csv"
    out_md = tmp_path / "summary.md"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_cell_type_full70_metric_summary.py",
            "--smoke-root",
            tmp_path.as_posix(),
            "--out-json",
            out_json.as_posix(),
            "--out-csv",
            out_csv.as_posix(),
            "--out-md",
            out_md.as_posix(),
        ],
        text=True,
        capture_output=True,
        check=True,
    )

    assert "tools=1" in completed.stdout
    assert json.loads(out_json.read_text(encoding="utf-8"))["summary"]["metric_row_count"] == 1
    with out_csv.open(newline="", encoding="utf-8") as handle:
        assert list(csv.DictReader(handle))[0]["tool"] == "rctd"
    assert "Cell Type Full70 Metric Summary" in out_md.read_text(encoding="utf-8")
