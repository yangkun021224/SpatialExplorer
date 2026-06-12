from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import pandas as pd

from spatial_explorer.agent_runtime.executor import (
    _is_relative_to,
    run_agent_runtime_executor,
)
from spatial_explorer.agent_runtime.execution_manifest import HOST_PYTHON
from spatial_explorer.agent_runtime.executor import ALLOWED_RUNNER_SCRIPTS

SCRIPT = Path("scripts/run_agent_runtime_executor.py")


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _manifest(tmp_path: Path, *, out_dir: Path) -> dict:
    return {
        "schema_version": "agent_runtime_execution_manifest.v1",
        "executes_tools": False,
        "would_execute": False,
        "tasks": [
            {
                "leaderboard_id": "svg_toy",
                "function": "spatial_variable_genes",
                "manifest_status": "planned",
                "candidate_count": 1,
                "planned_commands": [
                    {
                        "command_id": "svg_toy::01::moran_i",
                        "function": "spatial_variable_genes",
                        "leaderboard_id": "svg_toy",
                        "tool_id": "moran_i",
                        "runtime_tool_id": "moran_i",
                        "rank": 1,
                        "runner_script": "scripts/run_agent_function_svg_contract.py",
                        "command_argv": [
                            HOST_PYTHON,
                            "scripts/run_agent_function_svg_contract.py",
                            "--tool",
                            "moran_i",
                        ],
                        "out_dir": out_dir.as_posix(),
                        "required_inputs": [],
                        "expected_artifacts": [
                            {
                                "artifact_type": "prediction",
                                "relative_path": "csv/spatial_variable_genes.csv",
                                "required": True,
                                "validator": "svg_ranked_gene_table",
                            },
                            {
                                "artifact_type": "metrics",
                                "relative_path": "metrics/svg_metrics.v1.json",
                                "required": True,
                                "validator": "svg_leaderboard_metrics",
                            },
                        ],
                        "validators": [
                            {"name": "svg_ranked_gene_table"},
                            {"name": "svg_leaderboard_metrics"},
                        ],
                        "metric_targets": [
                            {
                                "target_id": "toy_kendall",
                                "name": "Kendall",
                                "direction": "higher",
                            },
                            {
                                "target_id": "toy_auprc",
                                "name": "auPRC",
                                "direction": "higher",
                            },
                        ],
                        "output_contract": "agent_function_result_contract.v1.json",
                        "working_dir": ".",
                        "executes_tools": False,
                        "would_execute": False,
                    }
                ],
                "blocked_reasons": [],
                "executes_tools": False,
            }
        ],
    }


def test_executor_allowlist_includes_multislice_runner_scripts():
    assert "scripts/run_agent_function_sdd_multislice_contract.py" in ALLOWED_RUNNER_SCRIPTS
    assert "scripts/run_agent_function_cci_multislice_contract.py" in ALLOWED_RUNNER_SCRIPTS


def _scoring_gate() -> dict:
    return {
        "schema_version": "agent_runtime_scoring_arbitration_gate.v1",
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "tasks": [
            {
                "leaderboard_id": "svg_toy",
                "function": "spatial_variable_genes",
                "gate_status": "planned",
                "scorer": {
                    "metric_priority_order": ["toy_kendall", "toy_auprc"],
                    "metric_name_by_target_id": {
                        "toy_kendall": "Kendall",
                        "toy_auprc": "auPRC",
                    },
                    "direction_by_metric": {
                        "Kendall": "higher",
                        "auPRC": "higher",
                    },
                },
                "arbitration_rule": {},
                "claim_gate": {"claim_ready": False},
                "scoring_candidates": [],
                "blocked_reasons": [],
                "executes_tools": False,
                "would_execute": False,
                "would_score": False,
            }
        ],
    }


def _preflight(*, allowed: bool) -> dict:
    return {
        "schema_version": "agent_runtime_real_run_preflight_gate.v1",
        "real_run_allowed": allowed,
        "formal_full_set_allowed": allowed,
        "any_task_runnable": allowed,
        "user_confirmed": allowed,
        "global_blockers": [] if allowed else [
            {
                "blocker_type": "missing_user_confirmation",
                "detail": "User has not explicitly approved running.",
            }
        ],
        "artifact_dependency_audit_status": "passed",
        "artifact_dependency_error_counts": {},
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "blocker_counts": {} if allowed else {"missing_user_confirmation": 1},
        "tasks": [
            {
                "leaderboard_id": "svg_toy",
                "real_run_allowed": allowed,
                "blockers": [],
                "executes_tools": False,
                "would_execute": False,
                "would_score": False,
            }
        ],
    }


def _mixed_manifest(tmp_path: Path, *, out_dir: Path) -> dict:
    manifest = _manifest(tmp_path, out_dir=out_dir)
    manifest["tasks"].extend(
        [
            {
                "leaderboard_id": "blocked_toy",
                "function": "deconvolution",
                "manifest_status": "blocked",
                "candidate_count": 0,
                "planned_commands": [],
                "blocked_reasons": ["missing paper-exact ground truth"],
                "executes_tools": False,
                "would_execute": False,
            },
            {
                "leaderboard_id": "resource_review_toy",
                "function": "cell_communication",
                "manifest_status": "needs_resource_review",
                "candidate_count": 0,
                "planned_commands": [],
                "blocked_reasons": ["requires paper-aligned pathway truth"],
                "executes_tools": False,
                "would_execute": False,
            },
        ]
    )
    return manifest


def _mixed_scoring_gate() -> dict:
    scoring = _scoring_gate()
    scoring["tasks"].extend(
        [
            {
                "leaderboard_id": "blocked_toy",
                "function": "deconvolution",
                "gate_status": "blocked",
                "scorer": {},
                "arbitration_rule": {},
                "claim_gate": {"claim_ready": False},
                "scoring_candidates": [],
                "blocked_reasons": ["missing paper-exact ground truth"],
                "executes_tools": False,
                "would_execute": False,
                "would_score": False,
            },
            {
                "leaderboard_id": "resource_review_toy",
                "function": "cell_communication",
                "gate_status": "needs_resource_review",
                "scorer": {},
                "arbitration_rule": {},
                "claim_gate": {"claim_ready": False},
                "scoring_candidates": [],
                "blocked_reasons": ["requires paper-aligned pathway truth"],
                "executes_tools": False,
                "would_execute": False,
                "would_score": False,
            },
        ]
    )
    return scoring


