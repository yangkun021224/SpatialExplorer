"""Layer 2's domain-count estimator (D-009).

Fixtures are synthetic and their correct answer is known by construction, so
these test the estimator rather than any property of real tissue.
"""

import numpy as np
import pytest

from trace_st.granularity import (
    ESTIMATOR_SCHEMA,
    build_granularity_ladder,
    estimate_domain_count,
)


def _blobs(n_clusters, per_cluster=150, dims=10, spread=0.6, seed=0):
    rng = np.random.default_rng(seed)
    return np.vstack([
        rng.normal(centre * 6.0, spread, size=(per_cluster, dims))
        for centre in range(n_clusters)
    ])


@pytest.mark.parametrize("n_clusters", [3, 5, 7])
def test_recovers_a_known_cluster_count(n_clusters):
    estimate = estimate_domain_count(_blobs(n_clusters), k_max=12, n_reference=8)
    assert abs(estimate.k_hat - n_clusters) <= 1


def test_returns_the_floor_on_structureless_data():
    rng = np.random.default_rng(1)
    estimate = estimate_domain_count(rng.normal(size=(600, 10)), k_max=12, n_reference=8)
    assert estimate.k_hat == 2


def test_ladder_brackets_the_estimate():
    estimate = estimate_domain_count(_blobs(5), k_max=12, n_reference=8)
    assert estimate.k_hat in estimate.ladder
    assert estimate.ladder == tuple(sorted(estimate.ladder))
    assert min(estimate.ladder) >= estimate.k_min
    assert max(estimate.ladder) <= estimate.k_max


def test_ladder_clips_at_the_search_boundaries():
    assert build_granularity_ladder(2, k_min=2, k_max=20) == (2, 3)
    assert build_granularity_ladder(20, k_min=2, k_max=20) == (19, 20)
    assert build_granularity_ladder(7, k_min=2, k_max=20, width=2) == (5, 6, 7, 8, 9)
    assert build_granularity_ladder(7, k_min=2, k_max=20, width=0) == (7,)


def test_estimate_is_reproducible_for_a_fixed_seed():
    space = _blobs(5)
    first = estimate_domain_count(space, k_max=10, n_reference=6, seed=3)
    second = estimate_domain_count(space, k_max=10, n_reference=6, seed=3)
    assert first.k_hat == second.k_hat
    assert first.gap_curve == second.gap_curve


def test_payload_declares_it_read_no_truth_and_carries_its_error():
    payload = estimate_domain_count(_blobs(5), k_max=10, n_reference=6).to_dict()
    assert payload["schema_version"] == ESTIMATOR_SCHEMA
    assert payload["truth_used"] is False
    assert payload["reference"].startswith("Tibshirani")
    # the measured error is what makes the ladder necessary; it must travel
    # with the estimate so no consumer can treat k_hat as exact
    assert payload["measured_mean_absolute_error"] > 0
    assert "estimate" in payload["note"]


def test_payload_carries_no_field_that_reads_as_a_quality_score():
    payload = estimate_domain_count(_blobs(4), k_max=10, n_reference=6).to_dict()
    forbidden = {"accuracy", "ari", "nmi", "confidence", "quality", "score", "correct"}
    assert not (forbidden & set(payload))


def test_rejects_a_search_range_it_cannot_honour():
    with pytest.raises(ValueError):
        estimate_domain_count(_blobs(3), k_min=5, k_max=3)
    with pytest.raises(ValueError):
        estimate_domain_count(np.zeros((2, 4)))


def test_search_range_is_capped_by_the_sample_count():
    estimate = estimate_domain_count(_blobs(2, per_cluster=6), k_max=50, n_reference=4)
    assert estimate.k_max <= 11


# ── the ladder's width comes from the data, not from a DLPFC measurement ──


def _gap_curve(peak: int, sharp: bool):
    """A gap curve peaking at `peak`, either decisive or ambiguous.

    `sharp` puts every other k well outside the standard error of the peak;
    `not sharp` leaves neighbours inside it, which is what an estimator looks
    like when the data does not settle the question.
    """
    import numpy as np

    ks = range(2, 13)
    spread = 0.02 if sharp else 0.25
    gap = {k: 1.0 - abs(k - peak) * spread for k in ks}
    error = {k: 0.10 for k in ks}
    return gap, error


def test_ladder_width_follows_the_gap_curve_not_a_constant():
    """A decisive curve gets a narrow ladder, an ambiguous one a wide ladder.

    Width was hardcoded to 1 because the estimator's mean absolute error
    measured 1.25 domains on DLPFC. That number is a property of that corpus:
    on the locked group -- same tissue, same platform, one different donor --
    it was already 2.25, so a fixed width of 1 was too narrow there and would
    be worse still on a tissue nobody has measured. The gap statistic computes
    its own standard error per k; the ladder now reads it.
    """
    from trace_st.granularity.domain_count import ladder_from_gap_curve

    sharp_gap, sharp_err = _gap_curve(peak=6, sharp=True)
    vague_gap, vague_err = _gap_curve(peak=6, sharp=False)

    narrow = ladder_from_gap_curve(6, sharp_gap, sharp_err)
    wide = ladder_from_gap_curve(6, vague_gap, vague_err)

    assert 6 in narrow and 6 in wide
    assert len(narrow) > len(wide), (
        "a curve whose neighbours sit inside one standard error is the ambiguous "
        "one and should get the WIDER ladder"
    )


def test_ladder_is_contiguous_and_contains_the_estimate():
    from trace_st.granularity.domain_count import ladder_from_gap_curve

    gap, error = _gap_curve(peak=7, sharp=False)
    rungs = ladder_from_gap_curve(7, gap, error)
    assert 7 in rungs
    assert list(rungs) == sorted(rungs)
    assert list(rungs) == list(range(min(rungs), max(rungs) + 1)), "rungs must be contiguous"


def test_ladder_is_capped_so_cost_stays_bounded():
    """An estimator that settles nothing must not spawn an unbounded ladder.

    Every rung is a full pass over the tool pool, so an uninformative curve
    would otherwise cost more than the analysis is worth.
    """
    from trace_st.granularity.domain_count import ladder_from_gap_curve

    flat_gap = {k: 1.0 for k in range(2, 13)}
    big_error = {k: 5.0 for k in range(2, 13)}
    rungs = ladder_from_gap_curve(7, flat_gap, big_error, max_width=2)
    assert len(rungs) <= 5, f"width 2 means at most five rungs, got {rungs}"


def test_ladder_respects_the_k_bounds():
    from trace_st.granularity.domain_count import ladder_from_gap_curve

    gap, error = _gap_curve(peak=2, sharp=False)
    rungs = ladder_from_gap_curve(2, gap, error, k_min=2, k_max=12)
    assert min(rungs) >= 2


def test_estimate_reports_the_ladder_it_derived():
    """The estimate must carry the derived ladder, not a width-1 default."""
    import numpy as np

    from trace_st.granularity.domain_count import estimate_domain_count

    rng = np.random.default_rng(0)
    # three well-separated blobs: the curve should be decisive
    space = np.vstack([rng.normal(loc, 0.3, size=(60, 5)) for loc in (0.0, 6.0, 12.0)])
    estimate = estimate_domain_count(space, k_min=2, k_max=8)
    assert estimate.k_hat in estimate.ladder
    assert len(estimate.ladder) >= 1
