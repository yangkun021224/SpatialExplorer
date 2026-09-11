"""How many spatial domains to ask for, decided without truth.

Published spatial-domain benchmarks pass the annotated class count into the
tool. No such number exists for a sample nobody has annotated, and on the
blinded corpus the difference between a good and a bad count is about 0.20 ARI
against roughly 0.05 for the choice of tool -- so this was the pipeline's
largest single decision, and until D-009 it was made by an LLM reading prose,
outside all four layers and audited by none of them.

This module puts it inside layer 2. The estimator is Tibshirani's gap
statistic (2001), not anything invented here; what this project measured is
that it works on this data while the alternatives do not. Measured on the
blinded DLPFC corpus, two label spaces, eight slices: mean absolute error 1.25
domains on each group, and the estimate tracked the reference downward (median
6 on the 7-class group, 4 on the 5-class one). That error is the reason
callers get a ladder rather than a single number.

Nothing here reads a label, and the estimator never sees the tool it is
choosing a granularity for.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np


ESTIMATOR_SCHEMA = "trace-st.domain-count-estimate.v1"

# Measured on the calibration and development-review groups of the blinded
# DLPFC corpus. Reported with every estimate so no caller can treat k_hat as
# exact; it is why build_granularity_ladder exists.
MEASURED_MEAN_ABSOLUTE_ERROR = 1.25
MEASURED_ON = "blinded DLPFC corpus, 8 slices, two label spaces (7 and 5 classes)"


@dataclass(frozen=True)
class DomainCountEstimate:
    """A domain count and the evidence for it. Never a certainty."""

    k_hat: int
    k_min: int
    k_max: int
    gap_curve: dict[int, float]
    standard_errors: dict[int, float]
    ladder: tuple[int, ...]
    estimator: str = "gap_statistic"
    reference: str = "Tibshirani, Walther & Hastie 2001"
    schema_version: str = ESTIMATOR_SCHEMA
    truth_used: bool = field(default=False, init=False)
    # Filled in by estimate_domain_count_from_h5ad when the raw counts are at
    # hand: k_hat on this sample against k_hat on samples with the same genes
    # and no co-expression. None means the check was not run, not that it passed.
    admissibility: dict[str, Any] | None = None
    # Whether the published rule fired at all, or k_hat is the fall-through to
    # k_max. Same convention: None means unchecked, not passed.
    bound_sensitivity: dict[str, Any] | None = None
    # What the platform's resolution implies about how this k_hat compares to a
    # region-level annotation. None means unchecked, not that it is comparable.
    resolution_context: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "estimator": self.estimator,
            "reference": self.reference,
            "k_hat": self.k_hat,
            "search_range": [self.k_min, self.k_max],
            "ladder": list(self.ladder),
            "gap_curve": {str(k): round(v, 6) for k, v in sorted(self.gap_curve.items())},
            "standard_errors": {str(k): round(v, 6) for k, v in sorted(self.standard_errors.items())},
            "truth_used": False,
            "admissibility": self.admissibility,
            "bound_sensitivity": self.bound_sensitivity,
            "resolution_context": self.resolution_context,
            "measured_mean_absolute_error": MEASURED_MEAN_ABSOLUTE_ERROR,
            "measured_on": MEASURED_ON,
            "note": (
                "k_hat is an estimate with a measured mean absolute error of "
                f"{MEASURED_MEAN_ABSOLUTE_ERROR} domains; use `ladder`, not "
                "k_hat alone, and let layer 3 grade the rungs"
            ),
        }


def _pooled_dispersion(space: np.ndarray, labels: np.ndarray) -> float:
    """W_k: summed squared distance to each cluster's own centre."""
    total = 0.0
    for value in np.unique(labels):
        points = space[labels == value]
        if len(points) < 2:
            continue
        total += float(((points - points.mean(axis=0)) ** 2).sum())
    return total


