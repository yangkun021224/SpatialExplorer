"""Unit tests for VLMInterpreter (Phase 4 Task 4.2-b).

No real LLM calls. Uses monkeypatch on
spatial_explorer.agents.llm_utils._completion_with_retry.
"""
from __future__ import annotations

import io
import os
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def small_png(tmp_path: Path) -> Path:
    try:
        from PIL import Image
    except ImportError:
        pytest.skip("Pillow not installed")
    p = tmp_path / "umap_domains.png"
    Image.new("RGB", (16, 16), (200, 30, 30)).save(p)
    return p


@pytest.fixture
def other_png(tmp_path: Path) -> Path:
    try:
        from PIL import Image
    except ImportError:
        pytest.skip("Pillow not installed")
    p = tmp_path / "misc_qc.png"
    Image.new("RGB", (16, 16), (30, 200, 30)).save(p)
    return p


@pytest.fixture(autouse=True)
def _restore_env(monkeypatch):
    monkeypatch.delenv("SPATIAL_EXPLORER_DISABLE_VLM", raising=False)
    yield


# ----------------------------------------------------------------------
# Parser
# ----------------------------------------------------------------------
def test_parse_well_formed_response():
    from spatial_explorer.agents.vlm_interpreter import VLMInterpreter

    text = (
        "[VLM_SUMMARY]\n"
        "Two panels show clear cortical layers.\n"
        "\n"
        "[VLM_OBSERVATIONS]\n"
        "- Panel A has 6 distinct colored regions\n"
        "- Panel B shows concentric arrangement\n"
        "- Clusters align along anterior-posterior axis\n"
        "\n"
        "[VLM_CONSISTENCY_CHECK]\n"
        "MATCH — the text claim of 5 domains is visible.\n"
        "\n"
        "[VLM_CONFIDENCE]\n"
        "0.82\n"
    )

    ev = VLMInterpreter._parse_response(text)
    assert "cortical layers" in ev.summary
    assert len(ev.observations) == 3
    assert ev.observations[0].startswith("Panel A")
    assert ev.consistency_check == "MATCH"
    assert "5 domains" in ev.consistency_note
    assert 0.8 <= ev.confidence <= 0.85
    assert ev.error == ""


def test_parse_empty_response():
    from spatial_explorer.agents.vlm_interpreter import VLMInterpreter

    ev = VLMInterpreter._parse_response("")
    assert ev.error == "empty VLM response"
    # P0-1 fix: parse failure → confidence is None (not 0.0), so the replan
    # threshold gate does not misfire on "unknown" as "low confidence".
    assert ev.confidence is None


def test_parse_missing_confidence_block_returns_none():
    from spatial_explorer.agents.vlm_interpreter import VLMInterpreter

    # Response has every block EXCEPT [VLM_CONFIDENCE].
    text = (
        "[VLM_SUMMARY]\nLooks ok.\n"
        "[VLM_OBSERVATIONS]\n- one obs\n"
        "[VLM_CONSISTENCY_CHECK]\nMATCH — consistent.\n"
    )
    ev = VLMInterpreter._parse_response(text)
    assert ev.consistency_check == "MATCH"
    assert ev.confidence is None


def test_parse_unparseable_confidence_returns_none():
    from spatial_explorer.agents.vlm_interpreter import VLMInterpreter

    # CONFIDENCE block present but no numeric token.
    text = (
        "[VLM_SUMMARY]\nok\n"
        "[VLM_CONSISTENCY_CHECK]\nCONFLICT — noisy.\n"
        "[VLM_CONFIDENCE]\nnot sure\n"
    )
    ev = VLMInterpreter._parse_response(text)
    assert ev.consistency_check == "CONFLICT"
    assert ev.confidence is None


def test_parse_invalid_verdict_keeps_note():
    from spatial_explorer.agents.vlm_interpreter import VLMInterpreter

    text = (
        "[VLM_SUMMARY]\nFigures look fine.\n"
        "[VLM_CONSISTENCY_CHECK]\nThe figures somewhat match.\n"
        "[VLM_CONFIDENCE]\n0.5\n"
    )
    ev = VLMInterpreter._parse_response(text)
    assert ev.consistency_check == ""  # no recognized verdict
    assert "somewhat match" in ev.consistency_note


def test_parse_confidence_clamped():
    from spatial_explorer.agents.vlm_interpreter import VLMInterpreter

    text = "[VLM_CONFIDENCE]\n1.7\n"
    ev = VLMInterpreter._parse_response(text)
    assert ev.confidence == 1.0

    text2 = "[VLM_CONFIDENCE]\n-0.3\n"
    ev2 = VLMInterpreter._parse_response(text2)
    assert ev2.confidence == 0.0


