"""Unit tests for PlannerAgent.inject_fix_step (Phase 4 Task 4.4-a).

No real LLM calls. Uses monkeypatch on
spatial_explorer.agents.llm_utils.llm_call_json and a fake skill manager
so we don't depend on the real skill template files.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pytest


# ----------------------------------------------------------------------
# Fakes
# ----------------------------------------------------------------------
@dataclass
class _FakeSkill:
    name: str
    category: str
    tools: list = field(default_factory=list)


class _FakeSkillManager:
    def __init__(self, skills=None):
        self._skills = {s.category: s for s in (skills or [])}

    def get_skill_by_category(self, category):
        return self._skills.get(category)

    def format_skill_guidance(self, skill):
        return f"## Skill: {skill.name}" if skill else ""

    def extract_tools_from_skill(self, skill):
        return list(skill.tools) if skill else []

    def list_skills(self):
        return list(self._skills.values())


class _FakeToolSelector:
    def select_tools(self, *a, **kw):
        return []

    def list_categories(self):
        return []

    def get_tools_by_category(self, cat):
        return []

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
            "custom_tool_1": {"id": "custom_tool_1", "category": "other"},
        }
        return tools.get(tool_id)

    def _passes_hard_requirements(self, tool, profile):
        fm = tool.get("data_feature_match", {})
        hard = fm.get("hard_requirements", {})
        reasons = []
        platforms = fm.get("platform_compatibility", [])
        platform = profile.get("platform_guess", "unknown")
        if platform != "unknown" and "any" not in platforms and platform not in platforms:
            reasons.append(f"platform={platform} not in platform_compatibility={platforms}")
        max_spots = hard.get("max_spots")
        if max_spots is not None and profile.get("n_obs", 0) > max_spots:
            reasons.append(f"n_obs={profile.get('n_obs')} > max_spots={max_spots}")
        return not reasons, reasons


def _make_planner(skills=None):
    from spatial_explorer.agents.planner_agent import PlannerAgent
    return PlannerAgent(
        skill_manager=_FakeSkillManager(skills or [
            _FakeSkill(
                name="Spatial Domain Detection",
                category="spatial_domain_detection",
                tools=["banksy", "graphst"],
            ),
        ]),
        tool_selector=_FakeToolSelector(),
    )


def _make_failed_step():
    from spatial_explorer.agents.planner_agent import AnalysisStep
    return AnalysisStep(
        scale_name="Detect spatial domains",
        scale_goal="Run BANKSY to produce adata.obs['banksy_domains']",
        skill_name="Spatial Domain Detection",
        skill_category="spatial_domain_detection",
        selected_tools=["banksy"],
    )


# ----------------------------------------------------------------------
# Happy path
# ----------------------------------------------------------------------
def test_inject_fix_step_happy_path(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    captured = {}

    def fake_llm_call_json(messages, max_tokens=400, temperature=0, agent=None):
        captured["messages"] = messages
        captured["max_tokens"] = max_tokens
        return {
            "name": "Produce banksy_domains column",
            "skill_category": "spatial_domain_detection",
            "goal": "produce adata.obs['banksy_domains'] via BANKSY run",
            "tools": ["banksy"],
            "rationale": "previous step ran but column was empty",
        }

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm_call_json)

    planner = _make_planner()
    step = planner.inject_fix_step(
        failed_step=_make_failed_step(),
        failure_reason="expected column 'banksy_domains' was not produced",
        failed_findings="No errors, but adata.obs has no new columns.",
    )

    assert step is not None
    assert step.is_fix_step is True
    assert step.scale_name.startswith("[FIX]")
    assert "banksy_domains" in step.scale_goal
    assert step.skill_category == "spatial_domain_detection"
    assert step.depends_on == "Detect spatial domains"
    # Skill tools merged before raw tools (dedup, preserves order)
    assert step.selected_tools[0] == "banksy"
    assert "graphst" in step.selected_tools
    # d889b35 raised the small budgets: a thinking-enabled upstream spends tokens on
    # reasoning before it writes the JSON, and 400 truncated the fix step.
    assert captured["max_tokens"] >= 2000


def test_inject_fix_step_name_truncated_to_80_chars(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    long_name = "Produce " + "very " * 30 + "long name"
    monkeypatch.setattr(llm_utils, "llm_call_json", lambda **kw: {
        "name": long_name,
        "skill_category": "spatial_domain_detection",
        "goal": "x",
    })

    planner = _make_planner()
    step = planner.inject_fix_step(_make_failed_step(), "r", "f")
    assert step is not None
    assert len(step.scale_name) <= 80


# ----------------------------------------------------------------------
# Failure modes — all must return None, never raise
# ----------------------------------------------------------------------
def test_inject_fix_step_returns_none_when_llm_raises(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    def boom(**kwargs):
        raise RuntimeError("proxy 524")

    monkeypatch.setattr(llm_utils, "llm_call_json", boom)

    planner = _make_planner()
    step = planner.inject_fix_step(_make_failed_step(), "r", "f")
    assert step is None


def test_inject_fix_step_returns_none_when_response_missing_name(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call_json", lambda **kw: {
        "skill_category": "spatial_domain_detection",
        "goal": "x",
    })

    planner = _make_planner()
    assert planner.inject_fix_step(_make_failed_step(), "r", "f") is None


def test_inject_fix_step_returns_none_when_response_missing_category(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call_json", lambda **kw: {
        "name": "Some fix",
        "goal": "x",
    })

    planner = _make_planner()
    assert planner.inject_fix_step(_make_failed_step(), "r", "f") is None


def test_inject_fix_step_returns_none_when_response_not_dict(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call_json", lambda **kw: ["not", "a", "dict"])

    planner = _make_planner()
    assert planner.inject_fix_step(_make_failed_step(), "r", "f") is None


def test_inject_fix_step_returns_none_when_prompt_missing(monkeypatch, tmp_path):
    """If the prompt template can't be loaded, return None (no crash)."""
    import spatial_explorer.agents.planner_agent as planner_mod
    import spatial_explorer.agents.llm_utils as llm_utils

    # Point Path(__file__) lookup at a nonexistent prompts dir by monkeypatching
    # the read_text on Path. Easiest: patch llm_call_json to something that
    # shouldn't be reached, and redirect the prompt file via monkeypatching
    # Path.read_text on that specific path.
    real_read_text = Path.read_text

    def fake_read_text(self, *a, **kw):
        if "inject_fix_step" in str(self):
            raise OSError("prompt missing")
        return real_read_text(self, *a, **kw)

    monkeypatch.setattr(Path, "read_text", fake_read_text)

    def should_not_be_called(**kw):
        raise AssertionError("LLM should not be called if template load fails")

    monkeypatch.setattr(llm_utils, "llm_call_json", should_not_be_called)

    planner = _make_planner()
    assert planner.inject_fix_step(_make_failed_step(), "r", "f") is None


