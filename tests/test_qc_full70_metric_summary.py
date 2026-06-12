from __future__ import annotations

import csv
import json
import subprocess
from pathlib import Path

from scripts.build_qc_full70_metric_summary import build_qc_full70_metric_summary


def _write_contract(root: Path, tool: str, metrics: dict) -> None:
    out_dir = root / "quality_control" / tool
    out_dir.mkdir(parents=True)
    (out_dir / "agent_function_result_contract.v1.json").write_text(
        json.dumps(
            {
                "schema_version": "agent_function_result_contract.v1",
                "function": "quality_control",
                "tool": tool,
                "status": "passed",
                "metrics": metrics,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def test_build_qc_full70_metric_summary_collects_contract_metrics(tmp_path):
    _write_contract(
        tmp_path,
        "scrublet",
        {"n_scored_cells": 120, "n_predicted_doublets": 12, "predicted_doublet_rate": 0.1},
    )
    _write_contract(tmp_path, "soupx", {"n_scored_cells": 120, "contamination_fraction": 0.05})

    payload = build_qc_full70_metric_summary(tmp_path)

    assert payload["schema_version"] == "qc_full70_metric_summary.v1"
    assert payload["summary"]["tool_count"] == 2
    assert payload["summary"]["passed_count"] == 2
    assert payload["rows"][0]["tool"] == "scrublet"
    assert payload["rows"][0]["predicted_doublet_rate"] == 0.1
    assert payload["rows"][1]["contamination_fraction"] == 0.05
    assert payload["claim_boundary"].startswith("Bounded real-data Agent")


def test_qc_full70_metric_summary_cli_writes_json_csv_md(tmp_path):
    _write_contract(tmp_path, "scrublet", {"n_scored_cells": 120, "predicted_doublet_rate": 0.1})
    out_json = tmp_path / "summary.json"
    out_csv = tmp_path / "summary.csv"
    out_md = tmp_path / "summary.md"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_qc_full70_metric_summary.py",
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
        assert list(csv.DictReader(handle))[0]["tool"] == "scrublet"
    assert "QC Full70 Metric Summary" in out_md.read_text(encoding="utf-8")
