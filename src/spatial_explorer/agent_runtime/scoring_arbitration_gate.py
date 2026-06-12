"""No-execution scoring and arbitration gate for future leaderboard runs."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.runtime_tool_ids import runtime_tool_id


SCORING_GATE_SCHEMA_VERSION = "agent_runtime_scoring_arbitration_gate.v1"
DEFAULT_EXECUTION_MANIFEST_PATH = (
    "docs/leaderboard10_20260609/agent_runtime_execution_manifest.v1.json"
)

SCORER_REGISTRY: dict[str, dict[str, str]] = {
    "spatial_domain_detection": {
        "scorer_id": "sdd_paper_metric_scorer",
        "description": "Scores domain labels against paper-aligned SDD targets.",
    },
    "spatial_variable_genes": {
        "scorer_id": "svg_paper_metric_scorer",
        "description": "Scores ranked SVG tables against paper Kendall/auPRC targets.",
    },
    "cell_type_annotation": {
        "scorer_id": "cell_type_accuracy_scorer",
        "description": "Scores cell-type labels against paper-aligned accuracy targets.",
    },
    "deconvolution": {
        "scorer_id": "deconvolution_jsd_rmse_scorer",
        "description": "Scores composition matrices against JSD/RMSE targets.",
    },
    "cell_communication": {
        "scorer_id": "cci_f1_precision_recall_scorer",
        "description": "Scores CCI predictions against F1/precision/recall targets.",
    },
}


@dataclass(frozen=True)
class MetricScoringSpec:
    scorer_id: str
    function: str
    metric_targets: list[dict[str, Any]] = field(default_factory=list)
    metric_priority_order: list[str] = field(default_factory=list)
    metric_name_priority_order: list[str] = field(default_factory=list)
    metric_name_by_target_id: dict[str, str] = field(default_factory=dict)
    direction_by_metric: dict[str, str] = field(default_factory=dict)
    description: str = ""
    would_score: bool = False
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if not self.scorer_id:
            raise ValueError("MetricScoringSpec.scorer_id is required")
        if self.would_score:
            raise ValueError("Scoring gate may not mark scorers as runnable")
        if self.executes_tools:
            raise ValueError("Scoring gate may not execute tools")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ScoringCandidate:
    source_command_id: str
    tool_id: str
    runtime_tool_id: str
    rank: int
    source_out_dir: str
    expected_metric_json: str
    expected_contract_json: str
    expected_artifact_validation_json: str
    required_validators: list[dict[str, Any]]
    metric_targets: list[dict[str, Any]]
    expected_artifacts: list[dict[str, Any]]
    would_execute: bool = False
    would_score: bool = False
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if not self.source_command_id:
            raise ValueError("ScoringCandidate.source_command_id is required")
        if not self.tool_id:
            raise ValueError("ScoringCandidate.tool_id is required")
        if not self.runtime_tool_id:
            raise ValueError("ScoringCandidate.runtime_tool_id is required")
        if int(self.rank) < 1:
            raise ValueError("ScoringCandidate.rank must be >= 1")
        if self.would_execute or self.would_score or self.executes_tools:
            raise ValueError("ScoringCandidate must remain non-executable")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ArbitrationRule:
    strategy: str = "best_validated_top_n_candidate"
    candidate_scope: str = "planned_top_n_tools"
    required_evidence: list[str] = field(default_factory=list)
    metric_priority_order: list[str] = field(default_factory=list)
    direction_by_metric: dict[str, str] = field(default_factory=dict)
    tie_breakers: list[str] = field(
        default_factory=lambda: ["metric_priority_order", "selector_rank", "tool_id"]
    )
    claim_boundary: str = (
        "Selects the best future candidate only after fresh Agent execution, "
        "artifact validation, paper-aligned scoring, and top-N arbitration."
    )
    would_execute: bool = False
    would_score: bool = False
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if self.would_execute or self.would_score or self.executes_tools:
            raise ValueError("ArbitrationRule must remain non-executable")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ClaimGateRequirement:
    requirement_id: str
    status: str
    description: str

    def __post_init__(self) -> None:
        if not self.requirement_id:
            raise ValueError("ClaimGateRequirement.requirement_id is required")
        if self.status not in {
            "pending_future_execution",
            "blocked",
            "needs_resource_review",
            "needs_runner_adapter",
        }:
            raise ValueError(
                "ClaimGateRequirement.status must be pending_future_execution, "
                "blocked, needs_resource_review, or needs_runner_adapter"
            )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ClaimGate:
    claim_ready: bool
    requirements: list[ClaimGateRequirement]
    blocked_reasons: list[str] = field(default_factory=list)
    would_execute: bool = False
    would_score: bool = False
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if self.claim_ready:
            raise ValueError("No-execution scoring gates cannot be claim-ready")
        if self.would_execute or self.would_score or self.executes_tools:
            raise ValueError("ClaimGate must remain non-executable")

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_ready": self.claim_ready,
            "requirements": [item.to_dict() for item in self.requirements],
            "blocked_reasons": list(self.blocked_reasons),
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "executes_tools": self.executes_tools,
        }


@dataclass(frozen=True)
class TaskScoringGate:
    leaderboard_id: str
    function: str
    gate_status: str
    manifest_status: str
    fresh_execution_status: str
    readiness_status: str
    candidate_count: int
    scorer: MetricScoringSpec
    required_validators: list[dict[str, Any]]
    arbitration_rule: ArbitrationRule
    claim_gate: ClaimGate
    scoring_candidates: list[ScoringCandidate] = field(default_factory=list)
    blocked_reasons: list[str] = field(default_factory=list)
    would_execute: bool = False
    would_score: bool = False
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if not self.leaderboard_id:
            raise ValueError("TaskScoringGate.leaderboard_id is required")
        if self.gate_status not in {
            "planned",
            "blocked",
            "needs_resource_review",
            "needs_runner_adapter",
        }:
            raise ValueError("TaskScoringGate.gate_status is invalid")
        if self.would_execute or self.would_score or self.executes_tools:
            raise ValueError("TaskScoringGate must remain non-executable")

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "gate_status": self.gate_status,
            "manifest_status": self.manifest_status,
            "fresh_execution_status": self.fresh_execution_status,
            "readiness_status": self.readiness_status,
            "candidate_count": self.candidate_count,
            "scorer": self.scorer.to_dict(),
            "required_validators": list(self.required_validators),
            "arbitration_rule": self.arbitration_rule.to_dict(),
            "claim_gate": self.claim_gate.to_dict(),
            "scoring_candidates": [
                candidate.to_dict() for candidate in self.scoring_candidates
            ],
            "blocked_reasons": list(self.blocked_reasons),
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "executes_tools": self.executes_tools,
        }


@dataclass(frozen=True)
class AgentRuntimeScoringArbitrationGate:
    tasks: list[TaskScoringGate]
    generated_from: str = DEFAULT_EXECUTION_MANIFEST_PATH
    would_execute: bool = False
    would_score: bool = False
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if self.would_execute or self.would_score or self.executes_tools:
            raise ValueError("AgentRuntimeScoringArbitrationGate must remain dry-run only")

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.gate_status] = counts.get(task.gate_status, 0) + 1
        return dict(sorted(counts.items()))

    def scoring_candidate_count(self) -> int:
        return sum(len(task.scoring_candidates) for task in self.tasks)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SCORING_GATE_SCHEMA_VERSION,
            "generated_from": self.generated_from,
            "task_count": len(self.tasks),
            "scoring_candidate_count": self.scoring_candidate_count(),
            "status_counts": self.status_counts(),
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "executes_tools": self.executes_tools,
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _ensure_no_execution_flag(payload: dict[str, Any], *, context: str) -> None:
    if payload.get("executes_tools") is True:
        raise ValueError(f"{context} unexpectedly has executes_tools=true")
    if payload.get("would_execute") is True:
        raise ValueError(f"{context} unexpectedly has would_execute=true")
    if payload.get("would_score") is True:
        raise ValueError(f"{context} unexpectedly has would_score=true")


def _metric_priority_order(metric_targets: list[dict[str, Any]]) -> list[str]:
    order: list[str] = []
    for metric in metric_targets:
        target_id = str(metric.get("target_id") or "").strip()
        name = str(metric.get("name") or "").strip()
        item = target_id or name
        if item and item not in order:
            order.append(item)
    return order


def _metric_name_priority_order(metric_targets: list[dict[str, Any]]) -> list[str]:
    order: list[str] = []
    for metric in metric_targets:
        name = str(metric.get("name") or "").strip()
        if name and name not in order:
            order.append(name)
    return order


def _metric_name_by_target_id(metric_targets: list[dict[str, Any]]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for metric in metric_targets:
        target_id = str(metric.get("target_id") or "").strip()
        name = str(metric.get("name") or "").strip()
        if target_id and name:
            mapping[target_id] = name
    return dict(sorted(mapping.items()))


def _direction_by_metric(metric_targets: list[dict[str, Any]]) -> dict[str, str]:
    directions: dict[str, str] = {}
    for metric in metric_targets:
        name = str(metric.get("name") or "").strip()
        direction = str(metric.get("direction") or "unknown").strip() or "unknown"
        if name and name not in directions:
            directions[name] = direction
    return dict(sorted(directions.items()))


def _unique_validators(commands: list[dict[str, Any]]) -> list[dict[str, Any]]:
    validators: list[dict[str, Any]] = []
    seen: set[str] = set()
    for command in commands:
        for validator in command.get("validators") or []:
            name = str(validator.get("name") or "")
            if name and name not in seen:
                validators.append(dict(validator))
                seen.add(name)
    return validators


def _metric_targets_from_commands(commands: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for command in commands:
        targets = command.get("metric_targets") or []
        if targets:
            return [dict(item) for item in targets]
    return []


def _scorer_for_function(
    function: str,
    *,
    metric_targets: list[dict[str, Any]],
) -> MetricScoringSpec:
    spec = SCORER_REGISTRY.get(function)
    if spec is None:
        raise ValueError(f"no scorer registered for function {function!r}")
    return MetricScoringSpec(
        scorer_id=spec["scorer_id"],
        function=function,
        metric_targets=metric_targets,
        metric_priority_order=_metric_priority_order(metric_targets),
        metric_name_priority_order=_metric_name_priority_order(metric_targets),
        metric_name_by_target_id=_metric_name_by_target_id(metric_targets),
        direction_by_metric=_direction_by_metric(metric_targets),
        description=spec["description"],
    )


def _candidate_from_command(command: dict[str, Any]) -> ScoringCandidate:
    _ensure_no_execution_flag(
        command,
        context=f"planned command {command.get('command_id')!r}",
    )
    out_dir = str(command.get("out_dir") or "")
    output_contract = str(
        command.get("output_contract") or "agent_function_result_contract.v1.json"
    )
    tool_id = str(command.get("tool_id") or "")
    return ScoringCandidate(
        source_command_id=str(command.get("command_id") or ""),
        tool_id=tool_id,
        runtime_tool_id=runtime_tool_id(
            tool_id,
            str(command.get("runtime_tool_id") or ""),
        ),
        rank=int(command.get("rank") or 0),
        source_out_dir=out_dir,
        expected_metric_json=(Path(out_dir) / "metrics.json").as_posix(),
        expected_contract_json=(Path(out_dir) / output_contract).as_posix(),
        expected_artifact_validation_json=(
            Path(out_dir) / "artifact_validation.v1.json"
        ).as_posix(),
        required_validators=[dict(item) for item in command.get("validators") or []],
        metric_targets=[dict(item) for item in command.get("metric_targets") or []],
        expected_artifacts=[dict(item) for item in command.get("expected_artifacts") or []],
    )


def _claim_requirements(status: str) -> list[ClaimGateRequirement]:
    requirement_status = (
        "pending_future_execution" if status == "planned" else status
    )
    return [
        ClaimGateRequirement(
            requirement_id="fresh_agent_execution_completed",
            status=requirement_status,
            description="All planned top-N Agent tool runs finish on fresh inputs.",
        ),
        ClaimGateRequirement(
            requirement_id="all_required_artifacts_validated",
            status=requirement_status,
            description="Required prediction and metric artifacts pass validators.",
        ),
        ClaimGateRequirement(
            requirement_id="paper_aligned_metrics_scored",
            status=requirement_status,
            description="Future scorer computes the same metric family and direction as the paper target.",
        ),
        ClaimGateRequirement(
            requirement_id="same_dataset_scope_as_paper_target",
            status=requirement_status,
            description="Inputs and target filters match the selected paper leaderboard scope.",
        ),
        ClaimGateRequirement(
            requirement_id="top_n_arbitration_completed",
            status=requirement_status,
            description="Best candidate is selected only after all planned top-N candidates are scored.",
        ),
    ]


def _gate_status(task: dict[str, Any]) -> str:
    status = str(task.get("manifest_status") or "")
    if status in {"planned", "blocked", "needs_resource_review", "needs_runner_adapter"}:
        return status
    raise ValueError(f"unsupported manifest_status for scoring gate: {status!r}")


def _task_gate(task: dict[str, Any]) -> TaskScoringGate:
    _ensure_no_execution_flag(
        task,
        context=f"task {task.get('leaderboard_id')!r}",
    )
    commands = [dict(item) for item in task.get("planned_commands") or []]
    for command in commands:
        _ensure_no_execution_flag(
            command,
            context=f"planned command {command.get('command_id')!r}",
        )
    status = _gate_status(task)
    metric_targets = _metric_targets_from_commands(commands)
    validators = _unique_validators(commands)
    scorer = _scorer_for_function(
        str(task.get("function") or ""),
        metric_targets=metric_targets,
    )
    candidates = (
        [_candidate_from_command(command) for command in commands]
        if status == "planned"
        else []
    )
    arbitration_rule = ArbitrationRule(
        required_evidence=[
            "fresh_agent_execution",
            "artifact_validation",
            "paper_aligned_metric_scoring",
        ],
        metric_priority_order=_metric_priority_order(metric_targets),
        direction_by_metric=_direction_by_metric(metric_targets),
    )
    blocked_reasons = [str(item) for item in task.get("blocked_reasons") or []]
    return TaskScoringGate(
        leaderboard_id=str(task.get("leaderboard_id") or ""),
        function=str(task.get("function") or ""),
        gate_status=status,
        manifest_status=str(task.get("manifest_status") or ""),
        fresh_execution_status=str(task.get("fresh_execution_status") or ""),
        readiness_status=str(task.get("readiness_status") or ""),
        candidate_count=int(task.get("candidate_count") or len(commands)),
        scorer=scorer,
        required_validators=validators,
        arbitration_rule=arbitration_rule,
        claim_gate=ClaimGate(
            claim_ready=False,
            requirements=_claim_requirements(status),
            blocked_reasons=blocked_reasons,
        ),
        scoring_candidates=candidates,
        blocked_reasons=blocked_reasons,
    )


def build_scoring_arbitration_gate(
    execution_manifest: dict[str, Any],
    *,
    source_path: str | Path = DEFAULT_EXECUTION_MANIFEST_PATH,
) -> AgentRuntimeScoringArbitrationGate:
    """Build a scoring/arbitration gate from a no-execution manifest.

    The returned object is declarative. It does not execute tools, run scorer
    code, or mark any paper-leaderboard claim as ready.
    """

    if execution_manifest.get("schema_version") != "agent_runtime_execution_manifest.v1":
        raise ValueError("expected agent_runtime_execution_manifest.v1")
    _ensure_no_execution_flag(execution_manifest, context="execution manifest")
    tasks = [_task_gate(dict(task)) for task in execution_manifest.get("tasks") or []]
    return AgentRuntimeScoringArbitrationGate(
        tasks=tasks,
        generated_from=Path(source_path).as_posix(),
    )
