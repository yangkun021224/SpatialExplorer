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

    def format_skill_guidance(self, skill):
        return f"## Skill: {skill.name}" if skill else ""

    def extract_tools_from_skill(self, skill):
        return list(skill.tools) if skill else []


class _FakeToolSelector:
    def list_categories(self):
        return ["spatial_domain_detection"]

    def get_tools_by_category(self, c):
        return [{"id": "banksy"}, {"id": "graphst"}]

    def get_tool_by_id(self, tool_id):
        tools = {
            "banksy": {
                "id": "banksy",
                "category": "spatial_domain_detection",
                "data_feature_match": {
                    "hard_requirements": {"max_spots": 500000},
                    "platform_compatibility": ["visium", "xenium", "stereo_seq"],
                },
            },
            "graphst": {
                "id": "graphst",
                "category": "spatial_domain_detection",
                "data_feature_match": {
                    "hard_requirements": {"max_spots": 25000},
                    "platform_compatibility": ["visium"],
                },
            },
            "stagate": {
                "id": "stagate",
                "category": "spatial_domain_detection",
                "data_feature_match": {
                    "hard_requirements": {"max_spots": 20000},
                    "platform_compatibility": ["visium"],
                },
            },
        }
        return tools.get(tool_id)

    def _passes_hard_requirements(self, tool, profile):
        fm = tool.get("data_feature_match", {})
        hard = fm.get("hard_requirements", {})
        reasons = []
        max_spots = hard.get("max_spots")
        if max_spots is not None and profile.get("n_obs", 0) > max_spots:
            reasons.append(f"n_obs={profile.get('n_obs')} > max_spots={max_spots}")
        return not reasons, reasons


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


class _FakeToolSelectionContract:
    def __init__(self, top_ids=None):
        self._top_ids = list(top_ids or ["graphst", "banksy", "stagate"])

    def top_tool_ids(self, function_name, limit=None):
        ids = self._top_ids if function_name == "spatial_domain_detection" else []
        return ids if limit is None else ids[:limit]

    def summary_for_planner(self, max_candidates=3):
        return (
            "ToolSelectionReport\n"
            "- dataset=mini\n"
            "- spatial_domain_detection: ready -> "
            + ", ".join(self._top_ids[:max_candidates])
        )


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


def test_scout_context_section_includes_tool_selection_contract_summary():
    planner = _make_planner()

    section = planner._build_scout_context_section(
        None,
        tool_selection_contract=_FakeToolSelectionContract(["graphst", "banksy"]),
    )

    assert "## TOOL SELECTION REPORT" in section
    assert "ToolSelectionReport" in section
    assert "spatial_domain_detection: ready -> graphst, banksy" in section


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


def test_generate_plan_llm_threads_tool_selection_contract_to_messages(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    captured = {}

    def fake_llm(messages, max_tokens=2000, agent=None):
        captured["user_content"] = messages[-1]["content"]
        return {"steps": [{
            "step_number": 1, "name": "step1", "goal": "g",
            "skill_category": "spatial_domain_detection",
            "tools": [], "rationale": "r",
        }]}

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm)

    planner = _make_planner()
    planner.generate_plan_llm(
        user_goal="detect domains",
        data_summary="2500 spots",
        tool_selection_contract=_FakeToolSelectionContract(["graphst", "banksy"]),
    )

    assert "TOOL SELECTION REPORT" in captured["user_content"]
    assert "spatial_domain_detection: ready -> graphst, banksy" in captured["user_content"]


def test_generate_plan_llm_empty_response_fallback_uses_scout_tools(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call_json", lambda *a, **k: {})

    planner = _make_planner()
    scout = _FakeScoutReport(
        tool_recommendations={
            "spatial_domain_detection": [
                _FakeMatch(tool_id="graphst", tool_name="GraphST", score=7.0),
                _FakeMatch(tool_id="banksy", tool_name="BANKSY", score=6.2),
            ],
        },
    )
    plan = planner.generate_plan_llm(
        user_goal="detect domains",
        data_summary="2500 spots",
        scout_report=scout,
    )

    sdd = next(
        step for step in plan
        if step["skill_category"] == "spatial_domain_detection"
    )
    assert sdd["tools"][:2] == ["graphst", "banksy"]


def test_generate_plan_llm_normalizes_common_schema_variants(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call_json", lambda *a, **k: {
        "steps": [{
            "title": "Preprocessing & Spatial Domain Detection",
            "description": "Run GraphST and BANKSY for DLPFC domains.",
            "skill_category": "spatial_domain_detection",
            "methods": ["GraphST", "BANKSY"],
            "tools": "graphst, banksy",
            "why": "Scout ranked GraphST first.",
        }],
    })

    planner = _make_planner()
    plan = planner.generate_plan_llm(
        user_goal="detect domains",
        data_summary="2500 spots",
        scout_report=_FakeScoutReport(
            tool_recommendations={
                "spatial_domain_detection": [
                    _FakeMatch(tool_id="graphst", tool_name="GraphST", score=7.0),
                    _FakeMatch(tool_id="banksy", tool_name="BANKSY", score=6.2),
                ],
            },
        ),
    )

    assert plan[0]["step_number"] == 1
    assert plan[0]["name"] == "Preprocessing & Spatial Domain Detection"
    assert plan[0]["goal"] == "Run GraphST and BANKSY for DLPFC domains."
    assert plan[0]["tools"] == ["graphst", "banksy"]
    assert plan[0]["rationale"] == "Scout ranked GraphST first."


