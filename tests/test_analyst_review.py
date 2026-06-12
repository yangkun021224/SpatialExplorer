"""Tests for AnalystAgent plan review with DataScout-aware tool gating."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class _FakeProfile:
    n_obs: int = 162033
    platform_guess: str = "xenium"
    has_he_image: bool = True
    has_reference_scrna: bool = False

    def to_dict(self):
        return {
            "n_obs": self.n_obs,
            "platform_guess": self.platform_guess,
            "has_he_image": self.has_he_image,
            "has_reference_scrna": self.has_reference_scrna,
            "scale_bin": "xlarge",
            "sparsity_bin": "low",
        }


@dataclass
class _FakeTopology:
    topology_label: str = "discrete_patches"


@dataclass
class _FakeMatch:
    tool_id: str
    tool_name: str
    score: float
    tool: dict = field(default_factory=dict)


@dataclass
class _FakeScout:
    profile: _FakeProfile = field(default_factory=_FakeProfile)
    topology: _FakeTopology = field(default_factory=_FakeTopology)
    tool_recommendations: dict = field(default_factory=dict)


class _FakeToolSelector:
    def __init__(self):
        self._tools = {
            "novae": self._tool("novae", "Novae", ["xenium", "visium", "stereo_seq"], 500000),
            "banksy": self._tool("banksy", "BANKSY", ["xenium", "visium", "stereo_seq"], 500000),
            "stagate": self._tool("stagate", "STAGATE", ["visium"], 20000),
            "spagcn": self._tool("spagcn", "SpaGCN", ["visium"], 20000),
        }

    @staticmethod
    def _tool(tool_id, name, platforms, max_spots):
        return {
            "id": tool_id,
            "name": name,
            "category": "spatial_domain_detection",
            "trigger_conditions": [],
            "anti_conditions": [],
            "data_feature_match": {
                "hard_requirements": {"max_spots": max_spots},
                "platform_compatibility": platforms,
            },
        }

    def get_tool_by_id(self, tool_id):
        return self._tools.get(str(tool_id).lower())

    def get_tools_by_category(self, category):
        return [
            tool for tool in self._tools.values()
            if tool.get("category") == category
        ]

    def match_by_data_features(self, profile, topology, category, top_k=4):
        return [
            _FakeMatch("novae", "Novae", 7.0, self._tools["novae"]),
            _FakeMatch("banksy", "BANKSY", 6.2, self._tools["banksy"]),
        ][:top_k]

    def select_tools(self, *a, **kw):
        return [self._tools["stagate"], self._tools["spagcn"]]

    def _passes_hard_requirements(self, tool, profile):
        fm = tool.get("data_feature_match", {})
        hard = fm.get("hard_requirements", {})
        reasons = []
        platform = profile.get("platform_guess", "unknown")
        platforms = fm.get("platform_compatibility", [])
        if platform != "unknown" and "any" not in platforms and platform not in platforms:
            reasons.append(f"platform={platform} not in platform_compatibility={platforms}")
        max_spots = hard.get("max_spots")
        if max_spots is not None and profile.get("n_obs", 0) > max_spots:
            reasons.append(f"n_obs={profile.get('n_obs')} > max_spots={max_spots}")
        return not reasons, reasons


def _make_agent():
    from spatial_explorer.agents.analyst_agent import AnalystAgent

    agent = AnalystAgent.__new__(AnalystAgent)
    agent.tool_selector = _FakeToolSelector()
    agent.hypothesis_generator = None
    agent.executor = None
    agent._last_analysis = None
    return agent


def test_review_plan_prompt_uses_datascout_compatible_tools(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    captured = {}

    def fake_llm(messages, max_tokens=1500):
        captured["prompt"] = messages[-1]["content"]
        return {
            "overall_score": 8,
            "tool_selection_score": 8,
            "step_ordering_score": 8,
            "completeness_score": 8,
            "scientific_rigor_score": 8,
            "verdict": "approved",
            "reasoning": "scout aligned",
            "suggestions": [],
        }

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm)

    plan = [{
        "name": "Spatial Domain Detection with Novae + BANKSY",
        "goal": "Detect spatial domains",
        "skill_category": "spatial_domain_detection",
        "tools": ["novae", "banksy"],
    }]
    _make_agent().review_plan(
        plan, "detect domains", "xenium data", scout_report=_FakeScout(),
    )

    assert "Compatible DataScout tools" in captured["prompt"]
    assert "Novae" in captured["prompt"]
    assert "BANKSY" in captured["prompt"]
    assert "STAGATE" not in captured["prompt"]
    assert "SpaGCN" not in captured["prompt"]


def test_review_plan_accepts_list_wrapped_review_object(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    def fake_llm(messages, max_tokens=1500):
        return [{
            "overall_score": 8,
            "tool_selection_score": 8,
            "step_ordering_score": 8,
            "completeness_score": 8,
            "scientific_rigor_score": 8,
            "verdict": "approved",
            "reasoning": "list-wrapped but valid",
            "suggestions": "Keep explicit tools aligned with the plan",
        }]

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm)

    result = _make_agent().review_plan(
        [{"name": "Spatial Domain Detection", "goal": "Detect domains",
          "skill_category": "spatial_domain_detection",
          "tools": ["novae", "banksy"]}],
        "detect domains",
        "merfish data",
        scout_report=_FakeScout(),
    )

    assert result["verdict"] == "approved"
    assert "Review failed" not in result["reasoning"]
    assert result["suggestions"] == ["Keep explicit tools aligned with the plan"]


def test_review_plan_drops_incompatible_tool_suggestions(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    def fake_llm(messages, max_tokens=1500):
        return {
            "overall_score": 7,
            "tool_selection_score": 7,
            "step_ordering_score": 8,
            "completeness_score": 8,
            "scientific_rigor_score": 8,
            "verdict": "rejected",
            "reasoning": "consider alternatives",
            "suggestions": [
                "Replace BANKSY with STAGATE or SpaGCN for stronger spatial domains",
                "Clarify n_domains on labeled Xenium cells",
            ],
        }

    monkeypatch.setattr(llm_utils, "llm_call_json", fake_llm)

    result = _make_agent().review_plan(
        [{"name": "Spatial Domain Detection", "goal": "Detect domains",
          "skill_category": "spatial_domain_detection",
          "tools": ["novae", "banksy"]}],
        "detect domains",
        "xenium data",
        scout_report=_FakeScout(),
    )

    joined = "\n".join(result["suggestions"])
    assert "STAGATE" not in joined
    assert "SpaGCN" not in joined
    assert "Clarify n_domains" in joined
    assert "Dropped incompatible suggestion" in result["reasoning"]