def estimate_domain_count(
    space,
    *,
    k_min: int = 2,
    k_max: int = 20,
    n_reference: int = 10,
    seed: int = 0,
    # One rung either side of k_hat. The width was briefly derived from the
    # gap curve's own standard error, on the reasoning that a flat curve should
    # widen the ladder; measured over the eight design slices that cost 0.051
    # ARI and lost on every one of them, and it raised peak memory enough to
    # halve the safe concurrency. Two cache measurements say why, and neither
    # reads a label: a tool's partitions at k and k+d agree at ARI 0.714 for
    # d=1 and decay monotonically to 0.140 at d=10, so distant rungs are not
    # describing the same tissue; and pool agreement by width runs
    # 0.454 / 0.455 / 0.426 / 0.388 / 0.371, so width 1 is the only width that
    # adds rungs without diluting what the pool agrees on. Pass None to get the
    # derived width back.
    ladder_width: int | None = 1,
    # A k_hat equal to k_max is the fall-through taken when no k satisfies the
    # published rule, and it is indistinguishable in the returned integer from
    # an answer the rule chose. Rather than report it, widen and try again.
    expand_until_fired: bool = True,
    expansion_step: int = 10,
    k_max_cap: int = 60,
) -> DomainCountEstimate:
    """Estimate how many domains the data supports, reading no labels.

    ``space`` should be a representation of expression that no spatial-domain
    tool produced -- a plain log-normalised PCA. Estimating the granularity
    inside a tool's own embedding would let the tool choose the question it is
    graded on.

    The reference distribution is uniform over the bounding box of ``space``,
    and ``k_hat`` is the smallest k whose gap is within one standard error of
    the next, which is the published rule rather than the argmax.
    """

    space = np.asarray(space, dtype=float)
    if space.ndim != 2 or len(space) < 3:
        raise ValueError("space must be a (n_samples, n_features) array with at least 3 rows")
    k_max = int(min(k_max, len(space) - 1))
    if not 2 <= k_min <= k_max:
        raise ValueError(f"need 2 <= k_min <= k_max, got {k_min} and {k_max}")

    from sklearn.cluster import KMeans

    rng = np.random.default_rng(seed)
    low, high = space.min(axis=0), space.max(axis=0)
    ks = list(range(k_min, k_max + 1))
    gap: dict[int, float] = {}
    error: dict[int, float] = {}
    for k in ks:
        observed = np.log(max(_pooled_dispersion(
            space, KMeans(k, n_init=10, random_state=seed).fit_predict(space)), 1e-12))
        draws = []
        for index in range(n_reference):
            sample = rng.uniform(low, high, size=space.shape)
            draws.append(np.log(max(_pooled_dispersion(
                sample, KMeans(k, n_init=3, random_state=seed + index).fit_predict(sample)), 1e-12)))
        gap[k] = float(np.mean(draws)) - observed
        error[k] = float(np.std(draws)) * float(np.sqrt(1.0 + 1.0 / n_reference))

    k_hat = ks[-1]
    fired = False
    for k in ks[:-1]:
        if gap[k] >= gap[k + 1] - error[k + 1]:
            k_hat = k
            fired = True
            break

    # Measured at k_max 20, 30, 45 and 60: all twelve DLPFC slices return the
    # same k_hat at every bound, so widening costs them nothing. Four of six
    # MERFISH sections sat exactly on 20 and moved to 21, 21, 24 and 26 once
    # the bound reached 30, then held there -- the rule had simply not been
    # given room to fire. Widening is not free of consequence: those four now
    # report more domains against an eight-class annotation and will score
    # worse for it. Reporting a fall-through as though it were an estimate is
    # the larger error.
    if not fired and expand_until_fired and k_max < k_max_cap:
        return estimate_domain_count(
            space, k_min=k_min, k_max=min(k_max + expansion_step, k_max_cap),
            n_reference=n_reference, seed=seed, ladder_width=ladder_width,
            expand_until_fired=True, expansion_step=expansion_step,
            k_max_cap=k_max_cap,
        )
    return DomainCountEstimate(
        k_hat=int(k_hat), k_min=k_min, k_max=k_max, gap_curve=gap, standard_errors=error,
        ladder=(
            build_granularity_ladder(k_hat, k_min=k_min, k_max=k_max, width=ladder_width)
            if ladder_width is not None
            else ladder_from_gap_curve(k_hat, gap, error, k_min=k_min, k_max=k_max)
        ),
    )


