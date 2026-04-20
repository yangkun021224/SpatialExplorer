"""Unit tests for DataScoutAgent + DataScoutReport (Task 3.4-a).

All tests use mocked Profiler/Classifier/Selector to isolate orchestration
behavior from real data/LLM. Three-dataset real validation is Task 3.4-b.
"""
from __future__ import annotations

import json

import pytest

from spatial_explorer.data_scout import (
    DataProfile,
    DataScoutAgent,
    DataScoutReport,
    SCOUT_REPORT_VERSION,
    TopologyResult,
)
from spatial_explorer.tool_registry import ToolMatch


def make_mock_profile() -> DataProfile:
    return DataProfile(
        n_obs=2500, n_vars=18000, zero_ratio=0.88, median_umi=5000,
        spatial_bbox_width=7000, spatial_bbox_height=8000, spot_density=5e-5,
        platform_guess="visium", platform_confidence="high",
        morans_I_top20_mean=0.3, morans_I_top20_max=0.5, morans_I_top20_min=0.1,
        morans_I_top5_genes={"GeneA": 0.5},
        has_he_image=True, has_reference_scrna=False,
        has_ground_truth=True, ground_truth_col="cluster",
        ground_truth_n_classes=7, species_guess="human", species_confidence="high",
        scale_bin="medium", sparsity_bin="medium", dataset_name="mock",
    )


def make_mock_topology() -> TopologyResult:
    return TopologyResult(
        topology_label="layered",
        confidence="high",
        reasoning="mock reasoning",
    )


def make_mock_match(tool_id="tool_a", score=7.0) -> ToolMatch:
    return ToolMatch(
        tool_id=tool_id,
        tool_name=tool_id.upper(),
        category="spatial_domain_detection",
        score=score,
        rationale=["mock rationale"],
        warnings=[],
        tool={"id": tool_id, "name": tool_id.upper()},
    )


class MockProfiler:
    def __init__(self, profile=None):
        self._profile = profile or make_mock_profile()

    def profile(self, adata, dataset_name, ground_truth_col=None,
                has_he_image=False, has_reference_scrna=False):
        p = make_mock_profile()
        p.dataset_name = dataset_name
        return p


class MockClassifier:
    def __init__(self):
        self.last_morphology_summary = None

    def classify(self, profile, morphology_summary=None):
        self.last_morphology_summary = morphology_summary
        return make_mock_topology()


class MockSelector:
    def match_by_data_features(self, profile, topology, category, top_k=3):
        return [
            make_mock_match(tool_id="best_tool", score=7.0),
            make_mock_match(tool_id="second_tool", score=5.5),
            make_mock_match(tool_id="third_tool", score=4.0),
        ][:top_k]


def test_scout_report_construction():
    report = DataScoutReport(
        dataset_name="test",
        timestamp="2026-01-01T00:00:00",
        profile=make_mock_profile(),
        topology=make_mock_topology(),
        tool_recommendations={
            "spatial_domain_detection": [make_mock_match()],
        },
        elapsed_seconds={"profile_s": 10.0, "classify_s": 5.0, "match_s": 0.01},
    )
    assert report.dataset_name == "test"
    assert report.scout_version == SCOUT_REPORT_VERSION
    assert "spatial_domain_detection" in report.tool_recommendations


def test_scout_report_to_dict_is_json_safe():
    report = DataScoutReport(
        dataset_name="test",
        timestamp="2026-01-01T00:00:00",
        profile=make_mock_profile(),
        topology=make_mock_topology(),
        tool_recommendations={"cat1": [make_mock_match()]},
        elapsed_seconds={"profile_s": 1.0},
    )
    d = report.to_dict()
    s = json.dumps(d)
    loaded = json.loads(s)
    assert loaded["dataset_name"] == "test"
    assert loaded["profile"]["n_obs"] == 2500
    assert "tool" not in loaded["tool_recommendations"]["cat1"][0]


def test_scout_report_to_dict_full_includes_raw_tools():
    report = DataScoutReport(
        dataset_name="test",
        timestamp="2026-01-01T00:00:00",
        profile=make_mock_profile(),
        topology=make_mock_topology(),
        tool_recommendations={"cat1": [make_mock_match()]},
    )
    d = report.to_dict_full()
    assert "tool" in d["tool_recommendations"]["cat1"][0]
    assert d["tool_recommendations"]["cat1"][0]["tool"]["id"] == "tool_a"


def test_scout_report_save_json(tmp_path):
    report = DataScoutReport(
        dataset_name="test",
        timestamp="2026-01-01T00:00:00",
        profile=make_mock_profile(),
        topology=make_mock_topology(),
        tool_recommendations={"cat1": [make_mock_match()]},
    )
    out_path = tmp_path / "scout_report.json"
    written = report.save_json(out_path)
    assert written == out_path
    assert out_path.exists()
    data = json.loads(out_path.read_text(encoding="utf-8"))
    assert data["dataset_name"] == "test"
    assert "tool" not in data["tool_recommendations"]["cat1"][0]