# ----------------------------------------------------------------------
# Figure selection
# ----------------------------------------------------------------------
def test_select_key_figures_prioritizes_domain_keywords(
    small_png: Path, other_png: Path
):
    from spatial_explorer.agents.vlm_interpreter import VLMInterpreter

    vlm = VLMInterpreter(enabled=True, max_images=2)
    selected = vlm._select_key_figures([other_png, small_png], max_n=2)
    assert [p.name for p in selected][0] == "umap_domains.png"


def test_select_key_figures_skips_missing(tmp_path: Path, small_png: Path):
    from spatial_explorer.agents.vlm_interpreter import VLMInterpreter

    vlm = VLMInterpreter(enabled=True)
    missing = tmp_path / "does_not_exist.png"
    selected = vlm._select_key_figures([missing, small_png], max_n=3)
    assert selected == [small_png]


def test_select_key_figures_returns_empty_for_none():
    from spatial_explorer.agents.vlm_interpreter import VLMInterpreter

    vlm = VLMInterpreter(enabled=True)
    assert vlm._select_key_figures([], max_n=3) == []


# ----------------------------------------------------------------------
# interpret_figures — None-safe paths
# ----------------------------------------------------------------------
def test_interpret_figures_disabled_returns_empty(small_png: Path):
    from spatial_explorer.agents.vlm_interpreter import VLMInterpreter

    vlm = VLMInterpreter(enabled=False)
    ev = vlm.interpret_figures([small_png], step_name="x", step_goal="y", text_finding="z")
    assert ev.is_empty()
    assert ev.error == ""


def test_interpret_figures_no_figures_returns_empty():
    from spatial_explorer.agents.vlm_interpreter import VLMInterpreter

    vlm = VLMInterpreter(enabled=True)
    ev = vlm.interpret_figures([], step_name="x", step_goal="y", text_finding="z")
    assert ev.is_empty()


def test_interpret_figures_disable_via_env(monkeypatch, small_png: Path):
    from spatial_explorer.agents.vlm_interpreter import VLMInterpreter

    monkeypatch.setenv("SPATIAL_EXPLORER_DISABLE_VLM", "1")
    vlm = VLMInterpreter()
    ev = vlm.interpret_figures([small_png])
    assert ev.is_empty()


# ----------------------------------------------------------------------
# interpret_figures — mocked LLM
# ----------------------------------------------------------------------
def test_interpret_figures_happy_path(monkeypatch, small_png: Path):
    from spatial_explorer.agents import vlm_interpreter as vlm_mod
    from spatial_explorer.agents.vlm_interpreter import VLMInterpreter

    fake_text = (
        "[VLM_SUMMARY]\nClear spatial domains visible.\n"
        "[VLM_OBSERVATIONS]\n- 5 colored regions\n- Good spatial coherence\n"
        "[VLM_CONSISTENCY_CHECK]\nMATCH — findings are supported.\n"
        "[VLM_CONFIDENCE]\n0.9\n"
    )

    def fake_completion(**kwargs):
        assert kwargs["model"]
        msgs = kwargs["messages"]
        assert isinstance(msgs[0]["content"], list)
        types = [c["type"] for c in msgs[0]["content"]]
        assert "text" in types
        assert "image_url" in types
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=fake_text))]
        )

    # Patch the retry wrapper that _call_vision uses
    import spatial_explorer.agents.llm_utils as llm_utils
    monkeypatch.setattr(llm_utils, "_completion_with_retry", fake_completion)

    vlm = VLMInterpreter(enabled=True)
    ev = vlm.interpret_figures(
        [small_png], step_name="Domains", step_goal="Detect domains",
        text_finding="Found 5 domains",
    )
    assert ev.consistency_check == "MATCH"
    assert ev.confidence == 0.9
    assert ev.figures_used == [str(small_png)]
    assert len(ev.observations) == 2


def test_interpret_figures_catches_llm_exception(monkeypatch, small_png: Path):
    from spatial_explorer.agents.vlm_interpreter import VLMInterpreter

    def boom(**kwargs):
        raise RuntimeError("proxy 524 boom")

    import spatial_explorer.agents.llm_utils as llm_utils
    monkeypatch.setattr(llm_utils, "_completion_with_retry", boom)

    vlm = VLMInterpreter(enabled=True)
    ev = vlm.interpret_figures([small_png])
    assert ev.error.startswith("VLM call failed")
    assert ev.summary == ""
    assert ev.figures_used == [str(small_png)]
