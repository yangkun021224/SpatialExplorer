from __future__ import annotations

import csv
import json
import subprocess
from pathlib import Path

from scripts.build_sdd_full70_metric_summary import build_sdd_full70_metric_summary


def _write_contract(root: Path, tool: str, metrics: dict) -> None:
    out_dir = root / "spatial_domain_detection" / tool
    out_dir.mkdir(parents=True)
    (out_dir / "agent_function_result_contract.v1.json").write_text(
        json.dumps(
            {
                "schema_version": "agent_function_result_contract.v1",
                "function": "spatial_domain_detection",
                "tool": tool,
                "status": "passed",
                "metrics": metrics,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def test_build_sdd_full70_metric_summary_ranks_passed_contracts(tmp_path):
    _write_contract(
        tmp_path,
        "banksy",
        {"ari": 0.7, "nmi": 0.8, "pas": 0.1, "metrics_claim": "bounded_real_banksy_route_metric_evidence"},
    )
    _write_contract(
        tmp_path,
        "stagate",
        {"ari": 0.2, "nmi": 0.3, "pas": 0.4, "metrics_claim": "bounded_real_stagate_route_metric_evidence"},
    )

    payload = build_sdd_full70_metric_summary(tmp_path)

    assert payload["schema_version"] == "sdd_full70_metric_summary.v1"
    assert payload["summary"]["tool_count"] == 2
    assert payload["summary"]["passed_count"] == 2
    assert payload["summary"]["best_by_ari"]["tool"] == "banksy"
    assert payload["rows"][0]["rank_by_ari"] == 1
    assert payload["rows"][0]["tool"] == "banksy"
    assert payload["rows"][1]["tool"] == "stagate"
    assert payload["claim_boundary"].startswith("Bounded real-data Agent output")


def test_sdd_full70_metric_summary_cli_writes_json_csv_md(tmp_path):
    _write_contract(
        tmp_path,
        "banksy",
        {"ari": 0.7, "nmi": 0.8, "pas": 0.1, "metrics_claim": "bounded_real_banksy_route_metric_evidence"},
    )
    out_json = tmp_path / "summary.json"
    out_csv = tmp_path / "summary.csv"
    out_md = tmp_path / "summary.md"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_sdd_full70_metric_summary.py",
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
    assert json.loads(out_json.read_text(encoding="utf-8"))["summary"]["passed_count"] == 1
    with out_csv.open(newline="", encoding="utf-8") as handle:
        assert list(csv.DictReader(handle))[0]["tool"] == "banksy"
    assert "SDD Full70 Metric Summary" in out_md.read_text(encoding="utf-8")
