"""iSTBench-specific metric helpers for multi-slice evaluation."""
from __future__ import annotations

from typing import Any


_INVALID_GT_LABELS = frozenset({
    "",
    "nan",
    "na",
    "n/a",
    "none",
    "null",
    "unlabeled",
    "unassigned",
    "unknown",
})

_SCIB_COLUMN_ALIASES = {
    "dASW": ("Silhouette label", "dASW"),
    "dLISI": ("cLISI", "dLISI"),
    "ILL": ("Isolated labels", "ilF1", "ILL"),
    "bASW": ("Silhouette batch", "BRAS", "bASW"),
    "iLISI": ("iLISI",),
    "GC": ("Graph connectivity", "GC"),
}


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        import math

        parsed = float(value)
        if math.isnan(parsed):
            return None
        return parsed
    except (TypeError, ValueError):
        return None


def normalize_scib_integration_metric_row(row: Any) -> dict[str, Any]:
    """Normalize scib-metrics Benchmarker columns to iSTBench metric keys.

    iSTBench author scripts were written against an older scib-metrics API where
    batch ASW appeared as ``Silhouette batch``. scib-metrics 0.5.x exposes the
    same batch-removal ASW metric as ``BRAS``. Keep the source column so later
    reports do not silently conflate package-version-specific names.
    """
    out: dict[str, Any] = {}
    source_columns: dict[str, str] = {}
    for metric, aliases in _SCIB_COLUMN_ALIASES.items():
        out[metric] = None
        for alias in aliases:
            try:
                value = row[alias]
            except (KeyError, TypeError):
                continue
            parsed = _optional_float(value)
            if parsed is not None:
                out[metric] = parsed
                source_columns[metric] = alias
                break
    out["scib_source_columns"] = source_columns
    return out


def _valid_gt_mask(series: Any):
    import pandas as pd

    s = pd.Series(series)
    text = s.astype("string").str.strip().str.lower()
    return s.notna() & ~text.isin(_INVALID_GT_LABELS)


def _bool_indexer(mask: Any):
    import pandas as pd

    return pd.Series(mask).fillna(False).to_numpy(dtype=bool)


def _ari_nmi(gt: Any, pred: Any) -> dict[str, Any]:
    import pandas as pd
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

    gt_s = pd.Series(gt)
    pred_s = pd.Series(pred, index=gt_s.index)
    pred_text = pred_s.astype("string").str.strip().str.lower()
    mask = _valid_gt_mask(gt_s) & pred_s.notna() & ~pred_text.isin({"", "nan"})

    n = int(mask.sum())
    if n == 0:
        return {"ari": None, "nmi": None, "n_gt_evaluated": 0}

    return {
        "ari": round(float(adjusted_rand_score(
            gt_s[mask].astype(str), pred_s[mask].astype(str)
        )), 4),
        "nmi": round(float(normalized_mutual_info_score(
            gt_s[mask].astype(str), pred_s[mask].astype(str)
        )), 4),
        "n_gt_evaluated": n,
    }


def _scale_coords(coords):
    import numpy as np

    arr = np.asarray(coords, dtype=float)
    if arr.size == 0:
        return arr
    if arr.ndim != 2:
        raise ValueError("coords must be 2D")
    mean = arr.mean(axis=0)
    std = arr.std(axis=0, ddof=1)
    std = np.where((std == 0) | ~np.isfinite(std), 1.0, std)
    return (arr - mean) / std


def _chaos_score(coords, labels) -> tuple[float | None, int, int]:
    import numpy as np
    import pandas as pd
    from sklearn.neighbors import NearestNeighbors

    coords = np.asarray(coords, dtype=float)
    labels = pd.Series(labels).astype("string")
    mask = _bool_indexer(labels.notna())
    coords = coords[mask]
    labels = labels[mask].astype(str).to_numpy()

    n = int(coords.shape[0])
    if n <= 1:
        return None, 0, n

    scaled = _scale_coords(coords)
    total = 0.0
    for cluster in sorted(set(labels.tolist())):
        idx = np.where(labels == cluster)[0]
        if idx.size <= 1:
            continue
        cluster_coords = scaled[idx]
        if idx.size == 2:
            total += float(np.linalg.norm(cluster_coords[0] - cluster_coords[1]) * 2.0)
            continue
        nn = NearestNeighbors(n_neighbors=2).fit(cluster_coords)
        distances = nn.kneighbors(return_distance=True)[0][:, 1]
        total += float(distances.sum())
    return round(float(total / n), 6), 0, n


def _pas_score(coords, labels, k: int = 10) -> tuple[float | None, int, int]:
    import numpy as np
    import pandas as pd
    from sklearn.neighbors import NearestNeighbors

    coords = np.asarray(coords, dtype=float)
    labels = pd.Series(labels).astype("string")
    mask = _bool_indexer(labels.notna())
    coords = coords[mask]
    labels = labels[mask].astype(str).to_numpy()

    n = int(coords.shape[0])
    if n <= 1:
        return None, 0, n

    n_neighbors = min(k + 1, max(1, n - 1))
    indices = NearestNeighbors(n_neighbors=n_neighbors).fit(coords).kneighbors(
        return_distance=False
    )
    abnormal = 0
    evaluated = 0
    for i, row in enumerate(indices):
        neigh = row[row != i][:k]
        if len(neigh) == 0:
            continue
        evaluated += 1
        if int(np.sum(labels[neigh] != labels[i])) > (len(neigh) / 2):
            abnormal += 1
    if evaluated == 0:
        return None, 0, n
    return round(float(abnormal / evaluated), 6), abnormal, evaluated


