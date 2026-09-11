"""Falsification tests for spatial variable genes.

What this replaces tested nothing: rank_reproducibility and
spatial_effect_consistency were the same number, and null_control was 1.0
whenever the tool returned a non-empty result, so a ranking drawn at random
scored a perfect null control.
"""

import numpy as np
import pytest

from trace_st.falsification import (
    evaluate_spatial_variable_genes,
    morans_i,
    ranking_agreement_excess,
    spatial_signal_excess,
    spatial_weights,
)


def _grid(side=30):
    xx, yy = np.meshgrid(np.arange(side), np.arange(side))
    return np.c_[xx.ravel(), yy.ravel()].astype(float)


@pytest.fixture
def sample():
    """Three genes that follow a spatial gradient and five that are noise."""
    rng = np.random.default_rng(0)
    coords = _grid()
    n = len(coords)
    real = np.stack([coords[:, 0] / 30 + rng.normal(0, 0.15, n) for _ in range(3)], axis=1)
    noise = rng.normal(size=(n, 5))
    return coords, real, noise


def test_morans_i_separates_a_gradient_from_noise(sample):
    coords, real, noise = sample
    weights = spatial_weights(coords)
    assert morans_i(weights, real).min() > morans_i(weights, noise).max()


def test_only_the_spatial_genes_survive_the_permutation(sample):
    coords, real, noise = sample
    result = spatial_signal_excess(np.hstack([real, noise]), coords)
    assert result["n_supported_genes"] == 3
    assert result["per_gene_supported"][:3] == [True, True, True]
    assert not any(result["per_gene_supported"][3:])


def test_a_ranking_of_pure_noise_is_vetoed(sample):
    coords, _, noise = sample
    verdict = evaluate_spatial_variable_genes(noise, coords).to_dict()
    assert "no_gene_beats_spatial_permutation" in verdict["hard_veto"]
    assert verdict["falsified"] is True


def test_a_genuine_ranking_is_not_falsified(sample):
    coords, real, _ = sample
    verdict = evaluate_spatial_variable_genes(real, coords).to_dict()
    assert verdict["hard_veto"] == []
    assert verdict["resolution"]["n_supported_genes"] == 3


def test_resolution_is_reported_apart_from_the_verdict(sample):
    """D-008: how much was established is a different claim from whether it holds."""
    coords, real, noise = sample
    verdict = evaluate_spatial_variable_genes(np.hstack([real, noise]), coords).to_dict()
    assert verdict["hard_veto"] == []          # the ranking as a whole survives
    assert verdict["resolution"]["n_supported_genes"] == 3   # but only three genes did
    assert verdict["resolution"]["n_genes_claimed"] == 8


def test_ranking_agreement_needs_to_beat_a_random_pair():
    """Overlap on its own says nothing: two draws from a small panel overlap."""
    shared = [f"g{i}" for i in range(50)]
    agree = ranking_agreement_excess(shared, shared, universe_size=20000)
    assert agree["exceeds_all_random_draws"] is True

    rng = np.random.default_rng(1)
    universe = [f"g{i}" for i in range(60)]
    a = list(rng.choice(universe, 50, replace=False))
    b = list(rng.choice(universe, 50, replace=False))
    crowded = ranking_agreement_excess(a, b, universe_size=60)
    assert crowded["observed"] > 0.5          # they overlap heavily
    assert crowded["exceeds_all_random_draws"] is False   # so does any random pair


def test_an_empty_ranking_is_vetoed_on_structure(sample):
    coords, _, _ = sample
    verdict = evaluate_spatial_variable_genes(np.zeros((len(coords), 0)), coords).to_dict()
    assert verdict["hard_veto"] == ["structure_empty_ranking"]


def test_too_few_spots_is_vetoed_rather_than_scored():
    coords = _grid(side=4)          # 16 spots
    rng = np.random.default_rng(2)
    verdict = evaluate_spatial_variable_genes(rng.normal(size=(16, 4)), coords).to_dict()
    assert verdict["hard_veto"] == ["structure_too_few_spots"]


def test_output_carries_no_field_that_reads_as_accuracy(sample):
    coords, real, noise = sample
    verdict = evaluate_spatial_variable_genes(np.hstack([real, noise]), coords).to_dict()
    forbidden = {"accuracy", "auc", "fdr", "pvalue", "p_value", "confidence", "quality"}
    assert not (forbidden & set(verdict))
    assert not (forbidden & set(verdict["resolution"]))
    assert verdict["truth_used"] is False


def test_miss_rate_matches_the_exchangeability_bound(sample):
    """Under the null the miss rate is 1/(n_null+1), as in the domain battery."""
    coords, _, noise = sample
    misses = sum(
        spatial_signal_excess(noise, coords, n_null=20, seed=s)["n_supported_genes"]
        for s in range(12)
    )
    # 5 genes x 12 seeds = 60 draws; expectation 60/21 ~ 2.9
    assert misses < 12


def test_the_veto_accounts_for_how_many_genes_were_tested():
    """One gene passing out of many is what the null predicts, not evidence.

    Each gene clears the permutation null by chance with probability
    1/(n_null+1), so a list of n genes yields n/(n_null+1) false passes on
    average -- 1.9 for forty genes at the default twenty draws, 47.6 for a
    thousand. Requiring exactly zero passes meant the veto almost never fired
    on a list the size a real SVG tool reports.

    Measured on slice 151508: forty genes with the spots permuted produced two
    passes, against the 1.90 the miss rate predicts, and the old rule called
    that supported.
    """
    import numpy as np

    from trace_st.falsification.spatial_variable_genes import evaluate_spatial_variable_genes

    side = 26
    xx, yy = np.meshgrid(np.arange(side), np.arange(side))
    coords = np.c_[xx.ravel(), yy.ravel()].astype(float)
    n_obs = len(coords)

    # Twelve seeds rather than one: a single noise draw yields zero passes
    # often enough that the old rule looks correct by luck. Measured over
    # these twelve, noise produces 0 to 3 passes and the old rule let ten of
    # them through.
    for seed in range(12):
        noise = np.random.default_rng(100 + seed).normal(size=(n_obs, 40))
        result = evaluate_spatial_variable_genes(noise, coords, n_null=20, seed=seed)
        assert "no_gene_beats_spatial_permutation" in result.hard_veto, f"seed {seed}"

    # the same forty genes carrying a real gradient must not be vetoed
    noise = np.random.default_rng(100).normal(size=(n_obs, 40))
    gradient = noise + (coords[:, [0]] / side) * 3.0
    passing = evaluate_spatial_variable_genes(gradient, coords, n_null=20, seed=0)
    assert "no_gene_beats_spatial_permutation" not in passing.hard_veto


def test_the_veto_reports_what_the_null_predicted():
    """The count the veto was judged against has to be inspectable."""
    import numpy as np

    from trace_st.falsification.spatial_variable_genes import evaluate_spatial_variable_genes

    rng = np.random.default_rng(12)
    side = 20
    xx, yy = np.meshgrid(np.arange(side), np.arange(side))
    coords = np.c_[xx.ravel(), yy.ravel()].astype(float)
    result = evaluate_spatial_variable_genes(rng.normal(size=(len(coords), 30)), coords,
                                             n_null=20, seed=4)
    signal = result.spatial_signal
    assert signal["expected_supported_under_null"] == pytest.approx(30 / 21, rel=1e-6)
    assert 0.0 <= signal["supported_count_p_value"] <= 1.0
