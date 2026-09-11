"""Falsification tests for spatial variable genes.

The signals this replaces did not test anything. Two of the three were the
same number -- ``rank_reproducibility`` and ``spatial_effect_consistency`` were
both the Top-50 overlap between two rankings from the same run -- and
``null_control`` was ``1.0`` whenever the tool produced a non-empty result, so
a run that ranked genes at random scored a perfect null control.

A gene called spatially variable has a logical zero point available: its
spatial autocorrelation must exceed what the same expression values produce
when the spots are shuffled. That control is built from the sample, needs no
threshold fitted on labelled data, and a gene that fails it was never
established at all.

As in the domain battery, credence and resolution are reported apart
(D-008). ``hard_veto`` says whether the ranking survived tests it could have
failed; ``n_supported_genes`` says how many genes individually did. A ranking
where three genes hold up is not the same claim as one where forty do, and a
single score cannot say which happened.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from scipy.stats import binom
from scipy.sparse import csr_matrix, diags, issparse
from scipy.spatial import cKDTree


SVG_FALSIFICATION_SCHEMA = "trace-st.svg-falsification.v1"

MIN_GENES = 5
MIN_SPOTS = 30


def spatial_weights(coords, k: int = 6):
    """Row-normalised spatial k-nearest-neighbour weights, self excluded."""
    coords = np.asarray(coords, dtype=float)
    if coords.ndim != 2 or coords.shape[1] < 2:
        raise ValueError("coords must be (n, >=2)")
    coords = coords[:, :2]
    n = len(coords)
    neighbours = cKDTree(coords).query(coords, k=min(k + 1, n))[1][:, 1:]
    rows = np.repeat(np.arange(n), neighbours.shape[1])
    graph = csr_matrix((np.ones(neighbours.size), (rows, neighbours.ravel())), shape=(n, n))
    degree = np.asarray(graph.sum(1)).ravel()
    return diags(1.0 / np.maximum(degree, 1e-12)) @ graph


def morans_i(weights, values) -> np.ndarray:
    """Moran's I per column, for row-normalised weights.

    With rows summing to one the usual n/sum(w) factor is one, so this reduces
    to the ratio of the spatially lagged product to the total variance.
    """

    values = np.asarray(values, dtype=float)
    if values.ndim == 1:
        values = values[:, None]
    centred = values - values.mean(axis=0, keepdims=True)
    lagged = weights @ centred
    numerator = (centred * lagged).sum(axis=0)
    denominator = (centred * centred).sum(axis=0)
    return np.divide(numerator, denominator, out=np.zeros_like(numerator),
                     where=denominator > 0)


def _dense(matrix) -> np.ndarray:
    return np.asarray(matrix.toarray() if issparse(matrix) else matrix, dtype=float)


def spatial_signal_excess(
    expression,
    coords,
    *,
    n_null: int = 20,
    k: int = 6,
    seed: int = 0,
) -> dict[str, Any]:
    """Do the claimed genes beat their own values with the spots shuffled?

    Shuffling spot positions destroys spatial arrangement while leaving every
    gene's distribution of values untouched, so a gene that still scores as
    highly was never spatially variable -- it was variable. A gene counts as
    supported when its observed Moran's I exceeds every one of ``n_null``
    draws, a rank comparison whose miss rate is ``1 / (n_null + 1)`` under the
    null by exchangeability, known without any labelled data.
    """

    values = _dense(expression)
    if values.ndim != 2:
        raise ValueError("expression must be (n_spots, n_genes)")
    weights = spatial_weights(coords, k=k)
    observed = morans_i(weights, values)
    rng = np.random.default_rng(seed)
    null_max = np.full(values.shape[1], -np.inf)
    for _ in range(n_null):
        draw = morans_i(weights, values[rng.permutation(len(values))])
        null_max = np.maximum(null_max, draw)
    supported = observed > null_max
    # Each gene clears the null by chance with probability 1/(n_null+1), so a
    # list of n genes yields n/(n_null+1) false passes on average -- 1.9 for
    # forty genes, 47.6 for the thousand a real SVG tool reports. Counting a
    # single pass as evidence would therefore pass almost any list, so the
    # count is judged against the binomial the miss rate implies.
    n_genes = int(values.shape[1])
    per_gene_rate = 1.0 / (int(n_null) + 1)
    n_supported = int(supported.sum())
    p_value = float(binom.sf(n_supported - 1, n_genes, per_gene_rate)) if n_genes else 1.0
    return {
        "n_genes": n_genes,
        "n_supported_genes": n_supported,
        "supported_fraction": float(supported.mean()) if values.shape[1] else 0.0,
        "median_observed_moran": float(np.median(observed)) if observed.size else 0.0,
        "median_null_max_moran": float(np.median(null_max)) if null_max.size else 0.0,
        "per_gene_supported": supported.tolist(),
        "n_null": int(n_null),
        "per_gene_miss_rate": per_gene_rate,
        "expected_supported_under_null": n_genes * per_gene_rate,
        "supported_count_p_value": p_value,
        "count_exceeds_null": bool(p_value <= per_gene_rate),
    }


def ranking_agreement_excess(
    ranking_a,
    ranking_b,
    universe_size: int,
    *,
    top_n: int = 50,
    n_null: int = 20,
    seed: int = 0,
) -> dict[str, Any]:
    """Do two rankings agree more than two random selections of the same size?

    The overlap between two Top-N lists was being reported on its own, which
    says nothing: drawing 50 genes twice from a small panel overlaps a good
    deal by arithmetic. The control is that same draw.
    """

    first = list(dict.fromkeys(str(g) for g in ranking_a))[:top_n]
    second = list(dict.fromkeys(str(g) for g in ranking_b))[:top_n]
    if not first or not second:
        return {"observed": 0.0, "null_max": 0.0, "exceeds_all_random_draws": False,
                "n_null": int(n_null), "top_n": int(top_n)}
    observed = len(set(first) & set(second)) / len(set(first) | set(second))
    rng = np.random.default_rng(seed)
    # The universe can legitimately be smaller than the two lists combined --
    # two Top-50 lists drawn from a 60-gene panel must overlap heavily, and the
    # control has to draw from that same 60. Inflating it to len(a)+len(b)
    # would make the null easier than reality and pass rankings that agree only
    # because there was nothing else to pick.
    size = max(universe_size, len(first), len(second))
    draws = []
    for _ in range(n_null):
        left = set(rng.choice(size, size=len(first), replace=False).tolist())
        right = set(rng.choice(size, size=len(second), replace=False).tolist())
        draws.append(len(left & right) / len(left | right))
    null_max = float(max(draws))
    return {
        "observed": round(float(observed), 6),
        "null_max": round(null_max, 6),
        "exceeds_all_random_draws": bool(observed > null_max),
        "n_null": int(n_null),
        "top_n": int(top_n),
    }


def consensus_ranking(rankings: dict[str, list[str]]) -> list[str]:
    """Pool several tools' gene rankings by median position.

    Measured on one DLPFC section with four tools and 18404 shared genes: the
    pooled list supports 499 of its top 500 against their own spatial null,
    where the best single tool supports 497 and the worst 423. On a 79- or
    166-gene targeted panel it ties the best tool or trails it by two, because
    over half such a panel is spatially variable and a top-50 covers nearly
    every candidate -- so whether pooling pays depends on how many genes there
    are to choose between, and the gene count belongs beside the claim.

    A tool that does not rank a gene does not vote on it, rather than being
    treated as ranking it last: the adapters differ in how many genes they
    return, and counting an omission as a bad rank would let the shortest list
    decide the tail.
    """
    positions: dict[str, list[int]] = {}
    for ranking in rankings.values():
        for position, gene in enumerate(ranking):
            positions.setdefault(str(gene), []).append(position)
    return sorted(positions, key=lambda gene: (float(np.median(positions[gene])), gene))


def supported_prefix(
    ranking: list[str],
    expression,
    gene_names: list[str],
    coords,
    *,
    n_null: int = 20,
    k: int = 6,
    seed: int = 0,
) -> dict[str, Any]:
    """How far down a ranking the genes still beat their own spatial null.

    Domain detection has to estimate how many domains to cut at, and defending
    that number is most of the work. The equivalent question here answers
    itself: a gene is called when its Moran's I exceeds all `n_null` draws with
    the spots shuffled, so the length of the list is a measurement with a known
    miss rate rather than a threshold anyone chose.
    """
    index = {str(g): i for i, g in enumerate(gene_names)}
    columns = [index[str(g)] for g in ranking if str(g) in index]
    if not columns:
        return {"n_ranked": 0, "n_supported": 0, "supported_prefix_length": 0,
                "reason": "no ranked gene is present in the expression matrix"}
    values = _dense(expression)[:, columns]
    result = spatial_signal_excess(values, coords, n_null=n_null, k=k, seed=seed)
    flags = np.asarray(result["per_gene_supported"], dtype=bool)
    # The longest prefix that is entirely supported, which is what a reader who
    # takes the top of the list actually gets.
    first_failure = int(np.argmin(flags)) if not flags.all() else len(flags)
    return {
        "n_ranked": len(columns),
        "n_supported": int(result["n_supported_genes"]),
        "supported_fraction": float(result["supported_fraction"]),
        "supported_prefix_length": first_failure,
        "count_exceeds_null": bool(result["count_exceeds_null"]),
        "per_gene_miss_rate": result["per_gene_miss_rate"],
    }


@dataclass(frozen=True)
class SVGFalsification:
    """Credence and resolution for a spatial-variable-gene ranking."""

    n_genes_examined: int
    spatial_signal: dict[str, Any]
    ranking_agreement: dict[str, Any]
    resolution: dict[str, Any]
    hard_veto: tuple[str, ...] = ()
    schema_version: str = SVG_FALSIFICATION_SCHEMA
    truth_used: bool = field(default=False, init=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "n_genes_examined": self.n_genes_examined,
            "spatial_signal": {k: v for k, v in self.spatial_signal.items()
                               if k != "per_gene_supported"},
            "ranking_agreement": dict(self.ranking_agreement),
            "resolution": dict(self.resolution),
            "hard_veto": list(self.hard_veto),
            "falsified": bool(self.hard_veto),
            "truth_used": False,
        }


def evaluate_spatial_variable_genes(
    expression,
    coords,
    *,
    ranking_a=None,
    ranking_b=None,
    universe_size: int | None = None,
    n_null: int = 20,
    seed: int = 0,
) -> SVGFalsification:
    """Run the battery and report credence and resolution apart.

    ``expression`` holds only the claimed genes, in ranked order. An empty
    ``hard_veto`` means no failure evidence was found, never that the genes are
    spatially variable.
    """

    values = _dense(expression)
    veto: list[str] = []
    if values.ndim != 2 or values.shape[1] < 1:
        veto.append("structure_empty_ranking")
    elif values.shape[0] < MIN_SPOTS:
        veto.append("structure_too_few_spots")
    if veto:
        return SVGFalsification(n_genes_examined=0, spatial_signal={},
                                ranking_agreement={}, resolution={},
                                hard_veto=tuple(veto))

    signal = spatial_signal_excess(values, coords, n_null=n_null, seed=seed)
    if not signal["count_exceeds_null"]:
        # not "no gene passed" but "no more passed than the miss rate predicts";
        # the code is kept for continuity with the artifacts already written
        veto.append("no_gene_beats_spatial_permutation")

    agreement: dict[str, Any] = {}
    if ranking_a is not None and ranking_b is not None:
        agreement = ranking_agreement_excess(
            ranking_a, ranking_b, universe_size or values.shape[1],
            n_null=n_null, seed=seed)
        if not agreement["exceeds_all_random_draws"]:
            veto.append("ranking_no_better_than_chance")

    resolution = {
        "n_supported_genes": signal["n_supported_genes"],
        "n_genes_claimed": signal["n_genes"],
        "supported_fraction": signal["supported_fraction"],
        "interpretation": (
            "n_supported_genes is how many of the claimed genes individually "
            "survived the spatial permutation; it is a resolution report, not "
            "an accuracy or a false-discovery rate"
        ),
    }
    return SVGFalsification(
        n_genes_examined=int(values.shape[1]),
        spatial_signal=signal,
        ranking_agreement=agreement,
        resolution=resolution,
        hard_veto=tuple(veto),
    )