def ladder_from_gap_curve(
    k_hat: int,
    gap: dict[int, float],
    standard_errors: dict[int, float],
    *,
    k_min: int = 2,
    k_max: int = 20,
    max_width: int = 3,
) -> tuple[int, ...]:
    """Rungs the gap curve cannot rule out, read from the curve's own error.

    The width used to be the constant 1, justified by the estimator's mean
    absolute error of 1.25 domains on the DLPFC corpus. That number belongs to
    that corpus: on the locked group -- same tissue, same platform, a single
    different donor -- it was already 2.25, so a fixed width of 1 was too narrow
    there, and there is no reason to expect 1.25 to hold on a tissue nobody has
    measured. A width chosen on one dataset is a dataset-specific constant
    sitting in a configuration that claims to work on strangers.

    The gap statistic already computes what is needed. Alongside each gap value
    it produces the standard error of the reference draws, and Tibshirani's own
    selection rule is a comparison against that error rather than against a
    threshold. The same quantity says how far the curve can be trusted: a k
    whose gap, allowing for its own error, reaches the chosen k's gap less its
    error is a k the data does not rule out.

    The kept set is the contiguous run around ``k_hat`` -- a rung the curve
    excludes should not be jumped over to reach one it does not -- and it is
    capped, because every rung costs a full pass over the tool pool and an
    estimator that settles nothing must not spawn an unbounded ladder.
    """

    if k_hat not in gap:
        return (int(k_hat),)
    floor = float(gap[k_hat]) - float(standard_errors.get(k_hat, 0.0))
    keep = {
        k for k in gap
        if k_min <= k <= k_max
        and float(gap[k]) + float(standard_errors.get(k, 0.0)) >= floor
    }
    keep.add(int(k_hat))

    lower = upper = int(k_hat)
    while lower - 1 in keep and lower - 1 >= k_min and k_hat - (lower - 1) <= max_width:
        lower -= 1
    while upper + 1 in keep and upper + 1 <= k_max and (upper + 1) - k_hat <= max_width:
        upper += 1
    return tuple(range(lower, upper + 1))


def build_granularity_ladder(
    k_hat: int,
    *,
    k_min: int = 2,
    k_max: int = 20,
    width: int = 1,
) -> tuple[int, ...]:
    """Candidate granularities around an estimate whose error is about one domain.

    Layer 2 proposes the rungs and layer 3 grades each one; committing to a
    single k would spend the estimator's whole error budget on one guess.

    The ladder is not cheap as currently executed. A tool's embedding does not
    depend on k, so in principle it could be trained once and clustered at each
    rung -- but the adapter re-runs each tool's whole template per rung, which
    makes a width-1 ladder cost three tool runs rather than one training plus
    three clusterings. Widening it therefore costs real time: width 2 is 1.67x
    width 1. Splitting training from clustering in the templates would remove
    that, and is the change to make before any wider ladder is considered.

    What the width buys, measured end to end on eight slices: pooling five
    tools at a single granularity scores 0.566 mean ARI, and the same five
    across a width-1 ladder scores 0.622. Whether width 2 adds anything further
    is untested -- a surrogate pool built from k-means could not separate the
    widths from noise, and the real pool has not been run at width 2.
    """

    if width < 0:
        raise ValueError("width must be non-negative")
    rungs = {int(np.clip(k_hat + offset, k_min, k_max)) for offset in range(-width, width + 1)}
    return tuple(sorted(rungs))


