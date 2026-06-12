import pandas as pd

from spatial_explorer.core5.svg_metrics import (
    compute_svg_aupr,
    compute_svg_kendall,
    score_for_method,
)


def test_score_for_method_reverses_sparkx_adjusted_p_value():
    df = pd.DataFrame({"adjustedPval": [0.001, 0.2]})

    scored = score_for_method(df, "SPARK-X")

    assert list(scored) == [-0.001, -0.2]


def test_score_for_method_uses_morani_i_directly():
    df = pd.DataFrame({"I": [0.8, 0.1]})

    scored = score_for_method(df, "MoranI")

    assert list(scored) == [0.8, 0.1]


def test_score_for_method_fills_gpcounts_missing_values():
    df = pd.DataFrame({"log_likelihood_ratio": [1.2, None]})

    scored = score_for_method(df, "GPcounts")

    assert list(scored) == [1.2, 0.0]


def test_compute_svg_aupr_uses_spatial_var_binary_label():
    df = pd.DataFrame(
        {
            "spatial_var": [1.0, 0.0, 2.0, 0.0],
            "I": [0.9, 0.1, 0.8, 0.2],
        }
    )

    result = compute_svg_aupr(df, "MoranI")

    assert result == 1.0


def test_compute_svg_kendall_correlates_score_with_spatial_var():
    df = pd.DataFrame(
        {
            "gene": ["g1", "g2", "g3", "g4"],
            "spatial_var": [0.1, 0.2, 0.3, 0.4],
            "I": [0.1, 0.2, 0.3, 0.4],
        }
    )

    result = compute_svg_kendall(df, "MoranI")

    assert result == 1.0


def test_compute_svg_kendall_averages_per_gene_correlations():
    df = pd.DataFrame(
        {
            "gene": ["g1", "g1", "g2", "g2"],
            "spatial_var": [0.0, 1.0, 0.0, 1.0],
            "I": [10.0, 11.0, 0.0, 1.0],
        }
    )

    result = compute_svg_kendall(df, "MoranI")

    assert result == 1.0
