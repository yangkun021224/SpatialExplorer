from __future__ import annotations

import json
from pathlib import Path

from scripts import run_core7_real_data_rerun_batch as batch


def _write_json(path: Path, payload: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def test_batch_record_reads_failed_internal_agent_contract(tmp_path):
    out_dir = tmp_path / "quality_control" / "dropletutils"
    job = batch.BatchJob(
        function="quality_control",
        tool="dropletutils",
        action="fresh_bounded_rerun_available",
        command="python fake.py",
        rewritten_command=["python", "fake.py"],
        out_dir=out_dir,
    )
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "failed",
            "error": "missing QC adapter result JSON",
        },
    )

    status, artifacts, error = batch._inspect_expected_artifacts(job, return_code=0)

    assert status == "failed"
    assert artifacts[0]["status"] == "failed"
    assert "missing QC adapter result JSON" in error


def test_batch_record_reads_completed_pathway_contract(tmp_path):
    out_dir = tmp_path / "pathway_enrichment" / "aucell"
    job = batch.BatchJob(
        function="pathway_enrichment",
        tool="aucell",
        action="fresh_bounded_rerun_available",
        command="python fake.py",
        rewritten_command=["python", "fake.py"],
        out_dir=out_dir,
    )
    _write_json(
        out_dir / "pathway_aucell_result.v1.json",
        {
            "schema_version": "pathway_aucell_result.v1",
            "tool": "aucell",
            "activity_csv": "activity.csv",
            "n_activity_pathways": 2,
        },
    )

    status, artifacts, error = batch._inspect_expected_artifacts(job, return_code=0)

    assert status == "passed"
    assert error == ""
    assert artifacts[0]["status"] == "completed"
    assert artifacts[0]["path"].endswith("pathway_aucell_result.v1.json")
