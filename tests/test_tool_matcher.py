"""Unit tests for ToolMatcher (Task 3.3-a).

All tests use synthetic mini tools.json (not the real 108-tool registry) to
isolate algorithm behavior from production data. Three-dataset real-tools
validation is Task 3.3-b.
"""
from __future__ import annotations

import pytest

from spatial_explorer.data_scout import DataProfile
from spatial_explorer.tool_registry import ToolSelector, ToolMatch


def make_mini_tools_registry() -> dict:
    """Build a minimal fake tools.json with 4 tools in 2 categories."""
    return {
        "tools": [
            {
                "id": "tool_layered_verified",
                "name": "ToolLayered",
                "category": "spatial_domain_detection",
                "priority": "high",
                "tier": "A",
                "code_template": "import tool_layered\ntool_layered.run(adata)",
                "trigger_conditions": ["layered tissue"],
                "anti_conditions": ["discrete regions"],
                "alternatives": [],
                "data_feature_match": {
                    "hard_requirements": {
                        "min_spots": 1000, "max_spots": 20000,
                        "requires_he_image": False,
                        "requires_reference_scrna": False,
                        "requires_gpu": True,
                    },
                    "topology_fit": {
                        "discrete_patches": "weak",
                        "continuous_gradient": "strong",
                        "layered": "strong",
                        "mixed": "moderate",
                    },
                    "scale_fit": {
                        "small": "weak", "medium": "strong",
                        "large": "moderate", "xlarge": "weak",
                    },
                    "sparsity_tolerance": "medium",
                    "platform_compatibility": ["visium", "slide_seq"],
                    "species_support": ["any"],
                    "ground_truth_benchmark": {},
                    "paradigm": "graph_autoencoder",
                    "metadata_confidence": "verified",
                },
            },
            {
                "id": "tool_discrete_paper",
                "name": "ToolDiscrete",
                "category": "spatial_domain_detection",
                "priority": "medium",
                "tier": "B",
                "code_template": "import tool_discrete\ntool_discrete.run(adata)",
                "trigger_conditions": ["discrete"],
                "anti_conditions": ["layered"],
                "alternatives": [],
                "data_feature_match": {
                    "hard_requirements": {
                        "min_spots": 500, "max_spots": 50000,
                        "requires_he_image": False,
                        "requires_reference_scrna": False,
                        "requires_gpu": False,
                    },
                    "topology_fit": {
                        "discrete_patches": "strong",
                        "continuous_gradient": "weak",
                        "layered": "moderate",
                        "mixed": "moderate",
                    },
                    "scale_fit": {
                        "small": "strong", "medium": "strong",
                        "large": "strong", "xlarge": "moderate",
                    },
                    "sparsity_tolerance": "high",
                    "platform_compatibility": ["visium"],
                    "species_support": ["any"],
                    "ground_truth_benchmark": {},
                    "paradigm": "classical",
                    "metadata_confidence": "paper_only",
                },
            },
            {
                "id": "tool_he_required",
                "name": "ToolHE",
                "category": "spatial_domain_detection",
                "priority": "medium",
                "tier": "B",
                "code_template": "import tool_he\ntool_he.run(adata, he_image)",
                "trigger_conditions": ["HE-based"],
                "anti_conditions": [],
                "alternatives": [],
                "data_feature_match": {
                    "hard_requirements": {
                        "min_spots": 500, "max_spots": 20000,
                        "requires_he_image": True,
                        "requires_reference_scrna": False,
                        "requires_gpu": False,
                    },
                    "topology_fit": {
                        "discrete_patches": "moderate",
                        "continuous_gradient": "weak",
                        "layered": "strong",
                        "mixed": "moderate",
                    },
                    "scale_fit": {
                        "small": "moderate", "medium": "strong",
                        "large": "moderate", "xlarge": "weak",
                    },
                    "sparsity_tolerance": "medium",
                    "platform_compatibility": ["visium"],
                    "species_support": ["any"],
                    "ground_truth_benchmark": {},
                    "paradigm": "HE_fusion",
                    "metadata_confidence": "verified",
                },
            },
            {
                "id": "tool_other_cat",
                "name": "ToolOther",
                "category": "deconvolution",
                "priority": "high",
                "tier": "A",
                "code_template": "import other",
                "trigger_conditions": [],
                "anti_conditions": [],
                "alternatives": [],
                "data_feature_match": {
                    "hard_requirements": {
                        "min_spots": 500, "max_spots": 50000,
                        "requires_he_image": False,
                        "requires_reference_scrna": True,
                        "requires_gpu": False,
                    },
                    "topology_fit": {
                        "discrete_patches": "strong", "continuous_gradient": "strong",
                        "layered": "strong", "mixed": "strong",
                    },
                    "scale_fit": {
                        "small": "strong", "medium": "strong",
                        "large": "strong", "xlarge": "strong",
                    },
                    "sparsity_tolerance": "high",
                    "platform_compatibility": ["visium"],
                    "species_support": ["any"],
                    "ground_truth_benchmark": {},
                    "paradigm": "deconvolution",
                    "metadata_confidence": "verified",
                },
            },
        ]
    }


