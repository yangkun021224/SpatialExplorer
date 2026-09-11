"""Falsification tests for spatial domain detection.

Every control here is generated from the sample under analysis: labels
reassigned at random, a partition of the same size built from coordinates
alone, a partition of spatially permuted expression, blobs grown from random
seeds. Nothing is carried over from labelled data, so nothing needs a
threshold fitted on it, and the tests are usable on a sample whose truth is
unknown.

Every veto here is a rank comparison: the observed value must beat *all* of
``n_null`` controls generated from this same sample. Under the null the
observed value and the draws are exchangeable, so the miss rate is exactly
``1 / (n_null + 1)`` -- 4.8% at the default 20. That figure is known without
any labelled data, which is the point: ``n_null`` is a directly interpretable
knob, not a threshold somebody fitted, and raising it lowers the miss rate at
linear cost. The rate of wrongly vetoing a sound result has no closed form,
depends on effect size, and has to be measured.

Two outputs that must not be merged (D-008):

* the hard-veto reason codes and the two axis scores say how much *credence*
  the partition has earned -- whether it survived tests it could have failed;
* ``resolution`` says how much the run actually *resolved* -- how many domains
  stand up individually.

Collapsing them reports a coarse-but-correct partition as a failure. Measured
on the calibration group: the partition scoring worst by ARI (0.037) was a
100% pure white-matter domain with the cortical layers merged into one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from scipy.spatial import cKDTree


FALSIFICATION_SCHEMA = "trace-st.sdd-falsification.v1"

# A domain holding fewer spots than this cannot be tested: the held-out split
# leaves too few points for the projection to mean anything.
MIN_DOMAIN_SPOTS = 10
MIN_DOMAIN_FRACTION = 0.01


def _as_labels(labels) -> np.ndarray:
    arr = np.asarray(labels)
    if arr.ndim != 1:
        raise ValueError("labels must be one-dimensional")
    return arr.astype(str)


def _as_coords(coords) -> np.ndarray:
    arr = np.asarray(coords, dtype=float)
    if arr.ndim != 2 or arr.shape[1] < 2:
        raise ValueError("coords must be (n, >=2)")
    return arr[:, :2]


def _coherence(labels: np.ndarray, neighbours: np.ndarray) -> float:
    return float(np.mean(labels[neighbours] == labels[:, None]))


def coherence_excess(
    labels,
    coords,
    *,
    k: int = 4,
    n_null: int = 20,
    seed: int = 0,
) -> dict[str, Any]:
    """Axis 1: spatial coherence beyond a frequency-preserving random reassignment.

    Raw coherence is not comparable across partitions -- a two-domain
    partition scores high for arithmetic reasons alone -- so the reference is
    the coherence that reassigning these same labels at random produces.

    The verdict is ``exceeds_all_random_draws``, not the sign of ``excess``.
    Comparing against the analytic mean sum(p_i^2) alone is a knife edge: a
    genuinely random partition lands above it about half the time, so a veto
    keyed to ``excess <= 0`` would miss half of the results it exists to
    catch. Requiring the observed value to beat *every* one of ``n_null``
    draws keeps the test a within-sample rank comparison -- no threshold is
    fitted anywhere -- while giving it a real rejection region. ``excess``
    remains in the output as the comparable effect size. Miss rate under the
    null is ``1 / (n_null + 1)`` by exchangeability.
    """

    labels = _as_labels(labels)
    coords = _as_coords(coords)
    if len(labels) != len(coords):
        raise ValueError("labels and coords must have the same length")
    neighbours = cKDTree(coords).query(coords, k=min(k + 1, len(labels)))[1]
    if neighbours.shape[1] < 2:
        raise ValueError("need at least two spots to form a neighbourhood")
    neighbours = neighbours[:, 1:]
    observed = _coherence(labels, neighbours)
    _, counts = np.unique(labels, return_counts=True)
    p = counts / counts.sum()
    analytic = float((p ** 2).sum())
    rng = np.random.default_rng(seed)
    draws = [_coherence(rng.permutation(labels), neighbours) for _ in range(n_null)]
    null_max = float(np.max(draws)) if draws else analytic
    excess = (observed - analytic) / max(1e-12, 1.0 - analytic)
    return {
        "observed": round(observed, 6),
        "random_reassignment_null": round(analytic, 6),
        "random_reassignment_null_max": round(null_max, 6),
        "excess": round(float(np.clip(excess, -1.0, 1.0)), 6),
        "exceeds_all_random_draws": bool(observed > null_max),
        "n_null": int(n_null),
    }


def _partition_predictability(space: np.ndarray, labels: np.ndarray, seed: int = 0) -> float:
    """How well a held-out half of the spots can be assigned to their domain.

    Mean silhouette was the obvious choice here and it is the wrong one. It
    scores how far apart domains sit as blobs, and cortical layers are
    contiguous bands with a gradient between neighbours -- no partition of
    that tissue forms blobs, so the statistic sits within noise of zero for
    every partition, intact or destroyed. Measured on the DLPFC runs, an
    intact consensus partition scored -0.009 and the same partition with every
    label randomised scored -0.008; across five slices silhouette vetoed the
    intact partition four times and passed the fully randomised one twice.

    Held-out prediction asks the answerable question instead: does knowing
    where a spot sits in expression space tell you which domain it is in? A
    linear model is fit on half the spots and scored on the half it never saw,
    so a partition cannot earn a score by memorising its own noise. On the
    same five slices this declines monotonically with corruption --
    0.94, 0.82, 0.73, 0.64, 0.56, 0.49 -- and reaches chance exactly when the
    partition is destroyed.
    """
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import StratifiedKFold

    classes, encoded = np.unique(_as_labels(labels), return_inverse=True)
    if len(classes) < 2:
        return float("nan")
    if np.bincount(encoded).min() < 6:
        # too few spots in some domain to hold any of it out
        return float("nan")
    scores: list[float] = []
    for train, test in StratifiedKFold(n_splits=2, shuffle=True, random_state=seed).split(
        space, encoded
    ):
        model = LogisticRegression(max_iter=400)
        model.fit(space[train], encoded[train])
        prob = model.predict_proba(space[test])
        present = np.unique(encoded[test])
        if len(present) < 2:
            continue
        columns = [list(model.classes_).index(c) for c in present]
        sub = prob[:, columns]
        total = sub.sum(axis=1, keepdims=True)
        sub = np.divide(sub, total, out=np.full_like(sub, 1.0 / sub.shape[1]), where=total > 0)
        if len(present) == 2:
            # roc_auc_score wants one score column for two classes, not one per
            # class; the gap statistic does return k=2, so this is a real path.
            scores.append(float(roc_auc_score(encoded[test] == present[1], sub[:, 1])))
        else:
            scores.append(
                float(
                    roc_auc_score(
                        encoded[test], sub, multi_class="ovr", average="macro", labels=present
                    )
                )
            )
    return float(np.mean(scores)) if scores else float("nan")


def _silhouette(space: np.ndarray, labels: np.ndarray) -> float:
    from sklearn.metrics import silhouette_score

    if len(np.unique(labels)) < 2:
        return float("nan")
    return float(silhouette_score(space, labels))


def _random_voronoi(coords: np.ndarray, k: int, rng) -> np.ndarray:
    """A contiguous coordinates-only partition: nearest of k randomly chosen seeds."""
    seeds = rng.choice(len(coords), size=k, replace=False)
    return cKDTree(coords[seeds]).query(coords, k=1)[1].astype(str)


def separability_excess(
    space,
    coords,
    labels,
    *,
    n_null: int = 20,
    seed: int = 0,
) -> dict[str, Any]:
    """Axis 2: expression separability beyond same-size purely geometric partitions.

    ``space`` must be a representation the clustering did not produce -- a
    plain log-normalised PCA, not the tool's own embedding, which was
    optimised to look clusterable and would grade itself.

    Separability is measured as held-out predictability, not silhouette: see
    ``_partition_predictability`` for why blob separation is the wrong
    question to ask of gradient tissue.

    The control answers: would carving this tissue into the same number of
    contiguous blocks, using coordinates only, separate expression just as
    well? A single deterministic k-means control is a knife edge for the same
    reason axis 1 is, so the family is k-means plus ``n_null`` random Voronoi
    partitions, and the verdict is whether the observed value beats all of
    them. Miss rate under the null is ``1 / (n_null + 1)`` by exchangeability.
    """

    from sklearn.cluster import KMeans

    labels = _as_labels(labels)
    coords = _as_coords(coords)
    space = np.asarray(space, dtype=float)
    k = int(len(np.unique(labels)))
    if k < 2:
        return {
            "observed": float("nan"),
            "geometric_null": float("nan"),
            "geometric_null_max": float("nan"),
            "excess": float("nan"),
            "exceeds_all_geometric_controls": False,
            "n_null": int(n_null),
        }
    rng = np.random.default_rng(seed)
    observed = _partition_predictability(space, labels, seed=seed)
    kmeans_null = _partition_predictability(
        space,
        KMeans(n_clusters=k, n_init=10, random_state=seed).fit_predict(coords).astype(str),
        seed=seed,
    )
    draws = [kmeans_null] if np.isfinite(kmeans_null) else []
    for _ in range(n_null):
        value = _partition_predictability(space, _random_voronoi(coords, k, rng), seed=seed)
        if np.isfinite(value):
            draws.append(value)
    if not draws:
        return {
            "observed": float(observed),
            "geometric_null": float("nan"),
            "geometric_null_max": float("nan"),
            "excess": float("nan"),
            "exceeds_all_geometric_controls": False,
            "n_null": int(n_null),
            "statistic": "heldout_macro_auc",
        }
    null_max = float(np.nanmax(draws))
    return {
        "observed": round(observed, 6),
        "geometric_null": round(float(kmeans_null), 6),
        "geometric_null_max": round(null_max, 6),
        "excess": round(observed - float(kmeans_null), 6),
        "exceeds_all_geometric_controls": bool(observed > null_max),
        "n_null": int(n_null),
        "statistic": "heldout_macro_auc",
    }


def _ring(coords, tree, member_idx, radius, cap, rng):
    """Spots just outside a region: within `radius` of it, not in it."""
    if member_idx.size == 0:
        return np.empty(0, dtype=int)
    near: set[int] = set()
    for group in tree.query_ball_point(coords[member_idx], r=radius):
        near.update(group)
    ring = np.array(sorted(near - set(member_idx.tolist())), dtype=int)
    if ring.size > cap:
        ring = rng.choice(ring, size=cap, replace=False)
    return ring


def _heldout_auc(space, a_idx, r_idx, rng) -> float:
    """AUC of a centroid-difference direction fitted on one half, scored on the other.

    Fitting and scoring on the same spots would report near-perfect separation
    for any partition at all; the split keeps the statistic honest without
    needing an external null.
    """

    if a_idx.size < 4 or r_idx.size < 4:
        return float("nan")
    a = rng.permutation(a_idx)
    r = rng.permutation(r_idx)
    a1, a2 = a[: a.size // 2], a[a.size // 2:]
    r1, r2 = r[: r.size // 2], r[r.size // 2:]
    direction = space[a1].mean(0) - space[r1].mean(0)
    norm = float(np.linalg.norm(direction))
    if not np.isfinite(norm) or norm == 0.0:
        return float("nan")
    direction = direction / norm
    sa, sr = space[a2] @ direction, space[r2] @ direction
    order = np.argsort(np.concatenate([sa, sr]), kind="mergesort")
    ranks = np.empty(order.size, dtype=float)
    ranks[order] = np.arange(1, order.size + 1)
    rank_sum = float(ranks[: sa.size].sum())
    return float((rank_sum - sa.size * (sa.size + 1) / 2) / (sa.size * sr.size))


def _grow_blob(tree, coords, size, rng) -> np.ndarray:
    """A spatially contiguous region of `size` spots grown from a random seed."""
    n = len(coords)
    picked = {int(rng.integers(n))}
    frontier = list(picked)
    k = min(9, n)
    while len(picked) < size and frontier:
        current = frontier.pop(0)
        for j in tree.query(coords[current], k=k)[1][1:]:
            j = int(j)
            if j not in picked:
                picked.add(j)
                frontier.append(j)
                if len(picked) >= size:
                    break
    return np.array(sorted(picked), dtype=int)


def domain_support(
    space,
    coords,
    labels,
    *,
    n_null: int = 20,
    seed: int = 0,
) -> dict[str, Any]:
    """Count the domains that stand up individually against their surroundings.

    A domain is SUPPORTED when it separates from the spots immediately around
    it better than every one of ``n_null`` size-matched blobs grown from random
    seeds in the same tissue. Beating all of them is a logical zero point --
    "better than an arbitrary region of this size" -- not a fitted threshold.

    The count is biased upward on its own: the domain was found by clustering
    this expression matrix and a random blob was not. Read it only against the
    controls returned by :func:`evaluate_spatial_domains`.
    """

    rng = np.random.default_rng(seed)
    labels = _as_labels(labels)
    coords = _as_coords(coords)
    space = np.asarray(space, dtype=float)
    if not (len(labels) == len(coords) == len(space)):
        raise ValueError("labels, coords and space must have the same length")

    tree = cKDTree(coords)
    nn_distance = tree.query(coords, k=min(2, len(coords)))[0]
    radius = float(np.median(nn_distance[:, -1])) * 2.5
    n = len(labels)
    floor = max(MIN_DOMAIN_SPOTS, MIN_DOMAIN_FRACTION * n)

    per_domain: list[dict[str, Any]] = []
    supported = 0
    for domain in np.unique(labels):
        mask = labels == domain
        size = int(mask.sum())
        if size < floor:
            per_domain.append({"domain": str(domain), "size": size, "auc": None,
                               "null_max": None, "supported": False,
                               "reason": "below_min_size"})
            continue
        member_idx = np.flatnonzero(mask)
        ring = _ring(coords, tree, member_idx, radius, size, rng)
        auc = _heldout_auc(space, member_idx, ring, rng)
        nulls = []
        for _ in range(n_null):
            blob = _grow_blob(tree, coords, size, rng)
            blob_ring = _ring(coords, tree, blob, radius, size, rng)
            value = _heldout_auc(space, blob, blob_ring, rng)
            if np.isfinite(value):
                nulls.append(value)
        null_max = float(np.max(nulls)) if nulls else float("nan")
        ok = bool(np.isfinite(auc) and np.isfinite(null_max) and auc > null_max)
        supported += int(ok)
        per_domain.append({
            "domain": str(domain),
            "size": size,
            "auc": None if not np.isfinite(auc) else round(float(auc), 4),
            "null_max": None if not np.isfinite(null_max) else round(null_max, 4),
            "supported": ok,
            "reason": "",
        })
    return {
        "n_domains": int(len(np.unique(labels))),
        "n_supported_domains": int(supported),
        "per_domain": per_domain,
    }


@dataclass(frozen=True)
class DomainFalsification:
    """Credence and resolution, reported side by side and never merged."""

    n_domains: int
    axis1_spatial_coherence: dict[str, float]
    axis2_expression_separability: dict[str, float]
    resolution: dict[str, Any]
    hard_veto: tuple[str, ...] = ()
    schema_version: str = FALSIFICATION_SCHEMA
    truth_used: bool = field(default=False, init=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "n_domains": self.n_domains,
            "axis1_spatial_coherence": dict(self.axis1_spatial_coherence),
            "axis2_expression_separability": dict(self.axis2_expression_separability),
            "resolution": dict(self.resolution),
            "hard_veto": list(self.hard_veto),
            "falsified": bool(self.hard_veto),
            "truth_used": False,
        }


def evaluate_spatial_domains(
    space,
    coords,
    labels,
    *,
    n_null: int = 20,
    seed: int = 0,
) -> DomainFalsification:
    """Run every self-controlled test and report credence and resolution apart.

    ``hard_veto`` carries reason codes only for logical zero points. It stays
    empty when nothing fired, which means "not falsified", never "correct".
    """

    from sklearn.cluster import KMeans

    labels = _as_labels(labels)
    coords = _as_coords(coords)
    space = np.asarray(space, dtype=float)
    n_domains = int(len(np.unique(labels)))

    veto: list[str] = []
    if n_domains < 2:
        veto.append("structure_single_domain")
    if not np.isfinite(coords).all():
        veto.append("structure_non_finite_coordinates")
    if veto:
        return DomainFalsification(
            n_domains=n_domains,
            axis1_spatial_coherence={},
            axis2_expression_separability={},
            resolution={},
            hard_veto=tuple(veto),
        )

    axis1 = coherence_excess(labels, coords)
    axis2 = separability_excess(space, coords, labels, seed=seed)
    if not axis1["exceeds_all_random_draws"]:
        veto.append("not_better_than_random_reassignment")
    if not axis2["exceeds_all_geometric_controls"]:
        veto.append("not_better_than_geometric_partition")

    rng = np.random.default_rng(seed)
    permuted = space[rng.permutation(len(space))]
    observed = domain_support(space, coords, labels, n_null=n_null, seed=seed)
    geometric_labels = KMeans(n_clusters=n_domains, n_init=10, random_state=seed).fit_predict(coords)
    permuted_labels = KMeans(n_clusters=n_domains, n_init=10, random_state=seed).fit_predict(permuted)
    geometric = domain_support(space, coords, geometric_labels.astype(str), n_null=n_null, seed=seed)
    permuted_ctrl = domain_support(space, coords, permuted_labels.astype(str), n_null=n_null, seed=seed)

    resolution = {
        "n_supported_domains": observed["n_supported_domains"],
        "geometric_control_supported": geometric["n_supported_domains"],
        "permuted_expression_control_supported": permuted_ctrl["n_supported_domains"],
        "per_domain": observed["per_domain"],
        "interpretation": (
            "n_supported_domains is the resolution this run earned; it is not a "
            "quality score and must be read against both controls"
        ),
    }
    return DomainFalsification(
        n_domains=n_domains,
        axis1_spatial_coherence=axis1,
        axis2_expression_separability=axis2,
        resolution=resolution,
        hard_veto=tuple(veto),
    )
