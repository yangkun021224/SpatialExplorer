"""Read-only audit of Representative5 tool-selection errors."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any


REPRESENTATIVE_SELECTION_ERROR_AUDIT_SCHEMA_VERSION = (
    "agent_runtime_representative_selection_error_audit.v1"
)

ISSUE_CATEGORIES = {
    "selection_priority_error",
    "metric_tradeoff_error",
    "configuration_error",
    "scorer_or_mapping_error",
    "tool_capability_limit",
    "resource_or_runtime_block",
    "not_enough_evidence",
}


def _tasks_by_id(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in payload.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _unique(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        clean = str(value or "").strip()
        if clean and clean not in result:
            result.append(clean)
    return result


def _paper_best_methods(gap_task: dict[str, Any]) -> list[str]:
    return _unique(
        [
            str(item.get("paper_best_method") or "")
            for item in gap_task.get("target_comparisons") or []
        ]
    )


def _metric_best_tools(gap_task: dict[str, Any], feedback_task: dict[str, Any]) -> list[str]:
    tools = [
        str(item.get("best_candidate_tool_id") or "")
        for item in gap_task.get("target_comparisons") or []
    ]
    metric_best = str(feedback_task.get("metric_best_tool_id") or "")
    if metric_best:
        tools.insert(0, metric_best)
    return _unique(tools)


def _blocked_candidates(
    feedback_task: dict[str, Any],
    claim_task: dict[str, Any],
    gap_task: dict[str, Any],
) -> list[dict[str, Any]]:
    by_tool: dict[str, dict[str, Any]] = {}
    for source in (feedback_task, claim_task, gap_task):
        for candidate in source.get("blocked_candidates") or []:
            tool_id = str(candidate.get("tool_id") or "")
            if not tool_id:
                continue
            existing = by_tool.setdefault(
                tool_id,
                {
                    "tool_id": tool_id,
                    "blocked_reasons": [],
                },
            )
            reasons = (
                candidate.get("blocked_reasons")
                or candidate.get("reasons")
                or candidate.get("claim_blockers")
                or []
            )
            existing["blocked_reasons"] = _unique(
                existing["blocked_reasons"] + [str(reason) for reason in reasons]
            )
    return list(by_tool.values())


def _paper_target_rows(gap_task: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in gap_task.get("target_comparisons") or []:
        rows.append(
            {
                "metric": str(item.get("metric") or ""),
                "direction": str(item.get("direction") or ""),
                "paper_best_method": str(item.get("paper_best_method") or ""),
                "paper_best_value": item.get("paper_best_value"),
                "selected_value": item.get("selected_value"),
                "selected_beats_paper_best": item.get("selected_beats_paper_best"),
                "best_candidate_tool_id": str(item.get("best_candidate_tool_id") or ""),
                "best_candidate_value": item.get("best_candidate_value"),
                "beat_paper_best": item.get("beat_paper_best"),
                "best_claim_ready_candidate_tool_id": str(
                    item.get("best_claim_ready_candidate_tool_id") or ""
                ),
                "best_claim_ready_candidate_value": item.get(
                    "best_claim_ready_candidate_value"
                ),
            }
        )
    return rows


def _claim_ready(claim_task: dict[str, Any], gap_task: dict[str, Any]) -> bool:
    if "claim_ready" in claim_task:
        return bool(claim_task.get("claim_ready"))
    return bool(gap_task.get("claim_ready"))


def _claim_status(claim_task: dict[str, Any], gap_task: dict[str, Any]) -> str:
    status = str(claim_task.get("claim_status") or "").strip()
    if status:
        return status
    return "claim_ready" if _claim_ready(claim_task, gap_task) else "not_claim_ready"


def _selected_tool(claim_task: dict[str, Any], gap_task: dict[str, Any]) -> str:
    return str(
        claim_task.get("selected_tool_id")
        or gap_task.get("selected_tool_id")
        or gap_task.get("best_claim_ready_tool_id")
        or ""
    )


def _issue_categories(
    *,
    top1_hit: bool,
    topn_contains_metric_best: bool,
    selected_tool: str,
    top1_tool: str,
    metric_best_tools: list[str],
    blocked_tool_ids: list[str],
    target_summary: dict[str, Any],
    target_rows: list[dict[str, Any]],
    selection_regret: Any,
    claim_ready: bool,
) -> list[str]:
    categories: list[str] = []
    if not top1_hit and metric_best_tools:
        categories.append("selection_priority_error")
    if top1_tool in blocked_tool_ids or any(tool in blocked_tool_ids for tool in metric_best_tools):
        categories.append("resource_or_runtime_block")
    if not topn_contains_metric_best and metric_best_tools:
        categories.append("not_enough_evidence")
    if not claim_ready:
        categories.append("scorer_or_mapping_error")

    best_tools = {
        str(row.get("best_candidate_tool_id") or "")
        for row in target_rows
        if row.get("best_candidate_tool_id")
    }
    if len(best_tools) > 1:
        categories.append("metric_tradeoff_error")
    if selected_tool and selected_tool not in metric_best_tools and metric_best_tools:
        categories.append("metric_tradeoff_error")

    not_beaten = int(target_summary.get("not_beaten") or 0)
    missing = int(target_summary.get("missing_agent_metric") or 0)
    if missing:
        categories.append("scorer_or_mapping_error")
    if not_beaten and claim_ready:
        categories.append("tool_capability_limit")

    if selection_regret is None and not top1_hit and not blocked_tool_ids:
        categories.append("not_enough_evidence")
    return [category for category in _unique(categories) if category in ISSUE_CATEGORIES]


def _recommendations(tasks: list[dict[str, Any]]) -> list[str]:
    categories = Counter(
        category
        for task in tasks
        for category in task.get("issue_categories") or []
    )
    recommendations = [
        "Do not use paper target values during tool selection; keep paper targets only for post-run evaluation.",
        "Keep `claim-ready` and `paper-best win` as separate report fields and separate gating decisions.",
    ]
    if categories.get("selection_priority_error"):
        recommendations.append(
            "Train or tune the selector on post-run feedback so top1 ranking accounts for dataset modality, metric direction, and previous representative regrets."
        )
    if categories.get("metric_tradeoff_error"):
        recommendations.append(
            "Use metric-aware arbitration for multi-metric leaderboards: run top-N, then select per primary metric and report tradeoffs per secondary metric."
        )
    if categories.get("resource_or_runtime_block"):
        recommendations.append(
            "Resolve blocked top-ranked tools separately before interpreting selector quality; runtime/resource blockers can make the a priori top1 unobservable."
        )
    if categories.get("tool_capability_limit"):
        recommendations.append(
            "For claim-ready but below-paper results, optimize runner parameters or expand candidates before concluding the framework can beat the collected paper baselines."
        )
    if categories.get("scorer_or_mapping_error"):
        recommendations.append(
            "Audit scorer input mapping before any rerun where claim readiness or metrics are missing."
        )
    return recommendations


def _task_audit(
    *,
    feedback_task: dict[str, Any],
    gap_task: dict[str, Any],
    claim_task: dict[str, Any],
) -> dict[str, Any]:
    leaderboard_id = str(
        feedback_task.get("leaderboard_id")
        or gap_task.get("leaderboard_id")
        or claim_task.get("leaderboard_id")
        or ""
    )
    function = str(
        feedback_task.get("function")
        or gap_task.get("function")
        or claim_task.get("function")
        or ""
    )
    top4 = [str(item) for item in feedback_task.get("llm_selected_tools") or [] if item]
    top1 = str(feedback_task.get("llm_top1_tool_id") or (top4[0] if top4 else ""))
    selected_tool = _selected_tool(claim_task, gap_task)
    metric_best_tools = _metric_best_tools(gap_task, feedback_task)
    blocked = _blocked_candidates(feedback_task, claim_task, gap_task)
    blocked_tool_ids = [str(item.get("tool_id") or "") for item in blocked if item.get("tool_id")]
    claim_ready = _claim_ready(claim_task, gap_task)
    target_summary = dict(gap_task.get("target_summary") or {})
    target_rows = _paper_target_rows(gap_task)
    top1_hit = bool(feedback_task.get("top1_hit")) or bool(
        top1 and top1 in metric_best_tools
    )
    topn_contains = bool(feedback_task.get("topn_contains_metric_best")) or any(
        tool in top4 for tool in metric_best_tools
    )
    decision_quality = dict(claim_task.get("decision_quality") or {})
    selection_regret = (
        feedback_task.get("selection_regret")
        if "selection_regret" in feedback_task
        else decision_quality.get("selection_regret")
    )
    categories = _issue_categories(
        top1_hit=top1_hit,
        topn_contains_metric_best=topn_contains,
        selected_tool=selected_tool,
        top1_tool=top1,
        metric_best_tools=metric_best_tools,
        blocked_tool_ids=blocked_tool_ids,
        target_summary=target_summary,
        target_rows=target_rows,
        selection_regret=selection_regret,
        claim_ready=claim_ready,
    )
    if not categories:
        categories = ["not_enough_evidence"]
    return {
        "leaderboard_id": leaderboard_id,
        "function": function,
        "claim_ready": claim_ready,
        "claim_status": _claim_status(claim_task, gap_task),
        "top1_tool_id": top1,
        "topn_tool_ids": top4,
        "selected_claim_ready_tool_id": selected_tool,
        "metric_best_tool_ids": metric_best_tools,
        "paper_best_methods": _paper_best_methods(gap_task),
        "primary_metric": str(feedback_task.get("primary_metric") or ""),
        "primary_metric_direction": str(
            feedback_task.get("primary_metric_direction") or ""
        ),
        "selection_regret": selection_regret,
        "top1_hit_metric_best": top1_hit,
        "topn_contains_metric_best": topn_contains,
        "blocked_candidate_tool_ids": blocked_tool_ids,
        "blocked_candidates": blocked,
        "paper_target_summary": target_summary,
        "paper_target_rows": target_rows,
        "issue_categories": categories,
        "decision_quality": {
            "a_priori_selection": dict(decision_quality.get("a_priori_selection") or {}),
            "oracle_best": dict(decision_quality.get("oracle_best") or {}),
            "selection_hit_oracle": decision_quality.get("selection_hit_oracle"),
            "selection_regret": decision_quality.get("selection_regret"),
        },
    }


def build_representative_selection_error_audit(
    *,
    llm_selection_feedback: dict[str, Any],
    paper_target_gap_report: dict[str, Any],
    claim_gate: dict[str, Any],
) -> dict[str, Any]:
    """Build a no-execution audit explaining Representative5 selection errors."""

    if (
        llm_selection_feedback.get("schema_version")
        != "agent_runtime_llm_selection_feedback_report.v1"
    ):
        raise ValueError("expected agent_runtime_llm_selection_feedback_report.v1")
    if (
        paper_target_gap_report.get("schema_version")
        != "agent_runtime_paper_target_gap_report.v1"
    ):
        raise ValueError("expected agent_runtime_paper_target_gap_report.v1")
    if claim_gate.get("schema_version") != "agent_runtime_postrun_claim_gate.v1":
        raise ValueError("expected agent_runtime_postrun_claim_gate.v1")

    gap_by_id = _tasks_by_id(paper_target_gap_report)
    claim_by_id = _tasks_by_id(claim_gate)
    tasks: list[dict[str, Any]] = []
    for feedback_task in llm_selection_feedback.get("tasks") or []:
        leaderboard_id = str(feedback_task.get("leaderboard_id") or "")
        if not leaderboard_id:
            continue
        tasks.append(
            _task_audit(
                feedback_task=dict(feedback_task),
                gap_task=gap_by_id.get(leaderboard_id, {}),
                claim_task=claim_by_id.get(leaderboard_id, {}),
            )
        )

    task_count = len(tasks)
    claim_ready_count = sum(1 for task in tasks if task["claim_ready"])
    top1_hit_count = sum(1 for task in tasks if task["top1_hit_metric_best"])
    topn_coverage_count = sum(1 for task in tasks if task["topn_contains_metric_best"])
    target_count = sum(
        sum(int(value or 0) for value in task["paper_target_summary"].values())
        for task in tasks
    )
    paper_beaten = sum(
        int(task["paper_target_summary"].get("beaten") or 0) for task in tasks
    )
    category_counts = Counter(
        category
        for task in tasks
        for category in task.get("issue_categories") or []
    )
    return {
        "schema_version": REPRESENTATIVE_SELECTION_ERROR_AUDIT_SCHEMA_VERSION,
        "task_count": task_count,
        "claim_ready_count": claim_ready_count,
        "all_claim_ready": bool(task_count) and claim_ready_count == task_count,
        "top1_metric_best_hit_count": top1_hit_count,
        "topn_metric_best_coverage_count": topn_coverage_count,
        "paper_target_count": target_count,
        "paper_targets_beaten_count": paper_beaten,
        "all_paper_targets_beaten": bool(target_count) and paper_beaten == target_count,
        "issue_category_counts": dict(sorted(category_counts.items())),
        "claim_boundary_note": (
            "`claim-ready` is not `paper-best win`; it validates artifacts, "
            "scorer inputs, and post-run gates."
        ),
        "leakage_risk_policy": (
            "Paper target values must remain post-run evaluation data and must not be "
            "fed into a priori tool selection or runner parameter search."
        ),
        "policy_recommendations": _recommendations(tasks),
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "tasks": tasks,
    }


def _fmt_list(values: list[str]) -> str:
    return ", ".join(f"`{value}`" for value in values) if values else ""


def render_representative_selection_error_audit_markdown(payload: dict[str, Any]) -> str:
    """Render a compact Representative5 selection-error audit."""

    lines = [
        "# Representative5 Selection Error Audit",
        "",
        f"- schema: `{payload['schema_version']}`",
        f"- tasks: `{payload['task_count']}`",
        "- claim-ready: "
        f"`{payload['claim_ready_count']}/{payload['task_count']}`",
        "- top1 metric-best hit: "
        f"`{payload['top1_metric_best_hit_count']}/{payload['task_count']}`",
        "- topN metric-best coverage: "
        f"`{payload['topn_metric_best_coverage_count']}/{payload['task_count']}`",
        "- paper targets beaten: "
        f"`{payload['paper_targets_beaten_count']}/{payload['paper_target_count']}`",
        f"- claim boundary: {payload['claim_boundary_note']}",
        f"- leakage policy: {payload['leakage_risk_policy']}",
        f"- issue categories: `{payload['issue_category_counts']}`",
        "",
        "## Task Audit",
        "",
        "| leaderboard | function | claim-ready | top1 | topN | selected claim-ready | metric-best tools | paper best methods | paper targets | categories |",
        "|---|---|---:|---|---|---|---|---|---:|---|",
    ]
    for task in payload.get("tasks") or []:
        summary = task.get("paper_target_summary") or {}
        paper_targets = "{}/{}".format(
            int(summary.get("beaten") or 0),
            int(summary.get("beaten") or 0)
            + int(summary.get("not_beaten") or 0)
            + int(summary.get("missing_agent_metric") or 0),
        )
        lines.append(
            "| `{leaderboard}` | `{function}` | {claim_ready} | `{top1}` | {topn} | `{selected}` | {metric_best} | {paper_methods} | {paper_targets} | {categories} |".format(
                leaderboard=task["leaderboard_id"],
                function=task["function"],
                claim_ready=str(task["claim_ready"]).lower(),
                top1=task["top1_tool_id"],
                topn=_fmt_list(task.get("topn_tool_ids") or []),
                selected=task["selected_claim_ready_tool_id"],
                metric_best=_fmt_list(task.get("metric_best_tool_ids") or []),
                paper_methods=_fmt_list(task.get("paper_best_methods") or []),
                paper_targets=paper_targets,
                categories=", ".join(task.get("issue_categories") or []),
            )
        )

    lines.extend(["", "## Per-Task Detail", ""])
    for task in payload.get("tasks") or []:
        lines.append(f"### {task['leaderboard_id']}")
        lines.append(f"- top1 hit metric-best: `{str(task['top1_hit_metric_best']).lower()}`")
        lines.append(
            f"- topN contains metric-best: `{str(task['topn_contains_metric_best']).lower()}`"
        )
        lines.append(f"- selection regret: `{task['selection_regret']}`")
        if task.get("blocked_candidate_tool_ids"):
            lines.append(
                f"- blocked candidates: {_fmt_list(task['blocked_candidate_tool_ids'])}"
            )
        lines.append(f"- categories: `{', '.join(task.get('issue_categories') or [])}`")
        lines.append("")

    lines.extend(["## Policy Recommendations", ""])
    for item in payload.get("policy_recommendations") or []:
        lines.append(f"- {item}")
    return "\n".join(lines).rstrip() + "\n"


def write_representative_selection_error_audit(
    *,
    llm_selection_feedback: dict[str, Any],
    paper_target_gap_report: dict[str, Any],
    claim_gate: dict[str, Any],
    out_json: str | Path,
    out_md: str | Path,
) -> dict[str, Any]:
    """Write JSON and Markdown Representative5 selection-error audit files."""

    payload = build_representative_selection_error_audit(
        llm_selection_feedback=llm_selection_feedback,
        paper_target_gap_report=paper_target_gap_report,
        claim_gate=claim_gate,
    )
    json_path = Path(out_json)
    md_path = Path(out_md)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    md_path.write_text(
        render_representative_selection_error_audit_markdown(payload),
        encoding="utf-8",
    )
    return payload
