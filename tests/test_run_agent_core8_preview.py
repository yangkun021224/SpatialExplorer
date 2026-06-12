from __future__ import annotations

import json
import subprocess
from pathlib import Path


PYTHON = "/home/indulge/envs/spatial-explorer/bin/python"


def test_run_agent_core8_preview_writes_no_execution_artifacts(tmp_path: Path):
    out_dir = tmp_path / "core8_preview"

    result = subprocess.run(
        [
            PYTHON,
            "run_agent.py",
            "core8-preview",
            "--out-dir",
            str(out_dir),
            "--top-n",
            "2",
            "--with-reference",
            "--with-lr-resource",
            "--with-pathway-gmt",
            "--with-tf-list",
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "core8-preview" in result.stdout
    blueprint = json.loads(
        (out_dir / "agent_runtime_core8_pipeline_blueprint.v1.json").read_text(
            encoding="utf-8"
        )
    )
    preview = json.loads(
        (out_dir / "agent_runtime_core8_pipeline_preview_report.v1.json").read_text(
            encoding="utf-8"
        )
    )

    assert blueprint["schema_version"] == "agent_runtime_core8_pipeline_blueprint.v1"
    assert blueprint["function_count"] == 8
    assert blueprint["executes_tools"] is False
    assert blueprint["would_execute"] is False

    assert preview["schema_version"] == "agent_runtime_core8_pipeline_preview_report.v1"
    assert preview["executes_tools"] is False
    assert preview["would_execute"] is False
    assert preview["report"]["plan_type"] == "core8_pipeline_preview"
    assert preview["report"]["total_steps"] == 8
    assert preview["report"]["completed_steps"] == 0
    assert all(
        step["status"] == "skipped"
        for step in preview["report"]["step_results"]
    )


def test_run_agent_core8_preview_does_not_call_real_run(monkeypatch, tmp_path: Path):
    import run_agent

    def fail_real_run(_args):
        raise AssertionError("core8-preview must not enter real run command")

    monkeypatch.setattr(run_agent, "_run_command", fail_real_run)
    parser = run_agent._build_top_parser()
    args = parser.parse_args(
        [
            "core8-preview",
            "--out-dir",
            str(tmp_path),
            "--top-n",
            "1",
        ]
    )

    assert args.command == "core8-preview"
    assert run_agent._core8_preview_command(args) is True