# ----------------------------------------------------------------------
# Scout summary formatting
# ----------------------------------------------------------------------
def test_inject_fix_step_formats_scout_with_summary_for_planner(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    class FakeScout:
        def summary_for_planner(self):
            return "Top: BANKSY (banksy) score=7.0"

    captured = {}

    def fake_llm(**kwargs):
        captured["prompt"] = kwargs["messages"][0]["content"]
        return {
            "name": "fix",
            "skill_category": "spatial_domain_detection",
            "goal": "g",
        }

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm)

    planner = _make_planner()
    planner.inject_fix_step(
        _make_failed_step(), "r", "f", scout_report=FakeScout(),
    )
    assert "BANKSY" in captured["prompt"]


def test_inject_fix_step_formats_scout_dict(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    captured = {}

    def fake_llm(**kwargs):
        captured["prompt"] = kwargs["messages"][0]["content"]
        return {
            "name": "fix",
            "skill_category": "spatial_domain_detection",
            "goal": "g",
        }

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm)

    scout = {"top_tools": [
        {"name": "GraphST", "category": "spatial_domain_detection"},
        {"name": "STAGATE", "category": "spatial_domain_detection"},
    ]}
    planner = _make_planner()
    planner.inject_fix_step(_make_failed_step(), "r", "f", scout_report=scout)
    assert "GraphST" in captured["prompt"]


def test_inject_fix_step_handles_scout_none(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    captured = {}

    def fake_llm(**kwargs):
        captured["prompt"] = kwargs["messages"][0]["content"]
        return {
            "name": "fix",
            "skill_category": "spatial_domain_detection",
            "goal": "g",
        }

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm)

    planner = _make_planner()
    step = planner.inject_fix_step(_make_failed_step(), "r", "f", scout_report=None)
    assert step is not None
    assert "<no scout report>" in captured["prompt"]


# ----------------------------------------------------------------------
# Remaining plan text
# ----------------------------------------------------------------------
def test_inject_fix_step_includes_remaining_plan(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    captured = {}

    def fake_llm(**kwargs):
        captured["prompt"] = kwargs["messages"][0]["content"]
        return {
            "name": "fix",
            "skill_category": "spatial_domain_detection",
            "goal": "g",
        }

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm)

    remaining = [
        {"name": "Characterize domains", "skill_category": "differential_expression"},
        {"name": "SVG analysis", "skill_category": "spatial_variable_genes"},
    ]
    planner = _make_planner()
    planner.inject_fix_step(
        _make_failed_step(), "r", "f", remaining_plan=remaining,
    )
    assert "Characterize domains" in captured["prompt"]
    assert "SVG analysis" in captured["prompt"]