def test_generate_plan_llm_accepts_list_root_response(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call_json", lambda *a, **k: [{
        "step_number": 1,
        "name": "List-root step",
        "goal": "Detect domains",
        "skill_category": "spatial_domain_detection",
        "tools": ["banksy"],
        "rationale": "direct list response",
    }])

    planner = _make_planner()
    plan = planner.generate_plan_llm(
        user_goal="detect domains",
        data_summary="2500 spots",
    )

    assert plan[0]["name"] == "List-root step"
    assert plan[0]["tools"] == ["banksy"]


def test_generate_plan_llm_filters_incompatible_tools_by_scout_profile(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    def fake_llm(messages, max_tokens=2000, agent=None):
        return {"steps": [{
            "step_number": 1, "name": "step1", "goal": "g",
            "skill_category": "spatial_domain_detection",
            "tools": ["stagate", "banksy"], "rationale": "r",
        }]}

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm)

    planner = _make_planner()
    scout = _FakeScoutReport(
        profile=_FakeProfile(n_obs=162033, platform_guess="xenium"),
    )
    plan = planner.generate_plan_llm(
        user_goal="detect domains",
        data_summary="162033 cells",
        scout_report=scout,
    )

    assert plan[0]["tools"] == ["banksy"]
    assert "excluded incompatible tools" in plan[0]["rationale"]
    assert "stagate" in plan[0]["rationale"]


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


def test_revise_plan_llm_threads_tool_selection_contract_to_messages(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    captured = {}

    def fake_llm(messages, max_tokens=2000, agent=None):
        captured["user_content"] = messages[-1]["content"]
        return {"steps": [{
            "step_number": 1, "name": "step1", "goal": "g",
            "skill_category": "spatial_domain_detection",
            "tools": [], "rationale": "r",
        }]}

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm)

    planner = _make_planner()
    planner.revise_plan_llm(
        plan=[{"step_number": 1, "name": "old"}],
        review_feedback={"verdict": "rejected", "overall_score": 5,
                         "reasoning": "weak", "suggestions": ["use contract"]},
        user_goal="detect domains",
        data_summary="2500 spots",
        tool_selection_contract=_FakeToolSelectionContract(["graphst", "banksy"]),
    )

    assert "TOOL SELECTION REPORT" in captured["user_content"]
    assert "spatial_domain_detection: ready -> graphst, banksy" in captured["user_content"]


def test_revise_plan_llm_accepts_list_root_response(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call_json", lambda *a, **k: [{
        "step_number": 1,
        "name": "List-root revision",
        "goal": "Detect domains",
        "skill_category": "spatial_domain_detection",
        "tools": ["banksy"],
        "rationale": "direct list response",
    }])

    planner = _make_planner()
    plan = planner.revise_plan_llm(
        plan=[{"step_number": 1, "name": "old"}],
        review_feedback={"verdict": "rejected", "overall_score": 5,
                         "reasoning": "weak", "suggestions": ["use BANKSY"]},
        user_goal="detect domains",
        data_summary="2500 spots",
    )

    assert plan[0]["name"] == "List-root revision"
    assert plan[0]["tools"] == ["banksy"]


def test_plan_to_analysis_steps_filters_skill_tools_by_scout_profile():
    planner = _make_planner()
    scout = _FakeScoutReport(
        profile=_FakeProfile(n_obs=162033, platform_guess="xenium"),
    )

    steps = planner.plan_to_analysis_steps([{
        "step_number": 1,
        "name": "Spatial Domain Detection",
        "goal": "run BANKSY",
        "skill_category": "spatial_domain_detection",
        "tools": ["banksy"],
        "rationale": "x",
    }], scout_report=scout)

    assert len(steps) == 1
    assert steps[0].selected_tools == ["banksy"]
    assert "excluded incompatible tools" not in steps[0].prompt_context
    assert "graphst" not in steps[0].prompt_context


