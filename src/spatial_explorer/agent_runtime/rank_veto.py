"""Run the label-free rank veto on the chosen spatial-domain column, live.

PAS scores a partition and a threshold fitted offline on labelled pairs turns
that score into a confidence label. This is the second reading: does the chosen
partition beat controls built from itself? Something with no signal clears that
with probability 1/(n_null+1) by exchangeability, a rate known before any data
is seen and needing no calibration set -- the one thing the PAS cap cannot
offer, because tau came from (PAS, ARI) pairs on annotated sections.

Used by the orchestrator at the spatial-domain selection site, next to where the
chosen column's blind PAS is already surfaced. Nothing here reads ground truth,
and nothing here changes which column was chosen -- selection has already
happened by the time this runs, and the verdict only travels into the step
findings for ``score_function_confidence`` to read.

Measured on the nineteen retained run19 sections: three of thirty-two partitions
fail, and on two of those three the blind selection had already picked the other
column, so the veto and PAS agree without either consulting a label.
"""

from __future__ import annotations

import os
from typing import Any

SDD_RANK_VETO_SCHEMA = "spatial-explorer.sdd-rank-veto.v1"

# The battery grades a partition against an expression representation, and its
# own contract asks for "a plain log-normalised PCA, not the tool's own
# embedding, which was optimised to look clusterable and would grade itself".
#
# An earlier draft here handed it a random subsample of raw genes instead. That
# was wrong twice over. It is not the representation the statistic was designed
# for, and the randomness leaks into the verdict: on her2st_f1 the chosen
# graphst partition was vetoed at seed 0 and passed at seeds 1, 2 and 3, at a
# larger cap, and on all 14861 genes. Seed 0 was a false veto, and a gate that
# flips with a seed has no business changing a confidence label.
#
# So the representation is deterministic: highly variable genes, scaled, then a
# fixed-seed PCA. It is also far cheaper -- tens of components instead of
# thousands of genes -- which removes the reason the subsample existed.
DEFAULT_N_PCS = 30
DEFAULT_HVG = 2000
DEFAULT_N_NULL = 20
PANEL_SEED = 0
# Repeats of the whole battery. Three is enough to catch a verdict that is not
# stable; a split result is reported rather than resolved by majority.
DEFAULT_REPEATS = 3

# Env escape hatch so a run can skip the extra minutes without a code change.
DISABLE_ENV = "SPATIAL_EXPLORER_DISABLE_RANK_VETO"

# Where this verdict has been SHOWN to track result quality, and is therefore
# allowed to move a confidence label. It is empty, and that is a measurement.
#
# The obvious thing to do with a label-free falsification test is to let it gate.
# Before doing that here, its second axis was checked against truth on the twelve
# DLPFC sections -- does "this partition separates expression better than the same
# number of geometric blocks" track ARI? It does not. Spearman rho = -0.427
# (p = 0.167, n = 12): the point estimate has the WRONG SIGN. The four sections
# with the lowest ARI (0.481-0.510) carry the LARGEST excess (0.045-0.079), while
# the two the test vetoes sit at ARI 0.602 and 0.600, mid-table and better than
# four it passes comfortably.
#
# The mechanism is visible in the numbers: cortical layers are spatially
# continuous bands, so any spatial carving inherits some of the layering, and the
# geometric controls reach a held-out AUC of 0.87-0.94 on their own. Observed and
# control end up inside a hand's width of each other and which side a section
# lands on is not about the partition's quality.
#
# So the veto reports everywhere and gates nowhere until some context has been
# measured and added here. A judge earns the right to fire by demonstrating it
# tracks what it claims to track, which is exactly the standard applied to tau in
# calibration_domain.py; it would be incoherent to hold the imported test to a
# lower one than the one already in the codebase. n=12 and p=0.167 cannot
# establish the negative correlation either -- but the burden runs the other way.
# Absence of evidence that a gate works is not a licence to install it.
#
# Evidence: outputs/trace_st_veto/axis2_vs_ari_dlpfc.csv,
# docs/tier2/trace_st_veto_gating_evidence.md
VETO_GATING_DOMAIN: frozenset[str] = frozenset()


def veto_may_gate(context: str) -> bool:
    """May a failing verdict lower a confidence label for this context?

    False unless the context has been measured and listed. Reporting is always
    allowed; gating has to be earned.
    """
    key = (context or "").strip().lower()
    return any(name in key for name in VETO_GATING_DOMAIN)


def rank_veto_enabled() -> bool:
    return os.environ.get(DISABLE_ENV, "").strip().lower() not in {"1", "true", "yes"}


