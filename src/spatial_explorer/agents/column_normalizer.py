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

from spatial_explorer.agents.column_naming import AGENT_COLUMN_TOKENS


# Tools whose canonical domain column is `<tool>_domains`. Single source
# of truth lives in ``column_naming.AGENT_COLUMN_TOKENS``.
_KNOWN_DOMAIN_TOOLS = AGENT_COLUMN_TOKENS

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
_TOOL_SPECIFIC_CANDIDATES = {
    "banksy": ("banksy_labels",),
}
_FALLBACK_PATTERNS = (
    "spatial_leiden_{tool}_fallback",
    "_{tool}_fb_tmp",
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
        scale_name_attr = getattr(step, "scale_name", "") or ""
        tool_id, is_parallel = _resolve_tool_id(
            selected_tools, scale_name=scale_name_attr
        )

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
        pre = set(existing_columns) if existing_columns is not None else None

        def _eligible():
            return (
                [c for c in adata.obs.columns if c not in pre]
                if pre is not None
                else list(adata.obs.columns)
            )

        # Pass 0 — detect honest tool-tagged fallback/tmp columns. These
        # columns must NOT be promoted to ``<tool>_domains`` because that
        # would make a Leiden fallback look like the real upstream tool.
        # Leave them in place so downstream metrics can still evaluate the
        # fallback honestly by its actual name.
        fallback_seen: list[str] = []
        for t in sorted(_KNOWN_DOMAIN_TOOLS):
            for pat_tpl in _FALLBACK_PATTERNS:
                pat = pat_tpl.format(tool=t)
                if pat in _eligible():
                    fallback_seen.append(pat)
        if fallback_seen:
            print(
                f"  [ColumnNormalizer] kept honest fallback column(s): "
                f"{fallback_seen}"
            )

        # Parallel step: the step ran multiple tools, so the primary rename
        # (``domain_labels`` -> ``<tool>_domains``) is ambiguous. Any
        # remaining ambiguity is the analyst's responsibility.
        if is_parallel:
            print(
                f"  [ColumnNormalizer] parallel step detected "
                f"(scale='{scale_name_attr}'); primary rename skipped"
            )
            return None

        if tool_id is None:
            return None

        expected_name = f"{tool_id}_domains"
        if expected_name in adata.obs.columns:
            return None

        eligible = _eligible()

        # Guard: if the step already produced SOME OTHER tool's canonical
        # column (e.g. scale_name says GraphST, but selected_tools[0]
        # resolved to "banksy", and graphst_domains is already present),
        # don't hijack a fallback column to a foreign canonical name.
        # Skip rather than mislabel.
        foreign_canonical = [
            c for c in eligible
            if c != expected_name
            and any(c == f"{t}_domains" for t in _KNOWN_DOMAIN_TOOLS)
        ]
        if foreign_canonical:
            print(
                f"  [ColumnNormalizer] skipped: step produced "
                f"{foreign_canonical}; will not hijack to '{expected_name}'"
            )
            return None

        candidate = _pick_candidate(
            adata,
            eligible,
            tool_id=tool_id,
            expected_n_classes=expected_n_classes,
            tolerance=tolerance,
        )
        if candidate is None:
            return None

        if _is_honest_fallback(candidate, tool_id):
            print(
                f"  [ColumnNormalizer] skipped: obs['{candidate}'] is an "
                f"honest fallback for '{tool_id}', not '{expected_name}'"
            )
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


def _resolve_tool_id(
    selected_tools: Iterable, scale_name: str = ""
) -> tuple[str | None, bool]:
    """Resolve the primary tool for a step.

    Returns ``(tool_id, is_parallel)``. ``is_parallel`` is True when
    ``scale_name`` names two or more known tools (e.g. a BANKSY+Novae
    parallel-run step) — in that case the primary rename is ambiguous
    and the caller should abstain from the scale-name-derived rename.

    Priority when not parallel:
      1. Single known tool appearing in ``scale_name`` (planner writes
         "Spatial Domain Detection with GraphST" — more reliable than
         ``selected_tools`` which is sometimes the tool-suitability
         candidate pool rather than the chosen primary tool).
      2. First known tool in ``selected_tools``.
    """
    scale_lower = (scale_name or "").lower()
    tools_in_scale = [t for t in sorted(_KNOWN_DOMAIN_TOOLS) if t in scale_lower]
    if len(tools_in_scale) >= 2:
        return None, True
    if len(tools_in_scale) == 1:
        return tools_in_scale[0], False
    for t in selected_tools:
        tid = t.lower() if isinstance(t, str) else str(t).lower()
        tid = tid.strip()
        if tid in _KNOWN_DOMAIN_TOOLS:
            return tid, False
    return None, False


def _primary_tool_id(
    selected_tools: Iterable, scale_name: str = ""
) -> str | None:
    """Back-compat wrapper: returns tool_id without the parallel flag."""
    tid, _ = _resolve_tool_id(selected_tools, scale_name=scale_name)
    return tid


def _pick_candidate(
    adata,
    obs_cols: list,
    tool_id: str | None,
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
    for name in _TOOL_SPECIFIC_CANDIDATES.get(tool_id or "", ()):
        if name in obs_cols:
            score = _score_candidate(adata, name, expected_n_classes, tolerance)
            if score is not None:
                generic_hits.append((score, name))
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
            if _is_foreign_tool_specific_candidate(name, tool_id):
                continue
            score = _score_candidate(
                adata, name, expected_n_classes, tolerance
            )
            if score is not None:
                any_hits.append((score, name))
        if any_hits:
            any_hits.sort()
            return any_hits[0][1]

    return None


def _is_honest_fallback(column: str, tool_id: str | None = None) -> bool:
    low = (column or "").lower()
    if tool_id:
        tl = tool_id.lower()
        for pat_tpl in _FALLBACK_PATTERNS:
            if low == pat_tpl.format(tool=tl):
                return True
    return (
        (low.startswith("spatial_leiden_") and low.endswith("_fallback"))
        or low.endswith("_fb_tmp")
    )


def _is_foreign_tool_specific_candidate(
    column: str, tool_id: str | None = None
) -> bool:
    """True when ``column`` is an alias owned by a different tool."""
    low = (column or "").lower()
    current = (tool_id or "").lower()
    for owner, aliases in _TOOL_SPECIFIC_CANDIDATES.items():
        if low in aliases and owner != current:
            return True
    return False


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