def make_profile(
    n_obs: int = 3000,
    has_he: bool = False,
    has_scrna: bool = False,
    sparsity_bin: str = "medium",
    scale_bin: str = "medium",
    platform: str = "visium",
) -> DataProfile:
    return DataProfile(
        n_obs=n_obs, n_vars=18000,
        zero_ratio=0.88, median_umi=5000,
        spatial_bbox_width=7000, spatial_bbox_height=8000,
        spot_density=0.00005,
        platform_guess=platform,
        platform_confidence="high",
        morans_I_top20_mean=0.3, morans_I_top20_max=0.5, morans_I_top20_min=0.1,
        morans_I_top5_genes={"G1": 0.5},
        has_he_image=has_he,
        has_reference_scrna=has_scrna,
        has_ground_truth=False,
        ground_truth_col=None, ground_truth_n_classes=None,
        species_guess="human", species_confidence="high",
        scale_bin=scale_bin,
        sparsity_bin=sparsity_bin,
        dataset_name="test",
    )


@pytest.fixture
def mini_selector(tmp_path):
    """ToolSelector loaded from a temporary mini tools.json."""
    import json
    registry_file = tmp_path / "mini_tools.json"
    registry_file.write_text(json.dumps(make_mini_tools_registry()), encoding="utf-8")
    return ToolSelector(tools_json_path=str(registry_file))


def test_toolmatch_construction():
    tm = ToolMatch(
        tool_id="test", tool_name="Test", category="cat", score=5.0,
        rationale=["+3.0"], warnings=[], tool=None,
    )
    assert tm.tool_id == "test"
    assert tm.score == 5.0
    d = tm.to_dict()
    assert "tool" not in d
    assert d["score"] == 5.0


def test_toolmatch_to_dict_full_includes_tool():
    tm = ToolMatch(
        tool_id="x", tool_name="X", category="c", score=1.0,
        tool={"id": "x", "some_large_field": [1, 2, 3]},
    )
    d = tm.to_dict_full()
    assert "tool" in d
    assert d["tool"]["id"] == "x"


def test_matcher_returns_top_k_empty_on_bad_category(mini_selector):
    profile = make_profile()
    matches = mini_selector.match_by_data_features(
        profile, topology="layered", category="nonexistent_cat", top_k=3
    )
    assert matches == []


def test_matcher_layered_profile_prefers_layered_tool(mini_selector):
    """With layered topology + no HE, tool_layered_verified should win."""
    profile = make_profile(has_he=False)
    matches = mini_selector.match_by_data_features(
        profile, topology="layered", category="spatial_domain_detection", top_k=3
    )
    assert len(matches) == 2
    ids = [m.tool_id for m in matches]
    assert "tool_he_required" not in ids
    assert matches[0].tool_id == "tool_layered_verified"
    assert matches[0].score > matches[1].score


def test_matcher_discrete_profile_prefers_discrete_tool(mini_selector):
    profile = make_profile(has_he=False)
    matches = mini_selector.match_by_data_features(
        profile, topology="discrete_patches", category="spatial_domain_detection", top_k=3
    )
    assert matches[0].tool_id == "tool_discrete_paper"
    assert any("paper_only" in r for r in matches[0].rationale)


def test_matcher_he_required_tool_filtered_when_no_he(mini_selector):
    profile = make_profile(has_he=False)
    matches = mini_selector.match_by_data_features(
        profile, topology="layered", category="spatial_domain_detection", top_k=5
    )
    ids = [m.tool_id for m in matches]
    assert "tool_he_required" not in ids


def test_matcher_he_required_tool_included_when_he_present(mini_selector):
    profile = make_profile(has_he=True)
    matches = mini_selector.match_by_data_features(
        profile, topology="layered", category="spatial_domain_detection", top_k=5
    )
    ids = [m.tool_id for m in matches]
    assert "tool_he_required" in ids


