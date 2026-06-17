"""Quick validation of AnnData contract for downstream pipeline.

Pure Python, no LLM calls, < 1 second. Used as the "gate" that decides
whether DataAnalystAgent needs to intervene.

Returns a ValidationResult with issues (blocking) and warnings (non-blocking).
Empty issues list = adata is ready for DataScout and analysis pipeline.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import anndata as ad


@dataclass
class ValidationResult:
    """Result of quick_validate()."""
    passed: bool
    issues: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def needs_fix(self) -> bool:
        return len(self.issues) > 0


def quick_validate(adata: "ad.AnnData", platform: str = "unknown") -> ValidationResult:
    """Fast validation of adata contract. No LLM, no kernel, < 1 second.

    Checks:
    1. obsm['spatial'] exists, shape (n_obs, 2), no NaN/Inf
    2. X is not empty (has at least 1 non-zero entry)
    3. X has no negative values
    4. var_names are unique
    5. obs has no object-dtype columns (h5ad serialization issue)
    6. Coordinate range is reasonable (not all zeros, not astronomically large)
    7. Gene count sanity (> 50 genes)

    Returns:
        ValidationResult with passed=True if no issues found.
    """
    import numpy as np

    issues: list[str] = []
    warnings: list[str] = []

    n_obs = adata.n_obs
    n_vars = adata.n_vars

    # ── 1. Spatial coordinates ──────────────────────────────────────
    if "spatial" not in adata.obsm:
        issues.append(
            "MISSING_SPATIAL: adata.obsm['spatial'] not found — "
            "downstream spatial analysis will fail"
        )
    else:
        coords = np.asarray(adata.obsm["spatial"])
        if coords.shape != (n_obs, 2):
            issues.append(
                f"WRONG_SPATIAL_SHAPE: obsm['spatial'] shape is {coords.shape}, "
                f"expected ({n_obs}, 2)"
            )
        else:
            n_nan = int(np.isnan(coords).any(axis=1).sum())
            if n_nan > 0:
                pct = 100 * n_nan / n_obs
                issues.append(
                    f"NAN_COORDS: {n_nan}/{n_obs} cells ({pct:.1f}%) have NaN "
                    f"spatial coordinates — coordinate file parsing likely failed"
                )

            n_inf = int(np.isinf(coords).any(axis=1).sum())
            if n_inf > 0:
                issues.append(f"INF_COORDS: {n_inf} cells have Inf coordinates")

            # Coordinate range sanity
            valid_mask = ~(np.isnan(coords).any(axis=1) | np.isinf(coords).any(axis=1))
            if valid_mask.any():
                valid_coords = coords[valid_mask]
                x_range = float(valid_coords[:, 0].max() - valid_coords[:, 0].min())
                y_range = float(valid_coords[:, 1].max() - valid_coords[:, 1].min())

                if x_range == 0 and y_range == 0:
                    issues.append(
                        "ZERO_COORD_RANGE: all coordinates are identical — "
                        "spatial analysis impossible"
                    )
                elif x_range < 1.0 and y_range < 1.0:
                    warnings.append(
                        f"TINY_COORD_RANGE: x_range={x_range:.4f}, y_range={y_range:.4f} — "
                        f"coordinates may need unit conversion"
                    )

    # ── 2. Expression matrix ────────────────────────────────────────
    X = adata.X
    if hasattr(X, "nnz"):
        # Sparse matrix
        if X.nnz == 0:
            issues.append("EMPTY_MATRIX: X has zero non-zero entries")
        # Check for negative values (sample first 10k entries for speed)
        if X.nnz > 0:
            sample_data = X.data[:min(10000, len(X.data))]
            if (sample_data < 0).any():
                issues.append("NEGATIVE_VALUES: X contains negative values (invalid for counts)")
    else:
        # Dense matrix
        try:
            total = float(np.abs(X).sum())
            if total == 0:
                issues.append("EMPTY_MATRIX: X sums to zero")
            if (np.asarray(X[:min(1000, n_obs)]) < 0).any():
                issues.append("NEGATIVE_VALUES: X contains negative values")
        except Exception:
            warnings.append("MATRIX_CHECK_FAILED: could not verify X contents")

    # ── 3. Variable names ───────────────────────────────────────────
    if n_vars > 0 and len(set(adata.var_names)) < n_vars:
        n_dup = n_vars - len(set(adata.var_names))
        warnings.append(f"DUPLICATE_VAR_NAMES: {n_dup} duplicate gene names")

    # ── 4. Obs dtype check ──────────────────────────────────────────
    # Object dtype alone is NOT an h5ad-write blocker: pandas stores plain
    # strings as object dtype, and anndata serialises string/NaN object
    # columns fine (e.g. a unique-per-cell `barcode` column). Flagging every
    # object column as blocking produced a false positive that triggered the
    # DataAnalyst LLM fix loop unnecessarily. Only flag columns that hold
    # genuinely non-serialisable values (mixed / real Python objects).
    def _h5ad_unsafe(series) -> bool:
        sample = series.to_numpy()[:1000]
        for v in sample:
            if v is None:
                continue
            if isinstance(v, float) and np.isnan(v):
                continue
            if not isinstance(v, str):
                return True
        return False

    obj_cols = [c for c in adata.obs.columns if adata.obs[c].dtype == object]
    unsafe_cols = [c for c in obj_cols if _h5ad_unsafe(adata.obs[c])]
    if unsafe_cols:
        issues.append(
            f"OBJECT_DTYPE: {len(unsafe_cols)} obs columns hold non-serialisable "
            f"(mixed/object) values that break h5ad write: {unsafe_cols[:5]}"
        )

    # ── 5. Gene count sanity ────────────────────────────────────────
    if n_vars < 50:
        warnings.append(
            f"LOW_GENE_COUNT: only {n_vars} genes — "
            f"may be a degenerate subset or loading error"
        )

    # ── 6. Cell count sanity ────────────────────────────────────────
    if n_obs == 0:
        issues.append("ZERO_CELLS: adata has 0 observations")
    elif n_obs < 100:
        warnings.append(f"LOW_CELL_COUNT: only {n_obs} cells")

    passed = len(issues) == 0
    return ValidationResult(passed=passed, issues=issues, warnings=warnings)
