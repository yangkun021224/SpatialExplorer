"""Unit tests for TopologyClassifier (Task 3.2-a).

All tests use mock LLM functions to avoid real API calls. Real LLM validation
on three datasets is Task 3.2-b (run by user in PowerShell).
"""
from __future__ import annotations

import pytest

from spatial_explorer.data_scout import (
    DataProfile,
    TopologyClassifier,
    TopologyResult,
    VALID_TOPOLOGIES,
)


def make_profile(
    dataset_name: str = "test",
    n_obs: int = 2500,
    moran_mean: float = 0.3,
    moran_max: float = 0.5,
    moran_min: float = 0.1,
    gt_n_classes: int | None = None,
    top5: dict[str, float] | None = None,
    species: str = "human",
) -> DataProfile:
    """Build a synthetic DataProfile for testing."""
    return DataProfile(
        n_obs=n_obs,
        n_vars=18000,
        zero_ratio=0.88,
        median_umi=5000,
        spatial_bbox_width=7000,
        spatial_bbox_height=8000,
        spot_density=0.00005,
        platform_guess="visium",
        platform_confidence="high",
        morans_I_top20_mean=moran_mean,
        morans_I_top20_max=moran_max,
        morans_I_top20_min=moran_min,
        morans_I_top5_genes=top5 or {"GeneA": moran_max, "GeneB": moran_max * 0.9},
        has_he_image=True,
        has_reference_scrna=False,
        has_ground_truth=gt_n_classes is not None,
        ground_truth_col="cluster" if gt_n_classes else None,
        ground_truth_n_classes=gt_n_classes,
        species_guess=species,
        species_confidence="high",
        scale_bin="medium",
        sparsity_bin="medium",
        dataset_name=dataset_name,
    )


def _mock_llm_discrete(messages, max_tokens=500, temperature=0.0):
    return {
        "topology_label": "discrete_patches",
        "confidence": "high",
        "reasoning": "Max Moran's I=0.672 is very high with top genes being region markers.",
        "alternative_labels": [],
    }


def _mock_llm_layered(messages, max_tokens=500, temperature=0.0):
    return {
        "topology_label": "layered",
        "confidence": "medium",
        "reasoning": "GT n_classes=7 suggests cortical layers; Moran's I moderate at 0.32.",
        "alternative_labels": ["continuous_gradient"],
    }


def _mock_llm_mixed(messages, max_tokens=500, temperature=0.0):
    return {
        "topology_label": "mixed",
        "confidence": "medium",
        "reasoning": "C1Q immune markers coexist with structural genes in TME.",
        "alternative_labels": ["discrete_patches"],
    }


def _mock_llm_invalid_label(messages, max_tokens=500, temperature=0.0):
    return {
        "topology_label": "totally_unknown_topology_xyz",
        "confidence": "high",
        "reasoning": "LLM hallucinated invalid label.",
        "alternative_labels": [],
    }


def _mock_llm_soft_match(messages, max_tokens=500, temperature=0.0):
    return {
        "topology_label": "discrete",
        "confidence": "high",
        "reasoning": "Soft match should recover full label.",
        "alternative_labels": [],
    }


def _mock_llm_bad_confidence(messages, max_tokens=500, temperature=0.0):
    return {
        "topology_label": "mixed",
        "confidence": "VERY HIGH",
        "reasoning": "Bad confidence value.",
        "alternative_labels": [],
    }


def _mock_llm_non_dict(messages, max_tokens=500, temperature=0.0):
    return "not a dict"


def _mock_llm_without_temp_kwarg(messages, max_tokens=500):
    """Simulates old llm_call_json signature without temperature param."""
    return {
        "topology_label": "mixed",
        "confidence": "medium",
        "reasoning": "Test backward-compat signature.",
        "alternative_labels": [],
    }


def test_topology_result_valid():
    r = TopologyResult(
        topology_label="layered",
        confidence="high",
        reasoning="test",
    )
    assert r.topology_label == "layered"
    assert r.alternative_labels == []


def test_topology_result_invalid_label_raises():
    with pytest.raises(ValueError, match="Invalid topology_label"):
        TopologyResult(topology_label="bad_label", confidence="high", reasoning="x")


def test_topology_result_invalid_confidence_raises():
    with pytest.raises(ValueError, match="Invalid confidence"):
        TopologyResult(topology_label="mixed", confidence="super", reasoning="x")


def test_topology_result_invalid_alternative_raises():
    with pytest.raises(ValueError, match="Invalid alternative"):
        TopologyResult(
            topology_label="mixed",
            confidence="high",
            reasoning="x",
            alternative_labels=["notalabel"],
        )


def test_topology_result_to_dict_serializable():
    import json
    r = TopologyResult(
        topology_label="layered",
        confidence="high",
        reasoning="cortex",
        alternative_labels=["mixed"],
    )
    s = json.dumps(r.to_dict())
    assert "layered" in s


