"""Pure re-arbitration of existing Agent runtime post-run outputs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.executor import POSTRUN_EXECUTION_SCHEMA_VERSION
from spatial_explorer.agent_runtime.postrun_claim_gate import build_postrun_claim_gate
from spatial_explorer.agent_runtime.scorer_preflight import SUPPORTED_METRIC_OUTPUT_KEYS
from spatial_explorer.agent_runtime.scored_candidate_arbitration import (
    arbitrate_scored_candidates,
)
from spatial_explorer.agent_runtime.scored_candidate_records import (
    build_scored_candidate_record,
)


POSTRUN_REARBITRATION_SCHEMA_VERSION = "agent_runtime_postrun_rearbitration.v1"


def _require_schema(payload: dict[str, Any], expected: str, *, context: str) -> None:
    if payload.get("schema_version") != expected:
        raise ValueError(f"{context}: expected {expected}")


def _scoring_tasks_by_id(scoring_gate: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in scoring_gate.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _metric_priority(scoring_task: dict[str, Any]) -> list[str]:
    scorer = scoring_task.get("scorer") or {}
    return [str(item) for item in scorer.get("metric_priority_order") or []]


def _metric_name_by_target_id(scoring_task: dict[str, Any]) -> dict[str, str]:
    scorer = scoring_task.get("scorer") or {}
    return {
        str(key): str(value)
        for key, value in (scorer.get("metric_name_by_target_id") or {}).items()
    }


def _direction_by_metric(scoring_task: dict[str, Any]) -> dict[str, str]:
    scorer = scoring_task.get("scorer") or {}
    return {
        str(key): str(value)
        for key, value in (scorer.get("direction_by_metric") or {}).items()
    }


def _scorer_metric_targets(scoring_task: dict[str, Any]) -> list[dict[str, Any]]:
    scorer = scoring_task.get("scorer") or {}
    return [dict(item) for item in scorer.get("metric_targets") or []]


def _unsupported_metric_blockers(
    *,
    function: str,
    scoring_task: dict[str, Any],
) -> list[str]:
    supported = SUPPORTED_METRIC_OUTPUT_KEYS.get(function, {})
    blockers: list[str] = []
    for target in _scorer_metric_targets(scoring_task):
        metric_name = str(target.get("name") or "")
        if metric_name and metric_name not in supported:
            blockers.append(f"unsupported_metric_target:{metric_name}")
    return sorted(set(blockers))


def _truth_method_from_path(path: str) -> str:
    if not path:
        return ""
    parts = Path(path).parts
    for index, part in enumerate(parts):
        if part == "benchmark_outputs" and index + 1 < len(parts):
            return str(parts[index + 1])
    return ""


def _svg_truth_method_blockers(
    *,
    record: dict[str, Any],
    scoring_task: dict[str, Any],
) -> list[str]:
    if record.get("metric_json"):
        try:
            metric_payload = json.loads(
                Path(str(record["metric_json"])).read_text(encoding="utf-8")
            )
        except (OSError, json.JSONDecodeError):
            metric_payload = {}
    else:
        metric_payload = {}
    truth_csv = str(metric_payload.get("truth_csv") or "")
    truth_provenance = metric_payload.get("truth_provenance")
    if not isinstance(truth_provenance, dict):
        truth_provenance = {}
    if not truth_csv:
        truth_csv = str(truth_provenance.get("truth_csv") or "")
    truth_source_type = str(truth_provenance.get("truth_source_type") or "")
    if not truth_source_type and truth_csv:
        try:
            import pandas as pd

            columns = set(pd.read_csv(truth_csv, nrows=0).columns)
        except Exception:
            columns = set()
        if "spatial_var" in columns:
            truth_source_type = "simulated_spatial_var"
    if truth_source_type == "simulated_spatial_var":
        return []
    truth_carrier_method = str(truth_provenance.get("truth_carrier_method") or "")
    if not truth_carrier_method:
        truth_carrier_method = _truth_method_from_path(truth_csv)
    if not truth_carrier_method:
        return []
    paper_methods = sorted(
        {
            str(target.get("paper_best_method") or "")
            for target in _scorer_metric_targets(scoring_task)
            if str(target.get("paper_best_method") or "")
        }
    )
    if not paper_methods or truth_carrier_method in paper_methods:
        return []
    return [
        f"svg_truth_method_mismatch:{paper_method}!={truth_carrier_method}"
        for paper_method in paper_methods
    ]


def _merge_claim_gate_blockers(
    *,
    record: dict[str, Any],
    blockers: list[str],
) -> dict[str, Any]:
    if not blockers:
        return record
    merged = dict(record)
    gate = dict(merged.get("metric_claim_gate") or {})
    existing = [str(item) for item in gate.get("blockers") or []]
    gate["blockers"] = sorted(set([*existing, *blockers]))
    gate["passed"] = False
    gate["postrun_rearbitration_overlay"] = True
    merged["metric_claim_gate"] = gate
    merged["benchmark_claim_ready"] = False
    return merged


def _candidate_record(
    command: dict[str, Any],
    *,
    function: str,
    scoring_task: dict[str, Any],
) -> dict[str, Any]:
    record = build_scored_candidate_record(
        source_command_id=str(command.get("command_id") or ""),
        tool_id=str(command.get("tool_id") or ""),
        runtime_tool=str(command.get("runtime_tool_id") or ""),
        rank=int(command.get("rank") or 0),
        out_dir=str(command.get("out_dir") or ""),
    )
    blockers = _unsupported_metric_blockers(
        function=function,
        scoring_task=scoring_task,
    )
    if function == "spatial_variable_genes":
        blockers.extend(
            _svg_truth_method_blockers(record=record, scoring_task=scoring_task)
        )
    return _merge_claim_gate_blockers(record=record, blockers=blockers)


def _command_payload(command: dict[str, Any]) -> dict[str, Any]:
    return {
        "command_id": command.get("command_id"),
        "tool_id": command.get("tool_id"),
        "runtime_tool_id": command.get("runtime_tool_id"),
        "rank": command.get("rank"),
        "out_dir": command.get("out_dir"),
        "status": "existing_output_reused",
        "original_status": command.get("status"),
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def re_arbitrate_postrun_execution(
    *,
    postrun_execution: dict[str, Any],
    scoring_gate: dict[str, Any],
    output_dir: str | Path,
) -> dict[str, Any]:
    """Rebuild candidate arbitration from completed post-run command outputs.

    This function is intentionally non-executable. It reads the command output
    folders recorded in an existing post-run execution payload and rebuilds the
    candidate records, arbitration payloads, and post-run claim gate.
    """

    _require_schema(
        postrun_execution,
        POSTRUN_EXECUTION_SCHEMA_VERSION,
        context="postrun execution",
    )
    _require_schema(
        scoring_gate,
        "agent_runtime_scoring_arbitration_gate.v1",
        context="scoring gate",
    )

    scoring_by_id = _scoring_tasks_by_id(scoring_gate)
    out_root = Path(output_dir)
    task_payloads: list[dict[str, Any]] = []
    skipped_completed_count = 0

    for task in postrun_execution.get("tasks") or []:
        leaderboard_id = str(task.get("leaderboard_id") or "")
        function = str(task.get("function") or "")
        commands = [dict(command) for command in task.get("commands") or []]
        if not commands:
            task_payloads.append(
                {
                    "leaderboard_id": leaderboard_id,
                    "function": function,
                    "executed": False,
                    "reason": "no_commands_to_rearbitrate",
                    "commands": [],
                    "executes_tools": False,
                    "would_execute": False,
                    "would_score": False,
                }
            )
            continue

        scoring_task = scoring_by_id.get(leaderboard_id)
        if scoring_task is None:
            raise ValueError(f"missing scoring task for {leaderboard_id}")

        records = [
            _candidate_record(
                command,
                function=function,
                scoring_task=scoring_task,
            )
            for command in commands
        ]
        command_payloads = [_command_payload(command) for command in commands]
        skipped_completed_count += len(command_payloads)
        arbitration = arbitrate_scored_candidates(
            leaderboard_id=leaderboard_id,
            function=function,
            metric_priority_order=_metric_priority(scoring_task),
            metric_name_by_target_id=_metric_name_by_target_id(scoring_task),
            direction_by_metric=_direction_by_metric(scoring_task),
            candidates=records,
        )
        task_out = out_root / leaderboard_id
        arbitration_path = task_out / "arbitration.v1.json"
        _write_json(arbitration_path, arbitration)
        task_payloads.append(
            {
                "leaderboard_id": leaderboard_id,
                "function": function,
                "executed": True,
                "reason": "postrun_rearbitrated_existing_outputs",
                "commands": command_payloads,
                "arbitration": arbitration,
                "arbitration_json": arbitration_path.as_posix(),
                "executes_tools": False,
                "would_execute": False,
                "would_score": False,
            }
        )

    payload = {
        "schema_version": POSTRUN_EXECUTION_SCHEMA_VERSION,
        "rearbitration_schema_version": POSTRUN_REARBITRATION_SCHEMA_VERSION,
        "executed": True,
        "reason": "postrun_rearbitrated_existing_outputs",
        "source_reason": postrun_execution.get("reason"),
        "task_count": len(task_payloads),
        "planned_command_count": skipped_completed_count,
        "executed_command_count": 0,
        "skipped_completed_count": skipped_completed_count,
        "tasks": task_payloads,
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "execution_semantics": "confirmed_postprocess_only_rearbitration_record",
    }
    _write_json(out_root / "agent_runtime_postrun_execution.v1.json", payload)
    claim_gate = build_postrun_claim_gate(payload)
    _write_json(out_root / "agent_runtime_postrun_claim_gate.v1.json", claim_gate)
    return payload