def test_matcher_hard_filter_n_obs_too_small(mini_selector):
    profile = make_profile(n_obs=100)
    matches = mini_selector.match_by_data_features(
        profile, topology="layered", category="spatial_domain_detection", top_k=5
    )
    ids = [m.tool_id for m in matches]
    assert "tool_layered_verified" not in ids
    assert "tool_discrete_paper" not in ids


def test_matcher_top_k_respected(mini_selector):
    profile = make_profile(has_he=True)
    matches = mini_selector.match_by_data_features(
        profile, topology="layered", category="spatial_domain_detection", top_k=1
    )
    assert len(matches) == 1


def test_matcher_confidence_penalty_applied(mini_selector):
    profile = make_profile(has_he=False)
    matches = mini_selector.match_by_data_features(
        profile, topology="discrete_patches",
        category="spatial_domain_detection", top_k=5,
    )
    discrete_match = next(m for m in matches if m.tool_id == "tool_discrete_paper")
    rationale_str = " ".join(discrete_match.rationale)
    assert "paper_only" in rationale_str
    assert "-1.00" in rationale_str


def test_matcher_accepts_profile_as_dict(mini_selector):
    profile = make_profile()
    profile_dict = profile.to_dict()
    matches_from_obj = mini_selector.match_by_data_features(
        profile, topology="layered", category="spatial_domain_detection", top_k=3
    )
    matches_from_dict = mini_selector.match_by_data_features(
        profile_dict, topology="layered", category="spatial_domain_detection", top_k=3
    )
    assert [m.tool_id for m in matches_from_obj] == [m.tool_id for m in matches_from_dict]


def test_matcher_invalid_profile_type_raises(mini_selector):
    with pytest.raises(TypeError, match="profile must be"):
        mini_selector.match_by_data_features(
            "not a profile", topology="layered",
            category="spatial_domain_detection", top_k=3,
        )


def test_matcher_gpu_warning_present(mini_selector):
    profile = make_profile()
    matches = mini_selector.match_by_data_features(
        profile, topology="layered", category="spatial_domain_detection", top_k=5
    )
    layered_match = next(m for m in matches if m.tool_id == "tool_layered_verified")
    warnings_str = " ".join(layered_match.warnings)
    assert "GPU" in warnings_str or "gpu" in warnings_str


def test_matcher_platform_mismatch_warning(mini_selector):
    profile = make_profile(platform="unknown")
    matches = mini_selector.match_by_data_features(
        profile, topology="layered", category="spatial_domain_detection", top_k=5
    )
    for m in matches:
        assert not any("platform:" in w and "NOT in" in w for w in m.warnings)


def test_matcher_canonicalizes_benchmarkst_platform_alias(mini_selector):
    alias_profile = make_profile(platform="benchmarkst_mhypo")
    canonical_profile = make_profile(platform="merfish")
    alias_matches = mini_selector.match_by_data_features(
        alias_profile, topology="layered", category="spatial_domain_detection", top_k=5
    )
    canonical_matches = mini_selector.match_by_data_features(
        canonical_profile, topology="layered", category="spatial_domain_detection", top_k=5
    )
    assert [m.tool_id for m in alias_matches] == [m.tool_id for m in canonical_matches]


def test_sdd_platform_mismatch_warns_but_survives(mini_selector):
    """Platform compatibility is metadata, not a technical impossibility.

    Registry platform tags are intentionally conservative/incomplete for
    several spatial-domain tools. A platform mismatch should therefore
    down-score and warn, while true hard requirements such as n_obs,
    H&E, and reference scRNA still gate the tool out.
    """
    profile = make_profile(platform="xenium")
    matches = mini_selector.match_by_data_features(
        profile, topology="layered",
        category="spatial_domain_detection", top_k=5,
    )
    ids = {m.tool_id for m in matches}
    assert "tool_layered_verified" in ids
    assert "tool_discrete_paper" in ids
    assert "tool_he_required" not in ids
    assert any(
        "platform:" in warning and "xenium" in warning
        for match in matches
        for warning in match.warnings
    )


def test_matcher_rationale_format(mini_selector):
    profile = make_profile()
    matches = mini_selector.match_by_data_features(
        profile, topology="layered", category="spatial_domain_detection", top_k=1
    )
    m = matches[0]
    rationale_str = "\n".join(m.rationale)
    assert "topology=layered" in rationale_str
    assert "scale=medium" in rationale_str
    assert "sparsity" in rationale_str.lower()
    assert "platform" in rationale_str.lower()


