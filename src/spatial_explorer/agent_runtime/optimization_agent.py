"""Optimization Agent core (Phase 24 P2.5) — blind, data-adaptive {tool x config} selection.

Given a set of candidate runs (each with a config + GT-free blind signals + meta), pick the
candidate a CALIBRATED blind objective prefers, but accept it over a designated `default`
candidate ONLY if it beats the default by a `margin` — otherwise REVERT to the default
(zero downside). A `veto` gate first drops degenerate candidates (implausible K, collapsed
domains). Every decision is logged (calibration evidence).

This is a PURE function: it takes signals already computed by the caller and returns a
`Decision`. It never reads GT (ground truth is used only OFFLINE to calibrate the frozen
objective/margin) and never touches os.environ or the filesystem.

Scoring is RAW (calibrated weights x direction x signal value), NOT z-normalised, so the
`margin` stays in interpretable signal units (e.g. PAS 0.02 matches the existing near-tie
band in orchestrator._select_best_domain_col / biology_markers.pas_biology_select). When
combining multiple signals, the calibration must set weights that account for each signal's
scale (that is the calibration's job, derived offline from objective_study.json).

Design: docs/superpowers/specs/2026-06-21-optimization-agent-design.md
Contract: never raises.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence


@dataclass
class Candidate:
    """One candidate run. ``signals`` are GT-free; ``meta`` may carry k, n_obs, etc.
    (and, in OFFLINE replay/eval only, an 'ari' for scoring — never read by the selector)."""
    id: str
    config: dict[str, Any] = field(default_factory=dict)
    signals: dict[str, float] = field(default_factory=dict)
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class ObjectiveSpec:
    """Frozen calibrated objective: per-signal weight + direction (+1 higher-better, -1 lower-better)."""
    weights: dict[str, float] = field(default_factory=dict)
    directions: dict[str, int] = field(default_factory=dict)


@dataclass
class Decision:
    accepted_id: str
    reverted: bool
    basis: str  # blind_objective | reverted_default | default_vetoed | no_survivors | error
    default_id: str
    margin: float
    scores: dict[str, float | None] = field(default_factory=dict)
    vetoed: dict[str, str] = field(default_factory=dict)
    log: list[dict[str, Any]] = field(default_factory=list)


def _veto_reason(c: Candidate, veto: Mapping[str, Any]) -> str | None:
    """Blind-decidable degeneracy check. Returns a reason string, or None if the candidate passes."""
    k = c.meta.get("k")
    if k is not None:
        k_min = veto.get("k_min")
        k_max = veto.get("k_max")
        if (k_min is not None and k < k_min) or (k_max is not None and k > k_max):
            return f"k={k} outside [{k_min},{k_max}]"
    mcf = c.meta.get("max_cluster_frac")
    if mcf is not None and "max_cluster_frac" in veto and mcf > veto["max_cluster_frac"]:
        return f"max_cluster_frac={mcf:.3f} > {veto['max_cluster_frac']} (domains collapsed)"
    eff = c.meta.get("n_effective_clusters", k)
    if eff is not None and "min_effective_clusters" in veto and eff < veto["min_effective_clusters"]:
        return f"n_effective_clusters={eff} < {veto['min_effective_clusters']} (degenerate)"
    return None


def _score(c: Candidate, objective: ObjectiveSpec) -> float:
    """Raw calibrated composite: sum_s weight[s] * direction[s] * signal[s]. Higher = better."""
    total = 0.0
    for sig, w in objective.weights.items():
        if sig in c.signals and c.signals[sig] is not None:
            direction = objective.directions.get(sig, 1)
            total += float(w) * float(direction) * float(c.signals[sig])
    return total


def select_optimized_candidate(
    candidates: Sequence[Candidate],
    default_id: str,
    objective: ObjectiveSpec,
    *,
    margin: float,
    veto: Mapping[str, Any] | None = None,
) -> Decision:
    """Pick the blind-objective-best candidate iff it beats `default` by `margin`, else revert.

    Args:
        candidates: the small, mechanistic candidate set (the caller's {tool x config} grid).
        default_id: the candidate to revert to (e.g. the current pipeline's pick) — zero downside.
        objective: frozen calibrated objective (weights + directions over blind signals).
        margin: minimum objective-score improvement over the default required to ACCEPT a deviation.
        veto: optional degeneracy thresholds (k_min/k_max/max_cluster_frac/min_effective_clusters).

    Returns:
        Decision with the accepted id, whether it reverted, the basis, per-candidate scores,
        veto reasons, and a full per-candidate log. Never raises.
    """
    veto = dict(veto or {})
    try:
        if not candidates:
            return Decision(accepted_id=default_id, reverted=False, basis="no_survivors",
                            default_id=default_id, margin=margin)

        vetoed: dict[str, str] = {}
        for c in candidates:
            r = _veto_reason(c, veto)
            if r:
                vetoed[c.id] = r

        scores: dict[str, float | None] = {
            c.id: (None if c.id in vetoed else _score(c, objective)) for c in candidates
        }
        log = [
            {"id": c.id, "score": scores[c.id], "vetoed": vetoed.get(c.id),
             "config": dict(c.config), "signals": dict(c.signals)}
            for c in candidates
        ]
        survivors = [c for c in candidates if c.id not in vetoed]

        if not survivors:
            return Decision(accepted_id=default_id, reverted=False, basis="no_survivors",
                            default_id=default_id, margin=margin, scores=scores,
                            vetoed=vetoed, log=log)

        best = max(survivors, key=lambda c: scores[c.id])  # type: ignore[arg-type]

        if default_id in vetoed or default_id not in scores or scores.get(default_id) is None:
            # default is degenerate/absent -> cannot safely revert; take the best survivor.
            return Decision(accepted_id=best.id, reverted=False, basis="default_vetoed",
                            default_id=default_id, margin=margin, scores=scores,
                            vetoed=vetoed, log=log)

        default_score = float(scores[default_id])  # type: ignore[arg-type]
        if best.id != default_id and (float(scores[best.id]) - default_score) >= margin:  # type: ignore[arg-type]
            return Decision(accepted_id=best.id, reverted=False, basis="blind_objective",
                            default_id=default_id, margin=margin, scores=scores,
                            vetoed=vetoed, log=log)

        return Decision(accepted_id=default_id, reverted=True, basis="reverted_default",
                        default_id=default_id, margin=margin, scores=scores,
                        vetoed=vetoed, log=log)
    except Exception as e:  # contract: never raise
        return Decision(accepted_id=default_id, reverted=False, basis=f"error:{type(e).__name__}",
                        default_id=default_id, margin=margin)