def independent_expression_space(adata, *, n_top_genes: int = 2000, n_pcs: int = 30):
    """A representation of expression that no spatial-domain tool produced.

    Kept sparse until the highly-variable subset so the full gene matrix is
    never densified. Counts are detected rather than assumed, so an already
    normalised cache is not normalised twice.
    """

    import scanpy as sc
    from scipy.sparse import issparse

    work = adata.copy()
    matrix = work.X
    if issparse(matrix):
        peak = float(matrix.data.max()) if matrix.nnz else 0.0
    else:
        peak = float(np.asarray(matrix).max())
    sc.pp.filter_genes(work, min_cells=3)
    if peak > 50.0:
        sc.pp.normalize_total(work, target_sum=1e4)
        sc.pp.log1p(work)
    if work.n_vars > n_top_genes:
        sc.pp.highly_variable_genes(work, n_top_genes=n_top_genes)
        work = work[:, work.var["highly_variable"]].copy()
    sc.pp.scale(work, max_value=10)
    # Scaling a gene with zero variance divides by zero and leaves NaN, which
    # PCA refuses. A 36-gene IMC panel has such genes and the whole estimate
    # failed there -- silently, since the caller falls back to the scout's
    # guess, so the run reported a domain count with no indication its
    # estimator had not run. Drop the columns that came out non-finite.
    dense = work.X.toarray() if issparse(work.X) else np.asarray(work.X)
    finite = np.isfinite(dense).all(axis=0)
    if not finite.all():
        if not finite.any():
            return None
        work = work[:, finite].copy()
        dense = dense[:, finite]
    work.X = dense
    n_pcs = int(min(n_pcs, work.n_vars - 1, work.n_obs - 1))
    if n_pcs < 2:
        return None
    from sklearn.decomposition import PCA

    dense = work.X.toarray() if issparse(work.X) else np.asarray(work.X)
    return PCA(n_components=n_pcs, random_state=0).fit_transform(dense)


def _permuted_counts(adata, rng):
    """Every gene shuffled across spots, independently of every other gene.

    Each gene keeps its own marginal -- same total, same dropout rate, same
    dynamic range -- so library size and the mean-variance relation survive.
    What does not survive is any agreement between two genes about which spots
    are high, which is the only thing a domain is made of.
    """
    import numpy as np
    from scipy.sparse import csr_matrix, issparse

    copy = adata.copy()
    matrix = copy.X.toarray() if issparse(copy.X) else np.asarray(copy.X)
    order = np.argsort(rng.random(matrix.shape), axis=0)
    copy.X = csr_matrix(np.take_along_axis(matrix, order, axis=0))
    return copy


def check_admissibility(adata, k_hat: int, *, n_null: int = 9, **kwargs) -> dict[str, Any]:
    """Does this estimator read structure, or its own arithmetic?

    The rank veto the rest of the framework applies to a result is applied here
    to the estimator that produced it. An estimator whose k on the real sample
    does not exceed its k on every gene-permuted control has not shown that it
    is reading anything the tissue put there. Miss rate is exactly
    1/(n_null+1) by exchangeability, the one error rate statable without labels.

    Measured over twelve blinded DLPFC slices with nine controls each, the gap
    statistic is admissible on eleven and no competing estimator exceeds one;
    the single failure is the slice where it under-estimates worst. Per D-008
    this is a statement about credence, not about resolution: that slice scored
    ARI 0.6864.
    """
    import numpy as np

    rng = np.random.default_rng(1000)
    nulls: list[int] = []
    for index in range(n_null):
        try:
            space = independent_expression_space(_permuted_counts(adata, rng))
            if space is None:
                continue
            nulls.append(int(estimate_domain_count(space, **kwargs).k_hat))
        except (ValueError, KeyError, TypeError, MemoryError):
            continue
    if not nulls:
        return {"checked": False, "reason": "no control could be built"}
    ceiling = max(nulls)
    return {
        "checked": True,
        "n_null": len(nulls),
        "k_null_max": ceiling,
        "k_null_mean": round(float(np.mean(nulls)), 2),
        "admissible": bool(k_hat > ceiling),
        "margin": int(k_hat - ceiling),
        "miss_rate": round(1.0 / (len(nulls) + 1), 4),
        "null": "each gene permuted across spots, independently per gene",
        "note": (
            "k_hat exceeds every control" if k_hat > ceiling else
            "k_hat does not exceed the controls: on this sample the estimate is "
            "not distinguishable from what this estimator returns on data with "
            "no co-expression, so k_hat carries reduced credence here"
        ),
    }


