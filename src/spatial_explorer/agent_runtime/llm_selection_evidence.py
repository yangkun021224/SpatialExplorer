"""LLM-backed, no-execution selection evidence for representative leaderboards."""

from __future__ import annotations

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from spatial_explorer.agents.llm_utils import llm_call_json
from spatial_explorer.agent_runtime.runtime_selection_capabilities import (
    runtime_selection_capability_card,
)


LLM_SELECTION_EVIDENCE_SCHEMA_VERSION = "agent_runtime_llm_selection_evidence.v1"


_PLATFORM_HINTS = (
    "visium",
    "merfish",
    "seqfish",
    "seqfish+",
    "stereo",
    "stereo_seq",
    "stereoseq",
    "slide_seq",
    "slideseq",
    "xenium",
    "starmap",
    "mosta",
    "dlpfc",
)


_REDACTED_INPUT_SOURCES = {
    "manifest_local_data",
}


def _compact_required_inputs(commands: list[dict[str, Any]]) -> list[dict[str, Any]]:
    compact: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for command in commands:
        for item in command.get("required_inputs") or []:
            name = str(item.get("name") or "")
            status = str(item.get("status") or "")
            source = str(item.get("source") or "")
            required = item.get("required") is True
            key = (name, source)
            if not name or key in seen:
                continue
            seen.add(key)
            redacted = source in _REDACTED_INPUT_SOURCES
            compact.append(
                {
                    "name": name,
                    "status": status,
                    "required": required,
                    "source": f"{source}_redacted" if redacted else source,
                    "path_hint": ""
                    if redacted
                    else _safe_path_hint(str(item.get("value") or "")),
                }
            )
    return compact


def _safe_path_hint(value: str) -> str:
    if not value:
        return ""
    parts = [part for part in re.split(r"[\\/]+", value) if part]
    return parts[-1] if parts else ""


def _platform_hints_from_text(text: str) -> list[str]:
    lower = text.lower()
    hints: list[str] = []
    for hint in _PLATFORM_HINTS:
        normalized = hint.lower()
        if normalized in lower and normalized not in hints:
            hints.append(normalized)
    return hints


def _dataset_context(task: dict[str, Any], commands: list[dict[str, Any]]) -> dict[str, Any]:
    required_inputs = _compact_required_inputs(commands)
    text = " ".join(
        [
            str(task.get("leaderboard_id") or ""),
            str(task.get("function") or ""),
            " ".join(str(item.get("path_hint") or "") for item in required_inputs),
            " ".join(str(item.get("source") or "") for item in required_inputs),
        ]
    )
    input_families = sorted(
        {
            str(item.get("name") or "")
            for item in required_inputs
            if item.get("name")
        }
    )
    return {
        "leaderboard_id": str(task.get("leaderboard_id") or ""),
        "function": str(task.get("function") or ""),
        "input_families": input_families,
        "required_inputs": required_inputs,
        "resolved_required_input_count": sum(
            1 for item in required_inputs if item.get("status") == "resolved"
        ),
        "unresolved_required_input_count": sum(
            1 for item in required_inputs if item.get("status") != "resolved"
        ),
        "platform_hints": _platform_hints_from_text(text),
    }


def _candidate_capability_summary(function: str, tool_id: str) -> dict[str, Any]:
    card = runtime_selection_capability_card(function, tool_id) or {}
    match = card.get("data_feature_match") if isinstance(card, dict) else {}
    hard = match.get("hard_requirements") if isinstance(match, dict) else {}
    return {
        "category": str(card.get("category") or ""),
        "requires_reference_scrna": bool(hard.get("requires_reference_scrna")),
        "requires_gpu": bool(hard.get("requires_gpu")),
        "platform_compatibility": [
            str(item)
            for item in (match.get("platform_compatibility") if isinstance(match, dict) else []) or []
        ],
        "metadata_confidence": str(match.get("metadata_confidence") or "")
        if isinstance(match, dict)
        else "",
    }


