"""The rank veto as a live part of the run, not a sidecar beside it.

Two halves are tested here: the token the orchestrator writes at the spatial
domain selection site, and the confidence gate that reads it back. The gate is
the point of the merge -- a partition that fails controls built from itself is
reported as not validated, and the rate at which a signal-free partition fails
those controls is 1/(n_null+1), known without any labelled data.
"""

from __future__ import annotations

import anndata
import numpy as np
import pandas as pd
import pytest

from spatial_explorer.agent_runtime.core8_report import score_function_confidence
from spatial_explorer.agent_runtime.rank_veto import (
    DISABLE_ENV,
    evaluate_chosen_partition,
    findings_token,
    rank_veto_enabled,
)


def _section(matrix, coords, labels):
    """A real AnnData: the veto builds its own representation with scanpy, so a
    stand-in object would only test the stand-in."""
    adata = anndata.AnnData(
        X=np.asarray(matrix, dtype=np.float32),
        obs=pd.DataFrame({"tool_domains": labels},
                         index=[f"s{i}" for i in range(len(coords))]),
        var=pd.DataFrame(index=[f"g{i}" for i in range(matrix.shape[1])]),
    )
    adata.obsm["spatial"] = np.asarray(coords, dtype=float)
    return adata


def _structured_section(seed: int = 0, n_side: int = 16, n_genes: int = 40, n_layers: int = 4):
    """A layered section: horizontal strata, each with its own marker block.

    The layering matters. Axis 2's controls are k-means on the coordinates plus
    random Voronoi partitions, all of which carve the tissue into compact
    blobs. A partition that is itself a compact geometric carving -- a left/right
    split, say -- is reproduced by those controls and is correctly vetoed, so it
    is the wrong shape to use as the positive case here. Strata are spatially
    coherent yet not recoverable by any contiguous blob carving, which is why
    real cortical layers survive this battery.
    """
    rng = np.random.default_rng(seed)
    xs, ys = np.meshgrid(np.arange(n_side), np.arange(n_side))
    coords = np.column_stack([xs.ravel(), ys.ravel()]).astype(float)
    layer = np.minimum((coords[:, 1] // (n_side / n_layers)).astype(int), n_layers - 1)
    matrix = rng.normal(0, 0.2, size=(len(coords), n_genes))
    block = n_genes // n_layers
    for index in range(n_layers):
        matrix[layer == index, index * block:(index + 1) * block] += 6.0
    labels = np.array([f"L{i}" for i in layer])
    return _section(matrix, coords, labels)


def _noise_section(seed: int = 1, n_side: int = 16, n_genes: int = 40):
    """The same geometry with labels that carry nothing."""
    rng = np.random.default_rng(seed)
    xs, ys = np.meshgrid(np.arange(n_side), np.arange(n_side))
    coords = np.column_stack([xs.ravel(), ys.ravel()]).astype(float)
    matrix = rng.normal(0, 1.0, size=(len(coords), n_genes))
    labels = rng.choice(["A", "B"], size=len(coords))
    return _section(matrix, coords, labels)


def _sdd_step(findings: str) -> dict:
    return {
        "skill_category": "spatial_domain_detection",
        "status": "completed",
        "validation": {"validated": True, "evidence_grounded": True},
        "findings": findings,
    }


def test_structured_partition_survives_its_own_controls():
    verdict = evaluate_chosen_partition(_structured_section(), "tool_domains", n_null=20)
    assert verdict is not None
    assert verdict["passed"] is True
    assert verdict["truth_used"] is False
    assert verdict["per_item_false_pass_rate"] == pytest.approx(1 / 21, rel=1e-6)


def test_a_partition_that_carries_nothing_is_vetoed():
    verdict = evaluate_chosen_partition(_noise_section(), "tool_domains", n_null=20)
    assert verdict is not None
    assert verdict["passed"] is False
    assert verdict["hard_veto"]


def test_no_verdict_is_returned_when_the_input_cannot_carry_the_test():
    section = _structured_section()
    section.obs["tool_domains"] = ["A"] * section.n_obs
    assert evaluate_chosen_partition(section, "tool_domains") is None

    no_coords = _structured_section()
    del no_coords.obsm["spatial"]
    assert evaluate_chosen_partition(no_coords, "tool_domains") is None

    assert evaluate_chosen_partition(_structured_section(), "missing_column") is None
    assert evaluate_chosen_partition(None, "tool_domains") is None


def test_an_absent_verdict_writes_no_token_at_all():
    # The silence matters: a section the battery could not judge must never be
    # readable as one that passed it.
    assert findings_token(None) == ""


def test_a_failed_veto_is_reported_but_does_not_lower_the_level_yet():
    # The verdict is real and is always said out loud. Whether it may MOVE a
    # label is a separate right, and it has not been earned: measured on the
    # twelve DLPFC sections, axis 2's excess runs against ARI at rho = -0.427,
    # with the four worst sections scoring the largest excess. Until some context
    # is measured and added to VETO_GATING_DOMAIN, the veto reports and nothing
    # more. See docs/tier2/trace_st_veto_gating_evidence.md.
    verdict = evaluate_chosen_partition(_noise_section(), "tool_domains", n_null=20)
    step = _sdd_step(findings_token(verdict))
    scored = score_function_confidence(step)
    assert scored["level"] == "high"
    assert any("did not survive its own controls" in r for r in scored["reasons"])
    assert any("NOT used to lower confidence" in r for r in scored["reasons"])
    assert any("0.0476" in r for r in scored["reasons"])


def test_gating_is_withheld_by_default_and_is_a_measurement_not_an_oversight():
    from spatial_explorer.agent_runtime.rank_veto import (
        VETO_GATING_DOMAIN, veto_may_gate)
    assert VETO_GATING_DOMAIN == frozenset()
    assert veto_may_gate("dlpfc151674_visium") is False
    assert veto_may_gate("") is False


def test_a_passing_veto_leaves_the_level_alone_and_reports_resolution():
    verdict = evaluate_chosen_partition(_structured_section(), "tool_domains", n_null=20)
    step = _sdd_step(findings_token(verdict))
    scored = score_function_confidence(step)
    assert scored["level"] == "high"
    assert any("survived its own controls" in r for r in scored["reasons"])
    assert any("hold up individually" in r for r in scored["reasons"])


def test_a_run_without_the_token_scores_exactly_as_before():
    without = score_function_confidence(_sdd_step("nothing to see here"))
    assert without["level"] == "high"
    assert not any("controls" in r for r in without["reasons"])


def test_the_gate_only_ever_drops_a_level():
    # A failing verdict on a step that was already failed must not lift it.
    verdict = evaluate_chosen_partition(_noise_section(), "tool_domains", n_null=20)
    step = _sdd_step(findings_token(verdict))
    step["status"] = "failed"
    step["validation"] = {"validated": False, "evidence_grounded": False}
    assert score_function_confidence(step)["level"] == "failed"


def test_the_veto_does_not_touch_other_functions():
    verdict = evaluate_chosen_partition(_noise_section(), "tool_domains", n_null=20)
    step = _sdd_step(findings_token(verdict))
    step["skill_category"] = "cell_type_annotation"
    assert score_function_confidence(step)["level"] == "high"


def test_the_env_switch_turns_the_live_pass_off(monkeypatch):
    monkeypatch.setenv(DISABLE_ENV, "1")
    assert rank_veto_enabled() is False
    monkeypatch.setenv(DISABLE_ENV, "0")
    assert rank_veto_enabled() is True
    monkeypatch.delenv(DISABLE_ENV, raising=False)
    assert rank_veto_enabled() is True


def test_the_verdict_does_not_move_with_the_seed():
    # The reason this test exists: an earlier draft handed the battery a random
    # subsample of raw genes, and on her2st_f1 the chosen partition was vetoed at
    # seed 0 while passing at seeds 1, 2 and 3 and on the full gene set. A gate
    # that flips with a seed cannot be allowed to move a confidence label, so the
    # representation is now a deterministic HVG PCA and the seed must not matter.
    section = _structured_section(n_genes=200)
    verdicts = [evaluate_chosen_partition(section, "tool_domains", seed=s)
                for s in (0, 1, 2, 3)]
    assert all(v is not None for v in verdicts)
    assert len({v["passed"] for v in verdicts}) == 1


def test_the_space_is_not_the_raw_matrix():
    # The battery grades against a representation the clustering did not make.
    verdict = evaluate_chosen_partition(_structured_section(n_genes=200), "tool_domains")
    assert verdict is not None
    assert verdict["n_pcs"] <= 30
    assert "PCA" in verdict["space"]


def test_a_split_verdict_is_reported_and_changes_nothing():
    # her2st_f1 is the section that motivated this: 691 spots, four domains, and
    # a verdict that came back pass, pass, veto over three projections. When the
    # repeats disagree the gate must say so and leave the level alone, rather
    # than letting whichever projection ran first decide a confidence label.
    split = {
        "passed": False,
        "indeterminate": True,
        "hard_veto": [],
        "n_domains": 4,
        "n_supported_domains": 1,
        "n_null": 20,
        "repeats": 3,
        "repeat_passes": 2,
    }
    token = findings_token(split)
    assert "SDD_RANK_VETO=indeterminate" in token
    assert "repeats=2/3" in token

    scored = score_function_confidence(_sdd_step(token))
    assert scored["level"] == "high"
    assert any("too close to call" in r for r in scored["reasons"])
    assert not any("did not survive" in r for r in scored["reasons"])


def test_a_split_verdict_and_a_unanimous_one_are_reported_differently():
    unanimous_fail = {
        "passed": False, "indeterminate": False,
        "hard_veto": ["not_better_than_geometric_partition"],
        "n_domains": 4, "n_supported_domains": 0,
        "n_null": 20, "repeats": 3, "repeat_passes": 0,
    }
    scored = score_function_confidence(_sdd_step(findings_token(unanimous_fail)))
    assert any("did not survive its own controls" in r for r in scored["reasons"])
    assert not any("too close to call" in r for r in scored["reasons"])