def independent_expression_space(adata, *, n_pcs: int = DEFAULT_N_PCS,
                                 n_hvg: int = DEFAULT_HVG, seed: int = PANEL_SEED):
    """A representation of the section that the clustering did not produce.

    Deliberately not the tool's own embedding: that embedding was optimised to
    look clusterable, so grading a partition on it lets the tool mark its own
    work. Log-normalise when the matrix still looks like counts, take highly
    variable genes, scale, and project onto a fixed-seed PCA. Every step is
    deterministic, so the verdict is a property of the section and the
    partition rather than of a random draw.
    """

    import numpy as np
    import scanpy as sc

    work = adata.copy()
    dense = work.X.toarray() if hasattr(work.X, "toarray") else np.asarray(work.X)
    if float(np.nanmax(np.asarray(dense, dtype=float))) > 50:
        sc.pp.normalize_total(work, target_sum=1e4)
        sc.pp.log1p(work)
    if n_hvg and work.n_vars > n_hvg:
        sc.pp.highly_variable_genes(work, n_top_genes=int(n_hvg))
        work = work[:, work.var["highly_variable"].to_numpy()].copy()
    if work.n_vars < 4:
        return None
    sc.pp.scale(work, max_value=10)
    components = int(min(n_pcs, work.n_vars - 1, work.n_obs - 1))
    if components < 2:
        return None
    from sklearn.decomposition import PCA
    matrix = work.X.toarray() if hasattr(work.X, "toarray") else np.asarray(work.X)
    return PCA(n_components=components, random_state=seed).fit_transform(
        np.nan_to_num(np.asarray(matrix, dtype=float)))


def evaluate_chosen_partition(
    adata,
    column: str,
    *,
    n_null: int = DEFAULT_N_NULL,
    n_pcs: int = DEFAULT_N_PCS,
    n_hvg: int = DEFAULT_HVG,
    seed: int = PANEL_SEED,
    repeats: int = DEFAULT_REPEATS,
) -> dict[str, Any] | None:
    """Verdict for one retained partition, or None when it cannot be judged.

    Returns None rather than a passing verdict whenever the input cannot carry
    the test -- no coordinates, a single domain, too few spots. An absent
    verdict must never read as a clean one.
    """

    import numpy as np

    if adata is None or not column:
        return None
    if "spatial" not in getattr(adata, "obsm", {}):
        return None
    if column not in getattr(adata, "obs", {}):
        return None

    from trace_st.falsification import evaluate_spatial_domains

    import pandas as pd

    labels = pd.Categorical(adata.obs[column]).codes
    if len(np.unique(labels[labels >= 0])) < 2:
        return None

    coords = np.asarray(adata.obsm["spatial"], dtype=float)[:, :2]
    if not np.isfinite(coords).all():
        return None

    # The representation is deterministic in its recipe but not bit-identical:
    # scikit-learn picks a randomised SVD on sections of this shape, so the
    # projection still carries a little noise. On her2st_f1 -- 691 spots, four
    # domains -- that is enough to move the verdict, which came back pass, pass,
    # veto over three seeds. The section is genuinely borderline.
    #
    # A gate that flips on a borderline case must not pretend otherwise, so it
    # is run several times and only speaks when every repeat agrees. A split
    # verdict is reported as indeterminate and changes nothing, which is the
    # same abstention the rest of the report already practises: not knowing is
    # a third answer, not a quiet vote for either side.
    verdicts = []
    for repeat in range(max(1, int(repeats))):
        space = independent_expression_space(
            adata, n_pcs=n_pcs, n_hvg=n_hvg, seed=seed + repeat)
        if space is None:
            return None
        verdicts.append(evaluate_spatial_domains(
            space, coords, labels, n_null=n_null).to_dict())

    passes = [not v["hard_veto"] for v in verdicts]
    unanimous = len(set(passes)) == 1
    head = verdicts[0]
    reasons = sorted({r for v in verdicts for r in v["hard_veto"]})
    return {
        "schema_version": SDD_RANK_VETO_SCHEMA,
        "column": column,
        "n_domains": int(head["n_domains"]),
        "n_supported_domains": int(min(
            v["resolution"]["n_supported_domains"] for v in verdicts)),
        "hard_veto": reasons if (unanimous and not passes[0]) else [],
        "passed": bool(unanimous and passes[0]),
        "indeterminate": not unanimous,
        "repeats": len(verdicts),
        "repeat_passes": int(sum(passes)),
        "n_null": int(n_null),
        "per_item_false_pass_rate": round(1.0 / (n_null + 1), 6),
        "n_pcs": int(space.shape[1]),
        "n_hvg": int(n_hvg),
        "seed": int(seed),
        "space": "log-normalised HVG PCA, independent of the tool's embedding",
        "truth_used": False,
    }


def findings_token(verdict: dict[str, Any] | None) -> str:
    """One line for the step findings, in the shape SDD_BLIND_PAS already uses.

    An absent verdict writes nothing at all, so a section the test could not
    judge is never mistaken for one that passed it.
    """
    if not verdict:
        return ""
    if verdict.get("indeterminate"):
        state = "indeterminate"
    else:
        state = "pass" if verdict["passed"] else "fail"
    reasons = ",".join(verdict["hard_veto"]) or "-"
    return (f"\nSDD_RANK_VETO={state};"
            f"n_domains={verdict['n_domains']};"
            f"supported={verdict['n_supported_domains']};"
            f"n_null={verdict['n_null']};"
            f"repeats={verdict.get('repeat_passes', 0)}/{verdict.get('repeats', 1)};"
            f"reasons={reasons}\n")
