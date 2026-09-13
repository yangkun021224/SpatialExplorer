"""--treat-unlabeled claims the run is blind. Check every channel, not the hook.

Nulling `ground_truth_col` disables scoring. It does not stop the annotation
reaching the model: the column stayed in `obs` because `native_obs_cols`
whitelists it, and _load_data prints the first five categoricals with their
category counts into the summary that goes in every prompt -- and the published
`paper_summary` states the annotated class count in English.

These tests read the real dataset registry, so they fail if a future entry
reintroduces either channel.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from run_agent import DATASETS, _apply_deployment_mode  # noqa: E402

LABELLED = [k for k, v in DATASETS.items() if v.get("ground_truth_col")]


def test_there_is_something_to_test():
    assert LABELLED, "no dataset declares a ground_truth_col"


@pytest.mark.parametrize("name", LABELLED)
def test_the_annotation_is_dropped_from_obs_not_merely_unscored(name):
    """Kept in obs, it reaches the summary, the prompts, and generated code."""
    blind = _apply_deployment_mode(DATASETS[name])
    gt = DATASETS[name]["ground_truth_col"]
    assert blind["ground_truth_col"] is None
    assert gt not in (blind.get("native_obs_cols") or []), (
        f"{name}: '{gt}' still whitelisted -- clean_obs keeps it and the loader "
        f"prints its category count into the model's data summary"
    )
    assert blind["_withheld_ground_truth_col"] == gt, "what was withheld must be recorded"


@pytest.mark.parametrize("name", LABELLED)
def test_the_published_summary_does_not_state_the_class_count(name):
    """'7 manually annotated regions' is the answer, written out."""
    blind = _apply_deployment_mode(DATASETS[name])
    text = str(blind.get("paper_summary") or "")
    hits = re.findall(r"\b\d+\s+(?:manually\s+)?(?:annotated|labell?ed|ground[- ]truth)"
                      r"\s+\w*(?:region|domain|layer|cluster|class|cell type)", text, re.I)
    assert not hits, f"{name}: deployment-mode summary still states the answer: {hits}"


@pytest.mark.parametrize("name", LABELLED)
def test_the_tissue_context_survives(name):
    """Blinding must remove the answer, not the legitimate input metadata.

    A real deployment knows the tissue and the platform; stripping those would
    measure a handicap nobody operates under.
    """
    blind = _apply_deployment_mode(DATASETS[name])
    if DATASETS[name].get("tissue_context"):
        assert blind["paper_summary"] == DATASETS[name]["tissue_context"]
    assert blind.get("platform") == DATASETS[name].get("platform")
    assert blind.get("h5ad_path") == DATASETS[name].get("h5ad_path")


def test_the_original_registry_entry_is_not_mutated():
    """The transform returns a copy; a labelled run in the same process must not
    silently inherit the blinding."""
    name = LABELLED[0]
    before = dict(DATASETS[name])
    _apply_deployment_mode(DATASETS[name])
    assert DATASETS[name] == before