# ----------------------------------------------------------------------
# Skill manager integration
# ----------------------------------------------------------------------
def test_inject_fix_step_merges_skill_tools_before_llm_tools(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call_json", lambda **kw: {
        "name": "fix",
        "skill_category": "spatial_domain_detection",
        "goal": "g",
        "tools": ["custom_tool_1", "banksy"],  # banksy dup with skill
    })

    planner = _make_planner(skills=[
        _FakeSkill(
            name="SDD", category="spatial_domain_detection",
            tools=["banksy", "graphst"],
        ),
    ])
    step = planner.inject_fix_step(_make_failed_step(), "r", "f")
    assert step is not None
    # Skill tools first (banksy, graphst), LLM tools deduped after
    assert step.selected_tools == ["banksy", "graphst", "custom_tool_1"]


def test_inject_fix_step_filters_skill_tools_by_scout_profile(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    class FakeProfile:
        def to_dict(self):
            return {
                "n_obs": 162033,
                "platform_guess": "xenium",
                "has_he_image": True,
                "has_reference_scrna": False,
            }

    class FakeScout:
        profile = FakeProfile()

        def summary_for_planner(self):
            return "Top: BANKSY (banksy)"

    monkeypatch.setattr(llm_utils, "llm_call_json", lambda **kw: {
        "name": "fix",
        "skill_category": "spatial_domain_detection",
        "goal": "g",
        "tools": ["stagate", "banksy"],
        "rationale": "x",
    })

    planner = _make_planner(skills=[
        _FakeSkill(
            name="SDD", category="spatial_domain_detection",
            tools=["banksy", "graphst"],
        ),
    ])
    step = planner.inject_fix_step(_make_failed_step(), "r", "f", scout_report=FakeScout())

    assert step is not None
    assert step.selected_tools == ["banksy"]
    assert "excluded incompatible tools" in step.prompt_context
    assert "graphst" in step.prompt_context
    assert "stagate" in step.prompt_context


def test_inject_fix_step_does_not_restore_real_tools_for_visualization_fix(monkeypatch):
    """Figure-only fixes should not inherit the whole failed tool pool."""
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call_json", lambda **kw: {
        "name": "Visualize Novae Domains and Compute ARI/NMI",
        "skill_category": "spatial_domain_detection",
        "goal": (
            "Using the already-persisted 'novae_domains' column in adata.obs, "
            "produce a spatial figure and compute ARI/NMI."
        ),
        "tools": ["novae"],
        "rationale": "previous step produced domains but no figure",
    })

    failed = _make_failed_step()
    failed.selected_tools = ["adept", "bass", "novae", "banksy", "stagate"]
    planner = _make_planner(skills=[
        _FakeSkill(
            name="SDD", category="spatial_domain_detection",
            tools=["banksy", "graphst"],
        ),
    ])

    step = planner.inject_fix_step(
        failed,
        "Goal requires a figure/visualization but no figure evidence found",
        "Produced columns: ['novae_domains']",
    )

    assert step is not None
    assert step.selected_tools == ["novae"]


def test_inject_fix_step_rejects_fallback_promotion(monkeypatch):
    """A fix must not launder an honest fallback into a real-tool column."""
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call_json", lambda **kw: {
        "name": "Rename Fallback Column to adept_domains",
        "skill_category": "spatial_domain_detection",
        "goal": (
            "Produce adata.obs['adept_domains'] by renaming the existing "
            "'spatial_leiden_adept_fallback' column."
        ),
        "tools": ["adept"],
        "rationale": "Use the existing fallback labels so downstream metrics can run.",
    })

    failed = _make_failed_step()
    failed.selected_tools = ["adept"]
    planner = _make_planner(skills=[
        _FakeSkill(
            name="SDD", category="spatial_domain_detection",
            tools=["banksy", "graphst"],
        ),
    ])

    assert planner.inject_fix_step(
        failed,
        "selected tools ['adept'] produced no canonical column; only "
        "fallback(s) ['spatial_leiden_adept_fallback'] appeared",
        "Produced columns: ['spatial_leiden_adept_fallback']",
    ) is None


def test_inject_fix_step_handles_missing_skill(monkeypatch):
    """If skill_category is unknown, still return a valid AnalysisStep."""
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call_json", lambda **kw: {
        "name": "Unknown-skill fix",
        "skill_category": "not_a_real_category",
        "goal": "g",
        "tools": ["only_tool"],
    })

    planner = _make_planner()
    step = planner.inject_fix_step(_make_failed_step(), "r", "f")
    assert step is not None
    assert step.skill_category == "not_a_real_category"
    assert step.skill_name == "Unknown-skill fix"  # falls back to raw name
    assert step.selected_tools == ["only_tool"]


def test_inject_fix_step_is_fix_step_flag_set(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call_json", lambda **kw: {
        "name": "flag test",
        "skill_category": "spatial_domain_detection",
        "goal": "g",
    })

    planner = _make_planner()
    step = planner.inject_fix_step(_make_failed_step(), "r", "f")
    assert step is not None
    assert step.is_fix_step is True
