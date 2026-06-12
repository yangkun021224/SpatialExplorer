from __future__ import annotations

import json
from pathlib import Path

from scripts import run_grn_full8_agent_batch as batch


def _write_record(root: Path, tool: str, status: str = "passed") -> None:
    out_dir = root / tool
    out_dir.mkdir(parents=True)
    (out_dir / "run_record.json").write_text(
        json.dumps(
            {
                "schema_version": "grn_fresh_full8_run_record.v1",
                "tool": tool,
                "status": status,
                "artifact_status": status,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def test_write_summary_merges_existing_run_records_with_rerun_record(tmp_path):
    _write_record(tmp_path, "arboreto_grnboost2")
    _write_record(tmp_path, "genie3")
    rerun_record = {
        "schema_version": "grn_fresh_full8_run_record.v1",
        "tool": "celloracle",
        "status": "passed",
        "artifact_status": "passed",
    }

    summary_path = batch._write_summary(tmp_path, [rerun_record])
    payload = json.loads(summary_path.read_text(encoding="utf-8"))

    assert payload["completed_count"] == 3
    assert payload["status_counts"] == {"passed": 3}
    assert {record["tool"] for record in payload["records"]} == {
        "arboreto_grnboost2",
        "celloracle",
        "genie3",
    }