def test_plan_to_analysis_steps_preserves_llm_tools_before_skill_fallbacks_without_scout():
    planner = _make_planner()

    steps = planner.plan_to_analysis_steps([{
        "step_number": 1,
        "name": "Spatial Domain Detection",
        "goal": "run Novae and BANKSY",
        "skill_category": "spatial_domain_detection",
        "tools": ["novae", "banksy"],
        "rationale": "x",
    }], scout_report=None)

    assert steps[0].selected_tools == ["novae", "banksy"]


def test_plan_to_analysis_steps_keeps_explicit_tools_ahead_of_scout_recommendations():
    """Explicitly named tools must stay ahead of scout alternatives."""
    planner = _make_planner()
    scout = _FakeScoutReport(
        profile=_FakeProfile(n_obs=2500, platform_guess="visium"),
        tool_recommendations={
            "spatial_domain_detection": [
                _FakeMatch(tool_id="graphst", tool_name="GraphST", score=7.0),
                _FakeMatch(tool_id="banksy", tool_name="BANKSY", score=6.2),
            ],
        },
    )

    steps = planner.plan_to_analysis_steps([{
        "step_number": 1,
        "name": "Spatial Domain Detection",
        "goal": "run Novae and BANKSY",
        "skill_category": "spatial_domain_detection",
        "tools": ["novae", "banksy"],
        "rationale": "x",
    }], scout_report=scout)

    assert steps[0].selected_tools[:2] == ["novae", "banksy"]
    assert "graphst" not in steps[0].selected_tools


def test_plan_to_analysis_steps_promotes_tool_selection_contract_candidates():
    planner = _make_planner()

    steps = planner.plan_to_analysis_steps([{
        "step_number": 1,
        "name": "Spatial Domain Detection",
        "goal": "detect domains",
        "skill_category": "spatial_domain_detection",
        "tools": [],
        "rationale": "x",
    }], tool_selection_contract=_FakeToolSelectionContract())

    assert steps[0].selected_tools[:3] == ["graphst", "banksy", "stagate"]


def test_plan_to_analysis_steps_explicit_tools_override_tool_selection_contract():
    planner = _make_planner()

    steps = planner.plan_to_analysis_steps([{
        "step_number": 1,
        "name": "Spatial Domain Detection with BANKSY",
        "goal": "run BANKSY",
        "skill_category": "spatial_domain_detection",
        "tools": ["banksy"],
        "rationale": "x",
    }], tool_selection_contract=_FakeToolSelectionContract())

    assert steps[0].selected_tools[:1] == ["banksy"]
    assert "graphst" not in steps[0].selected_tools


def test_plan_to_analysis_steps_filters_llm_incompatible_tools_by_scout_profile():
    planner = _make_planner()
    scout = _FakeScoutReport(
        profile=_FakeProfile(n_obs=162033, platform_guess="xenium"),
    )

    steps = planner.plan_to_analysis_steps([{
        "step_number": 1,
        "name": "Spatial Domain Detection",
        "goal": "run STAGATE and BANKSY",
        "skill_category": "spatial_domain_detection",
        "tools": ["stagate", "banksy"],
        "rationale": "x",
    }], scout_report=scout)

    assert steps[0].selected_tools == ["banksy"]
    assert "stagate" in steps[0].prompt_context


def test_plan_to_analysis_steps_normalizes_package_aliases():
    from spatial_explorer.agents.planner_agent import PlannerAgent

    planner = PlannerAgent(
        skill_manager=_FakeSkillManager([
            _FakeSkill("Spatial Domain Detection",
                       "spatial_domain_detection",
                       tools=[]),
        ]),
        tool_selector=_FakeToolSelector(),
    )

    steps = planner.plan_to_analysis_steps([{
        "step_number": 1,
        "name": "Spatial Domain Detection",
        "goal": "run STAGATE and BANKSY",
        "skill_category": "spatial_domain_detection",
        "tools": ["STAGATE_pyG", "BANKSY"],
        "rationale": "x",
    }], scout_report=None)

    assert steps[0].selected_tools[:2] == ["stagate", "banksy"]


def test_plan_to_analysis_steps_infers_missing_spatial_domain_category():
    from spatial_explorer.agents.planner_agent import PlannerAgent

    planner = PlannerAgent(
        skill_manager=_FakeSkillManager([
            _FakeSkill("Spatial Domain Detection",
                       "spatial_domain_detection",
                       tools=[]),
        ]),
        tool_selector=_FakeToolSelector(),
    )

    steps = planner.plan_to_analysis_steps([{
        "step_number": 1,
        "name": "Spatial Domain Detection with STAGATE",
        "goal": "Detect spatial domains with STAGATE.",
        "tools": ["STAGATE_pyG"],
        "rationale": "x",
    }], scout_report=None)

    assert steps[0].skill_category == "spatial_domain_detection"
    assert steps[0].selected_tools[:1] == ["stagate"]
