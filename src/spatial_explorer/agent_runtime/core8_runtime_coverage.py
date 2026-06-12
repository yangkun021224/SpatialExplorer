"""Coverage audit across Core8 planning and leaderboard runtime gates."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.scoring_arbitration_gate import SCORER_REGISTRY
from spatial_explorer.agent_runtime.taxonomy import (
    CORE8_FUNCTIONS,
    PRIMARY_RANKING_FUNCTIONS,
)


CORE8_RUNTIME_COVERAGE_SCHEMA_VERSION = "agent_runtime_core8_runtime_coverage.v1"

CONTRACT_RUNNER_BY_FUNCTION = {
    "quality_control": "scripts/run_agent_function_qc_contract.py",
    "spatial_domain_detection": "scripts/run_agent_function_sdd_contract.py",
    "spatial_variable_genes": "scripts/run_agent_function_svg_contract.py",
    "cell_type_annotation": "scripts/run_agent_function_cell_type_contract.py",
    "deconvolution": "scripts/run_agent_function_deconvolution_contract.py",
    "pathway_enrichment": "scripts/run_agent_function_pathway_contract.py",
    "cell_communication": "scripts/run_agent_function_cci_contract.py",
    "gene_regulatory_network": "scripts/run_agent_function_grn_contract.py",
}


@dataclass(frozen=True)
class Core8RuntimeCoverageFunction:
    function: str
    coverage_status: str
    core8_blueprint_status: str
    selected_tool_count: int
    primary_ranking_function: bool
    leaderboard10_task_count: int
    leaderboard10_command_count: int
    leaderboard10_scoring_candidate_count: int
    contract_runner_status: str
    contract_runner_path: str
    scorer_registered: bool
    artifact_validators_registered: bool
    coverage_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Core8RuntimeCoverageAudit:
    functions: list[Core8RuntimeCoverageFunction]
    source_paths: dict[str, str] = field(default_factory=dict)
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False

    def __post_init__(self) -> None:
        if self.executes_tools or self.would_execute or self.would_score:
            raise ValueError("Core8RuntimeCoverageAudit must remain non-executable")

    @property
    def audit_status(self) -> str:
        for row in self.functions:
            if not row.primary_ranking_function:
                continue
            if (
                row.contract_runner_status != "present"
                or not row.scorer_registered
                or not row.artifact_validators_registered
            ):
                return "failed"
        return "passed"

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for row in self.functions:
            counts[row.coverage_status] = counts.get(row.coverage_status, 0) + 1
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": CORE8_RUNTIME_COVERAGE_SCHEMA_VERSION,
            "audit_status": self.audit_status,
            "source_paths": dict(self.source_paths),
            "expected_functions": list(CORE8_FUNCTIONS),
            "primary_ranking_functions": list(PRIMARY_RANKING_FUNCTIONS),
            "function_count": len(self.functions),
            "status_counts": self.status_counts(),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "functions": [row.to_dict() for row in self.functions],
        }


def _tasks_by_function(payload: dict[str, Any], *, key: str) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for task in payload.get("tasks") or []:
        function = str(task.get("function") or "")
        if not function:
            continue
        grouped.setdefault(function, []).append(dict(task))
    return grouped


def _command_count(tasks: list[dict[str, Any]]) -> int:
    return sum(len(task.get("planned_commands") or []) for task in tasks)


def _scoring_candidate_count(tasks: list[dict[str, Any]]) -> int:
    return sum(len(task.get("scoring_candidates") or []) for task in tasks)


def _all_planned_scoring_tasks_have_validators(tasks: list[dict[str, Any]]) -> bool:
    planned = [task for task in tasks if str(task.get("gate_status") or "") == "planned"]
    if not planned:
        return False
    return all(bool(task.get("required_validators") or []) for task in planned)


def _runner_status(path: str, *, project_root: Path) -> str:
    return "present" if (project_root / path).exists() else "missing"


def _coverage_status(*, function: str, scoring_tasks: list[dict[str, Any]]) -> str:
    if scoring_tasks:
        return "leaderboard10_scoring_gate"
    if function in CORE8_FUNCTIONS:
        return "core8_only"
    return "unknown"


def _coverage_notes(
    *,
    function: str,
    coverage_status: str,
    runner_status: str,
    scoring_tasks: list[dict[str, Any]],
) -> list[str]:
    notes: list[str] = []
    if coverage_status == "core8_only":
        notes.append("covered by Core8 pipeline preview/selection, not by leaderboard10 scoring gate")
    if function not in PRIMARY_RANKING_FUNCTIONS:
        notes.append("not part of the current five-function paper-ranking leaderboard10 scope")
    if runner_status == "missing":
        notes.append(f"missing {CONTRACT_RUNNER_BY_FUNCTION[function]}")
    if scoring_tasks:
        notes.append("future leaderboard10 candidates require fresh execution, artifact validation, scoring, and arbitration before claims")
    return notes


def build_core8_runtime_coverage_audit(
    *,
    core8_blueprint: dict[str, Any],
    execution_manifest: dict[str, Any],
    scoring_gate: dict[str, Any],
    source_paths: dict[str, str] | None = None,
    project_root: str | Path = ".",
) -> Core8RuntimeCoverageAudit:
    """Build a no-execution audit separating Core8 and paper-ranking coverage."""

    root = Path(project_root)
    blueprint_functions = core8_blueprint.get("functions") or {}
    execution_by_function = _tasks_by_function(execution_manifest, key="function")
    scoring_by_function = _tasks_by_function(scoring_gate, key="function")

    rows: list[Core8RuntimeCoverageFunction] = []
    for function in CORE8_FUNCTIONS:
        blueprint_row = dict(blueprint_functions.get(function) or {})
        scoring_tasks = scoring_by_function.get(function, [])
        execution_tasks = execution_by_function.get(function, [])
        runner_path = CONTRACT_RUNNER_BY_FUNCTION[function]
        runner_status = _runner_status(runner_path, project_root=root)
        coverage_status = _coverage_status(
            function=function,
            scoring_tasks=scoring_tasks,
        )
        rows.append(
            Core8RuntimeCoverageFunction(
                function=function,
                coverage_status=coverage_status,
                core8_blueprint_status=str(blueprint_row.get("status") or "missing"),
                selected_tool_count=len(blueprint_row.get("selected_tools") or []),
                primary_ranking_function=function in PRIMARY_RANKING_FUNCTIONS,
                leaderboard10_task_count=len(scoring_tasks),
                leaderboard10_command_count=_command_count(execution_tasks),
                leaderboard10_scoring_candidate_count=_scoring_candidate_count(
                    scoring_tasks
                ),
                contract_runner_status=runner_status,
                contract_runner_path=runner_path,
                scorer_registered=function in SCORER_REGISTRY,
                artifact_validators_registered=_all_planned_scoring_tasks_have_validators(
                    scoring_tasks
                ),
                coverage_notes=_coverage_notes(
                    function=function,
                    coverage_status=coverage_status,
                    runner_status=runner_status,
                    scoring_tasks=scoring_tasks,
                ),
            )
        )
    return Core8RuntimeCoverageAudit(
        functions=rows,
        source_paths=dict(source_paths or {}),
    )
