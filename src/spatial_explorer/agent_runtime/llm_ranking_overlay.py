"""Apply LLM tool-order evidence to a no-execution runtime manifest."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.scoring_arbitration_gate import (
    build_scoring_arbitration_gate,
)


LLM_RANKING_OVERLAY_SCHEMA_VERSION = "agent_runtime_llm_ranking_overlay.v1"


def _tasks_by_id(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in payload.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _llm_order_by_id(payload: dict[str, Any]) -> dict[str, list[str]]:
    orders: dict[str, list[str]] = {}
    for task in payload.get("tasks") or []:
        leaderboard_id = str(task.get("leaderboard_id") or "")
        if not leaderboard_id:
            continue
        order: list[str] = []
        for tool_id in task.get("llm_selected_tools") or []:
            text = str(tool_id)
            if text and text not in order:
                order.append(text)
        orders[leaderboard_id] = order
    return orders


def _validate_called_llm_evidence(payload: dict[str, Any]) -> None:
    if payload.get("dry_run") is True:
        raise ValueError(
            "fresh called LLM selection evidence is required; got dry-run evidence"
        )
    tasks = list(payload.get("tasks") or [])
    if not tasks:
        raise ValueError("fresh called LLM selection evidence is required; no tasks found")
    invalid: list[str] = []
    for task in tasks:
        leaderboard_id = str(task.get("leaderboard_id") or "<unknown>")
        status = str(task.get("llm_status") or "")
        selected = [
            str(tool_id)
            for tool_id in task.get("llm_selected_tools") or []
            if str(tool_id)
        ]
        if status != "called" or not selected:
            invalid.append(f"{leaderboard_id}:{status or 'missing_status'}")
    if invalid:
        raise ValueError(
            "fresh called LLM selection evidence is required; invalid tasks: "
            + ", ".join(invalid)
        )


def _replace_out_dir(argv: list[Any], out_dir: str) -> list[str]:
    updated: list[str] = []
    skip_next = False
    for item in [str(value) for value in argv]:
        if skip_next:
            skip_next = False
            continue
        if item == "--out-dir":
            skip_next = True
            continue
        updated.append(item)
    updated.extend(["--out-dir", out_dir])
    return updated


def _command_id(leaderboard_id: str, rank: int, tool_id: str) -> str:
    return f"{leaderboard_id}::{rank:02d}::{tool_id}"


def _ordered_commands(
    commands: list[dict[str, Any]],
    *,
    llm_order: list[str],
) -> tuple[list[dict[str, Any]], list[str]]:
    by_tool = {str(command.get("tool_id") or ""): dict(command) for command in commands}
    ordered: list[dict[str, Any]] = []
    used: set[str] = set()
    for tool_id in llm_order:
        if tool_id in by_tool and tool_id not in used:
            ordered.append(by_tool[tool_id])
            used.add(tool_id)
    dropped = [
        str(command.get("tool_id") or "")
        for command in sorted(commands, key=lambda item: int(item.get("rank") or 10**9))
        if str(command.get("tool_id") or "") not in used
    ]
    ordered.extend(by_tool[tool_id] for tool_id in dropped if tool_id in by_tool)
    return ordered, dropped


def _rerank_task(
    task: dict[str, Any],
    *,
    llm_order: list[str],
    output_root: str,
) -> dict[str, Any]:
    leaderboard_id = str(task.get("leaderboard_id") or "")
    commands, dropped = _ordered_commands(
        [dict(command) for command in task.get("planned_commands") or []],
        llm_order=llm_order,
    )
    planned: list[dict[str, Any]] = []
    for rank, command in enumerate(commands, start=1):
        tool_id = str(command.get("tool_id") or "")
        updated = copy.deepcopy(command)
        out_dir = (Path(output_root) / leaderboard_id / f"rank{rank:02d}_{tool_id}").as_posix()
        updated["rank"] = rank
        updated["command_id"] = _command_id(leaderboard_id, rank, tool_id)
        updated["out_dir"] = out_dir
        updated["command_argv"] = _replace_out_dir(updated.get("command_argv") or [], out_dir)
        updated["executes_tools"] = False
        updated["would_execute"] = False
        planned.append(updated)

    status = "overlay_applied" if not dropped else "partial_overlay_missing_candidates"
    updated_task = copy.deepcopy(task)
    updated_task["planned_commands"] = planned
    updated_task["candidate_count"] = len(planned)
    updated_task["executes_tools"] = False
    updated_task["llm_ranking_overlay"] = {
        "status": status,
        "llm_selected_tools": list(llm_order),
        "dropped_candidates": dropped,
    }
    return updated_task


def apply_llm_ranking_overlay(
    *,
    execution_manifest: dict[str, Any],
    llm_selection_evidence: dict[str, Any],
    output_root: str | Path,
    source_execution_path: str | Path = "",
) -> dict[str, Any]:
    """Return an execution/scoring package with ranks ordered by LLM evidence.

    This is deliberately declarative. It does not execute tools, score metrics,
    or claim benchmark success.
    """

    if execution_manifest.get("schema_version") != "agent_runtime_execution_manifest.v1":
        raise ValueError("expected agent_runtime_execution_manifest.v1")
    if llm_selection_evidence.get("schema_version") != "agent_runtime_llm_selection_evidence.v1":
        raise ValueError("expected agent_runtime_llm_selection_evidence.v1")
    _validate_called_llm_evidence(llm_selection_evidence)
    root = Path(output_root).as_posix()
    orders = _llm_order_by_id(llm_selection_evidence)
    tasks: list[dict[str, Any]] = []
    report_tasks: list[dict[str, Any]] = []
    for task in execution_manifest.get("tasks") or []:
        leaderboard_id = str(task.get("leaderboard_id") or "")
        llm_order = orders.get(leaderboard_id, [])
        updated_task = (
            _rerank_task(dict(task), llm_order=llm_order, output_root=root)
            if llm_order
            else copy.deepcopy(task)
        )
        tasks.append(updated_task)
        overlay = updated_task.get("llm_ranking_overlay") or {
            "status": "no_llm_order",
            "llm_selected_tools": [],
            "dropped_candidates": [],
        }
        report_tasks.append(
            {
                "leaderboard_id": leaderboard_id,
                "function": str(updated_task.get("function") or ""),
                "status": str(overlay.get("status") or ""),
                "llm_selected_tools": list(overlay.get("llm_selected_tools") or []),
                "dropped_candidates": list(overlay.get("dropped_candidates") or []),
                "planned_commands": [
                    {
                        "rank": int(command.get("rank") or 0),
                        "tool_id": str(command.get("tool_id") or ""),
                        "runtime_tool_id": str(command.get("runtime_tool_id") or ""),
                        "out_dir": str(command.get("out_dir") or ""),
                    }
                    for command in updated_task.get("planned_commands") or []
                ],
            }
        )
    manifest = {
        **copy.deepcopy(execution_manifest),
        "generated_from": (
            Path(source_execution_path).as_posix()
            if source_execution_path
            else str(execution_manifest.get("generated_from") or "")
        ),
        "llm_ranking_overlay_source": "agent_runtime_llm_selection_evidence.v1",
        "task_count": len(tasks),
        "command_count": sum(len(task.get("planned_commands") or []) for task in tasks),
        "would_execute": False,
        "executes_tools": False,
        "tasks": tasks,
    }
    scoring_gate = build_scoring_arbitration_gate(
        manifest,
        source_path=source_execution_path or manifest.get("generated_from") or "",
    ).to_dict()
    reordered_count = sum(
        1 for task in report_tasks
        if task["status"] in {"overlay_applied", "partial_overlay_missing_candidates"}
    )
    dropped_count = sum(len(task["dropped_candidates"]) for task in report_tasks)
    return {
        "schema_version": LLM_RANKING_OVERLAY_SCHEMA_VERSION,
        "task_count": len(report_tasks),
        "reordered_task_count": reordered_count,
        "dropped_candidate_count": dropped_count,
        "output_root": root,
        "execution_manifest": manifest,
        "scoring_gate": scoring_gate,
        "tasks": report_tasks,
        "secrets_redacted": True,
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }
