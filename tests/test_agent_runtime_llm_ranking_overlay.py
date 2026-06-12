from __future__ import annotations

import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.llm_ranking_overlay import (
    LLM_RANKING_OVERLAY_SCHEMA_VERSION,
    apply_llm_ranking_overlay,
)


SCRIPT = Path("scripts/apply_agent_runtime_llm_ranking_overlay.py")


def _execution_manifest() -> dict:
    return {
        "schema_version": "agent_runtime_execution_manifest.v1",
        "generated_from": "source.json",
        "task_count": 1,
        "command_count": 3,
        "status_counts": {"planned": 1},
        "would_execute": False,
        "executes_tools": False,
        "tasks": [
            {
                "leaderboard_id": "deconv_toy",
                "function": "deconvolution",
                "manifest_status": "planned",
                "fresh_execution_status": "planned",
                "readiness_status": "ready",
                "candidate_count": 3,
                "executes_tools": False,
                "planned_commands": [
                    {
                        "command_id": "deconv_toy::01::spatialdwls",
                        "tool_id": "spatialdwls",
                        "runtime_tool_id": "spatialdwls",
                        "rank": 1,
                        "out_dir": "outputs/old/deconv_toy/rank01_spatialdwls",
                        "command_argv": [
                            "python",
                            "runner.py",
                            "--out-dir",
                            "outputs/old/deconv_toy/rank01_spatialdwls",
                        ],
                        "executes_tools": False,
                        "would_execute": False,
                    },
                    {
                        "command_id": "deconv_toy::02::rctd",
                        "tool_id": "rctd",
                        "runtime_tool_id": "rctd",
                        "rank": 2,
                        "out_dir": "outputs/old/deconv_toy/rank02_rctd",
                        "command_argv": [
                            "python",
                            "runner.py",
                            "--out-dir",
                            "outputs/old/deconv_toy/rank02_rctd",
                        ],
                        "executes_tools": False,
                        "would_execute": False,
                    },
                    {
                        "command_id": "deconv_toy::03::card",
                        "tool_id": "card",
                        "runtime_tool_id": "card",
                        "rank": 3,
                        "out_dir": "outputs/old/deconv_toy/rank03_card",
                        "command_argv": [
                            "python",
                            "runner.py",
                            "--out-dir",
                            "outputs/old/deconv_toy/rank03_card",
                        ],
                        "executes_tools": False,
                        "would_execute": False,
                    },
                ],
            }
        ],
    }


def _llm_evidence() -> dict:
    return {
        "schema_version": "agent_runtime_llm_selection_evidence.v1",
        "dry_run": False,
        "tasks": [
            {
                "leaderboard_id": "deconv_toy",
                "llm_status": "called",
                "llm_selected_tools": ["rctd", "card", "spatialdwls"],
            }
        ],
    }


def test_apply_llm_ranking_overlay_reorders_planned_commands_without_execution():
    payload = apply_llm_ranking_overlay(
        execution_manifest=_execution_manifest(),
        llm_selection_evidence=_llm_evidence(),
        output_root="outputs/llm_overlay",
    )

    assert payload["schema_version"] == LLM_RANKING_OVERLAY_SCHEMA_VERSION
    assert payload["reordered_task_count"] == 1
    assert payload["dropped_candidate_count"] == 0
    task = payload["execution_manifest"]["tasks"][0]
    commands = task["planned_commands"]
    assert [command["tool_id"] for command in commands] == [
        "rctd",
        "card",
        "spatialdwls",
    ]
    assert [command["rank"] for command in commands] == [1, 2, 3]
    assert commands[0]["command_id"] == "deconv_toy::01::rctd"
    assert commands[0]["out_dir"] == "outputs/llm_overlay/deconv_toy/rank01_rctd"
    assert commands[0]["command_argv"][-2:] == [
        "--out-dir",
        "outputs/llm_overlay/deconv_toy/rank01_rctd",
    ]
    scoring_task = payload["scoring_gate"]["tasks"][0]
    assert [candidate["tool_id"] for candidate in scoring_task["scoring_candidates"]] == [
        "rctd",
        "card",
        "spatialdwls",
    ]
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False


def test_apply_llm_ranking_overlay_reports_missing_candidates():
    llm = _llm_evidence()
    llm["tasks"][0]["llm_selected_tools"] = ["rctd", "spatialdwls"]

    payload = apply_llm_ranking_overlay(
        execution_manifest=_execution_manifest(),
        llm_selection_evidence=llm,
        output_root="outputs/llm_overlay",
    )

    assert payload["dropped_candidate_count"] == 1
    task = payload["tasks"][0]
    assert task["status"] == "partial_overlay_missing_candidates"
    assert task["dropped_candidates"] == ["card"]
    assert [command["tool_id"] for command in task["planned_commands"]] == [
        "rctd",
        "spatialdwls",
        "card",
    ]


def test_apply_llm_ranking_overlay_rejects_dry_run_or_failed_evidence():
    llm = _llm_evidence()
    llm["dry_run"] = True
    llm["tasks"][0]["llm_status"] = "dry_run_not_called"
    llm["tasks"][0]["llm_selected_tools"] = []

    try:
        apply_llm_ranking_overlay(
            execution_manifest=_execution_manifest(),
            llm_selection_evidence=llm,
            output_root="outputs/llm_overlay",
        )
    except ValueError as exc:
        assert "fresh called LLM selection evidence" in str(exc)
    else:
        raise AssertionError("dry-run LLM evidence must not produce an overlay")


def test_apply_agent_runtime_llm_ranking_overlay_script(tmp_path):
    execution_path = tmp_path / "execution.json"
    llm_path = tmp_path / "llm.json"
    out_manifest = tmp_path / "execution_overlay.json"
    out_scoring = tmp_path / "scoring_overlay.json"
    out_report = tmp_path / "overlay_report.json"
    execution_path.write_text(json.dumps(_execution_manifest()), encoding="utf-8")
    llm_path.write_text(json.dumps(_llm_evidence()), encoding="utf-8")

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--execution-manifest",
            str(execution_path),
            "--llm-selection-evidence",
            str(llm_path),
            "--output-root",
            "outputs/llm_overlay",
            "--out-manifest",
            str(out_manifest),
            "--out-scoring-gate",
            str(out_scoring),
            "--out-report",
            str(out_report),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    manifest = json.loads(out_manifest.read_text(encoding="utf-8"))
    scoring = json.loads(out_scoring.read_text(encoding="utf-8"))
    report = json.loads(out_report.read_text(encoding="utf-8"))
    assert manifest["schema_version"] == "agent_runtime_execution_manifest.v1"
    assert scoring["schema_version"] == "agent_runtime_scoring_arbitration_gate.v1"
    assert report["schema_version"] == LLM_RANKING_OVERLAY_SCHEMA_VERSION
    assert "reordered=1/1" in result.stdout
