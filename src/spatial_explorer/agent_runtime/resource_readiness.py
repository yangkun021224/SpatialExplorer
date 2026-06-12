"""No-execution resource readiness checks for Agent runtime plans."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.artifact_validators import validator_spec
from spatial_explorer.agent_runtime.task_contract import (
    AgentRuntimeDryRunPlan,
    FunctionTaskContract,
)

READINESS_SCHEMA_VERSION = "agent_runtime_readiness_report.v1"


@dataclass(frozen=True)
class ResourceCheck:
    kind: str
    path: str
    status: str
    required: bool = True
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TaskReadiness:
    leaderboard_id: str
    function: str
    fresh_execution_status: str
    readiness_status: str
    resource_checks: list[ResourceCheck]
    validators: list[dict[str, Any]]
    blockers: list[str] = field(default_factory=list)
    executes_tools: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "fresh_execution_status": self.fresh_execution_status,
            "readiness_status": self.readiness_status,
            "resource_checks": [check.to_dict() for check in self.resource_checks],
            "validators": list(self.validators),
            "blockers": list(self.blockers),
            "executes_tools": self.executes_tools,
        }


@dataclass(frozen=True)
class AgentRuntimeReadinessReport:
    tasks: list[TaskReadiness]
    generated_from: str = ""
    manifest_path: str = ""
    executes_tools: bool = False

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.readiness_status] = counts.get(task.readiness_status, 0) + 1
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": READINESS_SCHEMA_VERSION,
            "generated_from": self.generated_from,
            "manifest_path": self.manifest_path,
            "task_count": len(self.tasks),
            "status_counts": self.status_counts(),
            "executes_tools": self.executes_tools,
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _load_manifest_items(manifest_path: Path | str | None) -> dict[str, dict[str, Any]]:
    if manifest_path is None:
        return {}
    path = Path(manifest_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        str(item.get("leaderboard_id") or ""): item
        for item in data.get("leaderboards", []) or []
        if item.get("leaderboard_id")
    }


def _path_status(path_text: str, *, root: Path) -> str:
    if not path_text:
        return "missing_path"
    path = Path(path_text)
    if not path.is_absolute():
        path = root / path
    return "present" if path.exists() else "missing"


def _checks_for_task(
    task: FunctionTaskContract,
    manifest_item: dict[str, Any] | None,
    *,
    root: Path,
) -> list[ResourceCheck]:
    checks: list[ResourceCheck] = [
        ResourceCheck(
            kind="target_file",
            path=task.target_file,
            status=_path_status(task.target_file, root=root),
            detail="paper target table used for scoring/ranking",
        )
    ]
    for evidence in (manifest_item or {}).get("local_data_or_evidence", []) or []:
        checks.append(
            ResourceCheck(
                kind="local_evidence",
                path=str(evidence),
                status=_path_status(str(evidence), root=root),
                required=False,
                detail="existing local data/evidence reference from source manifest",
            )
        )
    for artifact in task.required_artifacts:
        checks.append(
            ResourceCheck(
                kind="future_artifact",
                path=artifact.relative_path,
                status="expected_after_execution",
                required=artifact.required,
                detail=artifact.description,
            )
        )
    return checks


def _readiness_status(task: FunctionTaskContract, checks: list[ResourceCheck]) -> str:
    if task.fresh_execution_status in {"blocked", "needs_resource_review"}:
        return task.fresh_execution_status
    missing_required_inputs = [
        check for check in checks
        if check.required
        and check.kind in {"target_file"}
        and check.status != "present"
    ]
    if missing_required_inputs:
        return "needs_resource_review"
    return "ready_for_execution_planning"


def _validators_for_task(task: FunctionTaskContract) -> list[dict[str, Any]]:
    seen: set[str] = set()
    validators: list[dict[str, Any]] = []
    for artifact in task.required_artifacts:
        if not artifact.validator or artifact.validator in seen:
            continue
        seen.add(artifact.validator)
        validators.append(validator_spec(artifact.validator).to_dict())
    return validators


def build_readiness_report(
    plan: AgentRuntimeDryRunPlan,
    *,
    manifest_path: Path | str | None = None,
    root: Path | str = Path("."),
) -> AgentRuntimeReadinessReport:
    """Build a conservative no-execution readiness report."""

    root_path = Path(root)
    manifest_items = _load_manifest_items(manifest_path)
    tasks: list[TaskReadiness] = []
    for task in plan.tasks:
        manifest_item = manifest_items.get(task.leaderboard_id)
        checks = _checks_for_task(task, manifest_item, root=root_path)
        status = _readiness_status(task, checks)
        blockers = list(task.blockers)
        if status == "needs_resource_review" and not blockers:
            blockers.append("Missing required local input resources for execution planning.")
        tasks.append(
            TaskReadiness(
                leaderboard_id=task.leaderboard_id,
                function=task.function,
                fresh_execution_status=task.fresh_execution_status,
                readiness_status=status,
                resource_checks=checks,
                validators=_validators_for_task(task),
                blockers=blockers,
            )
        )
    return AgentRuntimeReadinessReport(
        tasks=tasks,
        generated_from=plan.generated_from,
        manifest_path=str(manifest_path or ""),
    )
