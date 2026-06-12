"""No-execution dependency audit for retained Agent runtime artifacts."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


ARTIFACT_DEPENDENCY_AUDIT_SCHEMA_VERSION = (
    "agent_runtime_artifact_dependency_audit.v1"
)

EXECUTION_FLAGS = (
    "executes_tools",
    "would_execute",
    "would_score",
    "would_update_selection",
)


DEFAULT_ARTIFACT_SPECS: list[dict[str, Any]] = [
    {
        "artifact_name": "leaderboard10_manifest.v1.json",
        "expected_schema": "leaderboard10_manifest.v1",
        "dependencies": [],
    },
    {
        "artifact_name": "agent_runtime_selection_report.v1.json",
        "expected_schema": "agent_runtime_selection_report.v1",
        "dependencies": ["leaderboard10_manifest.v1.json"],
    },
    {
        "artifact_name": "agent_runtime_selection_capability_audit.v1.json",
        "expected_schema": "agent_runtime_selection_capability_audit.v1",
        "dependencies": ["agent_runtime_selection_report.v1.json"],
    },
    {
        "artifact_name": "agent_runtime_selection_shadow_ranking.v1.json",
        "expected_schema": "agent_runtime_selection_shadow_ranking.v1",
        "dependencies": [
            "agent_runtime_selection_report.v1.json",
            "leaderboard10_manifest.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_selection_handoff_gate.v1.json",
        "expected_schema": "agent_runtime_selection_handoff_gate.v1",
        "dependencies": [
            "agent_runtime_selection_capability_audit.v1.json",
            "agent_runtime_selection_shadow_ranking.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_selection_handoff_review.v1.json",
        "expected_schema": "agent_runtime_selection_handoff_review.v1",
        "dependencies": [
            "agent_runtime_selection_report.v1.json",
            "agent_runtime_selection_shadow_ranking.v1.json",
            "agent_runtime_selection_handoff_gate.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_selection_hybrid_preview.v1.json",
        "expected_schema": "agent_runtime_selection_hybrid_preview.v1",
        "dependencies": [
            "agent_runtime_selection_report.v1.json",
            "agent_runtime_selection_shadow_ranking.v1.json",
            "agent_runtime_selection_handoff_review.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_selection_hybrid_policy_contract.v1.json",
        "expected_schema": "agent_runtime_selection_hybrid_policy_contract.v1",
        "dependencies": [
            "agent_runtime_selection_hybrid_preview.v1.json",
            "agent_runtime_selection_handoff_review.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_selection_hybrid_policy_spec.v1.json",
        "expected_schema": "agent_runtime_selection_hybrid_policy_spec.v1",
        "dependencies": [
            "agent_runtime_selection_hybrid_policy_contract.v1.json",
            "agent_runtime_selection_hybrid_preview.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_dry_run_plan.v1.json",
        "expected_schema": "agent_runtime_dry_run_plan.v1",
        "dependencies": ["leaderboard10_manifest.v1.json"],
    },
    {
        "artifact_name": "agent_runtime_readiness_report.v1.json",
        "expected_schema": "agent_runtime_readiness_report.v1",
        "dependencies": ["leaderboard10_manifest.v1.json"],
    },
    {
        "artifact_name": "agent_runtime_sdd_multislice_input_contract.v1.json",
        "expected_schema": "agent_runtime_sdd_multislice_input_contract.v1",
        "dependencies": ["leaderboard10_manifest.v1.json"],
    },
    {
        "artifact_name": "agent_runtime_sdd_multislice_runner_plan.v1.json",
        "expected_schema": "agent_runtime_sdd_multislice_runner_plan.v1",
        "dependencies": [
            "leaderboard10_manifest.v1.json",
            "agent_runtime_sdd_multislice_input_contract.v1.json",
            "agent_runtime_dry_run_plan.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_cci_input_preparation_report.v1.json",
        "expected_schema": "agent_runtime_cci_input_preparation_report.v1",
        "dependencies": [],
    },
    {
        "artifact_name": "agent_runtime_cci_prepared_h5ad_manifest.v1.json",
        "expected_schema": "agent_runtime_cci_prepared_h5ad_manifest.v1",
        "dependencies": ["agent_runtime_cci_input_preparation_report.v1.json"],
    },
    {
        "artifact_name": "agent_runtime_cci_multislice_input_contract.v1.json",
        "expected_schema": "agent_runtime_cci_multislice_input_contract.v1",
        "dependencies": [
            "leaderboard10_manifest.v1.json",
            "agent_runtime_cci_prepared_h5ad_manifest.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_cci_multislice_runner_plan.v1.json",
        "expected_schema": "agent_runtime_cci_multislice_runner_plan.v1",
        "dependencies": [
            "leaderboard10_manifest.v1.json",
            "agent_runtime_cci_multislice_input_contract.v1.json",
            "agent_runtime_dry_run_plan.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_execution_manifest.v1.json",
        "expected_schema": "agent_runtime_execution_manifest.v1",
        "dependencies": [
            "leaderboard10_manifest.v1.json",
            "agent_runtime_dry_run_plan.v1.json",
            "agent_runtime_readiness_report.v1.json",
            "agent_runtime_sdd_multislice_runner_plan.v1.json",
            "agent_runtime_cci_multislice_runner_plan.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_scoring_arbitration_gate.v1.json",
        "expected_schema": "agent_runtime_scoring_arbitration_gate.v1",
        "dependencies": ["agent_runtime_execution_manifest.v1.json"],
    },
    {
        "artifact_name": "agent_runtime_scorer_preflight.v1.json",
        "expected_schema": "agent_runtime_scorer_preflight.v1",
        "dependencies": [
            "leaderboard10_manifest.v1.json",
            "agent_runtime_scoring_arbitration_gate.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_scorer_input_audit.v1.json",
        "expected_schema": "agent_runtime_scorer_input_audit.v1",
        "dependencies": [
            "agent_runtime_execution_manifest.v1.json",
            "agent_runtime_scorer_preflight.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_sdd_truth_export.v1.json",
        "expected_schema": "agent_runtime_sdd_truth_export.v1",
        "dependencies": ["agent_runtime_sdd_multislice_input_contract.v1.json"],
    },
    {
        "artifact_name": "agent_runtime_scorer_input_resolution_audit.v1.json",
        "expected_schema": "agent_runtime_scorer_input_resolution_audit.v1",
        "dependencies": [
            "agent_runtime_execution_manifest.v1.json",
            "agent_runtime_scorer_input_audit.v1.json",
            "agent_runtime_sdd_truth_export.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_scorer_input_manifest_mapping_preview.v1.json",
        "expected_schema": "agent_runtime_scorer_input_manifest_mapping_preview.v1",
        "dependencies": [
            "agent_runtime_execution_manifest.v1.json",
            "agent_runtime_scorer_input_resolution_audit.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_cci_scope_resolution_audit.v1.json",
        "expected_schema": "agent_runtime_cci_scope_resolution_audit.v1",
        "dependencies": [
            "leaderboard10_manifest.v1.json",
            "agent_runtime_execution_manifest.v1.json",
            "agent_runtime_cci_prepared_h5ad_manifest.v1.json",
            "agent_runtime_scorer_input_manifest_mapping_preview.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_scorer_input_mapping_gate.v1.json",
        "expected_schema": "agent_runtime_scorer_input_mapping_gate.v1",
        "dependencies": [
            "agent_runtime_scorer_input_manifest_mapping_preview.v1.json",
            "agent_runtime_cci_scope_resolution_audit.v1.json",
        ],
    },
    {
        "artifact_name": "agent_runtime_consistency_audit.v1.json",
        "expected_schema": "agent_runtime_consistency_audit.v1",
        "dependencies": [
            "agent_runtime_selection_report.v1.json",
            "agent_runtime_dry_run_plan.v1.json",
            "agent_runtime_readiness_report.v1.json",
            "agent_runtime_execution_manifest.v1.json",
            "agent_runtime_scoring_arbitration_gate.v1.json",
            "agent_runtime_scorer_preflight.v1.json",
            "agent_runtime_selection_hybrid_policy_spec.v1.json",
        ],
    },
]


@dataclass(frozen=True)
class ArtifactDependencyIssue:
    issue_type: str
    severity: str
    detail: str
    dependency_name: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ArtifactDependencyRecord:
    artifact_name: str
    expected_schema: str
    actual_schema: str = ""
    exists: bool = False
    mtime: float = 0.0
    dependency_names: list[str] = field(default_factory=list)
    declared_dependencies: list[str] = field(default_factory=list)
    issues: list[ArtifactDependencyIssue] = field(default_factory=list)

    @property
    def status(self) -> str:
        if any(issue.severity == "error" for issue in self.issues):
            return "failed"
        if any(issue.severity == "warning" for issue in self.issues):
            return "warning"
        return "passed"

    def to_dict(self) -> dict[str, Any]:
        return {
            "artifact_name": self.artifact_name,
            "expected_schema": self.expected_schema,
            "actual_schema": self.actual_schema,
            "exists": self.exists,
            "mtime": self.mtime,
            "status": self.status,
            "dependency_names": list(self.dependency_names),
            "declared_dependencies": list(self.declared_dependencies),
            "issues": [issue.to_dict() for issue in self.issues],
        }


@dataclass(frozen=True)
class AgentRuntimeArtifactDependencyAudit:
    artifacts: list[ArtifactDependencyRecord]
    artifact_dir: str
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False
    would_update_selection: bool = False

    def __post_init__(self) -> None:
        if (
            self.executes_tools
            or self.would_execute
            or self.would_score
            or self.would_update_selection
        ):
            raise ValueError("Artifact dependency audit must remain non-executable")

    @property
    def audit_status(self) -> str:
        if any(record.status == "failed" for record in self.artifacts):
            return "failed"
        return "passed"

    def _issue_counts(self, severity: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for record in self.artifacts:
            for issue in record.issues:
                if issue.severity != severity:
                    continue
                counts[issue.issue_type] = counts.get(issue.issue_type, 0) + 1
        return dict(sorted(counts.items()))

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for record in self.artifacts:
            counts[record.status] = counts.get(record.status, 0) + 1
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": ARTIFACT_DEPENDENCY_AUDIT_SCHEMA_VERSION,
            "audit_status": self.audit_status,
            "artifact_dir": self.artifact_dir,
            "artifact_count": len(self.artifacts),
            "status_counts": self.status_counts(),
            "error_counts": self._issue_counts("error"),
            "warning_counts": self._issue_counts("warning"),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_update_selection": self.would_update_selection,
            "artifacts": [record.to_dict() for record in self.artifacts],
        }


def _artifact_path(artifact_dir: Path, artifact_name: str) -> Path:
    return artifact_dir / artifact_name


def _load_json(path: Path) -> tuple[dict[str, Any], ArtifactDependencyIssue | None]:
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except Exception as exc:  # pragma: no cover - exact JSON exception is not important.
        return (
            {},
            ArtifactDependencyIssue(
                issue_type="json_parse_error",
                severity="error",
                detail=f"{path.name} could not be parsed as JSON: {type(exc).__name__}",
            ),
        )


def _declared_source_values(payload: dict[str, Any]) -> list[str]:
    values: list[str] = []
    source_paths = payload.get("source_paths")
    if isinstance(source_paths, dict):
        values.extend(str(value) for value in source_paths.values() if value)
    elif isinstance(source_paths, list):
        values.extend(str(value) for value in source_paths if value)
    for key in ("source_path", "generated_from"):
        value = payload.get(key)
        if value:
            values.append(str(value))
    return values


def _resolve_declared_source(
    value: str,
    *,
    artifact_dir: Path,
    project_root: Path,
) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    candidates = [project_root / path, artifact_dir / path.name]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def _execution_flag_issues(payload: dict[str, Any]) -> list[ArtifactDependencyIssue]:
    return [
        ArtifactDependencyIssue(
            issue_type="execution_flag_violation",
            severity="error",
            detail=f"{flag}=true",
        )
        for flag in EXECUTION_FLAGS
        if payload.get(flag) is True
    ]


def _record_for_spec(
    *,
    artifact_dir: Path,
    project_root: Path,
    spec: dict[str, Any],
    mtimes: dict[str, float],
) -> ArtifactDependencyRecord:
    artifact_name = str(spec["artifact_name"])
    expected_schema = str(spec.get("expected_schema") or "")
    dependency_names = [str(item) for item in spec.get("dependencies", []) or []]
    path = _artifact_path(artifact_dir, artifact_name)
    issues: list[ArtifactDependencyIssue] = []
    if not path.exists():
        return ArtifactDependencyRecord(
            artifact_name=artifact_name,
            expected_schema=expected_schema,
            exists=False,
            dependency_names=dependency_names,
            issues=[
                ArtifactDependencyIssue(
                    issue_type="missing_artifact",
                    severity="error",
                    detail=f"{artifact_name} is missing",
                )
            ],
        )

    payload, parse_issue = _load_json(path)
    if parse_issue is not None:
        issues.append(parse_issue)
    actual_schema = str(payload.get("schema_version") or "")
    if expected_schema and actual_schema != expected_schema:
        issues.append(
            ArtifactDependencyIssue(
                issue_type="schema_mismatch",
                severity="error",
                detail=(
                    f"{artifact_name} schema_version={actual_schema!r}; "
                    f"expected {expected_schema!r}"
                ),
            )
        )
    issues.extend(_execution_flag_issues(payload))

    for dependency_name in dependency_names:
        dependency_path = _artifact_path(artifact_dir, dependency_name)
        if not dependency_path.exists():
            issues.append(
                ArtifactDependencyIssue(
                    issue_type="missing_dependency",
                    severity="error",
                    dependency_name=dependency_name,
                    detail=f"{artifact_name} depends on missing {dependency_name}",
                )
            )
            continue
        dependency_mtime = mtimes.get(dependency_name, dependency_path.stat().st_mtime)
        if dependency_mtime >= path.stat().st_mtime:
            issues.append(
                ArtifactDependencyIssue(
                    issue_type="dependency_newer_than_artifact",
                    severity="warning",
                    dependency_name=dependency_name,
                    detail=(
                        f"{artifact_name} is older than dependency {dependency_name}; "
                        "content may still be consistent, but rebuild order should be reviewed"
                    ),
                )
            )

    declared_sources = _declared_source_values(payload)
    for source_value in declared_sources:
        resolved = _resolve_declared_source(
            source_value,
            artifact_dir=artifact_dir,
            project_root=project_root,
        )
        if not resolved.exists():
            issues.append(
                ArtifactDependencyIssue(
                    issue_type="unresolved_declared_source_path",
                    severity="error",
                    detail=f"{artifact_name} declares unresolved source path {source_value!r}",
                )
            )

    return ArtifactDependencyRecord(
        artifact_name=artifact_name,
        expected_schema=expected_schema,
        actual_schema=actual_schema,
        exists=True,
        mtime=path.stat().st_mtime,
        dependency_names=dependency_names,
        declared_dependencies=declared_sources,
        issues=issues,
    )


def build_artifact_dependency_audit(
    artifact_dir: str | Path,
    *,
    artifact_specs: list[dict[str, Any]] | None = None,
    project_root: str | Path | None = None,
) -> AgentRuntimeArtifactDependencyAudit:
    """Audit retained runtime artifact dependencies without executing anything."""

    artifact_root = Path(artifact_dir)
    root = Path(project_root) if project_root is not None else artifact_root.parents[1]
    specs = list(artifact_specs or DEFAULT_ARTIFACT_SPECS)
    mtimes = {
        str(spec["artifact_name"]): _artifact_path(artifact_root, str(spec["artifact_name"])).stat().st_mtime
        for spec in specs
        if _artifact_path(artifact_root, str(spec["artifact_name"])).exists()
    }
    records = [
        _record_for_spec(
            artifact_dir=artifact_root,
            project_root=root,
            spec=spec,
            mtimes=mtimes,
        )
        for spec in specs
    ]
    return AgentRuntimeArtifactDependencyAudit(
        artifacts=records,
        artifact_dir=artifact_root.as_posix(),
    )