def test_classifier_discrete_pattern():
    profile = make_profile(
        dataset_name="mouse_brain",
        moran_mean=0.53, moran_max=0.67, moran_min=0.43,
        gt_n_classes=15,
        species="mouse",
    )
    classifier = TopologyClassifier(llm_fn=_mock_llm_discrete)
    result = classifier.classify(profile)
    assert isinstance(result, TopologyResult)
    assert result.topology_label == "discrete_patches"
    assert result.confidence == "high"
    assert result.raw_llm_output is not None


def test_classifier_layered_pattern():
    profile = make_profile(
        dataset_name="dlpfc",
        moran_mean=0.16, moran_max=0.32, moran_min=0.09,
        gt_n_classes=7,
    )
    classifier = TopologyClassifier(llm_fn=_mock_llm_layered)
    result = classifier.classify(profile)
    assert result.topology_label == "layered"
    assert "continuous_gradient" in result.alternative_labels


def test_classifier_mixed_pattern():
    profile = make_profile(
        dataset_name="breast_cancer",
        moran_mean=0.34, moran_max=0.47, moran_min=0.24,
        top5={"C1QA": 0.47, "FCGR3B": 0.43, "C1QB": 0.39},
    )
    classifier = TopologyClassifier(llm_fn=_mock_llm_mixed)
    result = classifier.classify(profile)
    assert result.topology_label == "mixed"
    assert result.confidence == "medium"


def test_classifier_invalid_label_fallback():
    """LLM returns unparseable label -> fallback to mixed/low."""
    profile = make_profile()
    classifier = TopologyClassifier(llm_fn=_mock_llm_invalid_label)
    result = classifier.classify(profile)
    assert result.topology_label == "mixed"
    assert result.confidence == "low"
    assert "fallback" in result.reasoning.lower()


def test_classifier_soft_match_label():
    """LLM returns 'discrete' -> should soft-match to 'discrete_patches'."""
    profile = make_profile()
    classifier = TopologyClassifier(llm_fn=_mock_llm_soft_match)
    result = classifier.classify(profile)
    assert result.topology_label == "discrete_patches"
    assert result.confidence == "high"


def test_classifier_bad_confidence_defaults_to_medium():
    profile = make_profile()
    classifier = TopologyClassifier(llm_fn=_mock_llm_bad_confidence)
    result = classifier.classify(profile)
    assert result.confidence == "medium"


def test_classifier_non_dict_response_falls_back():
    """LLM returns non-dict (e.g. empty content from a thinking model) -> degrade to
    mixed/low so the deterministic scout/core8 pipeline proceeds, not raise."""
    profile = make_profile()
    classifier = TopologyClassifier(llm_fn=_mock_llm_non_dict)
    result = classifier.classify(profile)
    assert result.topology_label == "mixed"
    assert result.confidence == "low"
    assert "fallback" in result.reasoning.lower()


def test_classifier_llm_failure_falls_back():
    """LLM call raises (e.g. gateway 'No available accounts: scheduler db fallback limited')
    -> degrade to mixed/low so core8 is not aborted by a transient gateway hiccup."""
    def _raises(messages, **kw):
        raise RuntimeError("ServiceUnavailableError: No available accounts")
    profile = make_profile()
    classifier = TopologyClassifier(llm_fn=_raises)
    result = classifier.classify(profile)
    assert result.topology_label == "mixed"
    assert result.confidence == "low"
    assert "fallback" in result.reasoning.lower()


def test_classifier_backward_compat_llm_without_temperature_kwarg():
    """Older llm_call_json may not accept temperature kwarg — must not break."""
    profile = make_profile()
    classifier = TopologyClassifier(llm_fn=_mock_llm_without_temp_kwarg)
    result = classifier.classify(profile)
    assert result.topology_label == "mixed"


def test_classifier_prompt_contains_profile_fields():
    """Prompt must include key profile fields so LLM can reason."""
    profile = make_profile(
        dataset_name="test_dataset",
        moran_max=0.555,
        gt_n_classes=9,
    )
    classifier = TopologyClassifier(llm_fn=_mock_llm_discrete)
    prompt = classifier._build_user_prompt(profile)
    assert "test_dataset" in prompt
    assert "0.555" in prompt
    assert "9" in prompt
    assert "visium" in prompt
    assert "Moran's I" in prompt


def test_classifier_prompt_handles_empty_top5():
    """Empty top5 with status='ok' means genuinely aspatial — not failure."""
    profile = make_profile()
    profile.morans_I_top5_genes = {}
    classifier = TopologyClassifier(llm_fn=_mock_llm_mixed)
    prompt = classifier._build_user_prompt(profile)
    assert "genuinely aspatial" in prompt.lower()
    # Must NOT flag as FAILED — status is still 'ok'
    assert "FAILED" not in prompt
    result = classifier.classify(profile)
    assert result.topology_label == "mixed"


