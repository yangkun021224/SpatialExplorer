"""Unit tests for ModeratorAgent (Phase 4 Task 4.3-a)."""
from __future__ import annotations

import pytest


@pytest.fixture
def fake_plan() -> list[dict]:
    return [
        {"name": "Preprocessing", "goal": "Normalize",
         "selected_tools": ["scanpy"]},
        {"name": "Spatial Domains", "goal": "Detect domains",
         "selected_tools": ["banksy", "graphst"]},
    ]


@pytest.fixture
def fake_review() -> dict:
    return {
        "verdict": "approved",
        "overall_score": 8,
        "reasoning": "Plan is comprehensive.",
        "suggestions": ["Consider STAGATE as alt"],
    }


# ----------------------------------------------------------------------
# _coerce_verdict
# ----------------------------------------------------------------------
def test_coerce_verdict_clamps_scores():
    from spatial_explorer.agents.moderator_agent import ModeratorAgent

    raw = {
        "scores": {
            "tool_alignment_with_scout": 99,
            "step_coverage": -2,
            "risk_mitigation": 1,
            "scientific_logic": 5,
        },
        "total": 11,
        "verdict": "early_stop",
        "reasoning": "ok",
    }
    v = ModeratorAgent._coerce_verdict(raw, round_number=1)
    assert v.scores == {
        "tool_alignment_with_scout": 3,
        "step_coverage": 0,
        "risk_mitigation": 1,
        "scientific_logic": 2,
    }
    # Total should be recomputed because LLM total disagrees with sum
    assert v.total == 6.0
    assert v.verdict == "early_stop"


def test_coerce_verdict_invalid_verdict_falls_back():
    from spatial_explorer.agents.moderator_agent import ModeratorAgent

    raw = {"scores": {}, "total": 5, "verdict": "kill_it_with_fire"}
    v = ModeratorAgent._coerce_verdict(raw, round_number=2)
    assert v.verdict == "continue_debate"


def test_coerce_verdict_handles_garbage_scores():
    from spatial_explorer.agents.moderator_agent import ModeratorAgent

    raw = {
        "scores": {
            "tool_alignment_with_scout": "NaN",
            "step_coverage": None,
        },
        "verdict": "continue_debate",
    }
    v = ModeratorAgent._coerce_verdict(raw, round_number=1)
    assert v.scores["tool_alignment_with_scout"] == 0
    assert v.scores["step_coverage"] == 0
    assert v.total == 0.0


# ----------------------------------------------------------------------
# threshold enforcement
# ----------------------------------------------------------------------
def test_enforce_thresholds_force_revise_on_low_score():
    from spatial_explorer.agents.moderator_agent import (
        ModeratorAgent, ModeratorVerdict,
    )

    mod = ModeratorAgent()
    v = ModeratorVerdict(
        round_number=1, scores={}, total=3.0,
        verdict="continue_debate", reasoning="",
    )
    out = mod._enforce_thresholds(v, max_rounds=3)
    assert out.verdict == "force_revise"


def test_enforce_thresholds_early_stop_on_high_score():
    from spatial_explorer.agents.moderator_agent import (
        ModeratorAgent, ModeratorVerdict,
    )

    mod = ModeratorAgent()
    v = ModeratorVerdict(
        round_number=2, scores={}, total=9.5,
        verdict="continue_debate", reasoning="",
    )
    out = mod._enforce_thresholds(v, max_rounds=3)
    assert out.verdict == "early_stop"


def test_enforce_thresholds_final_round_always_terminates():
    from spatial_explorer.agents.moderator_agent import (
        ModeratorAgent, ModeratorVerdict,
    )

    mod = ModeratorAgent()
    v = ModeratorVerdict(
        round_number=3, scores={}, total=6.0,
        verdict="continue_debate", reasoning="",
    )
    out = mod._enforce_thresholds(v, max_rounds=3)
    assert out.verdict == "early_stop"


# ----------------------------------------------------------------------
# _format_scout
# ----------------------------------------------------------------------
def test_format_scout_none_returns_neutral_hint():
    from spatial_explorer.agents.moderator_agent import ModeratorAgent

    s = ModeratorAgent._format_scout(None)
    assert "no scout" in s.lower()


