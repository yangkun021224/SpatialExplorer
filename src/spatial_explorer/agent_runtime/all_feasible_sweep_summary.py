"""Summarize Representative5 all-feasible sweep outputs.

This module is intentionally read-only with respect to tool outputs. It reads
already completed candidate folders, optional repair batches, and execution
manifests, then produces a compact audit payload for review.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ALL_FEASIBLE_SWEEP_SUMMARY_SCHEMA_VERSION = (
    "agent_runtime_all_feasible_sweep_summary.v1"
)

MANIFEST_NAME = "agent_runtime_all_feasible_sweep_execution_manifest_representative5.v1.json"

NON_METRIC_NUMERIC_KEYS = {
    "benchmark_claim_ready",
    "executes_tools",
    "would_execute",
    "would_score",
    "paper_aligned",
    "not_lr_proxy",
    "not_benchmark_method_output",
}

KNOWN_NO_METRIC_REASONS = {
    ("cell_type_annotation", "celltrek"): (
        "coordinate_mapping_not_spot_label_transfer_accuracy"
    ),
    ("deconvolution", "stdeconvolve"): (
        "reference_free_topics_have_no_shared_named_cell_type_columns"
    ),
    ("cell_communication", "commot_lr_coexpression"): (
        "lr_coexpression_output_has_no_pathway_schema_for_paper_pathway_f1"
    ),
}


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def _read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace").strip()


def _find_arg(argv: list[Any], flag: str) -> str:
    values = [str(item) for item in argv]
    for idx, item in enumerate(values):
        if item == flag and idx + 1 < len(values):
            return values[idx + 1]
    return ""


def _batch_name(manifest_path: Path) -> str:
    try:
        return manifest_path.parents[1].name
    except IndexError:
        return ""


def discover_batch_manifests(batch_root: str | Path) -> list[Path]:
    """Return all batch execution manifests below ``batch_root``."""

    root = Path(batch_root)
    return sorted(root.glob(f"*/inputs/{MANIFEST_NAME}"))


def _iter_manifest_commands(
    manifest_path: Path,
) -> list[dict[str, Any]]:
    payload = _load_json(manifest_path)
    if payload is None:
        return []
    batch = _batch_name(manifest_path)
    attempt_kind = "repair" if batch.endswith("_repair") else "main"
    rows: list[dict[str, Any]] = []
    for task in payload.get("tasks") or []:
        for command in task.get("planned_commands") or []:
            row = dict(command)
            row["manifest_path"] = manifest_path.as_posix()
            row["batch_name"] = batch
            row["attempt_kind"] = attempt_kind
            row["function"] = str(row.get("function") or task.get("function") or "")
            row["leaderboard_id"] = str(
                row.get("leaderboard_id") or task.get("leaderboard_id") or ""
            )
            rows.append(row)
    return rows


def _candidate_key(row: dict[str, Any]) -> tuple[str, str, str, str]:
    return (
        str(row.get("leaderboard_id") or ""),
        str(row.get("function") or ""),
        str(row.get("tool_id") or ""),
        str(row.get("runtime_tool_id") or row.get("tool_id") or ""),
    )


def _numeric_metrics(payload: dict[str, Any] | None) -> dict[str, float]:
    if not payload:
        return {}
    source = payload.get("metrics") if isinstance(payload.get("metrics"), dict) else payload
    metrics: dict[str, float] = {}
    for key, value in source.items():
        if str(key) in NON_METRIC_NUMERIC_KEYS or isinstance(value, bool):
            continue
        if not isinstance(value, (int, float)):
            continue
        metrics[str(key)] = float(value)
    return metrics


def _normalize_metric_name(name: str) -> str:
    return name.strip().replace("-", "_").lower()


def _metric_for_target(metrics: dict[str, float], target_name: str) -> float | None:
    normalized = {_normalize_metric_name(key): value for key, value in metrics.items()}
    aliases = {
        "accuracy": ["accuracy", "median_accuracy"],
        "median_accuracy": ["median_accuracy", "accuracy"],
        "precision": ["precision"],
        "recall": ["recall"],
        "f1": ["f1", "avg_f1"],
        "avg_f1": ["avg_f1", "f1"],
        "kendall": ["kendall"],
        "auprc": ["auprc"],
        "ari": ["ari"],
        "nmi": ["nmi"],
        "pas": ["pas"],
        "chaos": ["chaos"],
        "jsd": ["jsd"],
        "rmse": ["rmse"],
    }
    target = _normalize_metric_name(target_name)
    for key in aliases.get(target, [target]):
        if key in normalized:
            return normalized[key]
    return None


def _compare_target(metric_value: float, target: dict[str, Any]) -> bool | None:
    try:
        paper_best = float(target.get("paper_best_value"))
    except (TypeError, ValueError):
        return None
    direction = str(target.get("direction") or "").lower()
    if direction == "higher":
        return metric_value >= paper_best
    if direction == "lower":
        return metric_value <= paper_best
    return None


def _claim_blockers(metric_payload: dict[str, Any] | None) -> list[str]:
    if not metric_payload:
        return []
    gates = []
    if isinstance(metric_payload.get("metric_claim_gate"), dict):
        gates.append(metric_payload["metric_claim_gate"])
    raw = metric_payload.get("raw_metrics")
    if isinstance(raw, dict) and isinstance(raw.get("claim_gate"), dict):
        gates.append(raw["claim_gate"])
    blockers: list[str] = []
    for gate in gates:
        raw_blockers = gate.get("blockers")
        if isinstance(raw_blockers, list):
            blockers.extend(str(item) for item in raw_blockers)
        elif isinstance(raw_blockers, str):
            blockers.append(raw_blockers)
    return sorted(set(blockers))


def _validation_status(payload: dict[str, Any] | None) -> str:
    if not payload:
        return ""
    return str(payload.get("status") or "")


def _attempt_status(
    *,
    out_dir: Path,
    contract: dict[str, Any] | None,
    metrics: dict[str, Any] | None,
    validation: dict[str, Any] | None,
    returncode: str,
) -> str:
    if metrics is not None:
        return "metrics_available"
    contract_status = str((contract or {}).get("status") or "")
    if contract_status == "passed":
        return "contract_passed_no_metrics"
    if contract_status == "failed":
        return "contract_failed"
    if returncode and returncode != "0":
        return "subprocess_failed"
    if out_dir.exists() or validation is not None or returncode:
        return "incomplete"
    return "not_started"


def _attempt_record(command: dict[str, Any]) -> dict[str, Any]:
    out_dir = Path(str(command.get("out_dir") or ""))
    contract = _load_json(out_dir / "agent_function_result_contract.v1.json")
    metrics_payload = _load_json(out_dir / "metrics.json")
    validation = _load_json(out_dir / "artifact_validation.v1.json")
    returncode = _read_text(out_dir / "executor_subprocess_returncode.txt")
    metrics = _numeric_metrics(metrics_payload)
    contract_status = str((contract or {}).get("status") or "")
    validation_status = _validation_status(validation)
    benchmark_claim_ready: Any = None
    if metrics_payload and "benchmark_claim_ready" in metrics_payload:
        benchmark_claim_ready = metrics_payload.get("benchmark_claim_ready")
    elif contract and "benchmark_claim_ready" in contract:
        benchmark_claim_ready = contract.get("benchmark_claim_ready")
    return {
        "batch_name": str(command.get("batch_name") or ""),
        "attempt_kind": str(command.get("attempt_kind") or ""),
        "manifest_path": str(command.get("manifest_path") or ""),
        "out_dir": out_dir.as_posix(),
        "returncode": returncode,
        "contract_status": contract_status,
        "artifact_validation_status": validation_status,
        "attempt_status": _attempt_status(
            out_dir=out_dir,
            contract=contract,
            metrics=metrics_payload,
            validation=validation,
            returncode=returncode,
        ),
        "metrics_available": bool(metrics_payload),
        "metrics": metrics,
        "benchmark_claim_ready": benchmark_claim_ready,
        "claim_blockers": _claim_blockers(metrics_payload),
        "contract_error": str((contract or {}).get("error") or ""),
    }


def _prefer_effective_attempt(attempts: list[dict[str, Any]]) -> dict[str, Any]:
    def score(attempt: dict[str, Any]) -> tuple[int, int, int, int]:
        return (
            1 if attempt["metrics_available"] else 0,
            1 if attempt["contract_status"] == "passed" else 0,
            1 if attempt["artifact_validation_status"] == "passed" else 0,
            1 if attempt["attempt_kind"] == "repair" else 0,
        )

    return sorted(attempts, key=score, reverse=True)[0]


def _no_metric_reason(
    *,
    command: dict[str, Any],
    effective: dict[str, Any],
) -> str:
    if effective["metrics_available"]:
        return ""
    function = str(command.get("function") or "")
    tool = str(command.get("tool_id") or "")
    known = KNOWN_NO_METRIC_REASONS.get((function, tool))
    if known:
        return known
    if effective["contract_error"]:
        return effective["contract_error"].splitlines()[0][:220]
    if effective["returncode"] and effective["returncode"] != "0":
        return f"subprocess_returncode_{effective['returncode']}"
    if effective["attempt_status"] in {"not_started", "incomplete"}:
        return "running_or_incomplete"
    if effective["contract_status"] == "passed":
        return "contract_passed_but_metric_json_missing"
    return "metric_json_missing"


def _target_comparisons(
    command: dict[str, Any],
    metrics: dict[str, float],
) -> tuple[int, int, list[dict[str, Any]]]:
    compared = 0
    wins = 0
    rows: list[dict[str, Any]] = []
    for target in command.get("metric_targets") or []:
        value = _metric_for_target(metrics, str(target.get("name") or ""))
        if value is None:
            continue
        result = _compare_target(value, target)
        if result is None:
            continue
        compared += 1
        wins += int(result)
        rows.append(
            {
                "target_id": str(target.get("target_id") or ""),
                "metric": str(target.get("name") or ""),
                "direction": str(target.get("direction") or ""),
                "paper_best_method": str(target.get("paper_best_method") or ""),
                "paper_best_value": target.get("paper_best_value"),
                "agent_value": value,
                "paper_target_beaten": bool(result),
            }
        )
    return compared, wins, rows


def build_all_feasible_sweep_summary(
    *,
    batch_root: str | Path,
    manifest_paths: list[str | Path] | None = None,
) -> dict[str, Any]:
    """Build a read-only summary for an all-feasible Representative5 batch."""

    root = Path(batch_root)
    paths = (
        [Path(path) for path in manifest_paths]
        if manifest_paths is not None
        else discover_batch_manifests(root)
    )
    commands_by_key: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    all_commands_by_key: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    attempts_by_key: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    repair_attempt_count = 0
    for manifest_path in paths:
        for command in _iter_manifest_commands(manifest_path):
            key = _candidate_key(command)
            all_commands_by_key.setdefault(key, command)
            attempt = _attempt_record(command)
            attempts_by_key[key].append(attempt)
            if command.get("attempt_kind") == "repair":
                repair_attempt_count += 1
            else:
                commands_by_key.setdefault(key, command)

    rows: list[dict[str, Any]] = []
    row_commands = dict(commands_by_key)
    for key, command in all_commands_by_key.items():
        if key not in row_commands:
            row_commands[key] = command

    for key, command in sorted(
        row_commands.items(),
        key=lambda item: (
            str(item[1].get("function") or ""),
            str(item[1].get("leaderboard_id") or ""),
            int(item[1].get("rank") or 0),
            str(item[1].get("tool_id") or ""),
        ),
    ):
        attempts = attempts_by_key.get(key) or []
        effective = _prefer_effective_attempt(attempts)
        sweep_inclusion = str(command.get("sweep_inclusion") or "")
        raw_benchmark_claim_ready = effective["benchmark_claim_ready"]
        claim_eligible_for_paper = sweep_inclusion == "primary_claim_scoring"
        repair_attempt_not_main_scope = effective["attempt_kind"] == "repair"
        paper_claim_ready = bool(
            claim_eligible_for_paper
            and raw_benchmark_claim_ready is True
            and not repair_attempt_not_main_scope
        )
        claim_blockers = list(effective["claim_blockers"])
        if repair_attempt_not_main_scope:
            claim_blockers.append("repair_attempt_not_main_full_scope")
        claim_blockers = sorted(set(claim_blockers))
        target_count, target_wins, target_rows = _target_comparisons(
            command,
            effective["metrics"],
        )
        rows.append(
            {
                "leaderboard_id": str(command.get("leaderboard_id") or ""),
                "function": str(command.get("function") or ""),
                "rank": int(command.get("rank") or 0),
                "tool_id": str(command.get("tool_id") or ""),
                "runtime_tool_id": str(
                    command.get("runtime_tool_id") or command.get("tool_id") or ""
                ),
                "repair_only": key not in commands_by_key,
                "sweep_inclusion": sweep_inclusion,
                "runner_script": str(command.get("runner_script") or ""),
                "attempt_count": len(attempts),
                "attempt_sources": [attempt["batch_name"] for attempt in attempts],
                "effective_attempt_source": effective["batch_name"],
                "effective_attempt_kind": effective["attempt_kind"],
                "effective_out_dir": effective["out_dir"],
                "returncode": effective["returncode"],
                "attempt_status": effective["attempt_status"],
                "contract_status": effective["contract_status"],
                "artifact_validation_status": effective["artifact_validation_status"],
                "metrics_available": effective["metrics_available"],
                "metrics": effective["metrics"],
                "raw_benchmark_claim_ready": raw_benchmark_claim_ready,
                "claim_eligible_for_paper": claim_eligible_for_paper,
                "paper_claim_ready": paper_claim_ready,
                "benchmark_claim_ready": paper_claim_ready,
                "claim_blockers": claim_blockers,
                "no_metric_reason": _no_metric_reason(
                    command=command,
                    effective=effective,
                ),
                "paper_target_compared_count": target_count,
                "paper_target_win_count": target_wins,
                "paper_target_comparisons": target_rows,
                "executes_tools": False,
                "would_execute": False,
                "would_score": False,
            }
        )

    function_rows: list[dict[str, Any]] = []
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[(row["function"], row["leaderboard_id"])].append(row)
    for (function, leaderboard_id), items in sorted(grouped.items()):
        function_rows.append(
            {
                "function": function,
                "leaderboard_id": leaderboard_id,
                "planned_command_count": len(items),
                "metrics_available_count": sum(
                    1 for item in items if item["metrics_available"]
                ),
                "contract_passed_count": sum(
                    1 for item in items if item["contract_status"] == "passed"
                ),
                "artifact_validation_passed_count": sum(
                    1
                    for item in items
                    if item["artifact_validation_status"] == "passed"
                ),
                "benchmark_claim_ready_count": sum(
                    1 for item in items if item["paper_claim_ready"] is True
                ),
                "raw_benchmark_claim_ready_count": sum(
                    1
                    for item in items
                    if item["raw_benchmark_claim_ready"] is True
                ),
                "primary_command_count": sum(
                    1
                    for item in items
                    if item["sweep_inclusion"] == "primary_claim_scoring"
                ),
                "secondary_command_count": sum(
                    1
                    for item in items
                    if item["sweep_inclusion"]
                    == "secondary_route_or_retained_metric"
                ),
                "paper_target_compared_count": sum(
                    int(item["paper_target_compared_count"]) for item in items
                ),
                "paper_target_win_count": sum(
                    int(item["paper_target_win_count"]) for item in items
                ),
            }
        )

    status_counts = Counter(str(row["attempt_status"]) for row in rows)
    return {
        "schema_version": ALL_FEASIBLE_SWEEP_SUMMARY_SCHEMA_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "batch_root": root.as_posix(),
        "manifest_paths": [path.as_posix() for path in paths],
        "main_command_count": len(commands_by_key),
        "candidate_row_count": len(rows),
        "extra_repair_only_count": len(rows) - len(commands_by_key),
        "repair_attempt_count": repair_attempt_count,
        "metrics_available_count": sum(1 for row in rows if row["metrics_available"]),
        "missing_metrics_count": sum(1 for row in rows if not row["metrics_available"]),
        "benchmark_claim_ready_count": sum(
            1 for row in rows if row["paper_claim_ready"] is True
        ),
        "raw_benchmark_claim_ready_count": sum(
            1 for row in rows if row["raw_benchmark_claim_ready"] is True
        ),
        "primary_command_count": sum(
            1 for row in rows if row["sweep_inclusion"] == "primary_claim_scoring"
        ),
        "secondary_command_count": sum(
            1
            for row in rows
            if row["sweep_inclusion"] == "secondary_route_or_retained_metric"
        ),
        "paper_target_compared_count": sum(
            int(row["paper_target_compared_count"]) for row in rows
        ),
        "paper_target_win_count": sum(int(row["paper_target_win_count"]) for row in rows),
        "attempt_status_counts": dict(sorted(status_counts.items())),
        "functions": function_rows,
        "candidates": rows,
        "claim_boundary_note": (
            "paper_claim_ready requires primary_claim_scoring, a true raw "
            "benchmark_claim_ready gate, and a main full-scope attempt. Secondary "
            "route/retained metrics and repair attempts are kept out of "
            "paper-claim counts. paper_target_win_count is post-run evaluation only."
        ),
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }


def _format_metric_value(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value)


def _metrics_text(metrics: dict[str, Any]) -> str:
    if not metrics:
        return ""
    parts = []
    for key in sorted(metrics):
        value = metrics[key]
        if key.startswith("n_") or key.endswith("_count"):
            continue
        parts.append(f"{key}={_format_metric_value(value)}")
    return ", ".join(parts)


def render_all_feasible_sweep_summary_markdown(payload: dict[str, Any]) -> str:
    """Render a compact markdown report for review."""

    lines = [
        "# Representative5 All-Feasible Sweep Summary",
        "",
        f"- schema: `{payload['schema_version']}`",
        f"- batch root: `{payload['batch_root']}`",
        f"- main commands: `{payload['main_command_count']}`",
        f"- candidate rows including repair-only: `{payload['candidate_row_count']}`",
        f"- extra repair-only rows: `{payload['extra_repair_only_count']}`",
        f"- repair attempts: `{payload['repair_attempt_count']}`",
        "- metrics available: "
        f"`{payload['metrics_available_count']}/{payload['candidate_row_count']}`",
        "- paper claim-ready: "
        f"`{payload['benchmark_claim_ready_count']}/{payload['candidate_row_count']}`",
        "- raw benchmark gate true: "
        f"`{payload['raw_benchmark_claim_ready_count']}/{payload['candidate_row_count']}`",
        "- paper target wins: "
        f"`{payload['paper_target_win_count']}/{payload['paper_target_compared_count']}`",
        f"- attempt status counts: `{payload['attempt_status_counts']}`",
        "- claim boundary: "
        "`paper_claim_ready` requires `primary_claim_scoring` plus a true raw gate; "
        "target wins are post-run evaluation only.",
        "",
        "## Function Summary",
        "",
        "| function | leaderboard | planned | metrics | validation passed | paper claim-ready | paper wins |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in payload.get("functions") or []:
        lines.append(
            "| `{function}` | `{leaderboard}` | {planned} | {metrics} | {validation} | {claim} | {wins}/{compared} |".format(
                function=row["function"],
                leaderboard=row["leaderboard_id"],
                planned=row["planned_command_count"],
                metrics=row["metrics_available_count"],
                validation=row["artifact_validation_passed_count"],
                claim=row["benchmark_claim_ready_count"],
                wins=row["paper_target_win_count"],
                compared=row["paper_target_compared_count"],
            )
        )

    lines.extend(
        [
            "",
            "## Candidate Results",
            "",
            "| function | tool | tier | status | metrics | paper claim-ready | paper wins | attempt | no-metric / claim blockers |",
            "|---|---|---|---|---|---:|---:|---|---|",
        ]
    )
    for row in payload.get("candidates") or []:
        blockers = ", ".join(row.get("claim_blockers") or [])
        note = str(row.get("no_metric_reason") or blockers)
        if blockers and row.get("no_metric_reason"):
            note = f"{row['no_metric_reason']}; blockers={blockers}"
        if row.get("repair_only"):
            note = (f"{note}; " if note else "") + "repair_only_not_in_main_60_manifest"
        if (
            row.get("raw_benchmark_claim_ready") is True
            and not row.get("claim_eligible_for_paper")
        ):
            note = (
                f"{note}; " if note else ""
            ) + "secondary_route_or_retained_metric_not_paper_claim"
        lines.append(
            "| `{function}` | `{tool}` | `{tier}` | `{status}` | {metrics} | {claim} | {wins}/{compared} | `{attempt}` | {note} |".format(
                function=row["function"],
                tool=row["tool_id"],
                tier=row["sweep_inclusion"],
                status=row["attempt_status"],
                metrics=_metrics_text(row.get("metrics") or {}),
                claim=str(row.get("paper_claim_ready")).lower(),
                wins=row["paper_target_win_count"],
                compared=row["paper_target_compared_count"],
                attempt=row["effective_attempt_source"],
                note=note,
            )
        )
    return "\n".join(lines) + "\n"