def check_bound_sensitivity(space, k_hat: int, *, k_max: int,
                            widen_by: int = 10, **kwargs) -> dict[str, Any]:
    """Did the rule fire, or is k_hat the fall-through to the search bound?

    The rule takes the smallest k with gap[k] >= gap[k+1] - s[k+1]. When no k
    satisfies it the implementation returns k_max, and the integer that comes
    back looks exactly like one the rule chose. Widening the bound separates
    them: an answer the rule fired on does not move, a fall-through follows the
    ceiling.

    Measured at k_max 12, 20 and 30: all twelve DLPFC slices return the same
    k_hat at every bound, while four of six MERFISH sections climb with it --
    20 then 21, 20 then 24, 20 then 21, 20 then 26. On those four the reported
    domain count was never an estimate. One extra run of the estimator, no
    labels.
    """
    import numpy as np  # noqa: F401

    widened = int(k_max + widen_by)
    try:
        other = int(estimate_domain_count(space, k_max=widened, **kwargs).k_hat)
    except (ValueError, MemoryError) as error:
        return {"checked": False, "reason": f"{type(error).__name__}: {error}"}
    fired = bool(other == k_hat and k_hat < k_max)
    return {
        "checked": True,
        "bound": int(k_max), "k_at_bound": int(k_hat),
        "widened_bound": widened, "k_at_widened_bound": other,
        "rule_fired": fired,
        "note": (
            "the stopping rule selected this k and it does not move with the "
            "search bound" if fired else
            "k_hat follows the search bound, so the published stopping rule "
            "never fired and this number is the fall-through to k_max rather "
            "than an estimate"
        ),
    }


# Platforms that resolve single cells. Measured over nineteen iSTBench datasets:
# every one of the sixteen cellular-resolution sections reports k_hat above its
# annotation's class count -- ratio 1.75 to 7.75 -- while all three Visium
# sections report at or below it, 0.40 to 1.00. The two groups do not overlap.
# Homogeneity exceeds completeness on every cellular section and none of the
# Visium ones, and the fine partition nests inside the coarse one far above a
# size-matched permuted control throughout.
CELLULAR_PLATFORMS = ("merfish", "starmap", "baristaseq", "seqfish", "xenium",
                      "cosmx", "stereo-seq", "imc", "codex", "mibi")
SPOT_PLATFORMS = ("visium", "st", "slide-seq", "slideseq", "dbit-seq")


