"""Compare real Agent post-run metrics against retained paper-best targets."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.claim_readiness import (
    claim_blockers_for_candidate,
)


PAPER_TARGET_GAP_REPORT_SCHEMA_VERSION = "agent_runtime_paper_target_gap_report.v1"


def _tasks_by_id(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in payload.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _metric_targets(task: dict[str, Any]) -> list[dict[str, Any]]:
    targets: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()
    for command in task.get("planned_commands") or []:
        for target in command.get("metric_targets") or []:
            key = (
                str(target.get("target_id") or ""),
                str(target.get("name") or ""),
                str(target.get("paper_best_method") or ""),
                str(target.get("paper_best_value") or ""),
            )
            if key in seen:
                continue
            seen.add(key)
            targets.append(dict(target))
    return targets


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _metric_value(metrics: dict[str, Any], metric_name: str) -> float | None:
    candidates = [
        metric_name,
        metric_name.lower(),
        metric_name.upper(),
        metric_name.replace("Accuracy", "accuracy"),
    ]
    for key in candidates:
        if key in metrics:
            return _finite(metrics.get(key))
    return None


def _gap(*, value: float | None, paper_best: float | None, direction: str) -> float | None:
    if value is None or paper_best is None:
        return None
    if direction == "lower":
        gap = paper_best - value
    else:
        gap = value - paper_best
    if abs(gap) < 1e-12:
        gap = 0.0
    return round(float(gap), 12)


def _beats(*, value: float | None, paper_best: float | None, direction: str) -> bool | None:
    if value is None or paper_best is None:
        return None
    if direction == "lower":
        return value < paper_best
    return value > paper_best


def _best_candidate_for_metric(
    candidates: list[dict[str, Any]],
    *,
    metric_name: str,
    direction: str,
) -> tuple[dict[str, Any] | None, float | None]:
    best: dict[str, Any] | None = None
    best_value: float | None = None
    for candidate in candidates:
        value = _metric_value(dict(candidate.get("metrics") or {}), metric_name)
        if value is None:
            continue
        if best_value is None:
            best = candidate
            best_value = value
            continue
        if (direction == "lower" and value < best_value) or (
            direction != "lower" and value > best_value
        ):
            best = candidate
            best_value = value
    return best, best_value


def _claim_blockers(arbitration: dict[str, Any]) -> list[str]:
    blockers = [str(item) for item in arbitration.get("claim_blockers") or []]
    selected = arbitration.get("selected_candidate") or {}
    for blocker in claim_blockers_for_candidate(selected, prefix="selected"):
        if blocker not in blockers:
            blockers.append(blocker)
    return blockers


def _task_gap(
    *,
    manifest_task: dict[str, Any],
    postrun_task: dict[str, Any],
) -> dict[str, Any]:
    arbitration = postrun_task.get("arbitration") or {}
    selected = arbitration.get("selected_candidate") or {}
    best_claim_ready = arbitration.get("best_claim_ready_candidate") or {}
    ranked = [dict(item) for item in arbitration.get("ranked_candidates") or []]
    blocked = [dict(item) for item in arbitration.get("blocked_candidates") or []]
    selected_metrics = dict(selected.get("metrics") or {})
    best_claim_ready_metrics = dict(best_claim_ready.get("metrics") or {})
    comparisons: list[dict[str, Any]] = []
    for target in _metric_targets(manifest_task):
        metric_name = str(target.get("name") or "")
        direction = str(target.get("direction") or "higher")
        paper_best = _finite(target.get("paper_best_value"))
        selected_value = _metric_value(selected_metrics, metric_name)
        best_candidate, best_candidate_value = _best_candidate_for_metric(
            ranked,
            metric_name=metric_name,
            direction=direction,
        )
        best_claim_ready_value = _metric_value(best_claim_ready_metrics, metric_name)
        comparison = {
            "target_id": str(target.get("target_id") or ""),
            "metric": metric_name,
            "direction": direction,
            "paper_best_method": str(target.get("paper_best_method") or ""),
            "paper_best_value": paper_best,
            "selected_value": selected_value,
            "selected_gap_to_paper_best": _gap(
                value=selected_value,
                paper_best=paper_best,
                direction=direction,
            ),
            "selected_beats_paper_best": _beats(
                value=selected_value,
                paper_best=paper_best,
                direction=direction,
            ),
            "best_candidate_tool_id": (
                str(best_candidate.get("tool_id") or "") if best_candidate else ""
            ),
            "best_candidate_value": best_candidate_value,
            "gap_to_paper_best": _gap(
                value=best_candidate_value,
                paper_best=paper_best,
                direction=direction,
            ),
            "beat_paper_best": _beats(
                value=best_candidate_value,
                paper_best=paper_best,
                direction=direction,
            ),
            "best_claim_ready_candidate_tool_id": str(
                best_claim_ready.get("tool_id") or ""
            ),
            "best_claim_ready_candidate_value": best_claim_ready_value,
            "best_claim_ready_gap_to_paper_best": _gap(
                value=best_claim_ready_value,
                paper_best=paper_best,
                direction=direction,
            ),
            "best_claim_ready_beats_paper_best": _beats(
                value=best_claim_ready_value,
                paper_best=paper_best,
                direction=direction,
            ),
        }
        comparisons.append(comparison)
    beaten = sum(1 for item in comparisons if item["beat_paper_best"] is True)
    missing = sum(1 for item in comparisons if item["beat_paper_best"] is None)
    return {
        "leaderboard_id": str(manifest_task.get("leaderboard_id") or ""),
        "function": str(manifest_task.get("function") or postrun_task.get("function") or ""),
        "claim_ready": bool(arbitration.get("claim_ready") and not _claim_blockers(arbitration)),
        "claim_blockers": _claim_blockers(arbitration),
        "selected_tool_id": str(selected.get("tool_id") or ""),
        "selected_metrics": selected_metrics,
        "best_claim_ready_tool_id": str(best_claim_ready.get("tool_id") or ""),
        "best_claim_ready_metrics": best_claim_ready_metrics,
        "candidate_count": len(ranked) + len(blocked),
        "ranked_candidate_count": len(ranked),
        "blocked_candidate_count": len(blocked),
        "ranked_candidates": [
            {
                "tool_id": str(candidate.get("tool_id") or ""),
                "selector_rank": int(candidate.get("rank") or 0),
                "arbitration_rank": candidate.get("arbitration_rank"),
                "metrics": dict(candidate.get("metrics") or {}),
            }
            for candidate in ranked
        ],
        "blocked_candidates": [
            {
                "tool_id": str(candidate.get("tool_id") or ""),
                "selector_rank": int(candidate.get("rank") or 0),
                "blocked_reasons": [
                    str(reason) for reason in candidate.get("blocked_reasons") or []
                ],
            }
            for candidate in blocked
        ],
        "target_summary": {
            "beaten": beaten,
            "not_beaten": len(comparisons) - beaten - missing,
            "missing_agent_metric": missing,
        },
        "target_comparisons": comparisons,
    }


def build_paper_target_gap_report(
    *,
    execution_manifest: dict[str, Any],
    postrun_execution: dict[str, Any],
) -> dict[str, Any]:
    """Build a non-executable paper-target gap report."""

    if execution_manifest.get("schema_version") != "agent_runtime_execution_manifest.v1":
        raise ValueError("expected agent_runtime_execution_manifest.v1")
    if postrun_execution.get("schema_version") != "agent_runtime_postrun_execution.v1":
        raise ValueError("expected agent_runtime_postrun_execution.v1")
    postrun_by_id = _tasks_by_id(postrun_execution)
    tasks = [
        _task_gap(
            manifest_task=dict(task),
            postrun_task=postrun_by_id.get(str(task.get("leaderboard_id") or ""), {}),
        )
        for task in execution_manifest.get("tasks") or []
        if task.get("leaderboard_id") in postrun_by_id
    ]
    target_count = sum(len(task["target_comparisons"]) for task in tasks)
    beaten = sum(task["target_summary"]["beaten"] for task in tasks)
    missing = sum(task["target_summary"]["missing_agent_metric"] for task in tasks)
    return {
        "schema_version": PAPER_TARGET_GAP_REPORT_SCHEMA_VERSION,
        "task_count": len(tasks),
        "target_count": target_count,
        "beaten_target_count": beaten,
        "not_beaten_target_count": target_count - beaten - missing,
        "missing_agent_metric_target_count": missing,
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "tasks": tasks,
    }


def render_paper_target_gap_report_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# Paper Target Gap Report",
        "",
        f"- schema: `{payload['schema_version']}`",
        f"- targets beaten: `{payload['beaten_target_count']}/{payload['target_count']}`",
        f"- missing agent metrics: `{payload['missing_agent_metric_target_count']}`",
        "",
        "| leaderboard | function | claim-ready | selected tool | metric | paper best | selected value | best candidate | agent best | best claim-ready | claim-ready best | claim-ready gap | gap | beat |",
        "|---|---|---:|---|---|---:|---:|---|---:|---|---:|---:|---:|---:|",
    ]
    for task in payload.get("tasks") or []:
        for item in task.get("target_comparisons") or []:
            lines.append(
                "| `{leaderboard}` | `{function}` | {claim_ready} | `{tool}` | {metric} ({paper_method}) | {paper} | {selected_value} | `{best_tool}` | {agent} | `{claim_tool}` | {claim_value} | {claim_gap} | {gap} | {beat} |".format(
                    leaderboard=task["leaderboard_id"],
                    function=task["function"],
                    claim_ready=str(task["claim_ready"]).lower(),
                    tool=task["selected_tool_id"],
                    metric=item["metric"],
                    paper_method=item["paper_best_method"],
                    paper=item["paper_best_value"],
                    selected_value=item["selected_value"],
                    best_tool=item["best_candidate_tool_id"],
                    agent=item["best_candidate_value"],
                    claim_tool=item["best_claim_ready_candidate_tool_id"],
                    claim_value=item["best_claim_ready_candidate_value"],
                    claim_gap=item["best_claim_ready_gap_to_paper_best"],
                    gap=item["gap_to_paper_best"],
                    beat=str(item["beat_paper_best"]).lower(),
                )
            )
    return "\n".join(lines) + "\n"


def write_paper_target_gap_report(
    *,
    execution_manifest: dict[str, Any],
    postrun_execution: dict[str, Any],
    out_json: str | Path,
    out_md: str | Path,
) -> dict[str, Any]:
    payload = build_paper_target_gap_report(
        execution_manifest=execution_manifest,
        postrun_execution=postrun_execution,
    )
    json_path = Path(out_json)
    md_path = Path(out_md)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    md_path.write_text(render_paper_target_gap_report_markdown(payload), encoding="utf-8")
    return payload