def build_llm_selection_tasks(execution_manifest: dict[str, Any]) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    for task in execution_manifest.get("tasks") or []:
        if str(task.get("manifest_status") or "") != "planned":
            continue
        commands = list(task.get("planned_commands") or [])
        if not commands:
            continue
        metric_targets = []
        seen_targets = set()
        for command in commands:
            for target in command.get("metric_targets") or []:
                key = (
                    str(target.get("name") or ""),
                    str(target.get("direction") or ""),
                )
                if key in seen_targets:
                    continue
                seen_targets.add(key)
                metric_targets.append(
                    {
                        "name": str(target.get("name") or ""),
                        "direction": str(target.get("direction") or ""),
                    }
                )
        candidates = []
        for command in sorted(
            commands,
            key=lambda item: str(item.get("tool_id") or ""),
        ):
            tool_id = str(command.get("tool_id") or "")
            candidates.append(
                {
                    "candidate_order": "neutral_tool_id_order",
                    "tool_id": tool_id,
                    "runtime_tool_id": str(
                        command.get("runtime_tool_id") or command.get("tool_id") or ""
                    ),
                    "capability_summary": _candidate_capability_summary(
                        str(task.get("function") or ""),
                        tool_id,
                    ),
                    "expected_artifacts": [
                        {
                            "validator": str(artifact.get("validator") or ""),
                            "artifact_type": str(artifact.get("artifact_type") or ""),
                        }
                        for artifact in command.get("expected_artifacts") or []
                    ],
                }
            )
        tasks.append(
            {
                "leaderboard_id": str(task.get("leaderboard_id") or ""),
                "function": str(task.get("function") or ""),
                "fresh_execution_status": str(task.get("fresh_execution_status") or ""),
                "dataset_context": _dataset_context(task, commands),
                "candidate_tools": candidates,
                "metric_targets": metric_targets,
            }
        )
    return tasks


def build_llm_selection_prompt(task: dict[str, Any]) -> str:
    prompt_payload = {
        "leaderboard_id": task["leaderboard_id"],
        "function": task["function"],
        "dataset_context": task.get("dataset_context") or {},
        "candidate_tools": task["candidate_tools"],
        "metric_targets": task["metric_targets"],
    }
    return (
        "You are SpatialExplorer's tool-selection agent. Select the best top-N "
        "tools for this spatial transcriptomics benchmark using only dataset "
        "profile, function, candidate capabilities, and metric definitions. "
        "The candidate list is deliberately neutral and does not contain the "
        "static selector rank or prior score. "
        "Do not use ground-truth outcome metrics or any post-run results. "
        "Do not use paper leaderboard winners, paper method names, paper scores, "
        "or benchmark outcome values for selection. "
        "Return strict JSON with keys selected_tools, rationale, risks, "
        "confidence, and assumptions. Keep selected_tools to candidate tool_id "
        "values only. Return every candidate exactly once, ordered from most "
        "preferred to least preferred, so downstream top-N execution can choose "
        "any prefix without rerunning the selection step.\n\n"
        + json.dumps(prompt_payload, ensure_ascii=False, indent=2)
    )


def _sanitize_response(response: Any) -> dict[str, Any]:
    if not isinstance(response, dict):
        return {"_raw_type": type(response).__name__}
    allowed = {
        "selected_tools",
        "rationale",
        "risks",
        "confidence",
        "assumptions",
    }
    sanitized = {key: response.get(key) for key in allowed if key in response}
    selected = sanitized.get("selected_tools")
    if isinstance(selected, str):
        sanitized["selected_tools"] = [selected]
    elif isinstance(selected, list):
        sanitized["selected_tools"] = [str(item) for item in selected]
    else:
        sanitized["selected_tools"] = []
    for key in ("rationale", "risks", "assumptions"):
        value = sanitized.get(key)
        if isinstance(value, str):
            sanitized[key] = [value]
        elif isinstance(value, list):
            sanitized[key] = [str(item) for item in value]
        elif value is None:
            sanitized[key] = []
    return sanitized


