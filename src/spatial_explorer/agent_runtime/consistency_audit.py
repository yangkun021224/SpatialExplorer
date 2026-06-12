"""Cross-artifact consistency audit for no-execution Agent runtime plans."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


CONSISTENCY_AUDIT_SCHEMA_VERSION = "agent_runtime_consistency_audit.v1"
ARTIFACT_LAYERS = (
    "selection",
    "dry_run",
    "readiness",
    "execution",
    "scoring_gate",
    "scorer_preflight",
)
EXPECTED_SCHEMAS = {
    "selection": "agent_runtime_selection_report.v1",
    "dry_run": "agent_runtime_dry_run_plan.v1",
    "readiness": "agent_runtime_readiness_report.v1",
    "execution": "agent_runtime_execution_manifest.v1",
    "scoring_gate": "agent_runtime_scoring_arbitration_gate.v1",
    "scorer_preflight": "agent_runtime_scorer_preflight.v1",
}
OPTIONAL_EXPECTED_SCHEMAS = {
    "hybrid_policy_spec": "agent_runtime_selection_hybrid_policy_spec.v1",
}


@dataclass(frozen=True)
class ConsistencyIssue:
    issue_type: str
    severity: str
    detail: str
    layer: str = ""

    def __post_init__(self) -> None:
        if not self.issue_type:
            raise ValueError("ConsistencyIssue.issue_type is required")
        if self.severity not in {"error", "warning"}:
            raise ValueError("ConsistencyIssue.severity must be error or warning")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TaskConsistencyAudit:
    leaderboard_id: str
    function: str
    status: str
    candidate_count: int
    layer_presence: dict[str, bool]
    layer_statuses: dict[str, str]
    layer_candidate_counts: dict[str, int]
    issues: list[ConsistencyIssue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "status": self.status,
            "candidate_count": self.candidate_count,
            "layer_presence": dict(self.layer_presence),
            "layer_statuses": dict(self.layer_statuses),
            "layer_candidate_counts": dict(self.layer_candidate_counts),
            "issues": [issue.to_dict() for issue in self.issues],
        }


@dataclass(frozen=True)
class AgentRuntimeConsistencyAudit:
    tasks: list[TaskConsistencyAudit]
    source_paths: dict[str, str] = field(default_factory=dict)
    global_issues: list[ConsistencyIssue] = field(default_factory=list)
    would_execute: bool = False
    would_score: bool = False
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if self.would_execute or self.would_score or self.executes_tools:
            raise ValueError("AgentRuntimeConsistencyAudit must remain non-executable")

    @property
    def audit_status(self) -> str:
        if any(issue.severity == "error" for issue in self.global_issues):
            return "failed"
        for task in self.tasks:
            if any(issue.severity == "error" for issue in task.issues):
                return "failed"
        return "passed"

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.status] = counts.get(task.status, 0) + 1
        return dict(sorted(counts.items()))

    def issue_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for issue in self.global_issues:
            counts[issue.issue_type] = counts.get(issue.issue_type, 0) + 1
        for task in self.tasks:
            for issue in task.issues:
                counts[issue.issue_type] = counts.get(issue.issue_type, 0) + 1
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": CONSISTENCY_AUDIT_SCHEMA_VERSION,
            "audit_status": self.audit_status,
            "source_paths": dict(self.source_paths),
            "task_count": len(self.tasks),
            "status_counts": self.status_counts(),
            "issue_counts": self.issue_counts(),
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "executes_tools": self.executes_tools,
            "global_issues": [issue.to_dict() for issue in self.global_issues],
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _status_for_layer(layer: str, task: dict[str, Any]) -> str:
    if layer in {"selection", "dry_run"}:
        return str(task.get("fresh_execution_status") or "")
    if layer == "readiness":
        status = str(task.get("readiness_status") or "")
        return "planned" if status == "ready_for_execution_planning" else status
    if layer == "execution":
        return str(task.get("manifest_status") or "")
    if layer == "scoring_gate":
        return str(task.get("gate_status") or "")
    if layer == "scorer_preflight":
        return str(task.get("support_status") or "")
    raise ValueError(f"unknown artifact layer: {layer!r}")


def _candidate_count_for_layer(layer: str, task: dict[str, Any]) -> int:
    if layer in {"selection", "dry_run"}:
        return len(task.get("candidate_tools") or [])
    if layer == "readiness":
        return -1
    if layer == "execution":
        return int(task.get("candidate_count") or len(task.get("planned_commands") or []))
    if layer == "scoring_gate":
        return int(task.get("candidate_count") or len(task.get("scoring_candidates") or []))
    if layer == "scorer_preflight":
        return -1
    raise ValueError(f"unknown artifact layer: {layer!r}")


def _tasks_by_id(artifact: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in artifact.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _execution_flags(payload: dict[str, Any]) -> list[str]:
    flags: list[str] = []
    if payload.get("executes_tools") is True:
        flags.append("executes_tools")
    if payload.get("would_execute") is True:
        flags.append("would_execute")
    if payload.get("would_score") is True:
        flags.append("would_score")
    if payload.get("would_update_selection") is True:
        flags.append("would_update_selection")
    return flags


def _missing_runtime_tool_id_issues(
    *,
    leaderboard_id: str,
    layer: str,
    row: dict[str, Any],
    statuses: dict[str, str],
) -> list[ConsistencyIssue]:
    if statuses.get(layer) != "planned":
        return []
    collection_key = {
        "execution": "planned_commands",
        "scoring_gate": "scoring_candidates",
    }.get(layer)
    if collection_key is None:
        return []
    issues: list[ConsistencyIssue] = []
    for item in row.get(collection_key) or []:
        tool_id = str(item.get("tool_id") or "")
        runtime_tool = str(item.get("runtime_tool_id") or "")
        if not runtime_tool:
            issues.append(
                ConsistencyIssue(
                    issue_type="missing_runtime_tool_id",
                    severity="error",
                    layer=layer,
                    detail=(
                        f"{leaderboard_id} {layer} item "
                        f"{item.get('command_id') or item.get('source_command_id') or tool_id!r} "
                        "is missing runtime_tool_id"
                    ),
                )
            )
    return issues


def _declared_candidate_count_issues(
    *,
    leaderboard_id: str,
    layer: str,
    row: dict[str, Any],
    statuses: dict[str, str],
) -> list[ConsistencyIssue]:
    if statuses.get(layer) != "planned":
        return []
    collection_key = {
        "execution": "planned_commands",
        "scoring_gate": "scoring_candidates",
    }.get(layer)
    if collection_key is None:
        return []
    if "candidate_count" not in row:
        return []
    declared = int(row.get("candidate_count") or 0)
    actual = len(row.get(collection_key) or [])
    if declared == actual:
        return []
    return [
        ConsistencyIssue(
            issue_type="declared_candidate_count_mismatch",
            severity="error",
            layer=layer,
            detail=(
                f"{leaderboard_id} {layer} declares candidate_count={declared} "
                f"but has {actual} {collection_key}"
            ),
        )
    ]


def _candidate_signatures(layer: str, row: dict[str, Any]) -> list[tuple[int, str, str]]:
    collection_key = {
        "selection": "candidate_tools",
        "dry_run": "candidate_tools",
        "execution": "planned_commands",
        "scoring_gate": "scoring_candidates",
    }.get(layer)
    if collection_key is None:
        return []
    signatures: list[tuple[int, str, str]] = []
    for item in row.get(collection_key) or []:
        signatures.append(
            (
                int(item.get("rank") or 0),
                str(item.get("tool_id") or ""),
                str(item.get("runtime_tool_id") or ""),
            )
        )
    return signatures


def _candidate_identity_issues(
    *,
    leaderboard_id: str,
    rows: dict[str, dict[str, Any]],
    statuses: dict[str, str],
) -> list[ConsistencyIssue]:
    layers = ("selection", "dry_run", "execution", "scoring_gate")
    comparable = {
        layer: _candidate_signatures(layer, rows[layer])
        for layer in layers
        if layer in rows
        and statuses.get(layer) == "planned"
        and _candidate_signatures(layer, rows[layer])
    }
    if len(comparable) < 2:
        return []
    expected = comparable.get("dry_run") or comparable.get("selection") or next(
        iter(comparable.values())
    )
    issues: list[ConsistencyIssue] = []
    for layer, signatures in comparable.items():
        if signatures == expected:
            continue
        issues.append(
            ConsistencyIssue(
                issue_type="candidate_identity_mismatch",
                severity="error",
                layer=layer,
                detail=(
                    f"{leaderboard_id} {layer} candidate signatures differ from "
                    f"selection/dry_run planned reference: {signatures} != {expected}"
                ),
            )
        )
    return issues


def _global_issues(artifacts: dict[str, dict[str, Any]]) -> list[ConsistencyIssue]:
    issues: list[ConsistencyIssue] = []
    for layer in ARTIFACT_LAYERS:
        artifact = artifacts.get(layer)
        if artifact is None:
            issues.append(
                ConsistencyIssue(
                    issue_type="missing_artifact",
                    severity="error",
                    layer=layer,
                    detail=f"Missing required runtime artifact layer: {layer}",
                )
            )
            continue
        expected_schema = EXPECTED_SCHEMAS[layer]
        if artifact.get("schema_version") != expected_schema:
            issues.append(
                ConsistencyIssue(
                    issue_type="schema_mismatch",
                    severity="error",
                    layer=layer,
                    detail=f"Expected {expected_schema}, got {artifact.get('schema_version')!r}",
                )
            )
        for flag in _execution_flags(artifact):
            issues.append(
                ConsistencyIssue(
                    issue_type="execution_flag_violation",
                    severity="error",
                    layer=layer,
                    detail=f"{layer} top-level {flag}=true",
                )
            )
    for layer, expected_schema in OPTIONAL_EXPECTED_SCHEMAS.items():
        artifact = artifacts.get(layer)
        if artifact is None:
            continue
        if artifact.get("schema_version") != expected_schema:
            issues.append(
                ConsistencyIssue(
                    issue_type="schema_mismatch",
                    severity="error",
                    layer=layer,
                    detail=f"Expected {expected_schema}, got {artifact.get('schema_version')!r}",
                )
            )
        for flag in _execution_flags(artifact):
            issues.append(
                ConsistencyIssue(
                    issue_type="execution_flag_violation",
                    severity="error",
                    layer=layer,
                    detail=f"{layer} top-level {flag}=true",
                )
            )
    issues.extend(_selection_guard_issues(artifacts))
    return issues


def _selection_guard_issues(artifacts: dict[str, dict[str, Any]]) -> list[ConsistencyIssue]:
    selection = artifacts.get("selection") or {}
    policy_spec = artifacts.get("hybrid_policy_spec")
    guard = dict(selection.get("selection_rebuild_guard") or {})
    issues: list[ConsistencyIssue] = []

    selector_mode = str(selection.get("selector_mode") or "")
    if selector_mode != "retained_static_prior":
        issues.append(
            ConsistencyIssue(
                issue_type="selector_mode_not_retained_static",
                severity="error",
                layer="selection",
                detail=f"selection selector_mode={selector_mode!r} is not retained_static_prior",
            )
        )

    if not guard:
        issues.append(
            ConsistencyIssue(
                issue_type="missing_selection_rebuild_guard",
                severity="error",
                layer="selection",
                detail="selection report is missing selection_rebuild_guard",
            )
        )
        return issues

    if policy_spec is None:
        return issues

    spec_status = str(policy_spec.get("spec_status") or "")
    spec_activation_allowed = bool(policy_spec.get("activation_allowed") is True)
    spec_update_policy = dict(policy_spec.get("selection_report_update_policy") or {})
    spec_allows_rebuild = bool(
        spec_activation_allowed
        and spec_update_policy.get("rebuild_selection_report_allowed") is True
    )
    expected = {
        "hybrid_policy_spec_status": spec_status,
        "hybrid_activation_allowed": spec_activation_allowed,
        "hybrid_policy_spec_allows_rebuild": spec_allows_rebuild,
        "hybrid_selection_report_rebuild_allowed": False,
    }
    for key, expected_value in expected.items():
        if guard.get(key) == expected_value:
            continue
        issues.append(
            ConsistencyIssue(
                issue_type="selection_rebuild_guard_mismatch",
                severity="error",
                layer="selection",
                detail=(
                    f"selection_rebuild_guard[{key}]={guard.get(key)!r} "
                    f"does not match policy spec value {expected_value!r}"
                ),
            )
        )
    if guard.get("hybrid_selection_report_builder_available") is not False:
        issues.append(
            ConsistencyIssue(
                issue_type="selection_rebuild_guard_mismatch",
                severity="error",
                layer="selection",
                detail=(
                    "selection_rebuild_guard must record "
                    "hybrid_selection_report_builder_available=false until the "
                    "hybrid report builder is implemented"
                ),
            )
        )
    return issues


def _task_issues(
    *,
    leaderboard_id: str,
    rows: dict[str, dict[str, Any]],
    statuses: dict[str, str],
    candidate_counts: dict[str, int],
) -> list[ConsistencyIssue]:
    issues: list[ConsistencyIssue] = []
    for layer in ARTIFACT_LAYERS:
        if layer not in rows:
            issues.append(
                ConsistencyIssue(
                    issue_type="missing_task",
                    severity="error",
                    layer=layer,
                    detail=f"{leaderboard_id} missing from {layer}",
                )
            )
            continue
        for flag in _execution_flags(rows[layer]):
            issues.append(
                ConsistencyIssue(
                    issue_type="execution_flag_violation",
                    severity="error",
                    layer=layer,
                    detail=f"{leaderboard_id} {layer} has {flag}=true",
                )
            )
    comparable_statuses = {
        layer: status
        for layer, status in statuses.items()
        if layer in rows and status and layer != "scorer_preflight"
    }
    expected_runner_adapter_transition = (
        comparable_statuses.get("selection") == "planned"
        and comparable_statuses.get("dry_run") == "planned"
        and comparable_statuses.get("readiness") == "planned"
        and comparable_statuses.get("execution") == "needs_runner_adapter"
        and comparable_statuses.get("scoring_gate") == "needs_runner_adapter"
    )
    if len(set(comparable_statuses.values())) > 1 and not expected_runner_adapter_transition:
        issues.append(
            ConsistencyIssue(
                issue_type="status_mismatch",
                severity="error",
                detail=f"Layer statuses disagree: {comparable_statuses}",
            )
        )

    comparable_counts = {
        layer: count
        for layer, count in candidate_counts.items()
        if count >= 0 and statuses.get(layer) not in {"blocked", "needs_runner_adapter"}
    }
    if len(set(comparable_counts.values())) > 1:
        issues.append(
            ConsistencyIssue(
                issue_type="candidate_count_mismatch",
                severity="error",
                detail=f"Layer candidate counts disagree: {comparable_counts}",
            )
        )
    scorer = rows.get("scorer_preflight")
    if scorer is not None and str(scorer.get("support_status") or "") != "supported":
        issues.append(
            ConsistencyIssue(
                issue_type="unsupported_metric",
                severity="warning",
                layer="scorer_preflight",
                detail=(
                    f"{leaderboard_id} has "
                    f"{int(scorer.get('unsupported_metric_count') or 0)} unsupported metric targets"
                ),
            )
        )
    for layer in ("execution", "scoring_gate"):
        row = rows.get(layer)
        if row is not None:
            issues.extend(
                _missing_runtime_tool_id_issues(
                    leaderboard_id=leaderboard_id,
                    layer=layer,
                    row=row,
                    statuses=statuses,
                )
            )
            issues.extend(
                _declared_candidate_count_issues(
                    leaderboard_id=leaderboard_id,
                    layer=layer,
                    row=row,
                    statuses=statuses,
                )
            )
    issues.extend(
        _candidate_identity_issues(
            leaderboard_id=leaderboard_id,
            rows=rows,
            statuses=statuses,
        )
    )
    return issues


def _task_audit(leaderboard_id: str, artifacts_by_layer: dict[str, dict[str, dict[str, Any]]]) -> TaskConsistencyAudit:
    rows = {
        layer: tasks[leaderboard_id]
        for layer, tasks in artifacts_by_layer.items()
        if leaderboard_id in tasks
    }
    layer_presence = {layer: layer in rows for layer in ARTIFACT_LAYERS}
    statuses = {
        layer: _status_for_layer(layer, row)
        for layer, row in rows.items()
    }
    candidate_counts = {
        layer: _candidate_count_for_layer(layer, row)
        for layer, row in rows.items()
    }
    function = ""
    for layer in ARTIFACT_LAYERS:
        if layer in rows:
            function = str(rows[layer].get("function") or "")
            break
    status = statuses.get("execution") or statuses.get("dry_run") or statuses.get("selection") or ""
    candidate_count = (
        candidate_counts.get("execution")
        if "execution" in candidate_counts
        else candidate_counts.get("dry_run", 0)
    )
    return TaskConsistencyAudit(
        leaderboard_id=leaderboard_id,
        function=function,
        status=status,
        candidate_count=int(candidate_count or 0),
        layer_presence=layer_presence,
        layer_statuses=statuses,
        layer_candidate_counts=candidate_counts,
        issues=_task_issues(
            leaderboard_id=leaderboard_id,
            rows=rows,
            statuses=statuses,
            candidate_counts=candidate_counts,
        ),
    )


def build_runtime_consistency_audit(
    artifacts: dict[str, dict[str, Any]],
    *,
    source_paths: dict[str, str] | None = None,
) -> AgentRuntimeConsistencyAudit:
    """Audit runtime planning artifacts without running tools or scoring."""

    global_issues = _global_issues(artifacts)
    artifacts_by_layer = {
        layer: _tasks_by_id(artifact)
        for layer, artifact in artifacts.items()
        if layer in ARTIFACT_LAYERS
    }
    leaderboard_ids: set[str] = set()
    for tasks in artifacts_by_layer.values():
        leaderboard_ids.update(tasks)
    task_audits = [
        _task_audit(leaderboard_id, artifacts_by_layer)
        for leaderboard_id in sorted(leaderboard_ids)
    ]
    return AgentRuntimeConsistencyAudit(
        tasks=task_audits,
        source_paths=dict(source_paths or {}),
        global_issues=global_issues,
    )
