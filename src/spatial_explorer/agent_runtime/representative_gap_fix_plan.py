"""Fix-priority plan for representative real-run paper target gaps."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


REPRESENTATIVE_GAP_FIX_PLAN_SCHEMA_VERSION = "agent_runtime_representative_gap_fix_plan.v1"


def _tasks_by_id(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in payload.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _claim_gate_blockers(status_task: dict[str, Any]) -> list[str]:
    blockers = [str(item) for item in status_task.get("claim_blockers") or []]
    gate = status_task.get("selected_metric_claim_gate") or {}
    if isinstance(gate, dict):
        blockers.extend(str(item) for item in gate.get("blockers") or [])
    return list(dict.fromkeys(blockers))


def _paper_best_methods(gap_task: dict[str, Any]) -> list[str]:
    methods: list[str] = []
    for comparison in gap_task.get("target_comparisons") or []:
        method = str(comparison.get("paper_best_method") or "").strip()
        if method and method not in methods:
            methods.append(method)
    return methods


def _largest_abs_gap(gap_task: dict[str, Any]) -> float | None:
    values = []
    for comparison in gap_task.get("target_comparisons") or []:
        value = comparison.get("gap_to_paper_best")
        try:
            values.append(abs(float(value)))
        except (TypeError, ValueError):
            continue
    return max(values) if values else None


def _classification(
    *,
    function: str,
    blockers: list[str],
    paper_methods: list[str],
    claim_ready: bool,
) -> tuple[str, str, list[str]]:
    if "svg_truth_scope_incomplete" in blockers:
        return (
            "scope_and_missing_paper_best_adapter",
            "P0",
            [
                "Rerun SVG candidates at full truth scope (1050 genes for this dataset) before paper-exact claims.",
                "Implement or wire GPcounts/SpatialDE2 adapters because the paper-best targets come from " + ", ".join(paper_methods) + ".",
                "Keep partial-scope SVG metrics usable for ranking only; do not mark them claim-ready.",
            ],
        )
    if "deconvolution_ordinal_row_alignment_fallback" in blockers:
        return (
            "non_paper_exact_alignment",
            "P0",
            [
                "Preserve or reconstruct prediction row IDs as original Rect_index values, not only ordinal row positions.",
                "Rerun deconvolution scoring after explicit Rect_index to truth spot mapping is available.",
                "Treat ordinal row-order scoring as diagnostic ranking evidence, not paper-exact leaderboard evidence.",
            ],
        )
    if function == "cell_communication":
        return (
            "missing_paper_aligned_cci_prediction_schema",
            "P0",
            [
                "Produce pathway-level paper-aligned CCI predictions with paper_aligned=true and dataset/method metadata.",
                "Do not convert LR coexpression route evidence into F1 claims without verified pathway truth mapping.",
                "Rerun SpaCCI/CellPhoneDB/SpatialDM/COMMOT only after the prediction schema can satisfy the claim gate.",
            ],
        )
    if claim_ready:
        return (
            "metric_gap_after_claim_ready_run",
            "P1",
            [
                "Use the current result as a valid baseline and optimize runner parameters or candidate set.",
                "Prioritize paper-best or near-paper-best methods named in the retained targets: " + ", ".join(paper_methods) + ".",
                "Rerun the representative leaderboard only after the changed runner/config is recorded in the manifest.",
            ],
        )
    return (
        "claim_gate_blocked",
        "P1",
        [
            "Resolve claim blockers before using the metric as paper-comparable evidence.",
            "Regenerate postrun status and paper gap reports after the scorer or runner fix.",
        ],
    )


def build_representative_gap_fix_plan(
    *,
    status_report: dict[str, Any],
    paper_gap_report: dict[str, Any],
) -> dict[str, Any]:
    """Classify representative real-run gaps into actionable fix priorities."""

    if status_report.get("schema_version") != "agent_runtime_representative_topn_status_report.v1":
        raise ValueError("expected agent_runtime_representative_topn_status_report.v1")
    if paper_gap_report.get("schema_version") != "agent_runtime_paper_target_gap_report.v1":
        raise ValueError("expected agent_runtime_paper_target_gap_report.v1")

    status_by_id = _tasks_by_id(status_report)
    tasks: list[dict[str, Any]] = []
    for gap_task in paper_gap_report.get("tasks") or []:
        leaderboard_id = str(gap_task.get("leaderboard_id") or "")
        status_task = status_by_id.get(leaderboard_id, {})
        function = str(gap_task.get("function") or status_task.get("function") or "")
        claim_ready = bool(status_task.get("claim_ready"))
        blockers = _claim_gate_blockers(status_task)
        paper_methods = _paper_best_methods(gap_task)
        root_cause, priority, next_actions = _classification(
            function=function,
            blockers=blockers,
            paper_methods=paper_methods,
            claim_ready=claim_ready,
        )
        tasks.append(
            {
                "leaderboard_id": leaderboard_id,
                "function": function,
                "selected_tool_id": str(
                    gap_task.get("selected_tool_id")
                    or status_task.get("selected_tool_id")
                    or ""
                ),
                "claim_ready": claim_ready,
                "claim_blockers": blockers,
                "root_cause_class": root_cause,
                "priority": priority,
                "paper_best_methods": paper_methods,
                "largest_abs_gap_to_paper_best": _largest_abs_gap(gap_task),
                "target_summary": dict(gap_task.get("target_summary") or {}),
                "next_actions": next_actions,
            }
        )
    priority_order = {"P0": 0, "P1": 1, "P2": 2}
    tasks.sort(
        key=lambda task: (
            priority_order.get(str(task.get("priority") or ""), 99),
            str(task.get("leaderboard_id") or ""),
        )
    )
    return {
        "schema_version": REPRESENTATIVE_GAP_FIX_PLAN_SCHEMA_VERSION,
        "task_count": len(tasks),
        "priority_counts": {
            priority: sum(1 for task in tasks if task["priority"] == priority)
            for priority in sorted({str(task["priority"]) for task in tasks})
        },
        "tasks": tasks,
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }


def render_representative_gap_fix_plan_markdown(payload: dict[str, Any]) -> str:
    """Render a compact review report for the next representative rerun."""

    lines = [
        "# Representative Gap Fix Plan",
        "",
        f"- schema: `{payload['schema_version']}`",
        f"- tasks: `{payload['task_count']}`",
        f"- priority counts: `{payload['priority_counts']}`",
        "",
        "| leaderboard | function | priority | root cause | claim-ready | blockers | next action |",
        "|---|---|---|---|---:|---|---|",
    ]
    for task in payload.get("tasks") or []:
        first_action = (task.get("next_actions") or [""])[0]
        lines.append(
            "| `{leaderboard}` | `{function}` | {priority} | `{root}` | {claim_ready} | {blockers} | {action} |".format(
                leaderboard=task["leaderboard_id"],
                function=task["function"],
                priority=task["priority"],
                root=task["root_cause_class"],
                claim_ready=str(task["claim_ready"]).lower(),
                blockers=", ".join(task.get("claim_blockers") or []),
                action=first_action,
            )
        )
    lines.extend(["", "## Actions", ""])
    for task in payload.get("tasks") or []:
        lines.append(f"### {task['leaderboard_id']}")
        for action in task.get("next_actions") or []:
            lines.append(f"- {action}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write_representative_gap_fix_plan(
    *,
    status_report: dict[str, Any],
    paper_gap_report: dict[str, Any],
    out_json: str | Path,
    out_md: str | Path,
) -> dict[str, Any]:
    """Write JSON and Markdown fix-priority reports."""

    payload = build_representative_gap_fix_plan(
        status_report=status_report,
        paper_gap_report=paper_gap_report,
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
        render_representative_gap_fix_plan_markdown(payload),
        encoding="utf-8",
    )
    return payload
