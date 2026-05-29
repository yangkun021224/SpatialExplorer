"""Unit tests for code_template_notes injection into Direct prompt tool cards (Task 4.1-b).

Verifies _format_tool_card_full renders the paper-adaptation guidance block
from tools.json::code_template_notes after the code skeleton (Option A layout),
so the LLM sees both the template and its ADAPTABLE / DO NOT CHANGE / PITFALLS
sections.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from spatial_explorer.agents.analyst_agent import AnalystAgent


def _make_agent() -> AnalystAgent:
    """Construct AnalystAgent without running __init__ (avoids LLM / kernel deps)."""
    return AnalystAgent.__new__(AnalystAgent)


def test_notes_present():
    """Tool with code_template + code_template_notes → card contains both, code precedes notes."""
    tool = {
        "id": "fake_tool",
        "name": "FakeTool",
        "tier": "A",
        "publication": "Fake et al. 2025",
        "input_format": "AnnData",
        "output_format": "adata.obs",
        "gpu_required": False,
        "trigger_conditions": ["test condition"],
        "anti_conditions": ["bad condition"],
        "code_template": "import fake_tool\nfake_tool.run(adata, param='x')\n# more code to exceed 50 chars threshold",
        "code_template_notes": "ADAPTABLE PARAMETERS:\n  - param: tune per dataset\nDO NOT CHANGE:\n  - random_seed\nKNOWN PITFALLS:\n  - watch out for memory",
    }
    card = _make_agent()._format_tool_card_full(tool)

    assert "- Code template:" in card
    assert "import fake_tool" in card
    assert "**Template adaptation guidance:**" in card
    assert "ADAPTABLE PARAMETERS" in card
    assert "DO NOT CHANGE" in card
    assert "KNOWN PITFALLS" in card

    idx_code = card.find("- Code template:")
    idx_notes = card.find("**Template adaptation guidance:**")
    assert idx_code >= 0 and idx_notes >= 0
    assert idx_code < idx_notes, "code skeleton must precede notes (Option A layout)"


def test_notes_absent():
    """Tool with code_template but no code_template_notes key → no guidance section."""
    tool = {
        "id": "fake_no_notes",
        "name": "FakeNoNotes",
        "tier": "B",
        "publication": "N/A",
        "trigger_conditions": [],
        "anti_conditions": [],
        "code_template": "import foo\nfoo.bar(adata)\n# padding to exceed 50 chars threshold for injection",
    }
    card = _make_agent()._format_tool_card_full(tool)

    assert "- Code template:" in card
    assert "import foo" in card
    assert "**Template adaptation guidance:**" not in card


def test_notes_empty_string():
    """Tool with empty-string code_template_notes → no guidance section rendered."""
    tool = {
        "id": "fake_empty_notes",
        "name": "FakeEmpty",
        "tier": "C",
        "publication": "N/A",
        "trigger_conditions": [],
        "anti_conditions": [],
        "code_template": "import bar\nbar.run(adata)\n# enough chars to pass the 50 threshold gate",
        "code_template_notes": "",
    }
    card = _make_agent()._format_tool_card_full(tool)

    assert "- Code template:" in card
    assert "**Template adaptation guidance:**" not in card


# ----------------------------------------------------------------------
# P0-3: n_classes hint + spatial coherence refinement tests
# ----------------------------------------------------------------------
class _StubHypGen:
    adata_summary = "mouse brain Visium, 2695 spots, 32285 genes"


class _StubExecutor:
    output_dir = "/tmp/out"
    h5ad_path = "/tmp/out/data/adata_cache.h5ad"


def _make_agent_for_prompt():
    """Build an AnalystAgent with the minimum attrs for _build_direct_prompt."""
    agent = AnalystAgent.__new__(AnalystAgent)
    agent.hypothesis_generator = _StubHypGen()
    agent.executor = _StubExecutor()
    agent.tool_selector = None
    return agent


def _make_step(category="spatial_domain_detection", tools=None):
    from spatial_explorer.agents.planner_agent import AnalysisStep
    return AnalysisStep(
        scale_name="Detect domains",
        scale_goal="Detect spatial domains and save adata.obs column.",
        skill_name="Spatial Domain Detection",
        skill_category=category,
        selected_tools=list(tools or ["banksy"]),
    )


def test_n_clusters_hint_injected():
    agent = _make_agent_for_prompt()
    step = _make_step()
    prompt = agent._build_direct_prompt(
        step, past_analyses="",
        domain_context={"n_classes": 7, "produced_columns": []},
    )
    assert "EXPECTED N_CLUSTERS (from scout): 7" in prompt
    # Hint should note where to apply it (k for clustering)
    assert "primary k" in prompt


def test_n_clusters_hint_absent_without_context():
    agent = _make_agent_for_prompt()
    step = _make_step()
    prompt = agent._build_direct_prompt(
        step, past_analyses="",
        domain_context={"produced_columns": []},
    )
    assert "EXPECTED N_CLUSTERS" not in prompt


def test_n_clusters_hint_skipped_when_none():
    agent = _make_agent_for_prompt()
    step = _make_step()
    prompt = agent._build_direct_prompt(
        step, past_analyses="",
        domain_context={"n_classes": None, "produced_columns": []},
    )
    # n_classes=None should be ignored (orchestrator already guards against
    # this, but the prompt builder stays defensive).
    assert "EXPECTED N_CLUSTERS" not in prompt


def test_spatial_coherence_block_present_for_domain_detection():
    agent = _make_agent_for_prompt()
    step = _make_step(category="spatial_domain_detection")
    prompt = agent._build_direct_prompt(step, past_analyses="")
    assert "SPATIAL COHERENCE REFINEMENT" in prompt
    assert "KNN majority voting" in prompt
    assert "REFINEMENT_APPLIED" in prompt


def test_spatial_coherence_block_present_for_cell_type_annotation():
    agent = _make_agent_for_prompt()
    step = _make_step(category="cell_type_annotation")
    prompt = agent._build_direct_prompt(step, past_analyses="")
    assert "SPATIAL COHERENCE REFINEMENT" in prompt


def test_spatial_coherence_block_absent_for_qc_category():
    agent = _make_agent_for_prompt()
    step = _make_step(category="quality_control")
    prompt = agent._build_direct_prompt(step, past_analyses="")
    assert "SPATIAL COHERENCE REFINEMENT" not in prompt


def test_spatial_coherence_block_absent_for_svg_category():
    agent = _make_agent_for_prompt()
    step = _make_step(category="spatial_variable_genes")
    prompt = agent._build_direct_prompt(step, past_analyses="")
    # SVG analysis produces gene-level stats, not per-spot labels → skip
    assert "SPATIAL COHERENCE REFINEMENT" not in prompt


def test_deterministic_seed_block_always_present():
    """Reproducibility: every direct prompt must include the seed requirement.

    Bit-exact strict replay depends on the analyst threading explicit seeds
    into every stochastic call. The setup cell seeds the global RNG, but
    GraphST / STAGATE / BANKSY re-seed internally — so the prompt names
    each library's seed kwarg.
    """
    agent = _make_agent_for_prompt()
    step = _make_step()
    prompt = agent._build_direct_prompt(step, past_analyses="")
    assert "DETERMINISTIC SEED REQUIREMENT" in prompt
    # Per-API seed kwargs are spelled out so the LLM can't guess wrong.
    for needle in (
        "sc.tl.leiden(adata, random_state=42",
        "sklearn.cluster.KMeans(..., random_state=42)",
        "GraphST.GraphST(adata, random_seed=42",
        "STAGATE_pyG.train_STAGATE(adata, random_seed=42",
        "run_banksy(..., seed=42)",
    ):
        assert needle in prompt, f"missing seed guidance: {needle!r}"


def test_seed_value_42_is_mandatory():
    """Replay drift root cause: LLM picked random_state=1234 for BANKSY leiden.

    The prompt now forbids any seed value other than 42 because strict
    replay verifies the seed kwarg matches across runs.
    """
    agent = _make_agent_for_prompt()
    step = _make_step()
    prompt = agent._build_direct_prompt(step, past_analyses="")
    assert "FORBIDDEN: using ANY seed value other than `42`" in prompt
    assert "random_state=1234" in prompt  # named as a forbidden example
    assert "literal `42` MUST appear in every seed kwarg" in prompt


def test_seed_block_present_for_non_spatial_categories():
    """Seed requirement applies to every step, not only spatial_domain_detection.

    QC / SVG / cell-type annotation also have stochastic substeps
    (sc.pp.pca, sc.tl.umap) whose output drift breaks replay just as
    badly as a GraphST seed drift.
    """
    agent = _make_agent_for_prompt()
    for category in ("quality_control", "spatial_variable_genes",
                     "cell_type_annotation"):
        step = _make_step(category=category, tools=["scanpy"])
        prompt = agent._build_direct_prompt(step, past_analyses="")
        assert "DETERMINISTIC SEED REQUIREMENT" in prompt, (
            f"seed block missing for category={category}"
        )


def test_real_graphst_from_registry():
    """Real tools.json → graphst card exhibits full paper-accurate guidance."""
    registry_path = (
        Path(__file__).resolve().parent.parent
        / "src" / "spatial_explorer" / "tool_registry" / "tools.json"
    )
    with registry_path.open(encoding="utf-8") as f:
        data = json.load(f)
    graphst = next(t for t in data["tools"] if t["id"] == "graphst")

    card = _make_agent()._format_tool_card_full(graphst)

    assert "GraphST paper-accurate template" in card or "GraphST" in card
    assert "normalize_total" in card
    assert "ADAPTABLE PARAMETERS" in card
    assert "DO NOT CHANGE" in card
    assert "KNOWN PITFALLS" in card
    assert "**Template adaptation guidance:**" in card
    assert len(card) > 3500
