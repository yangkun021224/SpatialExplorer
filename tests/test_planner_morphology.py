"""Unit tests for PlannerAgent morphology_summary plumbing (Phase 4 Task 4.4-e).

Covers:
- _build_scout_context_section morphology section injection
- generate_plan_llm threading morphology to LLM messages
- revise_plan_llm threading morphology to LLM messages
- backward compatibility (no morphology arg keeps old behavior)
- partial-scout fallback (morphology surfaced even when scout is None/malformed)

All LLM calls mocked; no real Anthropic / no real tools.json.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pytest


# ----------------------------------------------------------------------
# Fakes (mirror test_planner_inject_fix.py for consistency)
# ----------------------------------------------------------------------
@dataclass
class _FakeSkill:
    name: str
    category: str
    tools: list = field(default_factory=list)


class _FakeSkillManager:
    def __init__(self, skills=None):
        self._skills = {s.category: s for s in (skills or [])}

    def list_skills(self):
        return list(self._skills.values())

    def get_skill_by_category(self, c):
        return self._skills.get(c)


class _FakeToolSelector:
    def list_categories(self):
        return ["spatial_domain_detection"]

    def get_tools_by_category(self, c):
        return [{"id": "banksy"}, {"id": "graphst"}]


def _make_planner():
    from spatial_explorer.agents.planner_agent import PlannerAgent
    return PlannerAgent(
        skill_manager=_FakeSkillManager([
            _FakeSkill("Spatial Domain Detection",
                       "spatial_domain_detection",
                       tools=["banksy", "graphst"]),
        ]),
        tool_selector=_FakeToolSelector(),
    )


@dataclass
class _FakeProfile:
    n_obs: int = 2500
    scale_bin: str = "medium"
    sparsity_bin: str = "medium"
    platform_guess: str = "visium"
    species_guess: str = "human"
    morans_I_top20_min: float = 0.10
    morans_I_top20_max: float = 0.50
    morans_I_top20_mean: float = 0.30
    has_ground_truth: bool = False
    ground_truth_n_classes: int | None = None


@dataclass
class _FakeTopo:
    topology_label: str = "discrete_patches"
    confidence: str = "high"
    reasoning: str = "Max Moran's I=0.5 with regional markers."


@dataclass
class _FakeMatch:
    tool_id: str = "banksy"
    tool_name: str = "BANKSY"
    score: float = 7.0
    rationale: list = field(default_factory=lambda: ["topology fit"])
    warnings: list = field(default_factory=list)


@dataclass
class _FakeScoutReport:
    profile: _FakeProfile = field(default_factory=_FakeProfile)
    topology: _FakeTopo = field(default_factory=_FakeTopo)
    tool_recommendations: dict = field(default_factory=lambda: {
        "spatial_domain_detection": [_FakeMatch()],
    })


# ----------------------------------------------------------------------
# _build_scout_context_section morphology injection
# ----------------------------------------------------------------------
def test_scout_section_omits_morphology_when_none():
    planner = _make_planner()
    section = planner._build_scout_context_section(
        _FakeScoutReport(), morphology_summary=None,
    )
    assert "Tissue Morphology" not in section
    assert "Tissue Topology" in section  # baseline still present


def test_scout_section_omits_morphology_when_whitespace():
    planner = _make_planner()
    section = planner._build_scout_context_section(
        _FakeScoutReport(), morphology_summary="   \n  ",
    )
    assert "Tissue Morphology" not in section


def test_scout_section_injects_morphology_between_topology_and_tools():
    planner = _make_planner()
    morph = "Tissue type: cortex\nIdentified 4 regions"
    section = planner._build_scout_context_section(
        _FakeScoutReport(), morphology_summary=morph,
    )
    assert "### Tissue Morphology (H&E, VLM-extracted)" in section
    assert "Identified 4 regions" in section
    # Position: morphology after topology, before tool recommendations
    topo_idx = section.index("Tissue Topology")
    morph_idx = section.index("Tissue Morphology")
    tools_idx = section.index("Top Tool Recommendations")
    assert topo_idx < morph_idx < tools_idx


def test_scout_section_partial_fallback_when_scout_is_none():
    """Even when scout is missing, morphology must still surface."""
    planner = _make_planner()
    section = planner._build_scout_context_section(
        scout_report=None, morphology_summary="Tissue type: brain",
    )
    assert section  # non-empty
    assert "partial — scout unavailable" in section
    assert "Tissue type: brain" in section


def test_scout_section_partial_fallback_when_scout_malformed():
    planner = _make_planner()
    section = planner._build_scout_context_section(
        scout_report=object(),  # no .profile attribute
        morphology_summary="Tissue type: tumor",
    )
    assert section
    assert "partial — scout malformed" in section
    assert "Tissue type: tumor" in section


def test_scout_section_returns_empty_when_both_missing():
    planner = _make_planner()
    assert planner._build_scout_context_section(None, morphology_summary=None) == ""
    assert planner._build_scout_context_section(None, morphology_summary="") == ""


def test_scout_section_backward_compat_without_kwarg():
    """Old callers passing only scout_report keep working."""
    planner = _make_planner()
    section = planner._build_scout_context_section(_FakeScoutReport())
    assert "Tissue Topology" in section
    assert "Tissue Morphology" not in section


# ----------------------------------------------------------------------
# generate_plan_llm / revise_plan_llm threading
# ----------------------------------------------------------------------
def test_generate_plan_llm_threads_morphology_to_messages(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    captured = {}

    def fake_llm(messages, max_tokens=2000, agent=None):
        captured["user_content"] = messages[-1]["content"]
        return {"steps": [{
            "step_number": 1, "name": "step1", "goal": "g",
            "skill_category": "spatial_domain_detection",
            "tools": ["banksy"], "rationale": "r",
        }]}

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm)

    planner = _make_planner()
    planner.generate_plan_llm(
        user_goal="detect domains",
        data_summary="2500 spots",
        scout_report=_FakeScoutReport(),
        morphology_summary="Tissue type: hippocampus visible",
    )
    assert "Tissue Morphology" in captured["user_content"]
    assert "hippocampus" in captured["user_content"]


def test_generate_plan_llm_without_morphology_omits_section(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    captured = {}

    def fake_llm(messages, max_tokens=2000, agent=None):
        captured["user_content"] = messages[-1]["content"]
        return {"steps": []}

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm)

    planner = _make_planner()
    planner.generate_plan_llm(
        user_goal="g", data_summary="d",
        scout_report=_FakeScoutReport(),
    )
    assert "Tissue Morphology" not in captured["user_content"]


def test_revise_plan_llm_threads_morphology_to_messages(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    captured = {}

    def fake_llm(messages, max_tokens=2000, agent=None):
        captured["user_content"] = messages[-1]["content"]
        return {"steps": [{
            "step_number": 1, "name": "step1", "goal": "g",
            "skill_category": "spatial_domain_detection",
            "tools": ["banksy"], "rationale": "r",
        }]}

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm)

    planner = _make_planner()
    planner.revise_plan_llm(
        plan=[{"step_number": 1, "name": "old"}],
        review_feedback={"verdict": "rejected", "overall_score": 5,
                         "reasoning": "weak", "suggestions": ["use BANKSY"]},
        user_goal="detect domains",
        data_summary="2500 spots",
        scout_report=_FakeScoutReport(),
        morphology_summary="Tissue type: layered cortex",
    )
    assert "Tissue Morphology" in captured["user_content"]
    assert "layered cortex" in captured["user_content"]
