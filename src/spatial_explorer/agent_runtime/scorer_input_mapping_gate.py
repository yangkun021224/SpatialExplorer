"""No-execution gate for applying scorer input mappings to the manifest."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


SCORER_INPUT_MAPPING_GATE_SCHEMA_VERSION = "agent_runtime_scorer_input_mapping_gate.v1"


@dataclass(frozen=True)
class ScorerInputMappingGateCheck:
    gate_name: str
    status: str
    detail: str
    issue_type: str = ""
    count: int = 0

    def __post_init__(self) -> None:
        if self.status not in {"passed", "review_required", "blocked"}:
            raise ValueError("ScorerInputMappingGateCheck.status is invalid")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AgentRuntimeScorerInputMappingGate:
    gates: list[ScorerInputMappingGateCheck]
    eligible_mapping_count: int
    review_required_mapping_count: int
    blocked_mapping_count: int
    source_paths: dict[str, str] = field(default_factory=dict)
    cci_scope_resolution_status: str = ""
    cci_scope_missing_manifest_slice_ids: list[str] = field(default_factory=list)
    cci_scope_missing_prepared_h5ad_slice_ids: list[str] = field(default_factory=list)
    apply_allowed: bool = False
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False
    would_update_selection: bool = False
    would_apply_manifest_changes: bool = False

    def __post_init__(self) -> None:
        if (
            self.executes_tools
            or self.would_execute
            or self.would_score
            or self.would_update_selection
            or self.would_apply_manifest_changes
        ):
            raise ValueError("Scorer input mapping gate must remain non-executable")

    @property
    def gate_status(self) -> str:
        if any(gate.status == "blocked" for gate in self.gates):
            return "blocked"
        if any(gate.status == "review_required" for gate in self.gates):
            return "review_required_before_manifest_update"
        return "apply_ready" if self.apply_allowed else "blocked"

    def _gate_counts(self) -> dict[str, int]:
        counts = {"blocked": 0, "passed": 0, "review_required": 0}
        for gate in self.gates:
            counts[gate.status] += 1
        return counts

    def _issue_counts(self, status: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for gate in self.gates:
            if gate.status != status or not gate.issue_type:
                continue
            counts[gate.issue_type] = counts.get(gate.issue_type, 0) + gate.count
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SCORER_INPUT_MAPPING_GATE_SCHEMA_VERSION,
            "gate_status": self.gate_status,
            "apply_allowed": self.apply_allowed,
            "eligible_mapping_count": self.eligible_mapping_count,
            "review_required_mapping_count": self.review_required_mapping_count,
            "blocked_mapping_count": self.blocked_mapping_count,
            "cci_scope_resolution_status": self.cci_scope_resolution_status,
            "cci_scope_missing_manifest_slice_ids": list(
                self.cci_scope_missing_manifest_slice_ids
            ),
            "cci_scope_missing_prepared_h5ad_slice_ids": list(
                self.cci_scope_missing_prepared_h5ad_slice_ids
            ),
            "gate_counts": self._gate_counts(),
            "blocked_counts": self._issue_counts("blocked"),
            "review_required_counts": self._issue_counts("review_required"),
            "source_paths": dict(self.source_paths),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_update_selection": self.would_update_selection,
            "would_apply_manifest_changes": self.would_apply_manifest_changes,
            "gates": [gate.to_dict() for gate in self.gates],
        }


def _true_flags(payload: dict[str, Any]) -> list[str]:
    return [
        flag
        for flag in (
            "executes_tools",
            "would_execute",
            "would_score",
            "would_update_selection",
            "would_apply_manifest_changes",
        )
        if payload.get(flag) is True
    ]


def _schema_gate(mapping_preview: dict[str, Any]) -> ScorerInputMappingGateCheck:
    expected = "agent_runtime_scorer_input_manifest_mapping_preview.v1"
    actual = mapping_preview.get("schema_version")
    if actual != expected:
        return ScorerInputMappingGateCheck(
            gate_name="schema_version",
            status="blocked",
            issue_type="schema_version_mismatch",
            count=1,
            detail=f"mapping_preview={actual!r} expected {expected!r}",
        )
    return ScorerInputMappingGateCheck(
        gate_name="schema_version",
        status="passed",
        detail="Mapping preview schema matches expected version.",
    )


def _execution_flag_gate(mapping_preview: dict[str, Any]) -> ScorerInputMappingGateCheck:
    flags = _true_flags(mapping_preview)
    if flags:
        return ScorerInputMappingGateCheck(
            gate_name="no_execution_or_apply_flags",
            status="blocked",
            issue_type="execution_flag_violation",
            count=len(flags),
            detail="Mapping preview contains execution/apply flags: " + ", ".join(flags),
        )
    return ScorerInputMappingGateCheck(
        gate_name="no_execution_or_apply_flags",
        status="passed",
        detail="Mapping preview is non-executable and does not apply manifest changes.",
    )


def _blocked_mapping_gate(blocked_count: int) -> ScorerInputMappingGateCheck:
    if blocked_count:
        return ScorerInputMappingGateCheck(
            gate_name="blocked_mappings",
            status="blocked",
            issue_type="blocked_mapping",
            count=blocked_count,
            detail="One or more proposed scorer input mappings are blocked.",
        )
    return ScorerInputMappingGateCheck(
        gate_name="blocked_mappings",
        status="passed",
        detail="No scorer input mappings are blocked in the preview.",
    )


def _scope_warning_gate(warning_count: int) -> ScorerInputMappingGateCheck:
    if warning_count:
        return ScorerInputMappingGateCheck(
            gate_name="scope_warnings",
            status="review_required",
            issue_type="scope_warning",
            count=warning_count,
            detail=(
                "Some proposed scorer input mappings carry scope warnings and require "
                "review before the retained execution manifest is updated."
            ),
        )
    return ScorerInputMappingGateCheck(
        gate_name="scope_warnings",
        status="passed",
        detail="No proposed scorer input mappings carry scope warnings.",
    )


def _mapping_counts(mapping_preview: dict[str, Any]) -> tuple[int, int, int]:
    eligible = 0
    review_required = 0
    blocked = 0
    for mapping in mapping_preview.get("mappings") or []:
        status = str(mapping.get("status") or "")
        if status != "proposed_mapping":
            continue
        if mapping.get("scope_warnings") or []:
            review_required += 1
        else:
            eligible += 1
    blocked = int(mapping_preview.get("blocked_mapping_count") or 0)
    return eligible, review_required, blocked


def build_scorer_input_mapping_gate(
    *,
    mapping_preview: dict[str, Any],
    cci_scope_resolution_audit: dict[str, Any] | None = None,
    mapping_preview_source: str = "",
    cci_scope_resolution_audit_source: str = "",
) -> AgentRuntimeScorerInputMappingGate:
    """Build a pure gate for deciding whether scorer mappings may update a manifest."""

    eligible_count, review_required_count, blocked_count = _mapping_counts(mapping_preview)
    cci_scope_status = ""
    cci_missing_manifest: list[str] = []
    cci_missing_prepared: list[str] = []
    if cci_scope_resolution_audit is not None:
        if (
            cci_scope_resolution_audit.get("schema_version")
            != "agent_runtime_cci_scope_resolution_audit.v1"
        ):
            cci_scope_status = "schema_mismatch"
        else:
            cci_scope_status = str(cci_scope_resolution_audit.get("audit_status") or "")
            cci_missing_manifest = [
                str(item)
                for item in cci_scope_resolution_audit.get("missing_manifest_slice_ids") or []
            ]
            cci_missing_prepared = [
                str(item)
                for item in cci_scope_resolution_audit.get("missing_prepared_h5ad_slice_ids") or []
            ]
    gates = [
        _schema_gate(mapping_preview),
        _execution_flag_gate(mapping_preview),
        _blocked_mapping_gate(blocked_count),
        _scope_warning_gate(review_required_count),
    ]
    apply_allowed = all(gate.status == "passed" for gate in gates)
    return AgentRuntimeScorerInputMappingGate(
        gates=gates,
        eligible_mapping_count=eligible_count,
        review_required_mapping_count=review_required_count,
        blocked_mapping_count=blocked_count,
        source_paths={
            key: value
            for key, value in {
                "mapping_preview": mapping_preview_source,
                "cci_scope_resolution_audit": cci_scope_resolution_audit_source,
            }.items()
            if value
        },
        cci_scope_resolution_status=cci_scope_status,
        cci_scope_missing_manifest_slice_ids=cci_missing_manifest,
        cci_scope_missing_prepared_h5ad_slice_ids=cci_missing_prepared,
        apply_allowed=apply_allowed,
    )
