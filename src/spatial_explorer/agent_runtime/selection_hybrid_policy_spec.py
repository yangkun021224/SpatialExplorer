"""No-execution hybrid selection policy specification.

This module records the policy needed before a hybrid selector can replace the
retained static-prior selector. It is deliberately declarative: it does not
execute tools, score outputs, or update the retained selection report.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


SELECTION_HYBRID_POLICY_SPEC_SCHEMA_VERSION = (
    "agent_runtime_selection_hybrid_policy_spec.v1"
)
EXPECTED_HYBRID_POLICY_CONTRACT_SCHEMA_VERSION = (
    "agent_runtime_selection_hybrid_policy_contract.v1"
)
EXPECTED_HYBRID_PREVIEW_SCHEMA_VERSION = "agent_runtime_selection_hybrid_preview.v1"

DEFAULT_TIE_BREAK_POLICY = {
    "primary": "lower_hybrid_rank",
    "secondary": "lower_static_rank",
    "tertiary": "lower_data_feature_rank",
    "quaternary": "tool_id_alphabetical",
}
ACTIVATION_REQUIREMENT_COVERAGE = {
    "decide_static_vs_hybrid_tie_break_policy": "covered_by_tie_break_policy",
    "rebuild_selection_report_only_after_explicit_policy_update": (
        "covered_by_selection_report_update_policy"
    ),
    "record_gpu_runtime_policy_for_shadow_promoted_tools": (
        "covered_by_gpu_runtime_policy"
    ),
    "review_data_feature_top_disagreements": (
        "covered_by_disagreement_review_policy"
    ),
}
EXECUTION_FLAGS = (
    "executes_tools",
    "would_execute",
    "would_score",
    "would_update_selection",
)


@dataclass(frozen=True)
class HybridPolicySpecIssue:
    issue_type: str
    severity: str
    count: int
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SelectionHybridPolicySpec:
    spec_status: str
    activation_allowed: bool
    rank_fusion_weights: dict[str, float]
    tie_break_policy: dict[str, str]
    disagreement_review_policy: dict[str, Any]
    gpu_runtime_policy: dict[str, Any]
    selection_report_update_policy: dict[str, bool]
    activation_requirement_coverage: dict[str, str]
    source_paths: dict[str, str] = field(default_factory=dict)
    issues: list[HybridPolicySpecIssue] = field(default_factory=list)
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
            raise ValueError("SelectionHybridPolicySpec must remain non-executable")

    def _issue_counts(self, severity: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for issue in self.issues:
            if issue.severity != severity:
                continue
            counts[issue.issue_type] = counts.get(issue.issue_type, 0) + issue.count
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SELECTION_HYBRID_POLICY_SPEC_SCHEMA_VERSION,
            "spec_status": self.spec_status,
            "activation_allowed": self.activation_allowed,
            "rank_fusion_weights": dict(self.rank_fusion_weights),
            "tie_break_policy": dict(self.tie_break_policy),
            "disagreement_review_policy": dict(self.disagreement_review_policy),
            "gpu_runtime_policy": dict(self.gpu_runtime_policy),
            "selection_report_update_policy": dict(
                self.selection_report_update_policy
            ),
            "activation_requirement_coverage": dict(
                self.activation_requirement_coverage
            ),
            "blocked_counts": self._issue_counts("blocked"),
            "review_required_counts": self._issue_counts("review_required"),
            "warning_counts": self._issue_counts("warning"),
            "source_paths": dict(self.source_paths),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_update_selection": self.would_update_selection,
            "issues": [issue.to_dict() for issue in self.issues],
        }


def _true_execution_flags(*payloads: tuple[str, dict[str, Any]]) -> list[str]:
    flags: list[str] = []
    for label, payload in payloads:
        flags.extend(f"{label}.{flag}" for flag in EXECUTION_FLAGS if payload.get(flag) is True)
    return flags


def _schema_issues(
    *,
    hybrid_policy_contract: dict[str, Any],
    hybrid_preview: dict[str, Any],
) -> list[HybridPolicySpecIssue]:
    expected = {
        "hybrid_policy_contract": EXPECTED_HYBRID_POLICY_CONTRACT_SCHEMA_VERSION,
        "hybrid_preview": EXPECTED_HYBRID_PREVIEW_SCHEMA_VERSION,
    }
    actual = {
        "hybrid_policy_contract": hybrid_policy_contract.get("schema_version"),
        "hybrid_preview": hybrid_preview.get("schema_version"),
    }
    mismatches = [
        f"{name}={actual[name]!r} expected {schema!r}"
        for name, schema in expected.items()
        if actual[name] != schema
    ]
    if not mismatches:
        return []
    return [
        HybridPolicySpecIssue(
            issue_type="schema_version_mismatch",
            severity="blocked",
            count=len(mismatches),
            detail="; ".join(mismatches),
        )
    ]


def _input_execution_issues(
    *,
    hybrid_policy_contract: dict[str, Any],
    hybrid_preview: dict[str, Any],
) -> list[HybridPolicySpecIssue]:
    flags = _true_execution_flags(
        ("hybrid_policy_contract", hybrid_policy_contract),
        ("hybrid_preview", hybrid_preview),
    )
    if not flags:
        return []
    return [
        HybridPolicySpecIssue(
            issue_type="execution_flag_violation",
            severity="blocked",
            count=len(flags),
            detail="Hybrid policy spec inputs contain execution/update flags: "
            + ", ".join(flags),
        )
    ]


def _contract_issues(
    hybrid_policy_contract: dict[str, Any],
) -> list[HybridPolicySpecIssue]:
    issues: list[HybridPolicySpecIssue] = []
    blocked_counts = dict(hybrid_policy_contract.get("blocked_counts") or {})
    review_counts = dict(hybrid_policy_contract.get("review_required_counts") or {})
    for issue_type, count in sorted(blocked_counts.items()):
        issues.append(
            HybridPolicySpecIssue(
                issue_type=str(issue_type),
                severity="blocked",
                count=int(count),
                detail="Hybrid policy contract reports a blocking issue.",
            )
        )
    for issue_type, count in sorted(review_counts.items()):
        issues.append(
            HybridPolicySpecIssue(
                issue_type=str(issue_type),
                severity="review_required",
                count=int(count),
                detail="Hybrid policy contract requires review before activation.",
            )
        )
    return issues


def _rank_fusion_weights(
    *,
    hybrid_policy_contract: dict[str, Any],
    hybrid_preview: dict[str, Any],
) -> dict[str, float]:
    weights = dict(hybrid_policy_contract.get("rank_fusion_weights") or {})
    if not weights:
        weights = dict(hybrid_preview.get("rank_fusion_weights") or {})
    return {
        "static_rank": float(weights.get("static_rank", 0.6)),
        "data_feature_rank": float(weights.get("data_feature_rank", 0.4)),
    }


def _disagreement_review_policy(
    *,
    hybrid_policy_contract: dict[str, Any],
    hybrid_preview: dict[str, Any],
) -> dict[str, Any]:
    disagreement_count = int(
        (hybrid_policy_contract.get("review_required_counts") or {}).get(
            "data_feature_top_disagreement",
            hybrid_preview.get("data_feature_top_disagreement_count") or 0,
        )
    )
    return {
        "requires_review_before_activation": disagreement_count > 0,
        "data_feature_top_disagreement_count": disagreement_count,
        "current_resolution": (
            "retain_static_top_tool_until_reviewed"
            if disagreement_count
            else "no_disagreement_review_pending"
        ),
    }


def _gpu_runtime_policy(hybrid_preview: dict[str, Any]) -> dict[str, Any]:
    shadow_promoted_gpu_tasks: list[dict[str, str]] = []
    for task in hybrid_preview.get("tasks", []) or []:
        top_static = str(task.get("top_static_tool") or "")
        for candidate in task.get("hybrid_candidates", []) or []:
            if candidate.get("data_feature_signal") != "promoted_by_data_feature_rank":
                continue
            if str(candidate.get("tool_id") or "") == top_static:
                continue
            tool_id = str(candidate.get("tool_id") or "")
            if tool_id in {"stagate", "graphst", "spagcn", "deepst", "adept"}:
                shadow_promoted_gpu_tasks.append(
                    {
                        "leaderboard_id": str(task.get("leaderboard_id") or ""),
                        "tool_id": tool_id,
                    }
                )
    return {
        "shadow_promoted_gpu_tools_require_review": True,
        "runtime_check_required_before_activation": True,
        "shadow_promoted_gpu_candidates": shadow_promoted_gpu_tasks,
    }


def _selection_report_update_policy(
    *,
    policy_update_explicit: bool,
    rebuild_allowed: bool,
) -> dict[str, bool]:
    return {
        "requires_explicit_policy_update": True,
        "current_policy_update_explicit": bool(policy_update_explicit),
        "rebuild_selection_report_allowed": bool(rebuild_allowed),
    }


def _spec_status(
    *,
    issues: list[HybridPolicySpecIssue],
    contract_activation_allowed: bool,
    policy_update_explicit: bool,
) -> str:
    if any(issue.severity == "blocked" for issue in issues):
        return "blocked"
    if contract_activation_allowed and policy_update_explicit:
        return "active_policy_ready"
    return "draft_not_active"


def build_selection_hybrid_policy_spec(
    *,
    hybrid_policy_contract: dict[str, Any],
    hybrid_preview: dict[str, Any],
    contract_source: str = "",
    preview_source: str = "",
    policy_update_explicit: bool = False,
) -> SelectionHybridPolicySpec:
    """Build the declarative hybrid selection policy spec.

    The resulting object is a controlled policy artifact. It can say that a
    future rebuild is allowed only after the upstream contract is activation
    ready and the policy update is explicit.
    """

    issues = [
        *_schema_issues(
            hybrid_policy_contract=hybrid_policy_contract,
            hybrid_preview=hybrid_preview,
        ),
        *_input_execution_issues(
            hybrid_policy_contract=hybrid_policy_contract,
            hybrid_preview=hybrid_preview,
        ),
        *_contract_issues(hybrid_policy_contract),
    ]
    contract_activation_allowed = bool(
        hybrid_policy_contract.get("activation_allowed") is True
        and hybrid_policy_contract.get("contract_status") == "activation_ready"
    )
    status = _spec_status(
        issues=issues,
        contract_activation_allowed=contract_activation_allowed,
        policy_update_explicit=policy_update_explicit,
    )
    activation_allowed = status == "active_policy_ready"
    source_paths = {
        key: value
        for key, value in {
            "hybrid_policy_contract": contract_source,
            "hybrid_preview": preview_source,
        }.items()
        if value
    }
    return SelectionHybridPolicySpec(
        spec_status=status,
        activation_allowed=activation_allowed,
        rank_fusion_weights=_rank_fusion_weights(
            hybrid_policy_contract=hybrid_policy_contract,
            hybrid_preview=hybrid_preview,
        ),
        tie_break_policy=dict(DEFAULT_TIE_BREAK_POLICY),
        disagreement_review_policy=_disagreement_review_policy(
            hybrid_policy_contract=hybrid_policy_contract,
            hybrid_preview=hybrid_preview,
        ),
        gpu_runtime_policy=_gpu_runtime_policy(hybrid_preview),
        selection_report_update_policy=_selection_report_update_policy(
            policy_update_explicit=policy_update_explicit,
            rebuild_allowed=activation_allowed,
        ),
        activation_requirement_coverage=dict(ACTIVATION_REQUIREMENT_COVERAGE),
        source_paths=source_paths,
        issues=issues,
    )