def compute_istbench_metrics(
    adata,
    pred_col: str,
    *,
    gt_col: str = "original_domain",
    slice_col: str = "slices",
    spatial_key: str = "spatial",
    k: int = 10,
) -> dict[str, Any]:
    """Compute the official iSTBench-style multi-slice metrics.

    ARI/NMI are computed globally over valid GT rows.
    CHAOS and PAS are computed per slice and then averaged across slices,
    matching the official analysis scripts.
    """
    if pred_col not in adata.obs.columns:
        raise KeyError(f"{pred_col!r} not found in adata.obs")
    if gt_col not in adata.obs.columns:
        raise KeyError(f"{gt_col!r} not found in adata.obs")
    if slice_col not in adata.obs.columns:
        raise KeyError(f"{slice_col!r} not found in adata.obs")
    if spatial_key not in adata.obsm:
        raise KeyError(f"{spatial_key!r} not found in adata.obsm")

    out = _ari_nmi(adata.obs[gt_col], adata.obs[pred_col])
    coords = adata.obsm[spatial_key]
    slices = adata.obs[slice_col].astype("string")

    chaos_by_slice: dict[str, float | None] = {}
    pas_by_slice: dict[str, float | None] = {}
    chaos_values: list[float] = []
    pas_values: list[float] = []
    for slice_id in sorted(x for x in slices.dropna().unique().tolist()):
        mask = _bool_indexer(slices == slice_id)
        pred_slice = adata.obs[pred_col].iloc[mask]
        chaos, _, _ = _chaos_score(coords[mask], pred_slice)
        pas, _, _ = _pas_score(coords[mask], pred_slice, k=k)
        chaos_by_slice[str(slice_id)] = chaos
        pas_by_slice[str(slice_id)] = pas
        if chaos is not None:
            chaos_values.append(float(chaos))
        if pas is not None:
            pas_values.append(float(pas))

    out.update(
        {
            "chaos": round(float(sum(chaos_values) / len(chaos_values)), 6) if chaos_values else None,
            "chaos_by_slice": chaos_by_slice,
            "chaos_macro_by_slice": round(float(sum(chaos_values) / len(chaos_values)), 6) if chaos_values else None,
            "pas": round(float(sum(pas_values) / len(pas_values)), 6) if pas_values else None,
            "pas_by_slice": pas_by_slice,
            "pas_macro_by_slice": round(float(sum(pas_values) / len(pas_values)), 6) if pas_values else None,
            "pas_k": k,
            "slice_col": slice_col,
            "spatial_key": spatial_key,
            "n_slices": len(chaos_by_slice),
        }
    )
    return out


def compute_istbench_integration_metrics(
    adata,
    *,
    embedding_key: str,
    batch_key: str = "slices",
    label_key: str = "original_domain",
    n_jobs: int = 1,
    progress_bar: bool = False,
) -> dict[str, Any]:
    """Compute iSTBench integration metrics via scib-metrics Benchmarker.

    This optional scorer requires ``scib_metrics`` in the active Python
    environment. It intentionally returns a diagnostic metric payload and leaves
    claim-readiness decisions to the Agent runtime gate.
    """
    if embedding_key not in adata.obsm:
        raise KeyError(f"{embedding_key!r} not found in adata.obsm")
    if batch_key not in adata.obs.columns:
        raise KeyError(f"{batch_key!r} not found in adata.obs")
    if label_key not in adata.obs.columns:
        raise KeyError(f"{label_key!r} not found in adata.obs")

    import importlib.metadata
    import inspect

    from scib_metrics.benchmark import BatchCorrection, Benchmarker, BioConservation

    adata = adata.copy()
    adata.obs[batch_key] = adata.obs[batch_key].astype(str).astype("category")
    adata.obs[label_key] = adata.obs[label_key].astype(str).astype("category")

    batch_kwargs = {
        "ilisi_knn": True,
        "kbet_per_label": False,
        "graph_connectivity": True,
        "pcr_comparison": False,
    }
    batch_signature = inspect.signature(BatchCorrection)
    if "silhouette_batch" in batch_signature.parameters:
        batch_kwargs["silhouette_batch"] = True
    else:
        batch_kwargs["bras"] = True

    benchmarker = Benchmarker(
        adata,
        batch_key=batch_key,
        label_key=label_key,
        bio_conservation_metrics=BioConservation(
            isolated_labels=True,
            nmi_ari_cluster_labels_leiden=False,
            nmi_ari_cluster_labels_kmeans=False,
            silhouette_label=True,
            clisi_knn=True,
        ),
        batch_correction_metrics=BatchCorrection(**batch_kwargs),
        embedding_obsm_keys=[embedding_key],
        n_jobs=n_jobs,
        progress_bar=progress_bar,
    )
    benchmarker.benchmark()
    results = benchmarker.get_results(min_max_scale=False)
    row = results.loc[embedding_key]
    normalized = normalize_scib_integration_metric_row(row)
    try:
        scib_metrics_version = importlib.metadata.version("scib-metrics")
    except importlib.metadata.PackageNotFoundError:
        scib_metrics_version = "unknown"
    normalized.update(
        {
            "schema_version": "istbench_integration_metrics.v1",
            "metric_family": "scib_metrics_benchmarker",
            "embedding_key": embedding_key,
            "batch_key": batch_key,
            "label_key": label_key,
            "n_obs": int(adata.n_obs),
            "n_vars": int(adata.n_vars),
            "n_jobs": int(n_jobs),
            "scib_metrics_version": scib_metrics_version,
            "scib_result_columns": [str(column) for column in results.columns],
        }
    )
    normalized["metrics"] = {
        key: normalized.get(key)
        for key in ("dASW", "dLISI", "ILL", "bASW", "iLISI", "GC")
    }
    return normalized
