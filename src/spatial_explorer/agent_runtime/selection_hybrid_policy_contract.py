"""No-execution activation contract for a hybrid selection policy."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


SELECTION_HYBRID_POLICY_CONTRACT_SCHEMA_VERSION = (
    "agent_runtime_selection_hybrid_policy_contract.v1"
)

ACTIVATION_REQUIREMENTS = [
    "review_data_feature_top_disagreements",
    "decide_static_vs_hybrid_tie_break_policy",
    "record_gpu_runtime_policy_for_shadow_promoted_tools",
    "rebuild_selection_report_only_after_explicit_policy_update",
]


@dataclass(frozen=True)
class HybridPolicyGate:
    gate_name: str
    status: str
    detail: str
    issue_type: str = ""
    count: int = 0

    def __post_init__(self) -> None:
        if self.status not in {"passed", "review_required", "blocked"}:
            raise ValueError("HybridPolicyGate.status is invalid")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SelectionHybridPolicyContract:
    gates: list[HybridPolicyGate]
    rank_fusion_weights: dict[str, float]
    source_paths: dict[str, str] = field(default_factory=dict)
    activation_requirements: list[str] = field(default_factory=lambda: list(ACTIVATION_REQUIREMENTS))
    activation_allowed: bool = False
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
            raise ValueError("SelectionHybridPolicyContract must remain non-executable")

    @property
    def contract_status(self) -> str:
        if any(gate.status == "blocked" for gate in self.gates):
            return "blocked"
        if any(gate.status == "review_required" for gate in self.gates):
            return "review_required_before_activation"
        return "activation_ready" if self.activation_allowed else "blocked"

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
            "schema_version": SELECTION_HYBRID_POLICY_CONTRACT_SCHEMA_VERSION,
            "contract_status": self.contract_status,
            "activation_allowed": self.activation_allowed,
            "rank_fusion_weights": dict(self.rank_fusion_weights),
            "gate_counts": self._gate_counts(),
            "blocked_counts": self._issue_counts("blocked"),
            "review_required_counts": self._issue_counts("review_required"),
            "activation_requirements": list(self.activation_requirements),
            "source_paths": dict(self.source_paths),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_update_selection": self.would_update_selection,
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
        )
        if payload.get(flag) is True
    ]


def _execution_flag_gate(
    *,
    hybrid_preview: dict[str, Any],
    handoff_review: dict[str, Any],
) -> HybridPolicyGate:
    flags: list[str] = []
    for context, payload in (
        ("hybrid_preview", hybrid_preview),
        ("handoff_review", handoff_review),
    ):
        flags.extend(f"{context}.{flag}" for flag in _true_flags(payload))
    if flags:
        return HybridPolicyGate(
            gate_name="no_execution_flags",
            status="blocked",
            issue_type="execution_flag_violation",
            count=len(flags),
            detail="Hybrid policy inputs contain execution/update flags: " + ", ".join(flags),
        )
    return HybridPolicyGate(
        gate_name="no_execution_flags",
        status="passed",
        detail="Hybrid policy inputs are non-executable and do not update selection.",
    )


def _schema_gate(hybrid_preview: dict[str, Any], handoff_review: dict[str, Any]) -> HybridPolicyGate:
    expected = {
        "hybrid_preview": "agent_runtime_selection_hybrid_preview.v1",
        "handoff_review": "agent_runtime_selection_handoff_review.v1",
    }
    actual = {
        "hybrid_preview": hybrid_preview.get("schema_version"),
        "handoff_review": handoff_review.get("schema_version"),
    }
    mismatches = [
        f"{name}={actual[name]!r} expected {schema!r}"
        for name, schema in expected.items()
        if actual[name] != schema
    ]
    if mismatches:
        return HybridPolicyGate(
            gate_name="schema_versions",
            status="blocked",
            issue_type="schema_version_mismatch",
            count=len(mismatches),
            detail="; ".join(mismatches),
        )
    return HybridPolicyGate(
        gate_name="schema_versions",
        status="passed",
        detail="Hybrid preview and handoff review schemas match expected versions.",
    )


def _hybrid_order_gate(hybrid_preview: dict[str, Any]) -> HybridPolicyGate:
    changed_count = int(hybrid_preview.get("hybrid_order_changed_count") or 0)
    if changed_count:
        return HybridPolicyGate(
            gate_name="hybrid_order_stability",
            status="blocked",
            issue_type="hybrid_order_changed",
            count=changed_count,
            detail="Hybrid preview changes retained static candidate order.",
        )
    return HybridPolicyGate(
        gate_name="hybrid_order_stability",
        status="passed",
        detail="Hybrid preview does not change retained static candidate order.",
    )


def _data_feature_disagreement_gate(hybrid_preview: dict[str, Any]) -> HybridPolicyGate:
    disagreement_count = int(
        hybrid_preview.get("data_feature_top_disagreement_count") or 0
    )
    if disagreement_count:
        return HybridPolicyGate(
            gate_name="data_feature_top_disagreement",
            status="review_required",
            issue_type="data_feature_top_disagreement",
            count=disagreement_count,
            detail=(
                "Data-feature top candidates disagree with retained static top "
                "candidates and require policy review before activation."
            ),
        )
    return HybridPolicyGate(
        gate_name="data_feature_top_disagreement",
        status="passed",
        detail="Data-feature and retained static top candidates agree.",
    )


def build_selection_hybrid_policy_contract(
    *,
    hybrid_preview: dict[str, Any],
    handoff_review: dict[str, Any],
    hybrid_preview_source: str = "",
    handoff_review_source: str = "",
) -> SelectionHybridPolicyContract:
    """Build a pure activation contract for future hybrid selector promotion."""

    gates = [
        _schema_gate(hybrid_preview, handoff_review),
        _execution_flag_gate(
            hybrid_preview=hybrid_preview,
            handoff_review=handoff_review,
        ),
        _hybrid_order_gate(hybrid_preview),
        _data_feature_disagreement_gate(hybrid_preview),
    ]
    activation_allowed = all(gate.status == "passed" for gate in gates)
    source_paths = {
        key: value
        for key, value in {
            "hybrid_preview": hybrid_preview_source,
            "handoff_review": handoff_review_source,
        }.items()
        if value
    }
    return SelectionHybridPolicyContract(
        gates=gates,
        rank_fusion_weights=dict(hybrid_preview.get("rank_fusion_weights") or {}),
        source_paths=source_paths,
        activation_allowed=activation_allowed,
    )
