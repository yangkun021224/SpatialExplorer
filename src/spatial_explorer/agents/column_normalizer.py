"""Python-side domain-column normalizer (Phase 5 P1-3).

Some tool templates (notably GraphST's mclust branch) emit domain labels
into `adata.obs` under generic names like `domain_pred` or `mclust`
instead of the scout-expected `<tool>_domains` convention. The downstream
consistency check and accuracy scorer both look for the canonical
`*_domains` name, so a mismatch silently masks a good result.

This module runs after each step and renames newly-added categorical-ish
columns to the expected `{tool}_domains` name when it can identify a
strong match. It operates on the cached h5ad file directly (Python side),
so it does not depend on the Jupyter kernel still being alive.

Contract: never raises. Any error returns `None` and logs a one-line
message; the main pipeline is never blocked.
"""
from __future__ import annotations

import os
from typing import Iterable


# Tools whose canonical domain column is `<tool>_domains`. Adding a new
# verified tool with a custom column naming convention is the only reason
# to touch this list.
_KNOWN_DOMAIN_TOOLS = frozenset({
    "graphst", "stagate", "banksy", "novae", "spagcn",
    "sedr", "stlearn", "mclust",
})

# Skill categories for which column normalization applies. Outside of
# these, we skip (e.g., QC steps may create many obs columns that are
# not domain labels).
_NORMALIZE_CATEGORIES = frozenset({
    "spatial_domain_detection",
    "cell_type_annotation",
    "niche_analysis",
})

# Candidate generic names that tool templates sometimes emit instead of
# the scout-expected `<tool>_domains`. Order matters: earlier names win
# when multiple appear in the same step.
_GENERIC_CANDIDATES = (
    "domain_pred", "mclust", "leiden_r", "predicted_domain",
    "cluster_pred", "domain", "mclust_cluster",
)


def normalize_domain_columns(
    h5ad_path: str,
    step,
    expected_n_classes: int | None = None,
    tolerance: float = 0.5,
    existing_columns: Iterable | None = None,
) -> str | None:
    """Rename a step's domain column to the canonical `<tool>_domains` form.

    Parameters
    ----------
    h5ad_path : str
        Path to the cached AnnData file to operate on in place.
    step : AnalysisStep-like
        Must expose ``skill_category``, ``selected_tools``, and
        ``scale_name``. Anything else is ignored.
    expected_n_classes : int or None
        Scout-derived cluster count. Used to score candidate columns —
        closer match wins. ``None`` disables the heuristic.
    tolerance : float
        Allowed relative deviation from ``expected_n_classes`` before a
        candidate is disqualified. Default 0.5 = within 50%. Ignored when
        ``expected_n_classes`` is None.
    existing_columns : iterable of str, optional
        obs columns that were present BEFORE the step ran. Only newly-
        added columns are eligible for rename — this is what keeps the
        normalizer from hijacking the ground-truth column (e.g. the
        mouse_brain ``cluster`` GT happens to have 15 categories, which
        would otherwise look like a perfect match for expected_n_classes=15).
        When ``None``, the normalizer falls back to the previous
        behavior (considers every obs column). Pipeline callers MUST
        pass this in production.

    Returns
    -------
    str or None
        The new column name on success; ``None`` if nothing was renamed
        (skipped category, no candidates, already canonical, or error).
    """
    try:
        skill_cat = getattr(step, "skill_category", "") or ""
        if skill_cat not in _NORMALIZE_CATEGORIES:
            return None

        selected_tools = getattr(step, "selected_tools", None) or []
        tool_id = _primary_tool_id(selected_tools)
        if tool_id is None:
            return None

        expected_name = f"{tool_id}_domains"

        if not os.path.exists(h5ad_path):
            return None

        # Defer the import so tests that exercise the error path don't
        # need anndata installed. The real pipeline imports it once.
        try:
            import anndata as ad
        except ImportError:
            return None

        adata = ad.read_h5ad(h5ad_path)

        obs_cols = list(adata.obs.columns)
        if expected_name in obs_cols:
            return None  # already canonical, nothing to do

        # Restrict candidates to columns added during this step — this
        # prevents the normalizer from stealing pre-existing columns
        # (ground truth, QC metrics, etc.) that happen to have the right
        # cardinality.
        if existing_columns is not None:
            pre = set(existing_columns)
            eligible = [c for c in obs_cols if c not in pre]
        else:
            eligible = obs_cols

        candidate = _pick_candidate(
            adata,
            eligible,
            expected_n_classes=expected_n_classes,
            tolerance=tolerance,
        )
        if candidate is None:
            return None

        adata.obs.rename(columns={candidate: expected_name}, inplace=True)
        adata.write_h5ad(h5ad_path)
        print(
            f"  [ColumnNormalizer] Renamed obs['{candidate}'] -> "
            f"obs['{expected_name}'] (step='{getattr(step, 'scale_name', '?')}')"
        )
        return expected_name

    except (KeyError, TypeError, ValueError, AttributeError,
            OSError, FileNotFoundError) as e:
        print(f"  [ColumnNormalizer] skipped: {type(e).__name__}: {e}")
        return None
    except Exception as e:  # pragma: no cover — paranoia net
        print(f"  [ColumnNormalizer] unexpected {type(e).__name__}: {e}")
        return None


def _primary_tool_id(selected_tools: Iterable) -> str | None:
    """Pick the first known domain tool from `selected_tools`."""
    for t in selected_tools:
        tid = t.lower() if isinstance(t, str) else str(t).lower()
        tid = tid.strip()
        if tid in _KNOWN_DOMAIN_TOOLS:
            return tid
    return None


def _pick_candidate(
    adata,
    obs_cols: list,
    expected_n_classes: int | None,
    tolerance: float,
) -> str | None:
    """Find a plausible domain-column candidate among obs columns.

    Strategy: prefer known generic names, then any column whose n_unique
    is close to `expected_n_classes`. Columns with >100 unique values or
    <2 unique values are never considered (not a domain label).
    """
    # Pass 1: explicit generic-name matches, scored by closeness
    generic_hits: list[tuple[float, str]] = []
    for name in _GENERIC_CANDIDATES:
        if name in obs_cols:
            score = _score_candidate(adata, name, expected_n_classes, tolerance)
            if score is not None:
                generic_hits.append((score, name))
    if generic_hits:
        generic_hits.sort()
        return generic_hits[0][1]

    # Pass 2: if expected_n_classes is known, search all obs cols for a
    # categorical column with a matching unique count
    if expected_n_classes is not None:
        any_hits: list[tuple[float, str]] = []
        for name in obs_cols:
            if any(name.endswith(s) for s in ("_domains", "_clusters")):
                continue  # already-named columns are not candidates
            score = _score_candidate(
                adata, name, expected_n_classes, tolerance
            )
            if score is not None:
                any_hits.append((score, name))
        if any_hits:
            any_hits.sort()
            return any_hits[0][1]

    return None


def _score_candidate(
    adata, name: str, expected_n_classes: int | None, tolerance: float
) -> float | None:
    """Lower score = better. Returns None to disqualify."""
    try:
        col = adata.obs[name]
    except KeyError:
        return None
    try:
        n_unique = int(col.nunique(dropna=True))
    except (TypeError, AttributeError):
        return None
    if n_unique < 2 or n_unique > 100:
        return None
    if expected_n_classes is None:
        # No ground-truth hint: just prefer smallest n_unique (tighter
        # partition is more likely a domain label than free text)
        return float(n_unique)
    target = int(expected_n_classes)
    rel = abs(n_unique - target) / max(1, target)
    if rel > tolerance:
        return None
    return rel