# ── Tie-breaker tests (D13 resolution, added in Task 3.4-a) ──

def test_tie_breaker_uses_benchmark_first(mini_selector, tmp_path):
    """When two tools tie on score, higher DLPFC_ARI benchmark wins."""
    import json
    registry = {
        "tools": [
            {
                "id": "tool_low_bench",
                "name": "LowBench",
                "category": "spatial_domain_detection",
                "priority": "high",
                "tier": "A",
                "code_template": "x",
                "trigger_conditions": [],
                "anti_conditions": [],
                "alternatives": [],
                "data_feature_match": {
                    "hard_requirements": {
                        "min_spots": 500, "max_spots": 50000,
                        "requires_he_image": False,
                        "requires_reference_scrna": False,
                        "requires_gpu": False,
                    },
                    "topology_fit": {
                        "discrete_patches": "strong", "continuous_gradient": "strong",
                        "layered": "strong", "mixed": "strong",
                    },
                    "scale_fit": {"small": "strong", "medium": "strong",
                                  "large": "strong", "xlarge": "strong"},
                    "sparsity_tolerance": "high",
                    "platform_compatibility": ["visium"],
                    "species_support": ["any"],
                    "ground_truth_benchmark": {"DLPFC_ARI": 0.3},
                    "paradigm": "test",
                    "metadata_confidence": "verified",
                },
            },
            {
                "id": "tool_high_bench",
                "name": "HighBench",
                "category": "spatial_domain_detection",
                "priority": "high",
                "tier": "A",
                "code_template": "x",
                "trigger_conditions": [],
                "anti_conditions": [],
                "alternatives": [],
                "data_feature_match": {
                    "hard_requirements": {
                        "min_spots": 500, "max_spots": 50000,
                        "requires_he_image": False,
                        "requires_reference_scrna": False,
                        "requires_gpu": False,
                    },
                    "topology_fit": {
                        "discrete_patches": "strong", "continuous_gradient": "strong",
                        "layered": "strong", "mixed": "strong",
                    },
                    "scale_fit": {"small": "strong", "medium": "strong",
                                  "large": "strong", "xlarge": "strong"},
                    "sparsity_tolerance": "high",
                    "platform_compatibility": ["visium"],
                    "species_support": ["any"],
                    "ground_truth_benchmark": {"DLPFC_ARI": 0.7},
                    "paradigm": "test",
                    "metadata_confidence": "verified",
                },
            },
        ]
    }
    registry_file = tmp_path / "bench_tools.json"
    registry_file.write_text(json.dumps(registry), encoding="utf-8")
    sel = ToolSelector(tools_json_path=str(registry_file))

    profile = make_profile()
    matches = sel.match_by_data_features(
        profile, topology="layered",
        category="spatial_domain_detection", top_k=5,
    )
    assert matches[0].tool_id == "tool_high_bench"
    assert matches[1].tool_id == "tool_low_bench"
    assert matches[0].score == matches[1].score


def test_tie_breaker_confidence_when_no_benchmark(tmp_path):
    """verified confidence beats estimated via score (confidence penalty delta)."""
    import json
    registry = {
        "tools": [
            {
                "id": "tool_estimated",
                "name": "Estimated",
                "category": "spatial_domain_detection",
                "priority": "high", "tier": "A",
                "code_template": "x",
                "trigger_conditions": [], "anti_conditions": [],
                "alternatives": [],
                "data_feature_match": {
                    "hard_requirements": {
                        "min_spots": 500, "max_spots": 50000,
                        "requires_he_image": False,
                        "requires_reference_scrna": False,
                        "requires_gpu": False,
                    },
                    "topology_fit": {
                        "discrete_patches": "strong", "continuous_gradient": "strong",
                        "layered": "strong", "mixed": "strong",
                    },
                    "scale_fit": {"small": "strong", "medium": "strong",
                                  "large": "strong", "xlarge": "strong"},
                    "sparsity_tolerance": "high",
                    "platform_compatibility": ["visium"],
                    "species_support": ["any"],
                    "ground_truth_benchmark": {},
                    "paradigm": "test",
                    "metadata_confidence": "estimated",
                },
            },
            {
                "id": "tool_verified",
                "name": "Verified",
                "category": "spatial_domain_detection",
                "priority": "high", "tier": "A",
                "code_template": "x",
                "trigger_conditions": [], "anti_conditions": [],
                "alternatives": [],
                "data_feature_match": {
                    "hard_requirements": {
                        "min_spots": 500, "max_spots": 50000,
                        "requires_he_image": False,
                        "requires_reference_scrna": False,
                        "requires_gpu": False,
                    },
                    "topology_fit": {
                        "discrete_patches": "strong", "continuous_gradient": "strong",
                        "layered": "strong", "mixed": "strong",
                    },
                    "scale_fit": {"small": "strong", "medium": "strong",
                                  "large": "strong", "xlarge": "strong"},
                    "sparsity_tolerance": "high",
                    "platform_compatibility": ["visium"],
                    "species_support": ["any"],
                    "ground_truth_benchmark": {},
                    "paradigm": "test",
                    "metadata_confidence": "verified",
                },
            },
        ]
    }
    registry_file = tmp_path / "conf_tools.json"
    registry_file.write_text(json.dumps(registry), encoding="utf-8")
    sel = ToolSelector(tools_json_path=str(registry_file))

    profile = make_profile()
    matches = sel.match_by_data_features(
        profile, topology="layered",
        category="spatial_domain_detection", top_k=5,
    )
    assert matches[0].tool_id == "tool_verified"
    assert matches[0].score - matches[1].score == pytest.approx(2.0)


