"""Integration tests for DataScoutAgent — real Profiler + real ToolSelector
+ real tools.json + mock TopologyClassifier LLM.

Phase 5.x P5X-4 (commit 2/4). Complements the unit-level mocks in
tests/test_data_scout_agent.py by exercising the full 3-stage pipeline
with the production tools registry. Never hits a real LLM.
"""
from __future__ import annotations

import pytest


def _topology_mock(label: str = "discrete_patches", confidence: str = "high"):
    """Build a mock LLM callable for TopologyClassifier."""
    def _mock(messages, max_tokens=500, temperature=0.0, **_kw):
        return {
            "topology_label": label,
            "confidence": confidence,
            "reasoning": "mocked — see integration test",
            "alternative_labels": [],
        }
    return _mock


def test_scout_full_visium_synthetic(
    synthetic_adata_small, real_tools_json_path,
):
    """End-to-end Profiler → mocked Classifier → real ToolSelector on synthetic Visium.

    Asserts wiring contract, not biology — synthetic adata cannot yield
    meaningful topology labels.
    """
    from spatial_explorer.data_scout import (
        DataScoutAgent,
        DataScoutReport,
        TopologyClassifier,
    )
    from spatial_explorer.tool_registry.tool_selector import ToolSelector

    classifier = TopologyClassifier(llm_fn=_topology_mock("discrete_patches"))
    selector = ToolSelector(tools_json_path=real_tools_json_path)
    scout = DataScoutAgent(classifier=classifier, selector=selector)

    report = scout.scout(
        adata=synthetic_adata_small,
        dataset_name="synthetic_visium",
        has_he_image=True,
        has_reference_scrna=False,
    )

    assert isinstance(report, DataScoutReport)
    assert report.profile.n_obs == 1500
    assert report.profile.n_vars == 150
    assert report.topology.topology_label == "discrete_patches"
    # Real selector must return a non-empty list for spatial_domain_detection
    # when the registry contains the canonical 4 verified tools.
    recs = report.tool_recommendations.get("spatial_domain_detection", [])
    assert len(recs) > 0
    # Every match must have tool_id and a numeric score
    for m in recs:
        assert m.tool_id
        assert isinstance(m.score, (int, float))


def test_scout_with_morphology_summary_injection(
    synthetic_adata_small, real_tools_json_path,
):
    """morphology_summary is persisted on the report and fed into the classifier prompt."""
    from spatial_explorer.data_scout import DataScoutAgent, TopologyClassifier
    from spatial_explorer.tool_registry.tool_selector import ToolSelector

    captured = {}

    def _spy_mock(messages, max_tokens=500, temperature=0.0, **_kw):
        captured["user_content"] = messages[-1]["content"]
        return {
            "topology_label": "layered",
            "confidence": "medium",
            "reasoning": "mock",
            "alternative_labels": [],
        }

    scout = DataScoutAgent(
        classifier=TopologyClassifier(llm_fn=_spy_mock),
        selector=ToolSelector(tools_json_path=real_tools_json_path),
    )

    morph = "Tissue type: mouse DLPFC with 6 cortical layers visible"
    report = scout.scout(
        adata=synthetic_adata_small,
        dataset_name="synthetic_dlpfc",
        has_he_image=True,
        morphology_summary=morph,
    )

    assert report.morphology_summary == morph
    assert "Histology Observation" in captured["user_content"]
    assert "6 cortical layers" in captured["user_content"]


def test_scout_no_he_image_still_succeeds(
    synthetic_adata_small, real_tools_json_path,
):
    """has_he_image=False path: no morphology injection, pipeline still runs."""
    from spatial_explorer.data_scout import DataScoutAgent, TopologyClassifier
    from spatial_explorer.tool_registry.tool_selector import ToolSelector

    scout = DataScoutAgent(
        classifier=TopologyClassifier(llm_fn=_topology_mock("mixed")),
        selector=ToolSelector(tools_json_path=real_tools_json_path),
    )
    report = scout.scout(
        adata=synthetic_adata_small,
        dataset_name="syn_no_he",
        has_he_image=False,
        morphology_summary=None,
    )
    assert report.morphology_summary is None
    assert report.profile.has_he_image is False
    assert report.topology.topology_label == "mixed"


def test_real_selector_prioritizes_verified_starmap_domain_tools(
    real_tools_json_path,
):
    """STARmap should prefer locally verified BANKSY/GraphST over paper-only picks."""
    from spatial_explorer.data_scout import DataProfile
    from spatial_explorer.tool_registry.tool_selector import ToolSelector

    profile = DataProfile(
        n_obs=1207,
        n_vars=1020,
        zero_ratio=0.5,
        median_umi=1000.0,
        spatial_bbox_width=100.0,
        spatial_bbox_height=100.0,
        spot_density=0.12,
        platform_guess="starmap",
        platform_confidence="high",
        morans_I_top20_mean=0.1,
        morans_I_top20_max=0.2,
        morans_I_top20_min=0.0,
        has_ground_truth=True,
        ground_truth_col="label",
        ground_truth_n_classes=7,
        species_guess="mouse",
        species_confidence="high",
        scale_bin="medium",
        sparsity_bin="low",
        dataset_name="benchmarkst_mvc",
    )

    matches = ToolSelector(
        tools_json_path=real_tools_json_path,
    ).match_by_data_features(
        profile,
        topology="layered",
        category="spatial_domain_detection",
        top_k=5,
    )
    top_ids = [m.tool_id for m in matches[:2]]

    assert top_ids == ["banksy", "graphst"]