# ─── Phase 5.x P5X-2: Moran's I failure diagnostics in prompt ────────────────


def test_classifier_prompt_flags_failed_moran_status():
    """status='failed_unknown' → prompt must surface FAILED warning."""
    profile = make_profile()
    profile.morans_computation_status = "failed_unknown"
    classifier = TopologyClassifier(llm_fn=_mock_llm_mixed)
    prompt = classifier._build_user_prompt(profile)
    assert "FAILED" in prompt
    assert "failed_unknown" in prompt
    assert "DO NOT reference Moran's I" in prompt
    # Should NOT include the numeric Moran's I values when failed
    assert "Mean Moran" not in prompt
    assert "Top 5 genes by Moran" not in prompt


def test_classifier_prompt_ok_status_keeps_moran_values():
    """status='ok' keeps the numeric Moran's I section intact."""
    profile = make_profile(moran_max=0.55, moran_mean=0.35)
    assert profile.morans_computation_status == "ok"
    classifier = TopologyClassifier(llm_fn=_mock_llm_discrete)
    prompt = classifier._build_user_prompt(profile)
    assert "FAILED" not in prompt
    assert "Max  Moran's I: 0.550" in prompt
    assert "Top 5 genes by Moran's I" in prompt


def test_classifier_prompt_failed_import_status():
    """status='failed_import' also triggers the FAILED branch."""
    profile = make_profile()
    profile.morans_computation_status = "failed_import"
    classifier = TopologyClassifier(llm_fn=_mock_llm_mixed)
    prompt = classifier._build_user_prompt(profile)
    assert "FAILED" in prompt
    assert "failed_import" in prompt


def test_alternatives_filtered_to_valid_only():
    """Invalid alternatives should be silently filtered, not raise."""
    def _mock(messages, max_tokens=500, temperature=0.0):
        return {
            "topology_label": "layered",
            "confidence": "medium",
            "reasoning": "test",
            "alternative_labels": ["continuous_gradient", "not_a_label", "layered"],
        }

    profile = make_profile()
    classifier = TopologyClassifier(llm_fn=_mock)
    result = classifier.classify(profile)
    assert result.alternative_labels == ["continuous_gradient"]


# ----------------------------------------------------------------------
# Task 4.4-d: morphology_summary injection
# ----------------------------------------------------------------------
def test_classifier_prompt_omits_morphology_when_none():
    """Backward-compat: no morphology arg -> no Histology section."""
    profile = make_profile()
    classifier = TopologyClassifier(llm_fn=_mock_llm_discrete)
    prompt = classifier._build_user_prompt(profile)
    assert "Histology Observation" not in prompt


def test_classifier_prompt_omits_morphology_when_empty_string():
    """Empty/whitespace morphology is treated as None (no injection)."""
    profile = make_profile()
    classifier = TopologyClassifier(llm_fn=_mock_llm_discrete)
    prompt = classifier._build_user_prompt(profile, morphology_summary="   ")
    assert "Histology Observation" not in prompt


def test_classifier_prompt_injects_morphology_when_provided():
    """Non-empty morphology -> section appears before Task marker."""
    profile = make_profile()
    classifier = TopologyClassifier(llm_fn=_mock_llm_discrete)
    morph = (
        "Tissue type: mouse cortex\n"
        "Identified 4 morphological regions:\n"
        "  - cortex: dense (60% area)"
    )
    prompt = classifier._build_user_prompt(profile, morphology_summary=morph)
    assert "## Histology Observation" in prompt
    assert "mouse cortex" in prompt
    # Must be placed before the # Task section
    assert prompt.index("Histology Observation") < prompt.index("# Task")


def test_classifier_classify_threads_morphology_to_prompt():
    """classify() passes morphology_summary into _build_user_prompt."""
    captured = {}

    def _mock_with_capture(messages, max_tokens=500, temperature=0.0):
        captured["user_content"] = messages[-1]["content"]
        return {
            "topology_label": "layered",
            "confidence": "high",
            "reasoning": "morphology shows lamination.",
            "alternative_labels": [],
        }

    profile = make_profile()
    classifier = TopologyClassifier(llm_fn=_mock_with_capture)
    morph = "Tissue type: DLPFC with 6 cortical layers visible"
    result = classifier.classify(profile, morphology_summary=morph)
    assert result.topology_label == "layered"
    assert "Histology Observation" in captured["user_content"]
    assert "6 cortical layers" in captured["user_content"]


def test_classifier_classify_without_morphology_is_backward_compat():
    """Existing call sites that don't pass morphology_summary keep working."""
    profile = make_profile()
    classifier = TopologyClassifier(llm_fn=_mock_llm_discrete)
    result = classifier.classify(profile)  # no morphology kwarg
    assert result.topology_label == "discrete_patches"