def build_llm_selection_record(
    task: dict[str, Any],
    *,
    model: str,
    provider_slot: int,
    response: dict[str, Any],
    prompt: str,
    llm_status: str = "called",
    error: str = "",
) -> dict[str, Any]:
    sanitized = _sanitize_response(response)
    selected = [
        tool
        for tool in sanitized.get("selected_tools", [])
        if tool in {item["tool_id"] for item in task.get("candidate_tools") or []}
    ]
    return {
        "schema_version": LLM_SELECTION_EVIDENCE_SCHEMA_VERSION,
        "leaderboard_id": task["leaderboard_id"],
        "function": task["function"],
        "llm_status": llm_status,
        "model": model,
        "provider_slot": int(provider_slot),
        "dataset_context": dict(task.get("dataset_context") or {}),
        "candidate_tools": list(task.get("candidate_tools") or []),
        "metric_targets": list(task.get("metric_targets") or []),
        "llm_selected_tools": selected,
        "redacted_evidence": {
            "rationale": sanitized.get("rationale", []),
            "risks": sanitized.get("risks", []),
            "confidence": sanitized.get("confidence"),
            "assumptions": sanitized.get("assumptions", []),
        },
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "error": error,
        "secrets_redacted": True,
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }


def _call_one_task(task: dict[str, Any], *, model: str, provider_slot: int) -> dict[str, Any]:
    prompt = build_llm_selection_prompt(task)
    try:
        response = llm_call_json(
            [{"role": "user", "content": prompt}],
            max_tokens=1200,
            temperature=0,
            model=model,
            provider_start=max(provider_slot - 1, 0),
        )
        return build_llm_selection_record(
            task,
            model=model,
            provider_slot=provider_slot,
            response=response,
            prompt=prompt,
        )
    except Exception as exc:  # noqa: BLE001 - evidence artifact records failure.
        return build_llm_selection_record(
            task,
            model=model,
            provider_slot=provider_slot,
            response={},
            prompt=prompt,
            llm_status="failed",
            error=f"{type(exc).__name__}: {exc}",
        )


def build_llm_selection_evidence(
    *,
    execution_manifest: dict[str, Any],
    model: str = "claude-sonnet-4-6",
    dry_run: bool = False,
    max_workers: int = 5,
) -> dict[str, Any]:
    tasks = build_llm_selection_tasks(execution_manifest)
    records: list[dict[str, Any]] = []
    if dry_run:
        for index, task in enumerate(tasks, start=1):
            prompt = build_llm_selection_prompt(task)
            records.append(
                build_llm_selection_record(
                    task,
                    model=model,
                    provider_slot=index,
                    response={},
                    prompt=prompt,
                    llm_status="dry_run_not_called",
                )
            )
    else:
        with ThreadPoolExecutor(max_workers=max(1, int(max_workers))) as pool:
            futures = {
                pool.submit(
                    _call_one_task,
                    task,
                    model=model,
                    provider_slot=((index - 1) % 5) + 1,
                ): task["leaderboard_id"]
                for index, task in enumerate(tasks, start=1)
            }
            by_id: dict[str, dict[str, Any]] = {}
            for future in as_completed(futures):
                record = future.result()
                by_id[str(record["leaderboard_id"])] = record
            records = [by_id[task["leaderboard_id"]] for task in tasks]
    status_counts: dict[str, int] = {}
    for record in records:
        status = str(record.get("llm_status") or "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1
    return {
        "schema_version": LLM_SELECTION_EVIDENCE_SCHEMA_VERSION,
        "scope": "representative_top4",
        "model": model,
        "dry_run": bool(dry_run),
        "task_count": len(records),
        "status_counts": dict(sorted(status_counts.items())),
        "secrets_redacted": True,
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "tasks": records,
    }
