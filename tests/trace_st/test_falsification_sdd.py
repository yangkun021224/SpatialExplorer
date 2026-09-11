"""Self-controlled falsification tests for spatial domain detection.

Every fixture below is synthetic and its correct verdict is known by
construction, so the tests check the tests themselves rather than any
property of real data.
"""

import numpy as np
import pytest

from trace_st.falsification import (
    coherence_excess,
    domain_support,
    evaluate_spatial_domains,
    separability_excess,
)


def _grid(side=40):
    xx, yy = np.meshgrid(np.arange(side), np.arange(side))
    return np.c_[xx.ravel(), yy.ravel()].astype(float)


@pytest.fixture
def sample():
    """A grid whose left third is transcriptionally distinct from the rest."""
    rng = np.random.default_rng(0)
    coords = _grid()
    space = rng.normal(size=(len(coords), 20))
    left = coords[:, 0] < 13
    space[left, 0] += 6.0
    return coords, space, np.where(left, "A", "B").astype(object), left


def test_coherence_excess_is_near_one_for_a_contiguous_partition(sample):
    coords, _, labels, _ = sample
    result = coherence_excess(labels, coords)
    assert result["excess"] > 0.9
    assert result["observed"] > result["random_reassignment_null"]


def test_coherence_excess_does_not_clear_the_random_draws_for_shuffled_labels(sample):
    """The verdict is the rank against the draws, not the sign of the effect size.

    A single shuffle lands slightly either side of the analytic mean, so a
    veto keyed to ``excess <= 0`` would be a coin flip.
    """
    coords, _, labels, _ = sample
    shuffled = np.random.default_rng(1).permutation(labels)
    result = coherence_excess(shuffled, coords)
    assert result["exceeds_all_random_draws"] is False
    assert abs(result["excess"]) < 0.05


def test_coherence_excess_normalises_away_the_two_domain_advantage(sample):
    """Raw coherence rewards coarseness; the excess must not."""
    coords, _, _, _ = sample
    rng = np.random.default_rng(2)
    coarse = np.where(coords[:, 0] < 20, "A", "B")
    fine = rng.permutation(coarse)
    assert coherence_excess(coarse, coords)["observed"] > 0.9
    assert coherence_excess(fine, coords)["excess"] < coherence_excess(coarse, coords)["excess"]


def test_separability_excess_is_positive_only_when_expression_drives_the_split(sample):
    coords, space, labels, _ = sample
    geometric_only = np.where(coords[:, 1] < 20, "A", "B")
    assert separability_excess(space, coords, labels)["exceeds_all_geometric_controls"] is True
    assert separability_excess(space, coords, geometric_only)["exceeds_all_geometric_controls"] is False


@pytest.fixture
def graded_sample():
    """Bands whose expression changes gradually, the way cortical layers do.

    The blob fixture above is the case every separability statistic gets right.
    Real tissue is the hard case: five contiguous bands with a smooth
    expression gradient across them and no gap between neighbours. The
    partition is correct by construction -- the bands are exactly where the
    gradient generated them -- so any statistic that cannot pass it is
    measuring blob separation rather than separability.
    """
    rng = np.random.default_rng(4)
    coords = _grid(50)
    band = np.clip((coords[:, 0] / 10).astype(int), 0, 4)
    space = rng.normal(size=(len(coords), 20))
    # one graded axis plus noise: neighbouring bands overlap heavily
    space[:, 0] += band * 1.1
    space[:, 1] += np.sin(band) * 0.9
    return coords, space, band.astype(str).astype(object)


def test_separability_excess_passes_a_correct_partition_of_graded_bands(graded_sample):
    """The statistic must clear the geometric controls on gradient tissue.

    Mean silhouette does not: on the DLPFC runs it scored an intact partition
    at -0.009 and the same partition with every label randomised at -0.008,
    and vetoed the intact one in four slices of five while passing the fully
    randomised one in two. A statistic that ranks a destroyed partition above
    an intact one is not weak, it is inverted.
    """
    coords, space, labels = graded_sample
    assert separability_excess(space, coords, labels)["exceeds_all_geometric_controls"] is True


def test_separability_excess_declines_as_the_partition_is_destroyed(graded_sample):
    """Corrupting a partition must lower the statistic, monotonically.

    This is the property that can be checked without any reference annotation,
    and it is the one that distinguishes a working separability test from a
    number that happens to sit near zero for everything.
    """
    coords, space, labels = graded_sample
    rng = np.random.default_rng(5)
    classes = np.unique(labels)
    scores = []
    for fraction in (0.0, 0.5, 1.0):
        corrupted = labels.copy()
        idx = rng.choice(len(labels), size=int(fraction * len(labels)), replace=False)
        corrupted[idx] = rng.choice(classes, size=len(idx))
        scores.append(separability_excess(space, coords, corrupted, seed=1)["observed"])
    assert scores[0] > scores[1] > scores[2]


