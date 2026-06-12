"""Consistency audit for the no-execution Core8 pipeline blueprint."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from spatial_explorer.agent_runtime.core8_pipeline_blueprint import (
    CORE8_PIPELINE_BLUEPRINT_SCHEMA_VERSION,
    CORE8_DAG_ORDER,
)
from spatial_explorer.agent_runtime.selection_policy import (
    RUNNER_SUPPORTED_TOOLS,
    SELECTION_POLICY_VERSION,
)
from spatial_explorer.agent_runtime.taxonomy import CORE8_FUNCTIONS


CORE8_PIPELINE_CONSISTENCY_SCHEMA_VERSION = (
    "agent_runtime_core8_pipeline_consistency.v1"
)

RESOURCE_ONLY_TOOLS = {
    "quality_control": {"scanpy"},
    "pathway_enrichment": {"msigdbr", "go", "kegg", "reactome"},
    "gene_regulatory_network": {"motif_database", "cis_target_resource", "tf_list"},
}


@dataclass(frozen=True)
class Core8PipelineConsistencyIssue:
    issue_type: str
    severity: str
    detail: str
    function: str = ""
    tool_id: str = ""

    def __post_init__(self) -> None:
        if not self.issue_type:
            raise ValueError("Core8PipelineConsistencyIssue.issue_type is required")
        if self.severity not in {"error", "warning"}:
            raise ValueError("Core8PipelineConsistencyIssue.severity is invalid")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Core8PipelineFunctionAudit:
    function: str
    status: str
    selected_tool_ids: list[str]
    selection_policy_source: str
    selection_policy_sources: list[str]
    issue_count: int
    issues: list[Core8PipelineConsistencyIssue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "function": self.function,
            "status": self.status,
            "selected_tool_ids": list(self.selected_tool_ids),
            "selection_policy_source": self.selection_policy_source,
            "selection_policy_sources": list(self.selection_policy_sources),
            "issue_count": self.issue_count,
            "issues": [issue.to_dict() for issue in self.issues],
        }


@dataclass(frozen=True)
class Core8PipelineConsistencyAudit:
    functions: list[Core8PipelineFunctionAudit]
    issues: list[Core8PipelineConsistencyIssue] = field(default_factory=list)
    source_path: str = ""
    blueprint_schema_version: str = ""
    function_order: list[str] = field(default_factory=list)
    recommended_order: list[str] = field(default_factory=list)
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False

    def __post_init__(self) -> None:
        if self.executes_tools or self.would_execute or self.would_score:
            raise ValueError("Core8PipelineConsistencyAudit must remain non-executable")

    @property
    def audit_status(self) -> str:
        return "failed" if any(issue.severity == "error" for issue in self.issues) else "passed"

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for function in self.functions:
            counts[function.status] = counts.get(function.status, 0) + 1
        return dict(sorted(counts.items()))

    def issue_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for issue in self.issues:
            counts[issue.issue_type] = counts.get(issue.issue_type, 0) + 1
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": CORE8_PIPELINE_CONSISTENCY_SCHEMA_VERSION,
            "audit_status": self.audit_status,
            "source_path": self.source_path,
            "blueprint_schema_version": self.blueprint_schema_version,
            "expected_functions": list(CORE8_FUNCTIONS),
            "canonical_function_count": len(CORE8_FUNCTIONS),
            "function_order": list(self.function_order),
            "expected_dag_order": list(CORE8_DAG_ORDER),
            "dag_order": list(CORE8_DAG_ORDER),
            "recommended_order": list(self.recommended_order),
            "function_count": len(self.functions),
            "status_counts": self.status_counts(),
            "issue_counts": self.issue_counts(),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "issues": [issue.to_dict() for issue in self.issues],
            "functions": [function.to_dict() for function in self.functions],
        }


def _true_execution_flags(payload: dict[str, Any]) -> list[str]:
    flags: list[str] = []
    for flag in ("executes_tools", "would_execute", "would_score"):
        if payload.get(flag) is True:
            flags.append(flag)
    return flags


def _function_issue_count(
    issues: list[Core8PipelineConsistencyIssue],
    function: str,
) -> int:
    return sum(1 for issue in issues if issue.function == function)


def _tool_selection_source(tool: dict[str, Any]) -> str:
    return str(
        tool.get("selection_policy_source")
        or tool.get("selection_source")
        or ""
    )


def _selection_policy_sources(tools: list[dict[str, Any]]) -> list[str]:
    sources = {
        _tool_selection_source(tool)
        for tool in tools
        if _tool_selection_source(tool)
    }
    return sorted(sources)


def _selection_policy_source(tools: list[dict[str, Any]]) -> str:
    sources = _selection_policy_sources(tools)
    if not sources:
        return ""
    if len(sources) == 1:
        return sources[0]
    return "mixed"


def _add_execution_flag_issues(
    *,
    issues: list[Core8PipelineConsistencyIssue],
    payload: dict[str, Any],
    function: str = "",
    tool_id: str = "",
    scope: str,
) -> None:
    for flag in _true_execution_flags(payload):
        issues.append(
            Core8PipelineConsistencyIssue(
                issue_type="execution_flag_violation",
                severity="error",
                function=function,
                tool_id=tool_id,
                detail=f"{scope} has {flag}=true",
            )
        )


def _audit_function(
    *,
    function: str,
    row: dict[str, Any],
    issues: list[Core8PipelineConsistencyIssue],
) -> None:
    _add_execution_flag_issues(
        issues=issues,
        payload=row,
        function=function,
        scope=f"function {function}",
    )
    selected_tools = list(row.get("selected_tools") or [])
    allowed = set(RUNNER_SUPPORTED_TOOLS.get(function, []))
    resource_only = set(RESOURCE_ONLY_TOOLS.get(function, set()))
    for tool in selected_tools:
        tool_id = str(tool.get("tool_id") or "")
        runtime_tool_id = str(tool.get("runtime_tool_id") or "")
        _add_execution_flag_issues(
            issues=issues,
            payload=tool,
            function=function,
            tool_id=tool_id,
            scope=f"{function}/{tool_id}",
        )
        source = _tool_selection_source(tool)
        if source != SELECTION_POLICY_VERSION:
            issues.append(
                Core8PipelineConsistencyIssue(
                    issue_type="selection_source_mismatch",
                    severity="error",
                    function=function,
                    tool_id=tool_id,
                    detail=(
                        f"{function}/{tool_id} uses selection policy source={source!r}; "
                        f"expected {SELECTION_POLICY_VERSION}"
                    ),
                )
            )
        if not runtime_tool_id:
            issues.append(
                Core8PipelineConsistencyIssue(
                    issue_type="missing_runtime_tool_id",
                    severity="error",
                    function=function,
                    tool_id=tool_id,
                    detail=f"{function}/{tool_id} is missing runtime_tool_id",
                )
            )
        if tool_id in resource_only:
            issues.append(
                Core8PipelineConsistencyIssue(
                    issue_type="resource_only_tool_selected",
                    severity="error",
                    function=function,
                    tool_id=tool_id,
                    detail=f"{function}/{tool_id} is a resource/proxy name, not an Agent tool",
                )
            )
        if tool_id and allowed and tool_id not in allowed:
            issues.append(
                Core8PipelineConsistencyIssue(
                    issue_type="unsupported_tool_selected",
                    severity="error",
                    function=function,
                    tool_id=tool_id,
                    detail=f"{function}/{tool_id} is not in RUNNER_SUPPORTED_TOOLS",
                )
            )


def build_core8_pipeline_consistency_audit(
    blueprint: dict[str, Any],
    *,
    source_path: str = "",
) -> Core8PipelineConsistencyAudit:
    """Audit a Core8 pipeline blueprint without executing tools."""

    issues: list[Core8PipelineConsistencyIssue] = []
    _add_execution_flag_issues(
        issues=issues,
        payload=blueprint,
        scope="blueprint top-level",
    )
    if blueprint.get("schema_version") != CORE8_PIPELINE_BLUEPRINT_SCHEMA_VERSION:
        issues.append(
            Core8PipelineConsistencyIssue(
                issue_type="schema_mismatch",
                severity="error",
                detail=(
                    f"expected {CORE8_PIPELINE_BLUEPRINT_SCHEMA_VERSION}, "
                    f"got {blueprint.get('schema_version')!r}"
                ),
            )
        )

    functions_payload = blueprint.get("functions") or {}
    actual_functions = tuple(functions_payload)
    if set(actual_functions) != set(CORE8_FUNCTIONS):
        issues.append(
            Core8PipelineConsistencyIssue(
                issue_type="function_set_mismatch",
                severity="error",
                detail=(
                    f"expected {list(CORE8_FUNCTIONS)}, got {list(actual_functions)}"
                ),
            )
        )
    if int(blueprint.get("function_count") or 0) != len(CORE8_FUNCTIONS):
        issues.append(
            Core8PipelineConsistencyIssue(
                issue_type="function_count_mismatch",
                severity="error",
                detail=(
                    f"expected function_count={len(CORE8_FUNCTIONS)}, "
                    f"got {blueprint.get('function_count')!r}"
                ),
            )
        )

    computed_status_counts: dict[str, int] = {}
    for row in functions_payload.values():
        if isinstance(row, dict):
            status = str(row.get("status") or "")
            computed_status_counts[status] = computed_status_counts.get(status, 0) + 1
    computed_status_counts = dict(sorted(computed_status_counts.items()))
    if dict(blueprint.get("status_counts") or {}) != computed_status_counts:
        issues.append(
            Core8PipelineConsistencyIssue(
                issue_type="status_counts_mismatch",
                severity="error",
                detail=(
                    f"expected status_counts={computed_status_counts}, "
                    f"got {blueprint.get('status_counts')!r}"
                ),
            )
        )

    if list(blueprint.get("recommended_order") or []) != [
        function
        for function in CORE8_DAG_ORDER
        if function in functions_payload
        and (functions_payload[function] or {}).get("status") in {"ready", "proxy"}
    ]:
        issues.append(
            Core8PipelineConsistencyIssue(
                issue_type="recommended_order_mismatch",
                severity="error",
                detail="recommended_order does not match ready/proxy Core8 DAG order",
            )
        )

    for function in CORE8_FUNCTIONS:
        row = functions_payload.get(function)
        if not isinstance(row, dict):
            continue
        _audit_function(function=function, row=row, issues=issues)

    function_audits: list[Core8PipelineFunctionAudit] = []
    for function in CORE8_FUNCTIONS:
        row = functions_payload.get(function) or {}
        tools = list(row.get("selected_tools") or [])
        function_issues = [issue for issue in issues if issue.function == function]
        function_audits.append(
            Core8PipelineFunctionAudit(
                function=function,
                status=str(row.get("status") or "missing"),
                selected_tool_ids=[
                    str(tool.get("tool_id") or "") for tool in tools
                ],
                selection_policy_source=_selection_policy_source(tools),
                selection_policy_sources=_selection_policy_sources(tools),
                issue_count=len(function_issues),
                issues=function_issues,
            )
        )

    return Core8PipelineConsistencyAudit(
        functions=function_audits,
        issues=issues,
        source_path=source_path,
        blueprint_schema_version=str(blueprint.get("schema_version") or ""),
        function_order=list(actual_functions),
        recommended_order=list(blueprint.get("recommended_order") or []),
    )