def test_tie_breaker_helpers_exposed():
    """Ensure tie-breaker helpers exist on ToolSelector class."""
    from spatial_explorer.tool_registry import ToolSelector
    assert hasattr(ToolSelector, "_tie_breaker_benchmark")
    assert hasattr(ToolSelector, "_tie_breaker_confidence_order")
    assert hasattr(ToolSelector, "_CONFIDENCE_SORT_ORDER")
    assert ToolSelector._CONFIDENCE_SORT_ORDER == {
        "verified": 0, "paper_only": 1, "estimated": 2,
    }


def test_tie_breaker_benchmark_returns_zero_if_missing(mini_selector):
    """_tie_breaker_benchmark returns 0 when tool has no benchmark."""
    tool_no_bench = {"data_feature_match": {"ground_truth_benchmark": {}}}
    tool_no_fm = {}
    tool_with_bench = {
        "data_feature_match": {
            "ground_truth_benchmark": {"DLPFC_ARI": 0.5, "mouse_brain_ARI": 0.7}
        }
    }
    assert mini_selector._tie_breaker_benchmark(tool_no_bench) == 0.0
    assert mini_selector._tie_breaker_benchmark(tool_no_fm) == 0.0
    assert mini_selector._tie_breaker_benchmark(tool_with_bench) == 0.7


def test_tie_breaker_topology_filters_benchmarks():
    """_tie_breaker_benchmark(topology='layered') should use DLPFC_ARI only."""
    from spatial_explorer.tool_registry import ToolSelector
    import json, tempfile
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump({"tools": []}, f)
        fpath = f.name

    sel = ToolSelector(tools_json_path=fpath)

    tool = {
        "data_feature_match": {
            "ground_truth_benchmark": {
                "DLPFC_ARI": 0.52,
                "mouse_brain_ARI_observed": 0.59,
            }
        }
    }

    assert sel._tie_breaker_benchmark(tool, topology="layered") == 0.52
    assert sel._tie_breaker_benchmark(tool, topology="discrete_patches") == 0.59
    assert sel._tie_breaker_benchmark(tool, topology="continuous_gradient") == 0.52
    assert sel._tie_breaker_benchmark(tool, topology="mixed") == 0.59
    assert sel._tie_breaker_benchmark(tool) == 0.59


def test_tie_breaker_accepts_dlpfc_151673_key_for_new_tools():
    from spatial_explorer.tool_registry import ToolSelector
    import json, tempfile
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump({"tools": []}, f)
        fpath = f.name

    sel = ToolSelector(tools_json_path=fpath)
    tool = {
        "data_feature_match": {
            "ground_truth_benchmark": {"DLPFC_151673_ARI": 0.5845}
        }
    }
    assert sel._tie_breaker_benchmark(tool, topology="layered") == 0.5845


def test_tie_breaker_topology_specific_key_missing_returns_zero():
    """If topology has specific keys but tool doesn't have any of them, return 0."""
    from spatial_explorer.tool_registry import ToolSelector
    import json, tempfile
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump({"tools": []}, f)
        fpath = f.name

    sel = ToolSelector(tools_json_path=fpath)

    tool = {
        "data_feature_match": {
            "ground_truth_benchmark": {
                "breast_cancer_ARI": 0.4,
            }
        }
    }

    assert sel._tie_breaker_benchmark(tool, topology="layered") == 0.0
    assert sel._tie_breaker_benchmark(tool) == 0.4
