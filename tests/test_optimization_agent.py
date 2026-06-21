"""Phase 24 P2.5 — the optimization Agent core (pure function).

Blind, data-adaptive {tool x config} selection with a calibrated objective, a veto
gate for degenerate candidates, and a zero-downside accept/revert-vs-default margin.
GT is NEVER an input signal here (it only calibrates the frozen objective/margin offline).

Design: docs/superpowers/specs/2026-06-21-optimization-agent-design.md
"""
from __future__ import annotations

import json
from pathlib import Path

from spatial_explorer.agent_runtime.optimization_agent import (
    Candidate,
    ObjectiveSpec,
    select_optimized_candidate,
)

_PAS_MIN = ObjectiveSpec(weights={"pas": 1.0}, directions={"pas": -1})  # lower PAS = better


def _c(cid, pas, k=7, **meta):
    return Candidate(id=cid, config={"seed": cid}, signals={"pas": pas}, meta={"k": k, **meta})


def test_accepts_candidate_that_beats_default_by_margin():
    cands = [_c("default", pas=0.30), _c("cand", pas=0.10)]  # cand clearly more coherent
    d = select_optimized_candidate(cands, default_id="default", objective=_PAS_MIN, margin=0.02)
    assert d.accepted_id == "cand"
    assert d.reverted is False
    assert d.basis == "blind_objective"


def test_reverts_to_default_when_within_margin():
    cands = [_c("default", pas=0.30), _c("cand", pas=0.295)]  # negligibly better -> not worth it
    d = select_optimized_candidate(cands, default_id="default", objective=_PAS_MIN, margin=0.02)
    assert d.accepted_id == "default"
    assert d.reverted is True
    assert d.basis == "reverted_default"


def test_reverts_when_default_is_already_best():
    cands = [_c("default", pas=0.10), _c("cand", pas=0.40)]
    d = select_optimized_candidate(cands, default_id="default", objective=_PAS_MIN, margin=0.02)
    assert d.accepted_id == "default"
    assert d.reverted is True


def test_veto_drops_degenerate_then_picks_among_survivors():
    # 'cand' has the best PAS but collapsed to k=1 -> must be vetoed; default survives.
    cands = [_c("default", pas=0.30, k=7), _c("cand", pas=0.01, k=1)]
    d = select_optimized_candidate(
        cands, default_id="default", objective=_PAS_MIN, margin=0.02,
        veto={"k_min": 2, "k_max": 20},
    )
    assert "cand" in d.vetoed
    assert "k" in d.vetoed["cand"].lower()
    assert d.accepted_id == "default"  # only survivor / default


def test_default_vetoed_falls_back_to_best_survivor():
    cands = [_c("default", pas=0.30, k=1), _c("cand", pas=0.20, k=7)]
    d = select_optimized_candidate(
        cands, default_id="default", objective=_PAS_MIN, margin=0.02,
        veto={"k_min": 2, "k_max": 20},
    )
    assert "default" in d.vetoed
    assert d.accepted_id == "cand"
    assert d.basis == "default_vetoed"


def test_provenance_log_is_complete():
    cands = [_c("default", pas=0.30), _c("a", pas=0.10), _c("b", pas=0.25)]
    d = select_optimized_candidate(cands, default_id="default", objective=_PAS_MIN, margin=0.02)
    logged = {e["id"] for e in d.log}
    assert logged == {"default", "a", "b"}
    for e in d.log:
        assert {"id", "score", "vetoed", "signals"} <= set(e.keys())
    assert set(d.scores.keys()) == {"default", "a", "b"}


def test_fidelity_axis_accepts_paper_when_blind_signal_better():
    # Generality demo: candidates = {smoke, paper}; a blind 'coherence' signal (higher better)
    # prefers paper -> Agent accepts paper (the headroom/self-acceptance path).
    obj = ObjectiveSpec(weights={"coherence": 1.0}, directions={"coherence": +1})
    cands = [
        Candidate(id="smoke", config={"epochs": 2}, signals={"coherence": 0.40}, meta={"k": 7}),
        Candidate(id="paper", config={"epochs": 200}, signals={"coherence": 0.80}, meta={"k": 7}),
    ]
    d = select_optimized_candidate(cands, default_id="smoke", objective=obj, margin=0.02)
    assert d.accepted_id == "paper"
    assert d.reverted is False


def test_sdd_replay_never_regresses_vs_pas_min():
    """On the REAL 12-slice study, objective=PAS-min + default=current-pas-min-pick must
    reproduce the current pipeline exactly (accepted == pas-min), i.e. zero downside."""
    repo = Path(__file__).resolve().parent.parent
    data = json.loads((repo / "docs/tier2/objective_study.json").read_text())
    assert data, "objective_study.json missing"
    for sid, blk in data.items():
        rows = blk["rows"]
        K = blk.get("K", 7)
        cands = [
            Candidate(id=f"seed{r['seed']}", config={"seed": r["seed"]},
                      signals={"pas": float(r["pas"])}, meta={"k": K, "ari": float(r["ari"])})
            for r in rows
        ]
        pas_min = min(cands, key=lambda c: c.signals["pas"])
        d = select_optimized_candidate(cands, default_id=pas_min.id, objective=_PAS_MIN, margin=0.02)
        # current pipeline picks pas-min; the Agent must never return a worse-ARI candidate
        acc = next(c for c in cands if c.id == d.accepted_id)
        assert acc.meta["ari"] >= pas_min.meta["ari"] - 1e-9, f"{sid}: regressed below pas_min"
        assert d.accepted_id == pas_min.id  # with objective==PAS, best==default -> reverts to it