def test_scout_report_save_json_full(tmp_path):
    report = DataScoutReport(
        dataset_name="test",
        timestamp="2026-01-01T00:00:00",
        profile=make_mock_profile(),
        topology=make_mock_topology(),
        tool_recommendations={"cat1": [make_mock_match()]},
    )
    out_path = tmp_path / "scout_full.json"
    report.save_json(out_path, include_full_tools=True)
    data = json.loads(out_path.read_text(encoding="utf-8"))
    assert "tool" in data["tool_recommendations"]["cat1"][0]


def test_scout_report_summary_lines_non_empty():
    report = DataScoutReport(
        dataset_name="test",
        timestamp="2026-01-01T00:00:00",
        profile=make_mock_profile(),
        topology=make_mock_topology(),
        tool_recommendations={
            "spatial_domain_detection": [make_mock_match(), make_mock_match("t2")],
        },
        elapsed_seconds={"profile_s": 10.0},
    )
    lines = report.summary_lines()
    assert len(lines) > 0
    joined = "\n".join(lines)
    assert "test" in joined
    assert "layered" in joined
    assert "best_tool" in joined or "t2" in joined
    assert "Timing" in joined


def test_scout_agent_default_constructor_works():
    agent = DataScoutAgent(
        profiler=MockProfiler(),
        classifier=MockClassifier(),
        selector=MockSelector(),
    )
    assert agent._profiler is not None
    assert agent._classifier is not None
    assert agent._selector is not None


def test_scout_agent_composition_produces_report():
    agent = DataScoutAgent(
        profiler=MockProfiler(),
        classifier=MockClassifier(),
        selector=MockSelector(),
    )
    fake_adata = object()
    report = agent.scout(
        fake_adata, dataset_name="mock_dataset",
        ground_truth_col="cluster", has_he_image=True,
    )
    assert isinstance(report, DataScoutReport)
    assert report.dataset_name == "mock_dataset"
    assert report.profile.dataset_name == "mock_dataset"
    assert report.topology.topology_label == "layered"
    assert "spatial_domain_detection" in report.tool_recommendations
    assert len(report.tool_recommendations["spatial_domain_detection"]) == 3
    assert "profile_s" in report.elapsed_seconds
    assert "classify_s" in report.elapsed_seconds
    assert "match_s" in report.elapsed_seconds


def test_scout_agent_respects_top_k():
    agent = DataScoutAgent(
        profiler=MockProfiler(),
        classifier=MockClassifier(),
        selector=MockSelector(),
        top_k_per_category=2,
    )
    report = agent.scout(object(), dataset_name="test")
    matches = report.tool_recommendations["spatial_domain_detection"]
    assert len(matches) == 2


def test_scout_agent_respects_custom_categories():
    agent = DataScoutAgent(
        profiler=MockProfiler(),
        classifier=MockClassifier(),
        selector=MockSelector(),
        categories=("spatial_domain_detection", "cell_type_annotation"),
    )
    report = agent.scout(object(), dataset_name="test")
    assert set(report.tool_recommendations.keys()) == {
        "spatial_domain_detection", "cell_type_annotation"
    }


def test_scout_agent_timing_order_correct():
    agent = DataScoutAgent(
        profiler=MockProfiler(),
        classifier=MockClassifier(),
        selector=MockSelector(),
    )
    report = agent.scout(object(), dataset_name="test")
    assert report.elapsed_seconds["profile_s"] >= 0
    assert report.elapsed_seconds["classify_s"] >= 0
    assert report.elapsed_seconds["match_s"] >= 0


# Task 4.4-d: morphology_summary plumbing
def test_scout_agent_threads_morphology_summary_to_classifier():
    classifier = MockClassifier()
    agent = DataScoutAgent(
        profiler=MockProfiler(),
        classifier=classifier,
        selector=MockSelector(),
    )
    agent.scout(
        object(), dataset_name="test",
        morphology_summary="Tissue type: cortex, 4 regions identified",
    )
    assert classifier.last_morphology_summary == \
        "Tissue type: cortex, 4 regions identified"


def test_scout_agent_morphology_summary_default_none():
    classifier = MockClassifier()
    agent = DataScoutAgent(
        profiler=MockProfiler(),
        classifier=classifier,
        selector=MockSelector(),
    )
    agent.scout(object(), dataset_name="test")  # no morphology kwarg
    assert classifier.last_morphology_summary is None


# Plan A: morphology_summary is preserved on the emitted DataScoutReport
# so downstream consumers (Moderator DATA CONTEXT, future Planner
# revisions) can read it without being re-plumbed through run_agent.py.
def test_scout_agent_morphology_summary_stored_on_report():
    classifier = MockClassifier()
    agent = DataScoutAgent(
        profiler=MockProfiler(),
        classifier=classifier,
        selector=MockSelector(),
    )
    morph = "DLPFC with 6 visible cortical layers + white matter band"
    report = agent.scout(
        object(), dataset_name="test",
        morphology_summary=morph,
    )
    assert report.morphology_summary == morph
    assert report.to_dict()["morphology_summary"] == morph


def test_scout_agent_morphology_summary_none_roundtrips():
    classifier = MockClassifier()
    agent = DataScoutAgent(
        profiler=MockProfiler(),
        classifier=classifier,
        selector=MockSelector(),
    )
    report = agent.scout(object(), dataset_name="test")
    assert report.morphology_summary is None
    assert report.to_dict()["morphology_summary"] is None