def test_format_scout_dict_with_tools():
    from spatial_explorer.agents.moderator_agent import ModeratorAgent

    d = {"top_tools": [
        {"name": "BANKSY", "category": "spatial_domain_detection", "score": 7.0},
        {"name": "Novae", "category": "spatial_domain_detection", "score": 7.0},
    ]}
    s = ModeratorAgent._format_scout(d)
    assert "BANKSY" in s
    assert "Novae" in s


def test_format_scout_object_with_summary_for_planner():
    from spatial_explorer.agents.moderator_agent import ModeratorAgent

    class FakeScout:
        def summary_for_planner(self):
            return "Top: BANKSY (banksy) score=7.0"

    s = ModeratorAgent._format_scout(FakeScout())
    assert "BANKSY" in s


# ----------------------------------------------------------------------
# score_round — mocked LLM
# ----------------------------------------------------------------------
def test_score_round_happy_path(monkeypatch, fake_plan, fake_review):
    import spatial_explorer.agents.llm_utils as llm_utils
    from spatial_explorer.agents.moderator_agent import ModeratorAgent

    captured = {}

    def fake_llm_call_json(messages, max_tokens=600, temperature=0):
        captured["messages"] = messages
        return {
            "scores": {
                "tool_alignment_with_scout": 3,
                "step_coverage": 3,
                "risk_mitigation": 2,
                "scientific_logic": 2,
            },
            "total": 10,
            "verdict": "early_stop",
            "reasoning": "Strong plan, scout-aligned.",
        }

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm_call_json)
    # Also patch the symbol on whichever module imported it
    import spatial_explorer.agents.moderator_agent as mod_mod
    monkeypatch.setattr(mod_mod, "llm_call_json", fake_llm_call_json, raising=False)

    mod = ModeratorAgent()
    v = mod.score_round(
        plan=fake_plan, analyst_review=fake_review,
        user_goal="Find domains", data_summary="2k spots",
        round_number=2, max_rounds=3,
    )
    assert v.total == 10.0
    assert v.verdict == "early_stop"
    assert "BANKSY" not in (captured["messages"][0]["content"])  # no scout passed
    assert v.error == ""


def test_score_round_llm_failure_returns_neutral(monkeypatch):
    from spatial_explorer.agents.moderator_agent import ModeratorAgent
    import spatial_explorer.agents.llm_utils as llm_utils

    def boom(**kwargs):
        raise RuntimeError("proxy 524")

    monkeypatch.setattr(llm_utils, "llm_call_json", boom)

    mod = ModeratorAgent()
    v = mod.score_round(
        plan=[], analyst_review={"verdict": "rejected"},
        user_goal="x", data_summary="y",
        round_number=1, max_rounds=3,
    )
    assert v.verdict == "continue_debate"
    assert v.total == 5.0
    assert v.error.startswith("LLM call failed")


def test_score_round_low_score_overrides_to_force_revise(monkeypatch, fake_plan, fake_review):
    from spatial_explorer.agents.moderator_agent import ModeratorAgent
    import spatial_explorer.agents.llm_utils as llm_utils

    def fake_llm(**kwargs):
        return {
            "scores": {
                "tool_alignment_with_scout": 0,
                "step_coverage": 1,
                "risk_mitigation": 1,
                "scientific_logic": 1,
            },
            "total": 3,
            "verdict": "continue_debate",  # LLM said continue, threshold says force_revise
            "reasoning": "Misaligned tools.",
        }

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm)

    mod = ModeratorAgent()
    v = mod.score_round(
        plan=fake_plan, analyst_review=fake_review,
        user_goal="x", data_summary="y",
        round_number=1, max_rounds=3,
    )
    assert v.total == 3.0
    assert v.verdict == "force_revise"  # threshold override


# ----------------------------------------------------------------------
# Verdict serialization
# ----------------------------------------------------------------------
def test_verdict_to_dict_roundtrip():
    from spatial_explorer.agents.moderator_agent import ModeratorVerdict

    v = ModeratorVerdict(
        round_number=1,
        scores={"tool_alignment_with_scout": 2},
        total=7.0,
        verdict="continue_debate",
        reasoning="ok",
    )
    d = v.to_dict()
    assert d["round_number"] == 1
    assert d["total"] == 7.0
    assert d["verdict"] == "continue_debate"
    assert d["scores"]["tool_alignment_with_scout"] == 2
