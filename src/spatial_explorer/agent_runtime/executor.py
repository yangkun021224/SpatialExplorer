"""Controlled executor for Agent runtime command manifests.

The executor is the only Agent-runtime component intended to run planned
commands. It defaults to dry-run and requires an explicit confirmation plus a
passing preflight gate before it starts subprocesses.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.execution_manifest import (
    HOST_PYTHON,
    RUNNER_SCRIPT_BY_FUNCTION,
)
from spatial_explorer.agent_runtime.sdd_multislice_runner_plan import (
    SDD_MULTISLICE_RUNNER_SCRIPT,
)
from spatial_explorer.agent_runtime.cci_multislice_runner_plan import (
    CCI_MULTISLICE_RUNNER_SCRIPT,
)
from spatial_explorer.agent_runtime.artifact_validators import (
    validate_command_artifacts,
)
from spatial_explorer.agent_runtime.scored_candidate_arbitration import (
    arbitrate_scored_candidates,
)
from spatial_explorer.agent_runtime.scored_candidate_records import (
    build_scored_candidate_record,
)
from spatial_explorer.agent_runtime.scorer_dispatch import (
    score_command_outputs,
)
from spatial_explorer.agent_runtime.postrun_claim_gate import (
    build_postrun_claim_gate,
)


POSTRUN_EXECUTION_SCHEMA_VERSION = "agent_runtime_postrun_execution.v1"
ALLOWED_RUNNER_SCRIPTS = frozenset(
    {
        *RUNNER_SCRIPT_BY_FUNCTION.values(),
        SDD_MULTISLICE_RUNNER_SCRIPT,
        CCI_MULTISLICE_RUNNER_SCRIPT,
    }
)


def _require_schema(payload: dict[str, Any], expected: str, *, context: str) -> None:
    if payload.get("schema_version") != expected:
        raise ValueError(f"{context}: expected {expected}")


def _ensure_no_execution_flag(payload: Any, *, context: str) -> None:
    if isinstance(payload, dict):
        for flag in ("executes_tools", "would_execute", "would_score"):
            if payload.get(flag) is True:
                raise ValueError(f"{context}.{flag} unexpectedly has {flag}=true")
        for key, value in payload.items():
            _ensure_no_execution_flag(value, context=f"{context}.{key}")
    elif isinstance(payload, list):
        for index, value in enumerate(payload):
            _ensure_no_execution_flag(value, context=f"{context}[{index}]")


def _scoring_tasks_by_id(scoring_gate: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in scoring_gate.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _preflight_tasks_by_id(preflight_gate: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in preflight_gate.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _planned_commands(execution_manifest: dict[str, Any]) -> list[dict[str, Any]]:
    commands: list[dict[str, Any]] = []
    for task in execution_manifest.get("tasks") or []:
        if str(task.get("manifest_status") or "") != "planned":
            continue
        for command in task.get("planned_commands") or []:
            commands.append(dict(command))
    return commands


def _completed(out_dir: Path) -> bool:
    return _completion_state(out_dir) == "complete"


def _completion_state(out_dir: Path, command: dict[str, Any] | None = None) -> str:
    contract = out_dir / "agent_function_result_contract.v1.json"
    metrics = out_dir / "metrics.json"
    validation = out_dir / "artifact_validation.v1.json"
    if not (contract.exists() and validation.exists()):
        return "incomplete"
    try:
        contract_payload = json.loads(contract.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return "incomplete"
    try:
        validation_payload = json.loads(validation.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        validation_payload = {}
    if str(contract_payload.get("status") or "") != "passed":
        return "incomplete"
    if _route_only_output_completed(contract_payload, out_dir):
        return "complete"
    if metrics.exists():
        if str(validation_payload.get("status") or "") == "passed":
            if _postprocess_artifacts_fresh(contract_payload, out_dir, command=command):
                return "complete"
        return "needs_postprocess"
    return "needs_postprocess"


def _postprocess_artifacts_fresh(
    contract_payload: dict[str, Any],
    out_dir: Path,
    *,
    command: dict[str, Any] | None = None,
) -> bool:
    metric_payload = _read_metric_payload(out_dir)
    if metric_payload is None:
        return False
    if command is not None and not _metric_payload_matches_command(metric_payload, command):
        return False
    if contract_payload.get("evidence_type") != "agent_sdd_multislice_adapter":
        return True
    expected = int(contract_payload.get("subjob_count") or 0)
    scored = int(metric_payload.get("n_scored_subjobs") or 0)
    if expected <= 0 or scored != expected:
        return False
    status_counts = contract_payload.get("subjob_status_counts") or {}
    if status_counts != {"passed": expected}:
        return False
    return True


def _metric_payload_matches_command(
    metric_payload: dict[str, Any],
    command: dict[str, Any],
) -> bool:
    function = str(command.get("function") or "")
    scorer_inputs = command.get("scorer_inputs") or {}
    if function == "spatial_variable_genes" and scorer_inputs.get("truth_csv"):
        required = {"prediction_row_count", "truth_row_count", "n_joined_rows", "metric_claim_gate"}
        return required <= set(metric_payload)
    if function == "deconvolution" and scorer_inputs.get("row_alignment_csv"):
        raw = metric_payload.get("raw_metrics")
        if not isinstance(raw, dict):
            return False
        if raw.get("row_alignment_mode") not in {
            "row_alignment_csv",
            "ordinal_loc_order_fallback",
        }:
            return False
        return str(raw.get("row_alignment_csv") or "") == str(
            scorer_inputs.get("row_alignment_csv") or ""
        )
    return True


def _read_metric_payload(out_dir: Path) -> dict[str, Any] | None:
    for path in (out_dir / "metrics.json", out_dir / "metrics" / "sdd_metrics.v1.json"):
        if not path.exists():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            return payload
    return None


def _route_only_output_completed(contract_payload: dict[str, Any], out_dir: Path) -> bool:
    metrics = (
        contract_payload.get("metrics")
        if isinstance(contract_payload.get("metrics"), dict)
        else {}
    )
    metrics_claim = str(
        metrics.get("metrics_claim") or contract_payload.get("metrics_claim") or ""
    )
    if metrics_claim != "route_schema_evidence_only":
        return False
    for key in ("canonical_result_csv", "result_csv"):
        rel = str(contract_payload.get(key) or "")
        if rel and (out_dir / rel).exists():
            return True
    return False


def _expected_artifact_paths(command: dict[str, Any], out_dir: Path) -> dict[str, Path]:
    paths: dict[str, Path] = {}
    for artifact in command.get("expected_artifacts") or []:
        validator = str(artifact.get("validator") or "")
        relative_path = str(artifact.get("relative_path") or "")
        if validator and relative_path:
            paths[validator] = out_dir / relative_path
    return paths


def _is_relative_safe_path(path: Path) -> bool:
    return not path.is_absolute() and ".." not in path.parts


def _is_relative_to(path: Path, root: Path) -> bool:
    def _normalized_parts(candidate: Path) -> tuple[str, ...]:
        parts = candidate.resolve().parts
        if len(parts) >= 3 and parts[0] == "/" and parts[1] == "mnt":
            return tuple(part.lower() for part in parts)
        return parts

    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        path_parts = _normalized_parts(path)
        root_parts = _normalized_parts(root)
        return len(path_parts) >= len(root_parts) and path_parts[: len(root_parts)] == root_parts
    return True


def _validate_command_safety(
    command: dict[str, Any],
    *,
    repo_root: Path,
    output_root: Path,
) -> None:
    runner_script = str(command.get("runner_script") or "")
    argv = [str(item) for item in command.get("command_argv") or []]
    out_dir = Path(str(command.get("out_dir") or ""))
    working_dir = Path(str(command.get("working_dir") or "."))

    if runner_script not in ALLOWED_RUNNER_SCRIPTS:
        raise ValueError(
            f"unsafe planned command {command.get('command_id')!r}: "
            f"unregistered runner_script {runner_script!r}"
        )
    if len(argv) < 2 or argv[0] != HOST_PYTHON or argv[1] != runner_script:
        raise ValueError(
            f"unsafe planned command {command.get('command_id')!r}: "
            "command_argv must start with the configured Python and runner_script"
        )
    resolved_working_dir = working_dir if working_dir.is_absolute() else repo_root / working_dir
    if not _is_relative_to(resolved_working_dir, repo_root):
        raise ValueError(
            f"unsafe planned command {command.get('command_id')!r}: "
            f"working_dir escapes repository root: {working_dir}"
        )
    if out_dir.is_absolute():
        if not (
            _is_relative_to(out_dir, repo_root)
            or _is_relative_to(out_dir, output_root.parent)
        ):
            raise ValueError(
                f"unsafe planned command {command.get('command_id')!r}: "
                f"absolute out_dir escapes allowed roots: {out_dir}"
            )
    elif not _is_relative_safe_path(out_dir):
        raise ValueError(
            f"unsafe planned command {command.get('command_id')!r}: "
            f"out_dir must be a safe relative path: {out_dir}"
        )


def _write_metrics_json(
    command: dict[str, Any],
    out_dir: Path,
    *,
    force: bool = False,
) -> Path:
    target = out_dir / "metrics.json"
    if target.exists() and not force:
        try:
            json.loads(target.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            force = True
        else:
            return target

    expected = _expected_artifact_paths(command, out_dir)
    metric_paths = [
        path
        for validator, path in expected.items()
        if "metric" in validator and path.exists() and not force
    ]
    if not metric_paths:
        scoring_result = score_command_outputs(command=command, out_dir=out_dir)
        if scoring_result.metric_json is not None and scoring_result.metric_json.exists():
            metric_paths.append(scoring_result.metric_json)
    if not metric_paths:
        raise FileNotFoundError(
            f"missing metric artifact for {command.get('command_id')!r}; "
            "expected metrics.json or a planned metric JSON artifact"
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(metric_paths[0], target)
    return target


def _write_artifact_validation(
    command: dict[str, Any],
    out_dir: Path,
    *,
    force: bool = False,
) -> dict[str, Any]:
    validation_path = out_dir / "artifact_validation.v1.json"
    if validation_path.exists() and not force:
        try:
            existing = json.loads(validation_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing = {}
        if str(existing.get("status") or "") == "passed":
            return existing

    artifact_paths = {
        validator: path
        for validator, path in _expected_artifact_paths(command, out_dir).items()
    }
    payload = validate_command_artifacts(artifact_paths_by_validator=artifact_paths)
    validation_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return payload


def _postprocess_candidate(
    command: dict[str, Any],
    out_dir: Path,
    *,
    force: bool = False,
) -> list[str]:
    errors: list[str] = []

    try:
        _write_metrics_json(command, out_dir, force=force)
    except FileNotFoundError:
        errors.append("missing_metric_json")
    except Exception as exc:  # noqa: BLE001 - keep batch execution auditable.
        errors.append(f"metrics_json_failed:{type(exc).__name__}")

    try:
        _write_artifact_validation(command, out_dir, force=force)
    except Exception as exc:  # noqa: BLE001 - keep batch execution auditable.
        errors.append(f"artifact_validation_failed:{type(exc).__name__}")

    return errors


def _run_command(command: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    argv = [str(item) for item in command.get("command_argv") or []]
    if not argv:
        raise ValueError(f"planned command {command.get('command_id')!r} has no argv")
    cwd = str(command.get("working_dir") or ".")
    out_dir = Path(str(command.get("out_dir") or ""))
    out_dir.mkdir(parents=True, exist_ok=True)
    timeout_seconds = _planned_timeout_seconds(argv)
    try:
        completed = subprocess.run(
            argv,
            cwd=cwd,
            text=True,
            capture_output=True,
            check=False,
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        completed = subprocess.CompletedProcess(
            argv,
            124,
            _timeout_stream_text(exc.output),
            _timeout_stream_text(exc.stderr),
        )
        if timeout_seconds is not None:
            (out_dir / "executor_subprocess_timeout_seconds.txt").write_text(
                str(timeout_seconds),
                encoding="utf-8",
            )
    (out_dir / "executor_subprocess_stdout.txt").write_text(
        completed.stdout or "",
        encoding="utf-8",
    )
    (out_dir / "executor_subprocess_stderr.txt").write_text(
        completed.stderr or "",
        encoding="utf-8",
    )
    (out_dir / "executor_subprocess_returncode.txt").write_text(
        str(completed.returncode),
        encoding="utf-8",
    )
    return completed


def _planned_timeout_seconds(argv: list[str]) -> int | None:
    for index, item in enumerate(argv):
        if item == "--timeout-seconds" and index + 1 < len(argv):
            try:
                timeout = int(argv[index + 1])
            except ValueError:
                return None
            return timeout if timeout > 0 else None
        if item.startswith("--timeout-seconds="):
            try:
                timeout = int(item.split("=", 1)[1])
            except ValueError:
                return None
            return timeout if timeout > 0 else None
    return None


def _timeout_stream_text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _candidate_record(command: dict[str, Any]) -> dict[str, Any]:
    return build_scored_candidate_record(
        source_command_id=str(command.get("command_id") or ""),
        tool_id=str(command.get("tool_id") or ""),
        runtime_tool=str(command.get("runtime_tool_id") or ""),
        rank=int(command.get("rank") or 0),
        out_dir=str(command.get("out_dir") or ""),
    )


def _process_command(
    command: dict[str, Any],
    *,
    repo_root: Path,
    output_root: Path,
    force_postprocess: bool = False,
    postprocess_only: bool = False,
) -> tuple[dict[str, Any], dict[str, Any], int, int]:
    """Run or postprocess one planned command and return audit payload pieces."""
    _ensure_no_execution_flag(
        command,
        context=f"planned command {command.get('command_id')!r}",
    )
    _validate_command_safety(
        command,
        repo_root=repo_root,
        output_root=output_root,
    )
    out_dir = Path(str(command.get("out_dir") or ""))
    command_status = "executed"
    executed_delta = 0
    skipped_delta = 0
    postprocess_errors: list[str] = []
    completion_state = _completion_state(out_dir, command)
    if completion_state == "complete" and force_postprocess:
        skipped_delta = 1
        postprocess_errors = _postprocess_candidate(
            command,
            out_dir,
            force=True,
        )
        command_status = (
            "postprocess_failed" if postprocess_errors else "reprocessed_completed"
        )
    elif completion_state == "complete":
        skipped_delta = 1
        command_status = "skipped_completed"
    elif completion_state == "needs_postprocess":
        skipped_delta = 1
        postprocess_errors = _postprocess_candidate(
            command,
            out_dir,
            force=True,
        )
        command_status = (
            "postprocess_failed" if postprocess_errors else "reprocessed_completed"
        )
    elif postprocess_only:
        skipped_delta = 1
        postprocess_errors = _postprocess_candidate(
            command,
            out_dir,
            force=True,
        )
        postprocess_errors.append("postprocess_only_no_subprocess")
        command_status = "postprocess_failed"
    else:
        completed = _run_command(command)
        executed_delta = 1
        if completed.returncode != 0:
            command_status = f"subprocess_failed:{completed.returncode}"
        else:
            postprocess_errors = _postprocess_candidate(command, out_dir)
            if postprocess_errors:
                command_status = "postprocess_failed"
    record = _candidate_record(command)
    command_payload = {
        "command_id": command.get("command_id"),
        "tool_id": command.get("tool_id"),
        "runtime_tool_id": command.get("runtime_tool_id"),
        "rank": command.get("rank"),
        "out_dir": command.get("out_dir"),
        "status": command_status,
    }
    if command_status == "postprocess_failed":
        command_payload["postprocess_errors"] = postprocess_errors
    return record, command_payload, executed_delta, skipped_delta


def _metric_priority(scoring_task: dict[str, Any], command: dict[str, Any]) -> list[str]:
    scorer = scoring_task.get("scorer") or {}
    order = [str(item) for item in scorer.get("metric_priority_order") or []]
    if order:
        return order
    return [
        str(metric.get("target_id") or metric.get("name") or "")
        for metric in command.get("metric_targets") or []
        if metric.get("target_id") or metric.get("name")
    ]


def _metric_name_by_target_id(
    scoring_task: dict[str, Any],
    command: dict[str, Any],
) -> dict[str, str]:
    scorer = scoring_task.get("scorer") or {}
    mapping = {
        str(key): str(value)
        for key, value in (scorer.get("metric_name_by_target_id") or {}).items()
    }
    if mapping:
        return mapping
    return {
        str(metric.get("target_id")): str(metric.get("name"))
        for metric in command.get("metric_targets") or []
        if metric.get("target_id") and metric.get("name")
    }


def _direction_by_metric(
    scoring_task: dict[str, Any],
    command: dict[str, Any],
) -> dict[str, str]:
    scorer = scoring_task.get("scorer") or {}
    directions = {
        str(key): str(value)
        for key, value in (scorer.get("direction_by_metric") or {}).items()
    }
    if directions:
        return directions
    return {
        str(metric.get("name")): str(metric.get("direction") or "unknown")
        for metric in command.get("metric_targets") or []
        if metric.get("name")
    }


def _task_output_dir(output_dir: Path, leaderboard_id: str) -> Path:
    return output_dir / leaderboard_id


def _preflight_top_level_blockers(
    preflight_gate: dict[str, Any],
    *,
    existing_global_blockers: list[dict[str, Any]],
) -> list[dict[str, str]]:
    blockers: list[dict[str, str]] = []
    existing_types = {
        str(blocker.get("blocker_type") or "")
        for blocker in existing_global_blockers
    }
    if (
        preflight_gate.get("user_confirmed") is not True
        and "missing_user_confirmation" not in existing_types
        and "preflight_user_not_confirmed" not in existing_types
    ):
        blockers.append(
            {
                "blocker_type": "preflight_user_not_confirmed",
                "detail": "Preflight gate does not record user_confirmed=true.",
            }
        )
    if (
        preflight_gate.get("artifact_dependency_audit_status") != "passed"
        and "artifact_dependency_audit_failed" not in existing_types
        and "preflight_dependency_audit_not_passed" not in existing_types
    ):
        blockers.append(
            {
                "blocker_type": "preflight_dependency_audit_not_passed",
                "detail": (
                    "Preflight gate does not record "
                    "artifact_dependency_audit_status=passed."
                ),
            }
        )
    dependency_error_counts = preflight_gate.get("artifact_dependency_error_counts") or {}
    if (
        dependency_error_counts
        and "artifact_dependency_audit_error" not in existing_types
        and "preflight_dependency_audit_errors" not in existing_types
    ):
        blockers.append(
            {
                "blocker_type": "preflight_dependency_audit_errors",
                "detail": (
                    "Preflight gate records non-empty "
                    f"artifact_dependency_error_counts={dependency_error_counts!r}."
                ),
            }
        )
    return blockers


def _blocker_counts(blockers: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for blocker in blockers:
        blocker_type = str(blocker.get("blocker_type") or "unknown")
        counts[blocker_type] = counts.get(blocker_type, 0) + 1
    return dict(sorted(counts.items()))


def run_agent_runtime_executor(
    *,
    execution_manifest: dict[str, Any],
    scoring_gate: dict[str, Any],
    preflight_gate: dict[str, Any],
    confirm: bool = False,
    output_dir: str | Path = "outputs/agent_runtime_postrun",
    max_workers: int = 1,
    force_postprocess: bool = False,
    postprocess_only: bool = False,
) -> dict[str, Any]:
    """Run or dry-run a planned Agent runtime manifest."""

    _require_schema(
        execution_manifest,
        "agent_runtime_execution_manifest.v1",
        context="execution manifest",
    )
    _require_schema(
        scoring_gate,
        "agent_runtime_scoring_arbitration_gate.v1",
        context="scoring gate",
    )
    _require_schema(
        preflight_gate,
        "agent_runtime_real_run_preflight_gate.v1",
        context="preflight gate",
    )
    _ensure_no_execution_flag(execution_manifest, context="execution manifest")
    _ensure_no_execution_flag(scoring_gate, context="scoring gate")
    _ensure_no_execution_flag(preflight_gate, context="preflight gate")

    commands = _planned_commands(execution_manifest)
    if not confirm:
        return {
            "schema_version": POSTRUN_EXECUTION_SCHEMA_VERSION,
            "executed": False,
            "reason": "dry_run_default",
            "planned_command_count": len(commands),
            "planned_commands": [
                {
                    "command_id": command.get("command_id"),
                    "leaderboard_id": command.get("leaderboard_id"),
                    "tool_id": command.get("tool_id"),
                    "command_argv": list(command.get("command_argv") or []),
                    "out_dir": command.get("out_dir"),
                }
                for command in commands
            ],
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
        }

    original_global_blockers = list(preflight_gate.get("global_blockers") or [])
    synthesized_global_blockers = _preflight_top_level_blockers(
        preflight_gate,
        existing_global_blockers=original_global_blockers,
    )
    global_blockers = [*original_global_blockers, *synthesized_global_blockers]
    if global_blockers:
        blocker_counts = dict(preflight_gate.get("blocker_counts") or {})
        for blocker_type, count in _blocker_counts(synthesized_global_blockers).items():
            blocker_counts[blocker_type] = blocker_counts.get(blocker_type, 0) + count
        return {
            "schema_version": POSTRUN_EXECUTION_SCHEMA_VERSION,
            "executed": False,
            "reason": "preflight_blocked_global",
            "planned_command_count": len(commands),
            "global_blockers": global_blockers,
            "blocker_counts": blocker_counts,
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
        }
    runnable_ids = {
        str(task.get("leaderboard_id") or "")
        for task in preflight_gate.get("tasks") or []
        if task.get("real_run_allowed") is True
    }
    if runnable_ids and (
        preflight_gate.get("real_run_allowed") is not True
        and preflight_gate.get("any_task_runnable") is not True
    ):
        global_blockers = [
            {
                "blocker_type": "preflight_top_level_not_allowed",
                "detail": (
                    "Preflight gate has runnable task gates but neither "
                    "real_run_allowed=true nor any_task_runnable=true."
                ),
            }
        ]
        return {
            "schema_version": POSTRUN_EXECUTION_SCHEMA_VERSION,
            "executed": False,
            "reason": "preflight_blocked_global",
            "planned_command_count": len(commands),
            "global_blockers": global_blockers,
            "blocker_counts": _blocker_counts(global_blockers),
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
        }
    if not runnable_ids:
        return {
            "schema_version": POSTRUN_EXECUTION_SCHEMA_VERSION,
            "executed": False,
            "reason": "no_runnable_tasks",
            "planned_command_count": len(commands),
            "blocker_counts": dict(preflight_gate.get("blocker_counts") or {}),
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
        }

    output_root = Path(output_dir)
    repo_root = Path(__file__).resolve().parents[3]
    scoring_by_id = _scoring_tasks_by_id(scoring_gate)
    preflight_by_id = _preflight_tasks_by_id(preflight_gate)
    worker_count = max(1, int(max_workers))
    executed_count = 0
    skipped_completed_count = 0
    task_payloads: list[dict[str, Any]] = []

    for task in execution_manifest.get("tasks") or []:
        leaderboard_id = str(task.get("leaderboard_id") or "")
        if str(task.get("manifest_status") or "") != "planned":
            preflight_task = preflight_by_id.get(leaderboard_id, {})
            task_payloads.append(
                {
                    "leaderboard_id": leaderboard_id,
                    "function": task.get("function"),
                    "executed": False,
                    "reason": "task_preflight_blocked",
                    "blockers": list(preflight_task.get("blockers") or []),
                }
            )
            continue
        preflight_task = preflight_by_id.get(leaderboard_id, {})
        if preflight_task.get("real_run_allowed") is not True:
            task_payloads.append(
                {
                    "leaderboard_id": leaderboard_id,
                    "function": task.get("function"),
                    "executed": False,
                    "reason": "task_preflight_blocked",
                    "blockers": list(preflight_task.get("blockers") or []),
                }
            )
            continue

        records: list[dict[str, Any]] = []
        command_payloads: list[dict[str, Any]] = []
        task_commands = [dict(item) for item in task.get("planned_commands") or []]
        if worker_count == 1 or len(task_commands) <= 1:
            command_results = [
                _process_command(
                    command,
                    repo_root=repo_root,
                    output_root=output_root,
                    force_postprocess=force_postprocess,
                    postprocess_only=postprocess_only,
                )
                for command in task_commands
            ]
        else:
            with ThreadPoolExecutor(max_workers=min(worker_count, len(task_commands))) as pool:
                command_results = list(
                    pool.map(
                        lambda command: _process_command(
                            command,
                            repo_root=repo_root,
                            output_root=output_root,
                            force_postprocess=force_postprocess,
                            postprocess_only=postprocess_only,
                        ),
                        task_commands,
                    )
                )
        for record, command_payload, executed_delta, skipped_delta in command_results:
            records.append(record)
            command_payloads.append(command_payload)
            executed_count += executed_delta
            skipped_completed_count += skipped_delta

        scoring_task = scoring_by_id.get(leaderboard_id, {})
        reference_command = task_commands[0] if task_commands else {}
        arbitration = arbitrate_scored_candidates(
            leaderboard_id=leaderboard_id,
            function=str(task.get("function") or ""),
            metric_priority_order=_metric_priority(scoring_task, reference_command),
            metric_name_by_target_id=_metric_name_by_target_id(
                scoring_task,
                reference_command,
            ),
            direction_by_metric=_direction_by_metric(scoring_task, reference_command),
            candidates=records,
        )
        task_out = _task_output_dir(output_root, leaderboard_id)
        task_out.mkdir(parents=True, exist_ok=True)
        (task_out / "arbitration.v1.json").write_text(
            json.dumps(arbitration, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        task_payloads.append(
            {
                "leaderboard_id": leaderboard_id,
                "function": task.get("function"),
                "executed": True,
                "commands": command_payloads,
                "arbitration": arbitration,
                "arbitration_json": (task_out / "arbitration.v1.json").as_posix(),
            }
        )

    payload = {
        "schema_version": POSTRUN_EXECUTION_SCHEMA_VERSION,
        "executed": True,
        "reason": "confirmed_preflight_allowed",
        "task_count": len(task_payloads),
        "planned_command_count": len(commands),
        "executed_command_count": executed_count,
        "skipped_completed_count": skipped_completed_count,
        "max_workers": worker_count,
        "force_postprocess": bool(force_postprocess),
        "postprocess_only": bool(postprocess_only),
        "tasks": task_payloads,
        "executes_tools": not bool(postprocess_only),
        "would_execute": False,
        "would_score": False,
        "execution_semantics": (
            "confirmed_postprocess_only_record"
            if postprocess_only
            else "confirmed_subprocess_execution_record"
        ),
    }
    output_root.mkdir(parents=True, exist_ok=True)
    (output_root / "agent_runtime_postrun_execution.v1.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    claim_gate = build_postrun_claim_gate(payload)
    (output_root / "agent_runtime_postrun_claim_gate.v1.json").write_text(
        json.dumps(claim_gate, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return payload
