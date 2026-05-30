"""Integration tests for Orchestrator.debate_plan — planner/analyst/moderator
wired together with mock LLM responses. No real LLM, no Jupyter kernel.

Phase 5.x P5X-4 (commit 3/4). Covers the debate state machine's three key
branches: early_stop on approval, force_revise → continue → early_stop,
and scout_report=None backward-compat.
"""
from __future__ import annotations


def _mk_plan(n: int = 2) -> list[dict]:
    return [
        {"step_number": i + 1, "name": f"step_{i+1}", "goal": f"do thing {i+1}",
         "skill_category": "spatial_domain_detection",
         "primary_tool_id": "banksy",
         "success_criteria": "adata.obs['banksy_domains'] exists"}
        for i in range(n)
    ]


def _mk_review(verdict: str = "approved", score: float = 8.5) -> dict:
    return {
        "verdict": verdict,
        "llm_verdict": verdict,
        "overall_score": score,
        "reasoning": "stub",
        "suggestions": [],
    }


class _MockPlanner:
    """Minimal planner with generate_plan_llm / revise_plan_llm."""

    def __init__(self):
        self.generate_calls = 0
        self.revise_calls = 0

    def generate_plan_llm(self, user_goal, data_summary, tissue_type,
                          scout_report=None, morphology_summary=None,
                          platform_context=None):
        self.generate_calls += 1
        return _mk_plan()

    def revise_plan_llm(self, plan, review, user_goal, data_summary,
                        scout_report=None, morphology_summary=None,
                        platform_context=None):
        self.revise_calls += 1
        return _mk_plan(n=3)


class _MockAnalyst:
    """Analyst whose review_plan response is scripted per round."""

    def __init__(self, reviews: list[dict]):
        self._reviews = list(reviews)
        self.review_calls = 0

    def review_plan(self, plan, user_goal, data_summary,
                    scout_report=None, platform_context=None):
        idx = min(self.review_calls, len(self._reviews) - 1)
        self.review_calls += 1
        return self._reviews[idx]


class _MockModerator:
    """Moderator whose score_round response is scripted per round."""

    def __init__(self, verdicts: list[dict]):
        # verdicts is list of dict with keys: verdict, total, reasoning, scores
        self._verdicts = list(verdicts)
        self.call_count = 0
        self.last_scout_report = None

    def score_round(self, plan, analyst_review, user_goal, data_summary,
                    round_number, max_rounds, scout_report=None):
        from spatial_explorer.agents.moderator_agent import ModeratorVerdict
        idx = min(self.call_count, len(self._verdicts) - 1)
        entry = self._verdicts[idx]
        self.call_count += 1
        self.last_scout_report = scout_report
        return ModeratorVerdict(
            round_number=round_number,
            scores=entry.get("scores", {}),
            total=entry["total"],
            verdict=entry["verdict"],
            reasoning=entry.get("reasoning", ""),
        )


def _make_orchestrator(planner, analyst, moderator):
    from spatial_explorer.agents.orchestrator import Orchestrator

    # Pass moderator explicitly so lazy-init doesn't reach for real LLM.
    # Planner/analyst just need the debate-relevant methods; interpreter/
    # validator aren't touched by debate_plan.
    return Orchestrator(
        planner=planner,
        analyst=analyst,
        interpreter=None,
        validator=None,
        vlm=None,
        moderator=moderator,
    )


def test_debate_loop_early_stop_on_first_round_approval():
    planner = _MockPlanner()
    analyst = _MockAnalyst([_mk_review(verdict="approved", score=9.0)])
    moderator = _MockModerator([
        {"verdict": "early_stop", "total": 9.5, "reasoning": "solid plan"},
    ])
    orch = _make_orchestrator(planner, analyst, moderator)

    plan, history, verdicts = orch.debate_plan(
        user_goal="find spatial domains",
        data_summary="synthetic data",
        max_rounds=3,
    )

    assert len(plan) == 2
    assert len(history) == 1
    assert len(verdicts) == 1
    assert verdicts[0]["verdict"] == "early_stop"
    assert planner.generate_calls == 1
    assert planner.revise_calls == 0
    assert moderator.call_count == 1


def test_debate_loop_force_revise_then_converge():
    """R1 force_revise(4.0) → R2 continue_debate(5.0) → R3 early_stop(8.0)."""
    planner = _MockPlanner()
    analyst = _MockAnalyst([
        _mk_review(verdict="rejected", score=4.0),  # R1
        _mk_review(verdict="rejected", score=6.0),  # R2
        _mk_review(verdict="approved", score=8.5),  # R3
    ])
    moderator = _MockModerator([
        {"verdict": "force_revise", "total": 4.0, "reasoning": "redo"},
        {"verdict": "continue_debate", "total": 5.0, "reasoning": "better"},
        {"verdict": "early_stop", "total": 8.5, "reasoning": "converged"},
    ])
    orch = _make_orchestrator(planner, analyst, moderator)

    plan, history, verdicts = orch.debate_plan(
        user_goal="stabilize", data_summary="synthetic", max_rounds=3,
    )

    assert len(history) == 3
    assert len(verdicts) == 3
    assert [v["verdict"] for v in verdicts] == [
        "force_revise", "continue_debate", "early_stop",
    ]
    # Planner called: generate R1 + revise R2 + revise R3 = 1 + 2
    assert planner.generate_calls == 1
    assert planner.revise_calls == 2
    # Final plan comes from the R3 revise (3 steps)
    assert len(plan) == 3


def test_debate_without_scout_report_preserves_backward_compat():
    """scout_report=None path must still complete. Moderator sees None."""
    planner = _MockPlanner()
    analyst = _MockAnalyst([_mk_review(verdict="approved", score=9.0)])
    moderator = _MockModerator([
        {"verdict": "early_stop", "total": 9.0, "reasoning": "OK"},
    ])
    orch = _make_orchestrator(planner, analyst, moderator)

    plan, history, verdicts = orch.debate_plan(
        user_goal="no scout", data_summary="synthetic",
        scout_report=None,
    )

    assert len(verdicts) == 1
    assert moderator.last_scout_report is None