def _mixed_preflight() -> dict:
    preflight = _preflight(allowed=True)
    preflight["real_run_allowed"] = False
    preflight["global_blockers"] = []
    preflight["blocker_counts"] = {
        "needs_resource_review": 1,
        "task_blocked": 1,
    }
    preflight["tasks"].extend(
        [
            {
                "leaderboard_id": "blocked_toy",
                "real_run_allowed": False,
                "blockers": [
                    {
                        "blocker_type": "task_blocked",
                        "detail": "missing paper-exact ground truth",
                    }
                ],
                "executes_tools": False,
                "would_execute": False,
                "would_score": False,
            },
            {
                "leaderboard_id": "resource_review_toy",
                "real_run_allowed": False,
                "blockers": [
                    {
                        "blocker_type": "needs_resource_review",
                        "detail": "requires paper-aligned pathway truth",
                    }
                ],
                "executes_tools": False,
                "would_execute": False,
                "would_score": False,
            },
        ]
    )
    return preflight


def _write_candidate_outputs(out_dir: Path) -> None:
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "tool": "moran_i",
        },
    )
    csv_path = out_dir / "csv" / "spatial_variable_genes.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.write_text("rank,gene,score\n1,g1,0.9\n2,g2,0.7\n", encoding="utf-8")
    _write_json(
        out_dir / "metrics" / "svg_metrics.v1.json",
        {
            "tool": "moran_i",
            "Kendall": 0.8,
            "auPRC": 0.9,
            "benchmark_claim_ready": True,
            "metric_claim_gate": {"passed": True},
        },
    )


def test_executor_dry_run_does_not_execute_or_write_outputs(tmp_path, monkeypatch):
    out_dir = tmp_path / "candidate"
    calls = []

    def fake_run(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("dry-run must not execute subprocess")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=_manifest(tmp_path, out_dir=out_dir),
        scoring_gate=_scoring_gate(),
        preflight_gate=_preflight(allowed=True),
        confirm=False,
        output_dir=tmp_path / "postrun",
    )

    assert payload["executed"] is False
    assert payload["reason"] == "dry_run_default"
    assert payload["planned_command_count"] == 1
    assert calls == []
    assert not (tmp_path / "postrun").exists()


def test_executor_is_exported_from_agent_runtime_package():
    from spatial_explorer.agent_runtime import (
        POSTRUN_EXECUTION_SCHEMA_VERSION as exported_schema,
    )
    from spatial_explorer.agent_runtime import (
        run_agent_runtime_executor as exported_executor,
    )

    assert exported_schema == "agent_runtime_postrun_execution.v1"
    assert exported_executor is run_agent_runtime_executor


def test_executor_path_safety_treats_wsl_drive_paths_case_insensitively():
    assert _is_relative_to(
        Path("/mnt/f/resource/spatialexplorer_standalone"),
        Path("/mnt/f/Resource/SpatialExplorer_Standalone"),
    )
    assert not _is_relative_to(
        Path("/mnt/f/resource/other_project"),
        Path("/mnt/f/Resource/SpatialExplorer_Standalone"),
    )


def test_executor_rejects_nested_no_execution_flag_violation(tmp_path):
    out_dir = tmp_path / "candidate"
    manifest = _manifest(tmp_path, out_dir=out_dir)
    manifest["tasks"][0]["planned_commands"][0]["validators"][0]["would_execute"] = True

    with pytest.raises(ValueError, match="would_execute=true"):
        run_agent_runtime_executor(
            execution_manifest=manifest,
            scoring_gate=_scoring_gate(),
            preflight_gate=_preflight(allowed=True),
            confirm=True,
            output_dir=tmp_path / "postrun",
        )


def test_executor_validates_scoring_and_preflight_schema(tmp_path):
    out_dir = tmp_path / "candidate"

    with pytest.raises(ValueError, match="agent_runtime_scoring_arbitration_gate.v1"):
        run_agent_runtime_executor(
            execution_manifest=_manifest(tmp_path, out_dir=out_dir),
            scoring_gate={"schema_version": "wrong"},
            preflight_gate=_preflight(allowed=True),
            confirm=True,
            output_dir=tmp_path / "postrun",
        )

    with pytest.raises(ValueError, match="agent_runtime_real_run_preflight_gate.v1"):
        run_agent_runtime_executor(
            execution_manifest=_manifest(tmp_path, out_dir=out_dir),
            scoring_gate=_scoring_gate(),
            preflight_gate={"schema_version": "wrong", "real_run_allowed": True},
            confirm=True,
            output_dir=tmp_path / "postrun",
        )


def test_executor_rejects_unsafe_confirm_commands(tmp_path):
    out_dir = tmp_path / "candidate"

    cases = [
        ("shell command", {"command_argv": ["bash", "-c", "echo unsafe"]}),
        (
            "runner mismatch",
            {
                "runner_script": "scripts/run_agent_function_svg_contract.py",
                "command_argv": [
                    "/home/indulge/envs/spatial-explorer/bin/python",
                    "scripts/run_agent_function_cci_contract.py",
                    "--tool",
                    "moran_i",
                ],
            },
        ),
        ("working dir outside", {"working_dir": "/tmp"}),
        ("out dir outside", {"out_dir": "../outside"}),
    ]

    for label, updates in cases:
        manifest = _manifest(tmp_path, out_dir=out_dir)
        manifest["tasks"][0]["planned_commands"][0].update(updates)
        with pytest.raises(ValueError, match="unsafe planned command"):
            run_agent_runtime_executor(
                execution_manifest=manifest,
                scoring_gate=_scoring_gate(),
                preflight_gate=_preflight(allowed=True),
                confirm=True,
                output_dir=tmp_path / f"postrun_{label.replace(' ', '_')}",
            )