def test_separability_excess_vetoes_a_fully_randomised_partition(graded_sample):
    coords, space, labels = graded_sample
    shuffled = np.random.default_rng(6).permutation(labels)
    assert separability_excess(space, coords, shuffled)["exceeds_all_geometric_controls"] is False


def test_separability_excess_handles_two_domains(graded_sample):
    """The gap statistic can return k=2, and a two-class AUC is a separate
    code path from the one-vs-rest average."""
    coords, space, _ = graded_sample
    two = np.where(coords[:, 0] < 25, "A", "B").astype(object)
    result = separability_excess(space, coords, two)
    assert np.isfinite(result["observed"])


def test_domain_support_counts_the_real_domains_and_rejects_noise(sample):
    coords, space, labels, _ = sample
    assert domain_support(space, coords, labels)["n_supported_domains"] == 2
    shuffled = np.random.default_rng(3).permutation(labels)
    assert domain_support(space, coords, shuffled)["n_supported_domains"] == 0


def test_domain_support_skips_domains_too_small_to_test(sample):
    coords, space, labels, _ = sample
    labels = labels.copy()
    labels[:5] = "tiny"
    entry = next(d for d in domain_support(space, coords, labels)["per_domain"]
                 if d["domain"] == "tiny")
    assert entry["reason"] == "below_min_size"
    assert entry["supported"] is False


def test_evaluate_vetoes_a_partition_no_better_than_random(sample):
    coords, space, labels, _ = sample
    shuffled = np.random.default_rng(4).permutation(labels)
    result = evaluate_spatial_domains(space, coords, shuffled).to_dict()
    assert "not_better_than_random_reassignment" in result["hard_veto"]
    assert result["falsified"] is True


def test_evaluate_vetoes_a_partition_no_better_than_geometry(sample):
    coords, space, _, _ = sample
    geometric_only = np.where(coords[:, 1] < 20, "A", "B")
    result = evaluate_spatial_domains(space, coords, geometric_only).to_dict()
    assert "not_better_than_geometric_partition" in result["hard_veto"]


def test_evaluate_leaves_a_sound_partition_unfalsified(sample):
    coords, space, labels, _ = sample
    result = evaluate_spatial_domains(space, coords, labels).to_dict()
    assert result["hard_veto"] == []
    assert result["falsified"] is False


def test_evaluate_reports_resolution_separately_from_credence(sample):
    """D-008: a coarse but correct partition keeps its credence and reports low resolution."""
    coords, space, labels, _ = sample
    result = evaluate_spatial_domains(space, coords, labels).to_dict()
    assert result["hard_veto"] == []
    resolution = result["resolution"]
    assert resolution["n_supported_domains"] == 2
    assert "geometric_control_supported" in resolution
    assert "permuted_expression_control_supported" in resolution
    assert result["truth_used"] is False


def test_evaluate_vetoes_a_single_domain_result(sample):
    coords, space, labels, _ = sample
    result = evaluate_spatial_domains(space, coords, np.full(len(labels), "only")).to_dict()
    assert result["hard_veto"] == ["structure_single_domain"]


def test_no_output_field_carries_a_quality_score(sample):
    """The layer must never emit an absolute quality number (master plan 3.3)."""
    coords, space, labels, _ = sample
    result = evaluate_spatial_domains(space, coords, labels).to_dict()
    forbidden = {"accuracy", "ari", "nmi", "quality", "score", "confidence", "correct"}
    assert not (forbidden & set(result))
    assert not (forbidden & set(result["resolution"]))


def test_rank_veto_miss_rate_matches_the_exchangeability_bound(sample):
    """Under the null the miss rate is 1/(n_null+1); check it empirically.

    This is the property that makes n_null an interpretable knob rather than a
    fitted threshold, so it is worth pinning down rather than assuming.
    """
    coords, _, labels, _ = sample
    rng = np.random.default_rng(11)
    misses = sum(
        coherence_excess(rng.permutation(labels), coords, n_null=20, seed=int(s))[
            "exceeds_all_random_draws"
        ]
        for s in range(60)
    )
    assert misses / 60 < 0.20  # expectation 1/21 ~ 0.048, generous upper bound
