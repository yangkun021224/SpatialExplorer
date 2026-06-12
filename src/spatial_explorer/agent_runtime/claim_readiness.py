"""Shared strict paper-claim readiness checks for Agent runtime candidates."""

from __future__ import annotations

from typing import Any


def claim_blockers_for_candidate(
    candidate: dict[str, Any] | None,
    *,
    prefix: str = "candidate",
) -> list[str]:
    """Return blockers for a candidate's paper-benchmark claim readiness.

    Claim readiness is intentionally strict: a candidate must explicitly declare
    ``benchmark_claim_ready is True`` and ``metric_claim_gate.passed is True``.
    Missing fields are blockers because absence of a gate is not evidence that a
    result matches the paper benchmark scope.
    """

    if candidate is None:
        return []
    blockers: list[str] = []
    benchmark_claim_ready = candidate.get("benchmark_claim_ready")
    if benchmark_claim_ready is False:
        blockers.append(f"{prefix}_benchmark_claim_ready_false")
    elif benchmark_claim_ready is not True:
        blockers.append(f"{prefix}_benchmark_claim_ready_unknown")

    metric_claim_gate = candidate.get("metric_claim_gate")
    if not isinstance(metric_claim_gate, dict) or "passed" not in metric_claim_gate:
        blockers.append(f"{prefix}_metric_claim_gate_missing")
    elif metric_claim_gate.get("passed") is not True:
        blockers.append(f"{prefix}_metric_claim_gate_not_passed")
    return blockers


def candidate_is_claim_ready(candidate: dict[str, Any] | None) -> bool:
    """Return True only when candidate has explicit positive claim gates."""

    return candidate is not None and not claim_blockers_for_candidate(
        candidate,
        prefix="candidate",
    )