def test_executor_confirm_requires_preflight_allowed(tmp_path, monkeypatch):
    out_dir = tmp_path / "candidate"
    calls = []

    def fake_run(*args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args[0], 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=_manifest(tmp_path, out_dir=out_dir),
        scoring_gate=_scoring_gate(),
        preflight_gate=_preflight(allowed=False),
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    assert payload["executed"] is False
    assert payload["reason"] == "preflight_blocked_global"
    assert payload["blocker_counts"] == {"missing_user_confirmation": 1}
    assert calls == []


def test_executor_confirm_requires_top_level_preflight_real_run_allowed(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    calls = []

    def fake_run(*args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args[0], 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    preflight = _preflight(allowed=True)
    preflight["real_run_allowed"] = False
    preflight["formal_full_set_allowed"] = False
    preflight["any_task_runnable"] = False
    preflight["global_blockers"] = []
    preflight["blocker_counts"] = {}

    payload = run_agent_runtime_executor(
        execution_manifest=_manifest(tmp_path, out_dir=out_dir),
        scoring_gate=_scoring_gate(),
        preflight_gate=preflight,
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    assert payload["executed"] is False
    assert payload["reason"] == "preflight_blocked_global"
    assert payload["blocker_counts"] == {"preflight_top_level_not_allowed": 1}
    assert calls == []


def test_executor_confirm_requires_preflight_user_confirmed_record(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    calls = []

    def fake_run(*args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args[0], 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    preflight = _preflight(allowed=True)
    preflight["user_confirmed"] = False

    payload = run_agent_runtime_executor(
        execution_manifest=_manifest(tmp_path, out_dir=out_dir),
        scoring_gate=_scoring_gate(),
        preflight_gate=preflight,
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    assert payload["executed"] is False
    assert payload["reason"] == "preflight_blocked_global"
    assert payload["blocker_counts"] == {"preflight_user_not_confirmed": 1}
    assert calls == []


def test_executor_confirm_requires_preflight_dependency_audit_passed(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    calls = []

    def fake_run(*args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args[0], 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    preflight = _preflight(allowed=True)
    preflight["artifact_dependency_audit_status"] = "failed"

    payload = run_agent_runtime_executor(
        execution_manifest=_manifest(tmp_path, out_dir=out_dir),
        scoring_gate=_scoring_gate(),
        preflight_gate=preflight,
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    assert payload["executed"] is False
    assert payload["reason"] == "preflight_blocked_global"
    assert payload["blocker_counts"] == {"preflight_dependency_audit_not_passed": 1}
    assert calls == []


def test_executor_confirm_requires_preflight_dependency_audit_error_counts_empty(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    calls = []

    def fake_run(*args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args[0], 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    preflight = _preflight(allowed=True)
    preflight["artifact_dependency_error_counts"] = {"schema_mismatch": 1}

    payload = run_agent_runtime_executor(
        execution_manifest=_manifest(tmp_path, out_dir=out_dir),
        scoring_gate=_scoring_gate(),
        preflight_gate=preflight,
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    assert payload["executed"] is False
    assert payload["reason"] == "preflight_blocked_global"
    assert payload["blocker_counts"] == {"preflight_dependency_audit_errors": 1}
    assert calls == []


def test_executor_reports_no_runnable_tasks_when_all_task_gates_are_closed(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    calls = []

    def fake_run(*args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args[0], 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    preflight = _preflight(allowed=False)
    preflight["user_confirmed"] = True
    preflight["global_blockers"] = []
    preflight["blocker_counts"] = {"unresolved_required_input": 1}
    preflight["tasks"][0]["blockers"] = [
        {
            "blocker_type": "unresolved_required_input",
            "detail": "missing h5ad_path",
        }
    ]

    payload = run_agent_runtime_executor(
        execution_manifest=_manifest(tmp_path, out_dir=out_dir),
        scoring_gate=_scoring_gate(),
        preflight_gate=preflight,
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    assert payload["executed"] is False
    assert payload["reason"] == "no_runnable_tasks"
    assert calls == []


def test_executor_runs_runnable_tasks_when_mixed_preflight_has_task_blockers(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    calls = []

    def fake_run(*args, **kwargs):
        calls.append((args, kwargs))
        _write_candidate_outputs(out_dir)
        return subprocess.CompletedProcess(args[0], 0, "ok", "")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=_mixed_manifest(tmp_path, out_dir=out_dir),
        scoring_gate=_mixed_scoring_gate(),
        preflight_gate=_mixed_preflight(),
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    assert payload["executed"] is True
    assert payload["reason"] == "confirmed_preflight_allowed"
    assert payload["executes_tools"] is True
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["execution_semantics"] == "confirmed_subprocess_execution_record"
    assert payload["executed_command_count"] == 1
    assert len(calls) == 1
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}
    assert by_id["svg_toy"]["executed"] is True
    assert by_id["blocked_toy"]["executed"] is False
    assert by_id["blocked_toy"]["reason"] == "task_preflight_blocked"
    assert by_id["resource_review_toy"]["executed"] is False
    assert by_id["resource_review_toy"]["reason"] == "task_preflight_blocked"

    claim_gate = json.loads(
        (tmp_path / "postrun" / "agent_runtime_postrun_claim_gate.v1.json").read_text(
            encoding="utf-8"
        )
    )
    assert claim_gate["claim_ready_count"] == 1
    assert claim_gate["blocked_or_not_claim_ready_count"] == 2
    assert claim_gate["overall_claim_ready"] is False


def test_executor_runs_fake_candidate_validates_and_arbitrates(tmp_path, monkeypatch):
    out_dir = tmp_path / "candidate"

    def fake_run(*args, **kwargs):
        _write_candidate_outputs(out_dir)
        return subprocess.CompletedProcess(args[0], 0, "ok", "")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=_manifest(tmp_path, out_dir=out_dir),
        scoring_gate=_scoring_gate(),
        preflight_gate=_preflight(allowed=True),
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    assert payload["schema_version"] == "agent_runtime_postrun_execution.v1"
    assert payload["executed"] is True
    assert payload["executes_tools"] is True
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["execution_semantics"] == "confirmed_subprocess_execution_record"
    assert payload["executed_command_count"] == 1
    assert payload["task_count"] == 1
    task = payload["tasks"][0]
    assert task["leaderboard_id"] == "svg_toy"
    assert task["arbitration"]["claim_ready"] is True
    assert task["arbitration"]["selected_candidate"]["tool_id"] == "moran_i"
    assert (out_dir / "metrics.json").exists()
    assert (out_dir / "artifact_validation.v1.json").exists()
    assert (tmp_path / "postrun" / "svg_toy" / "arbitration.v1.json").exists()
    assert (tmp_path / "postrun" / "agent_runtime_postrun_execution.v1.json").exists()
    claim_gate = tmp_path / "postrun" / "agent_runtime_postrun_claim_gate.v1.json"
    assert claim_gate.exists()
    claim_payload = json.loads(claim_gate.read_text(encoding="utf-8"))
    assert claim_payload["schema_version"] == "agent_runtime_postrun_claim_gate.v1"
    assert claim_payload["claim_ready_count"] == 1
    assert claim_payload["overall_claim_ready"] is True
    assert claim_payload["decision_quality_summary"]["evaluated_task_count"] == 1
    assert claim_payload["decision_quality_summary"]["selection_hit_count"] == 1
    assert claim_payload["decision_quality_summary"]["selection_accuracy"] == 1.0
    assert claim_payload["tasks"][0]["decision_quality"]["selection_hit_oracle"] is True


def test_executor_skips_completed_candidate_without_subprocess(tmp_path, monkeypatch):
    out_dir = tmp_path / "candidate"
    _write_candidate_outputs(out_dir)
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {"schema_version": "agent_runtime_artifact_validation.v1", "status": "passed"},
    )
    _write_json(
        out_dir / "metrics.json",
        {
            "tool": "moran_i",
            "Kendall": 0.8,
            "auPRC": 0.9,
            "benchmark_claim_ready": True,
            "metric_claim_gate": {"passed": True},
        },
    )

    def fake_run(*args, **kwargs):
        raise AssertionError("completed candidate should be skipped")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=_manifest(tmp_path, out_dir=out_dir),
        scoring_gate=_scoring_gate(),
        preflight_gate=_preflight(allowed=True),
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    assert payload["executed"] is True
    assert payload["executes_tools"] is True
    assert payload["execution_semantics"] == "confirmed_subprocess_execution_record"
    assert payload["executed_command_count"] == 0
    assert payload["skipped_completed_count"] == 1
    assert payload["tasks"][0]["arbitration"]["claim_ready"] is True


def test_executor_force_postprocess_refreshes_completed_candidate_without_subprocess(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "tool": "singler",
        },
    )
    prediction_csv = out_dir / "csv" / "cell_type_predictions.csv"
    prediction_csv.parent.mkdir(parents=True)
    prediction_csv.write_text(
        "cell_id,predicted_celltype\nc1,A\nc2,B\n",
        encoding="utf-8",
    )
    truth_csv = tmp_path / "cell_type_truth.csv"
    truth_csv.write_text("cell_id,celltype\nc1,A\nc2,B\n", encoding="utf-8")
    _write_json(
        out_dir / "metrics.json",
        {
            "schema_version": "agent_runtime_cell_type_metrics.v1",
            "accuracy": 1.0,
            "median_accuracy": 1.0,
        },
    )
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {"schema_version": "agent_runtime_artifact_validation.v1", "status": "passed"},
    )

    manifest = _manifest(tmp_path, out_dir=out_dir)
    task = manifest["tasks"][0]
    task["leaderboard_id"] = "celltype_toy"
    task["function"] = "cell_type_annotation"
    command = task["planned_commands"][0]
    command.update(
        {
            "command_id": "celltype_toy::01::singler",
            "function": "cell_type_annotation",
            "leaderboard_id": "celltype_toy",
            "tool_id": "singler",
            "runtime_tool_id": "singler",
            "runner_script": "scripts/run_agent_function_cell_type_contract.py",
            "command_argv": [
                HOST_PYTHON,
                "scripts/run_agent_function_cell_type_contract.py",
                "--tool",
                "singler",
            ],
            "scorer_inputs": {"truth_csv": truth_csv.as_posix()},
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/cell_type_predictions.csv",
                    "required": True,
                    "validator": "cell_type_prediction_table",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/cell_type_metrics.v1.json",
                    "required": True,
                    "validator": "cell_type_accuracy_metrics",
                },
            ],
            "metric_targets": [
                {"target_id": "accuracy", "name": "Accuracy", "direction": "higher"},
            ],
        }
    )
    scoring = _scoring_gate()
    scoring["tasks"][0]["leaderboard_id"] = "celltype_toy"
    scoring["tasks"][0]["function"] = "cell_type_annotation"
    scoring["tasks"][0]["scorer"] = {
        "metric_priority_order": ["accuracy"],
        "metric_name_by_target_id": {"accuracy": "Accuracy"},
        "direction_by_metric": {"Accuracy": "higher"},
    }
    preflight = _preflight(allowed=True)
    preflight["tasks"][0]["leaderboard_id"] = "celltype_toy"

    def fake_run(*args, **kwargs):
        raise AssertionError("force postprocess must not rerun completed subprocess")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=manifest,
        scoring_gate=scoring,
        preflight_gate=preflight,
        confirm=True,
        output_dir=tmp_path / "postrun",
        force_postprocess=True,
    )

    metrics = json.loads((out_dir / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["benchmark_claim_ready"] is True
    assert metrics["metric_claim_gate"] == {
        "passed": True,
        "blockers": [],
        "scope": "cell_id_matched_cell_type_labels",
    }
    assert payload["tasks"][0]["commands"][0]["status"] == "reprocessed_completed"
    assert payload["executed_command_count"] == 0
    assert payload["skipped_completed_count"] == 1
    assert payload["tasks"][0]["arbitration"]["claim_ready"] is True


def test_executor_postprocess_only_never_starts_subprocess_for_incomplete_candidate(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    manifest = _manifest(tmp_path, out_dir=out_dir)
    calls = []

    def fake_run(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("postprocess-only mode must not start subprocesses")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=manifest,
        scoring_gate=_scoring_gate(),
        preflight_gate=_preflight(allowed=True),
        confirm=True,
        output_dir=tmp_path / "postrun",
        postprocess_only=True,
    )

    assert calls == []
    assert payload["executed"] is True
    assert payload["executes_tools"] is False
    assert payload["execution_semantics"] == "confirmed_postprocess_only_record"
    assert payload["executed_command_count"] == 0
    assert payload["skipped_completed_count"] == 1
    command = payload["tasks"][0]["commands"][0]
    assert command["status"] == "postprocess_failed"
    assert "postprocess_only_no_subprocess" in command["postprocess_errors"]


def test_executor_recomputes_stale_sdd_multislice_metrics_without_subprocess(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "spatial_domain_detection",
            "tool": "graphst",
            "evidence_type": "agent_sdd_multislice_adapter",
            "subjob_count": 2,
            "subjob_status_counts": {"passed": 2},
            "subjobs": [
                {
                    "status": "passed",
                    "subjob_id": "slice1",
                    "slice_id": "1",
                    "metrics": {"ari": 0.5, "nmi": 0.6, "pas": 0.01},
                },
                {
                    "status": "passed",
                    "subjob_id": "slice2",
                    "slice_id": "2",
                    "metrics": {"ari": 0.7, "nmi": 0.8, "pas": 0.03},
                },
            ],
        },
    )
    csv_path = out_dir / "csv" / "graphst_domains.csv"
    csv_path.parent.mkdir(parents=True)
    csv_path.write_text(
        "subjob_id,sample_id,slice_id,spot_id,raw_spot_id,domain\n"
        "slice1,sample,1,slice1::s1,s1,A\n"
        "slice2,sample,2,slice2::s1,s1,B\n",
        encoding="utf-8",
    )
    metric_path = out_dir / "metrics" / "sdd_metrics.v1.json"
    _write_json(
        metric_path,
        {
            "schema_version": "agent_runtime_sdd_metrics.v1",
            "dataset_id": "sdd_multislice",
            "tool": "graphst",
            "ARI": 0.5,
            "NMI": 0.6,
            "PAS": 0.01,
            "CHAOS": None,
            "CHAOS_status": "not_computed_by_current_sdd_dispatch",
            "n_scored_subjobs": 1,
            "metrics": {"ARI": 0.5, "NMI": 0.6, "PAS": 0.01, "CHAOS": None},
        },
    )
    _write_json(out_dir / "metrics.json", json.loads(metric_path.read_text(encoding="utf-8")))
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {"schema_version": "agent_runtime_artifact_validation.v1", "status": "passed"},
    )
    truth = tmp_path / "sdd_truth.csv"
    truth.write_text(
        "spot_id,ground_truth\nslice1::s1,A\nslice2::s1,B\n",
        encoding="utf-8",
    )
    manifest = _manifest(tmp_path, out_dir=out_dir)
    task = manifest["tasks"][0]
    task["leaderboard_id"] = "sdd_multislice"
    task["function"] = "spatial_domain_detection"
    command = task["planned_commands"][0]
    command.update(
        {
            "command_id": "sdd_multislice::01::graphst",
            "function": "spatial_domain_detection",
            "leaderboard_id": "sdd_multislice",
            "tool_id": "graphst",
            "runtime_tool_id": "graphst",
            "runner_script": "scripts/run_agent_function_sdd_multislice_contract.py",
            "command_argv": [
                HOST_PYTHON,
                "scripts/run_agent_function_sdd_multislice_contract.py",
                "--tool",
                "graphst",
            ],
            "scorer_inputs": {"truth_csv": truth.as_posix()},
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/graphst_domains.csv",
                    "required": True,
                    "validator": "sdd_domain_labels",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/sdd_metrics.v1.json",
                    "required": True,
                    "validator": "sdd_metric_table",
                },
            ],
            "metric_targets": [
                {"target_id": "ari", "name": "ARI", "direction": "higher"},
            ],
        }
    )
    scoring = _scoring_gate()
    scoring["tasks"][0]["leaderboard_id"] = "sdd_multislice"
    scoring["tasks"][0]["function"] = "spatial_domain_detection"
    scoring["tasks"][0]["scorer"] = {
        "metric_priority_order": ["ari"],
        "metric_name_by_target_id": {"ari": "ARI"},
        "direction_by_metric": {"ARI": "higher"},
    }
    preflight = _preflight(allowed=True)
    preflight["tasks"][0]["leaderboard_id"] = "sdd_multislice"

    def fake_run(*args, **kwargs):
        raise AssertionError("stale postprocess artifacts should refresh without subprocess")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=manifest,
        scoring_gate=scoring,
        preflight_gate=preflight,
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    metrics = json.loads(metric_path.read_text(encoding="utf-8"))
    assert metrics["n_scored_subjobs"] == 2
    assert metrics["ARI"] == pytest.approx(0.6)
    assert payload["tasks"][0]["commands"][0]["status"] == "reprocessed_completed"
    assert payload["executed_command_count"] == 0
    assert payload["skipped_completed_count"] == 1


def test_executor_recomputes_corrupt_sdd_top_level_metrics_without_subprocess(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "spatial_domain_detection",
            "tool": "graphst",
            "evidence_type": "agent_sdd_multislice_adapter",
            "subjob_count": 1,
            "subjob_status_counts": {"passed": 1},
            "subjobs": [
                {
                    "status": "passed",
                    "subjob_id": "slice1",
                    "slice_id": "1",
                    "metrics": {"ari": 0.5, "nmi": 0.6, "pas": 0.01},
                }
            ],
        },
    )
    csv_path = out_dir / "csv" / "graphst_domains.csv"
    csv_path.parent.mkdir(parents=True)
    csv_path.write_text(
        "subjob_id,sample_id,slice_id,spot_id,raw_spot_id,domain\n"
        "slice1,sample,1,slice1::s1,s1,A\n",
        encoding="utf-8",
    )
    metric_path = out_dir / "metrics" / "sdd_metrics.v1.json"
    _write_json(
        metric_path,
        {
            "schema_version": "agent_runtime_sdd_metrics.v1",
            "dataset_id": "sdd_multislice",
            "tool": "graphst",
            "ARI": 0.5,
            "NMI": 0.6,
            "PAS": 0.01,
            "n_scored_subjobs": 1,
            "metrics": {"ARI": 0.5, "NMI": 0.6, "PAS": 0.01},
        },
    )
    (out_dir / "metrics.json").write_bytes(b"\0" * 16)
    (out_dir / "artifact_validation.v1.json").write_bytes(b"\0" * 16)
    truth = tmp_path / "sdd_truth.csv"
    truth.write_text("spot_id,ground_truth\nslice1::s1,A\n", encoding="utf-8")
    manifest = _manifest(tmp_path, out_dir=out_dir)
    task = manifest["tasks"][0]
    task["leaderboard_id"] = "sdd_multislice"
    task["function"] = "spatial_domain_detection"
    command = task["planned_commands"][0]
    command.update(
        {
            "command_id": "sdd_multislice::01::graphst",
            "function": "spatial_domain_detection",
            "leaderboard_id": "sdd_multislice",
            "tool_id": "graphst",
            "runtime_tool_id": "graphst",
            "runner_script": "scripts/run_agent_function_sdd_multislice_contract.py",
            "command_argv": [
                HOST_PYTHON,
                "scripts/run_agent_function_sdd_multislice_contract.py",
                "--tool",
                "graphst",
            ],
            "scorer_inputs": {"truth_csv": truth.as_posix()},
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/graphst_domains.csv",
                    "required": True,
                    "validator": "sdd_domain_labels",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/sdd_metrics.v1.json",
                    "required": True,
                    "validator": "sdd_metric_table",
                },
            ],
            "metric_targets": [
                {"target_id": "ari", "name": "ARI", "direction": "higher"},
            ],
        }
    )
    scoring = _scoring_gate()
    scoring["tasks"][0]["leaderboard_id"] = "sdd_multislice"
    scoring["tasks"][0]["function"] = "spatial_domain_detection"
    scoring["tasks"][0]["scorer"] = {
        "metric_priority_order": ["ari"],
        "metric_name_by_target_id": {"ari": "ARI"},
        "direction_by_metric": {"ARI": "higher"},
    }
    preflight = _preflight(allowed=True)
    preflight["tasks"][0]["leaderboard_id"] = "sdd_multislice"

    def fake_run(*args, **kwargs):
        raise AssertionError("corrupt postprocess artifacts should refresh without subprocess")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=manifest,
        scoring_gate=scoring,
        preflight_gate=preflight,
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    metrics = json.loads((out_dir / "metrics.json").read_text(encoding="utf-8"))
    validation = json.loads(
        (out_dir / "artifact_validation.v1.json").read_text(encoding="utf-8")
    )
    assert metrics["ARI"] == 0.5
    assert validation["status"] == "passed"
    assert payload["tasks"][0]["commands"][0]["status"] == "reprocessed_completed"
    assert payload["executed_command_count"] == 0
    assert payload["skipped_completed_count"] == 1


def test_executor_recomputes_stale_svg_scope_metrics_without_subprocess(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    _write_candidate_outputs(out_dir)
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {"schema_version": "agent_runtime_artifact_validation.v1", "status": "passed"},
    )
    _write_json(
        out_dir / "metrics.json",
        {"tool": "moran_i", "Kendall": 0.8, "auPRC": 0.9},
    )
    truth = tmp_path / "truth.csv"
    pd.DataFrame(
        {
            "gene": ["g1", "g2", "g3"],
            "spatial_var": [1.0, 0.0, 1.0],
        }
    ).to_csv(truth, index=False)
    manifest = _manifest(tmp_path, out_dir=out_dir)
    manifest["tasks"][0]["planned_commands"][0]["scorer_inputs"] = {
        "truth_csv": truth.as_posix()
    }

    def fake_run(*args, **kwargs):
        raise AssertionError("stale SVG metrics should refresh without subprocess")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=manifest,
        scoring_gate=_scoring_gate(),
        preflight_gate=_preflight(allowed=True),
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    metrics = json.loads((out_dir / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["truth_row_count"] == 3
    assert metrics["metric_claim_gate"]["passed"] is False
    assert payload["tasks"][0]["commands"][0]["status"] == "reprocessed_completed"
    assert payload["tasks"][0]["arbitration"]["claim_ready"] is False
    assert "selected_benchmark_claim_ready_false" in payload["tasks"][0]["arbitration"]["claim_blockers"]


def test_executor_recomputes_stale_deconvolution_alignment_metrics_without_subprocess(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {"schema_version": "agent_function_result_contract.v1", "status": "passed"},
    )
    prediction = out_dir / "csv" / "cell_type_proportions.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "spot": ["0", "1"],
            "A": [0.0, 1.0],
            "B": [1.0, 0.0],
        }
    ).to_csv(prediction, index=False)
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {"schema_version": "agent_runtime_artifact_validation.v1", "status": "passed"},
    )
    _write_json(
        out_dir / "metrics.json",
        {"tool": "spatialdwls", "JSD": 1.0, "RMSE": 1.0},
    )
    truth = tmp_path / "truth_rectindex_order.csv"
    pd.DataFrame(
        {
            "celltype": ["spot_a", "spot_b"],
            "A": [1.0, 0.0],
            "B": [0.0, 1.0],
        }
    ).to_csv(truth, index=False)
    alignment = tmp_path / "rectindex_to_truth.csv"
    pd.DataFrame(
        {
            "rect_index": ["0", "1"],
            "spatialdwls_spot_id": ["spot_b", "spot_a"],
        }
    ).to_csv(alignment, index=False)

    manifest = _manifest(tmp_path, out_dir=out_dir)
    task = manifest["tasks"][0]
    task["leaderboard_id"] = "deconv_aligned"
    task["function"] = "deconvolution"
    command = task["planned_commands"][0]
    command.update(
        {
            "command_id": "deconv_aligned::01::spatialdwls",
            "function": "deconvolution",
            "leaderboard_id": "deconv_aligned",
            "tool_id": "spatialdwls",
            "runtime_tool_id": "spatialdwls",
            "runner_script": "scripts/run_agent_function_deconvolution_contract.py",
            "command_argv": [
                HOST_PYTHON,
                "scripts/run_agent_function_deconvolution_contract.py",
                "--tool",
                "spatialdwls",
            ],
            "scorer_inputs": {
                "truth_csv": truth.as_posix(),
                "row_alignment_csv": alignment.as_posix(),
                "prediction_row_id_column": "rect_index",
                "truth_row_id_column": "spatialdwls_spot_id",
            },
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/cell_type_proportions.csv",
                    "required": True,
                    "validator": "deconvolution_composition_matrix",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/deconvolution_metrics.v1.json",
                    "required": True,
                    "validator": "deconvolution_jsd_rmse_metrics",
                },
            ],
            "metric_targets": [
                {"target_id": "jsd", "name": "JSD", "direction": "lower"},
                {"target_id": "rmse", "name": "RMSE", "direction": "lower"},
            ],
        }
    )
    scoring = _scoring_gate()
    scoring["tasks"][0]["leaderboard_id"] = "deconv_aligned"
    scoring["tasks"][0]["function"] = "deconvolution"
    scoring["tasks"][0]["scorer"] = {
        "metric_priority_order": ["jsd", "rmse"],
        "metric_name_by_target_id": {"jsd": "JSD", "rmse": "RMSE"},
        "direction_by_metric": {"JSD": "lower", "RMSE": "lower"},
    }
    preflight = _preflight(allowed=True)
    preflight["tasks"][0]["leaderboard_id"] = "deconv_aligned"

    def fake_run(*args, **kwargs):
        raise AssertionError("stale deconvolution metrics should refresh without subprocess")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=manifest,
        scoring_gate=scoring,
        preflight_gate=preflight,
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    metrics = json.loads((out_dir / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["JSD"] == 0.0
    assert metrics["RMSE"] == 0.0
    assert metrics["raw_metrics"]["row_alignment_mode"] == "row_alignment_csv"
    assert metrics["raw_metrics"]["row_alignment_csv"] == alignment.as_posix()
    assert payload["tasks"][0]["commands"][0]["status"] == "reprocessed_completed"


def test_executor_skips_route_only_candidate_without_paper_metrics(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_communication",
            "tool": "commot_lr_coexpression",
            "canonical_result_csv": "csv/cell_communication.csv",
            "metrics": {"metrics_claim": "route_schema_evidence_only"},
        },
    )
    csv_path = out_dir / "csv" / "cell_communication.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.write_text(
        "ligand,receptor,coexpression_score\nTGFB1,TGFBR1,0.8\n",
        encoding="utf-8",
    )
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {"schema_version": "agent_runtime_artifact_validation.v1", "status": "failed"},
    )

    def fake_run(*args, **kwargs):
        raise AssertionError("route-only candidate already executed and must not rerun")

    monkeypatch.setattr(subprocess, "run", fake_run)
    manifest = _manifest(tmp_path, out_dir=out_dir)
    command = manifest["tasks"][0]["planned_commands"][0]
    command.update(
        {
            "function": "cell_communication",
            "leaderboard_id": "cci_toy",
            "tool_id": "commot",
            "runtime_tool_id": "commot_lr_coexpression",
            "runner_script": "scripts/run_agent_function_cci_contract.py",
            "command_argv": [
                HOST_PYTHON,
                "scripts/run_agent_function_cci_contract.py",
                "--tool",
                "commot",
            ],
            "expected_artifacts": [
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/cci_metrics.v1.json",
                    "required": True,
                    "validator": "cci_f1_precision_recall_metrics",
                },
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/cell_communication.csv",
                    "required": True,
                    "validator": "cci_interaction_table",
                },
            ],
        }
    )
    manifest["tasks"][0]["leaderboard_id"] = "cci_toy"
    manifest["tasks"][0]["function"] = "cell_communication"
    scoring = _scoring_gate()
    scoring["tasks"][0]["leaderboard_id"] = "cci_toy"
    scoring["tasks"][0]["function"] = "cell_communication"
    scoring["tasks"][0]["scorer"] = {
        "metric_priority_order": ["F1"],
        "metric_name_by_target_id": {"F1": "F1"},
        "direction_by_metric": {"F1": "higher"},
    }
    preflight = _preflight(allowed=True)
    preflight["tasks"][0]["leaderboard_id"] = "cci_toy"

    payload = run_agent_runtime_executor(
        execution_manifest=manifest,
        scoring_gate=scoring,
        preflight_gate=preflight,
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    command_payload = payload["tasks"][0]["commands"][0]
    assert command_payload["status"] == "skipped_completed"
    assert payload["executed_command_count"] == 0
    assert payload["skipped_completed_count"] == 1
    blocked = payload["tasks"][0]["arbitration"]["blocked_candidates"][0]
    assert "route_schema_evidence_only_not_paper_claim" in blocked["blocked_reasons"]


def test_executor_recomputes_stale_failed_artifact_validation_after_rerun(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {
            "schema_version": "agent_runtime_artifact_validation.v1",
            "status": "failed",
            "results": [{"validator": "svg_ranked_gene_table", "status": "missing_file"}],
        },
    )
    truth = tmp_path / "truth.csv"
    pd.DataFrame(
        {
            "gene": ["g1", "g2", "g3", "g4"],
            "spatial_var": [1.0, 0.0, 1.0, 0.0],
        }
    ).to_csv(truth, index=False)
    manifest = _manifest(tmp_path, out_dir=out_dir)
    manifest["tasks"][0]["planned_commands"][0]["scorer_inputs"] = {
        "truth_csv": truth.as_posix()
    }

    def fake_run(*args, **kwargs):
        _write_json(
            out_dir / "agent_function_result_contract.v1.json",
            {
                "schema_version": "agent_function_result_contract.v1",
                "status": "passed",
                "tool": "moran_i",
            },
        )
        csv_path = out_dir / "csv" / "spatial_variable_genes.csv"
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        csv_path.write_text(
            "rank,gene,score\n1,g1,0.9\n2,g2,0.1\n3,g3,0.8\n4,g4,0.2\n",
            encoding="utf-8",
        )
        return subprocess.CompletedProcess(args[0], 0, "ok", "")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=manifest,
        scoring_gate=_scoring_gate(),
        preflight_gate=_preflight(allowed=True),
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    validation = json.loads(
        (out_dir / "artifact_validation.v1.json").read_text(encoding="utf-8")
    )
    assert validation["status"] == "passed"
    assert payload["tasks"][0]["commands"][0]["status"] == "executed"
    assert payload["tasks"][0]["arbitration"]["claim_ready"] is True


def test_executor_keeps_successful_subprocess_with_missing_metrics_as_blocked(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"

    def fake_run(*args, **kwargs):
        _write_json(
            out_dir / "agent_function_result_contract.v1.json",
            {
                "schema_version": "agent_function_result_contract.v1",
                "status": "passed",
                "tool": "moran_i",
            },
        )
        csv_path = out_dir / "csv" / "spatial_variable_genes.csv"
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        csv_path.write_text("rank,gene,score\n1,g1,0.9\n", encoding="utf-8")
        return subprocess.CompletedProcess(args[0], 0, "ok", "")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=_manifest(tmp_path, out_dir=out_dir),
        scoring_gate=_scoring_gate(),
        preflight_gate=_preflight(allowed=True),
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    command = payload["tasks"][0]["commands"][0]
    assert command["status"] == "postprocess_failed"
    assert command["postprocess_errors"] == ["missing_metric_json"]
    arbitration = payload["tasks"][0]["arbitration"]
    assert arbitration["claim_ready"] is False
    assert arbitration["selected_candidate"] is None
    assert arbitration["blocked_count"] == 1
    assert "missing_metric_json" in arbitration["blocked_candidates"][0]["blocked_reasons"]
    assert (tmp_path / "postrun" / "agent_runtime_postrun_execution.v1.json").exists()


def test_executor_scores_svg_outputs_when_explicit_truth_is_available(tmp_path, monkeypatch):
    out_dir = tmp_path / "candidate"
    truth = tmp_path / "truth.csv"
    pd.DataFrame(
        {
            "gene": ["g1", "g2", "g3", "g4"],
            "spatial_var": [1.0, 0.0, 1.0, 0.0],
        }
    ).to_csv(truth, index=False)
    manifest = _manifest(tmp_path, out_dir=out_dir)
    manifest["tasks"][0]["planned_commands"][0]["scorer_inputs"] = {
        "truth_csv": truth.as_posix()
    }

    def fake_run(*args, **kwargs):
        _write_json(
            out_dir / "agent_function_result_contract.v1.json",
            {
                "schema_version": "agent_function_result_contract.v1",
                "status": "passed",
                "tool": "moran_i",
            },
        )
        csv_path = out_dir / "csv" / "spatial_variable_genes.csv"
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        csv_path.write_text(
            "rank,gene,score\n1,g1,0.9\n2,g2,0.1\n3,g3,0.8\n4,g4,0.2\n",
            encoding="utf-8",
        )
        return subprocess.CompletedProcess(args[0], 0, "ok", "")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=manifest,
        scoring_gate=_scoring_gate(),
        preflight_gate=_preflight(allowed=True),
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    assert payload["tasks"][0]["commands"][0]["status"] == "executed"
    assert (out_dir / "metrics" / "svg_metrics.v1.json").exists()
    metrics = json.loads((out_dir / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["schema_version"] == "agent_runtime_svg_metrics.v1"
    assert metrics["auPRC"] == 1.0
    assert payload["tasks"][0]["arbitration"]["claim_ready"] is True
    assert payload["tasks"][0]["arbitration"]["selected_candidate"]["tool_id"] == "moran_i"


def test_executor_keeps_failed_subprocess_as_blocked_candidate(tmp_path, monkeypatch):
    out_dir = tmp_path / "candidate"

    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args[0], 17, "partial stdout", "boom")

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=_manifest(tmp_path, out_dir=out_dir),
        scoring_gate=_scoring_gate(),
        preflight_gate=_preflight(allowed=True),
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    command = payload["tasks"][0]["commands"][0]
    assert command["status"] == "subprocess_failed:17"
    assert (out_dir / "executor_subprocess_stdout.txt").read_text(encoding="utf-8") == (
        "partial stdout"
    )
    assert (out_dir / "executor_subprocess_stderr.txt").read_text(encoding="utf-8") == "boom"
    assert (out_dir / "executor_subprocess_returncode.txt").read_text(
        encoding="utf-8"
    ) == "17"
    arbitration = payload["tasks"][0]["arbitration"]
    assert arbitration["claim_ready"] is False
    assert arbitration["selected_candidate"] is None
    assert arbitration["blocked_count"] == 1
    assert set(arbitration["blocked_candidates"][0]["blocked_reasons"]) >= {
        "missing_contract_json",
        "missing_metric_json",
        "missing_artifact_validation_json",
        "candidate_not_validated",
        "missing_artifact_validation",
    }


def test_executor_applies_planned_timeout_and_records_timeout_failure(
    tmp_path,
    monkeypatch,
):
    out_dir = tmp_path / "candidate"
    manifest = _manifest(tmp_path, out_dir=out_dir)
    manifest["tasks"][0]["planned_commands"][0]["command_argv"].extend(
        ["--timeout-seconds", "123"]
    )
    captured = {}

    def fake_run(*args, **kwargs):
        captured["timeout"] = kwargs.get("timeout")
        raise subprocess.TimeoutExpired(
            cmd=args[0],
            timeout=kwargs.get("timeout"),
            output="partial stdout",
            stderr="partial stderr",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    payload = run_agent_runtime_executor(
        execution_manifest=manifest,
        scoring_gate=_scoring_gate(),
        preflight_gate=_preflight(allowed=True),
        confirm=True,
        output_dir=tmp_path / "postrun",
    )

    command = payload["tasks"][0]["commands"][0]
    assert captured["timeout"] == 123
    assert command["status"] == "subprocess_failed:124"
    assert (out_dir / "executor_subprocess_stdout.txt").read_text(
        encoding="utf-8"
    ) == "partial stdout"
    assert (out_dir / "executor_subprocess_stderr.txt").read_text(
        encoding="utf-8"
    ) == "partial stderr"
    assert (out_dir / "executor_subprocess_returncode.txt").read_text(
        encoding="utf-8"
    ) == "124"
    assert (out_dir / "executor_subprocess_timeout_seconds.txt").read_text(
        encoding="utf-8"
    ) == "123"


def test_executor_cli_defaults_to_dry_run(tmp_path):
    out_dir = tmp_path / "candidate"
    execution = tmp_path / "execution.json"
    scoring = tmp_path / "scoring.json"
    preflight = tmp_path / "preflight.json"
    _write_json(execution, _manifest(tmp_path, out_dir=out_dir))
    _write_json(scoring, _scoring_gate())
    _write_json(preflight, _preflight(allowed=True))

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--execution-manifest",
            str(execution),
            "--scoring-gate",
            str(scoring),
            "--preflight-gate",
            str(preflight),
            "--out-dir",
            str(tmp_path / "postrun"),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "executed=False" in completed.stdout
    assert "reason=dry_run_default" in completed.stdout
    assert not (tmp_path / "postrun").exists()