def resolution_context(platform: str, k_hat: int) -> dict[str, Any]:
    """What this platform group implies for comparing k_hat to regions.

    Across nineteen datasets the two platform groups do not overlap: on every
    cellular section k_hat exceeds a region-level class count and on every spot
    section it does not. Scoring such a partition against a region annotation
    penalises a division that is finer rather than wrong, so the comparison has
    to be reported with the platform beside it.

    The mechanism is NOT established, and an earlier version of this docstring
    claimed it was. Two interventions were run to separate resolution from panel
    composition, which the datasets confound. Pooling cells into pseudo-spots
    with the gene set untouched moved k_hat no differently from randomly
    subsampling to the same number of loose cells -- nine matched pairs, sign
    -,+,-,+,-,-,+,0,0, mean -0.083 -- so no effect of resolution beyond sample
    size was detected. Replacing DLPFC's transcriptome with a variance-selected
    panel of imaging-panel size, resolution untouched, raised the ratio on all
    three sections raised every ratio and carried 13 of 15 section-by-panel-size
    combinations across 1, reaching 3.400 -- inside the band the cellular
    platforms occupy. So neither crossing 1 nor the magnitude is a property of
    resolution; panel composition accounts for both. Two gene-selection methods,
    seurat_v3 and ranking by variance after log-normalisation, agree on the
    direction and differ only in strength.

    The platform group still predicts which band the ratio falls in, which is
    what this reports. It reports a caution and adjusts nothing.

    The platform string is metadata a genuinely unseen sample arrives with; no
    labels are read here.
    """
    name = str(platform or "").strip().lower()
    if any(token in name for token in CELLULAR_PLATFORMS):
        kind, band, note = "cellular", [1.75, 7.75], (
            "this platform resolves single cells, so k_hat counts transcriptional "
            "groups at cell-type scale. The measured claim is the side of 1, not "
            "the band: on all sixteen cellular sections k_hat exceeded a "
            "region-level annotation's class count, with the finer partition "
            "nested inside the coarser one. The band is the range over one "
            "section per dataset and a different section of the same dataset can "
            "fall outside it -- STARMap gives 1.75 on one and 1.25 on another. "
            "ARI against a region annotation penalises that as error rather than "
            "as scale -- report the platform with it. Why the two groups separate "
            "is unresolved: a spot section given a curated imaging-sized panel "
            "reaches 1.429, above 1 but nowhere near this band's top")
    elif any(token in name for token in SPOT_PLATFORMS):
        kind, band, note = "spot", [0.40, 1.00], (
            "on the three spot sections measured, k_hat landed at or below a "
            "region-level class count, at 0.40 to 1.00. The reason is not "
            "established: pooling cells into pseudo-spots does not move k_hat "
            "beyond what the matching loss of sample size does, and giving a "
            "spot section a curated imaging-sized panel instead of the whole "
            "transcriptome raised all three ratios and carried two across 1. "
            "Treat this as a band the platform group predicts, not as a "
            "mechanism")
    else:
        return {"checked": False, "platform": platform,
                "reason": "platform not in either measured group"}
    return {"checked": True, "platform": platform, "resolution": kind,
            "k_hat": int(k_hat), "measured_ratio_band": band,
            "measured_on": "19 iSTBench datasets, one section each, 6 platforms; "
                           "the side of 1 held with no exception, the band is a "
                           "range over single sections and varies between sections",
            "note": note}


def estimate_domain_count_from_h5ad(path, **kwargs) -> DomainCountEstimate | None:
    """Estimate the domain count for one stored sample, reading no labels.

    Returns None rather than raising when the file cannot be read or carries
    too little expression to work with: layer 2 has a documented fallback and
    an estimator failure must not take the run down.
    """

    try:
        import anndata as ad

        n_null = int(kwargs.pop("n_null", 9))
        platform = str(kwargs.pop("platform", "") or "")
        adata = ad.read_h5ad(path)
        space = independent_expression_space(adata)
        if space is None:
            return None
        estimate = estimate_domain_count(space, **kwargs)
        bound = check_bound_sensitivity(space, estimate.k_hat,
                                        k_max=estimate.k_max,
                                        **{k: v for k, v in kwargs.items()
                                           if k != "k_max"})
        context = resolution_context(platform, estimate.k_hat) if platform else None
        if n_null <= 0:
            return replace(estimate, bound_sensitivity=bound,
                           resolution_context=context)
        return replace(
            estimate,
            admissibility=check_admissibility(adata, estimate.k_hat,
                                              n_null=n_null, **kwargs),
            bound_sensitivity=bound,
            resolution_context=context,
        )
    except (ImportError, OSError, ValueError, KeyError, TypeError, MemoryError):
        return None
