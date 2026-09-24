"""Deconvolution adapters for bounded Core5 contract trials."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from spatial_explorer.unpacked_paths import resolve_unpacked_rel
from spatial_explorer.resources import tool_source


DECONVOLUTION_RESULT_SCHEMA_VERSION = "deconvolution_result.v1"
DEFAULT_BC_SPATIAL_H5AD = Path(resolve_unpacked_rel("data/derived/unpacked_benchmarks/BenchmarkST/021_BenchmarkST_data_cd7895abe0/"
    "data/visium_human_breast_cancer/human_bc_spatial_CID4290.h5ad"))
DEFAULT_BC_SCRNA_H5AD = Path(resolve_unpacked_rel("data/derived/unpacked_benchmarks/BenchmarkST/021_BenchmarkST_data_cd7895abe0/"
    "data/visium_human_breast_cancer/human_bc_scrna.h5ad"))
DEFAULT_STRIDE_SOURCE_ROOT = tool_source("deconvolution/STRIDE-main/STRIDE-main/src")
DEFAULT_STEREOSCOPE_SOURCE_ROOT = tool_source(
    "deconvolution/stereoscope-master/stereoscope-master"
)
DEFAULT_SPICEMIX_SOURCE_ROOT = tool_source(
    "deconvolution/SpiceMix-master/SpiceMix-master/SpiceMix"
)
DEFAULT_DSTG_SOURCE_ROOT = tool_source("deconvolution/DSTG-main/DSTG-main/DSTG")
DEFAULT_SD2_SOURCE_ROOT = tool_source("deconvolution/SD2-main/SD2-main")
DEFAULT_BERGLUND_SOURCE_ROOT = tool_source(
    "deconvolution/std-poisson-master/std-poisson-master"
)
# Built by scripts/build_berglund_std.sh next to the vendored source, with its
# non-system shared libraries bundled under install/lib (RUNPATH $ORIGIN/../lib).
DEFAULT_BERGLUND_BINARY = tool_source("deconvolution/std-poisson-master/install/bin/std")
_LEGACY_BERGLUND_BINARY = Path(
    "outputs/core7_realdata_rerun_20260608_build/std_poisson_release/src/std"
)


def _berglund_binary() -> Path:
    env = os.environ.get("SPATIAL_EXPLORER_BERGLUND_STD_BINARY")
    if env:
        return Path(env)
    if not DEFAULT_BERGLUND_BINARY.exists() and _LEGACY_BERGLUND_BINARY.exists():
        return _LEGACY_BERGLUND_BINARY
    return DEFAULT_BERGLUND_BINARY


def _dense_matrix(x: Any) -> np.ndarray:
    return x.toarray() if hasattr(x, "toarray") else np.asarray(x)


def _write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _row_normalize_composition(frame: pd.DataFrame) -> pd.DataFrame:
    values = frame.astype(float).clip(lower=0.0)
    row_sums = values.sum(axis=1)
    nonzero = row_sums > 0
    normalized = values.copy()
    normalized.loc[nonzero] = normalized.loc[nonzero].div(row_sums.loc[nonzero], axis=0)
    return normalized


def _normalize_with_unassigned(frame: pd.DataFrame) -> pd.DataFrame:
    numeric = frame.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    normalized = _row_normalize_composition(numeric)
    zero_rows = normalized.sum(axis=1) <= 0
    if bool(zero_rows.any()):
        if "unassigned" not in normalized.columns:
            normalized["unassigned"] = 0.0
        normalized.loc[zero_rows, "unassigned"] = 1.0
    return normalized


def _write_deconvolution_contract(
    *,
    tool: str,
    mode: str,
    matrix: pd.DataFrame,
    out_dir: Path,
    spatial_dataset: Path | str,
    reference_dataset: Path | str | None,
    label_column: str | None,
    n_genes: int | None,
    warnings: list[str],
    extra_payload: dict[str, Any] | None = None,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_numeric = matrix.apply(pd.to_numeric, errors="coerce")
    raw_values = raw_numeric.to_numpy(dtype=float, na_value=np.nan)
    nonfinite_entry_count = int((~np.isfinite(raw_values)).sum())
    negative_entry_count = int((raw_numeric.replace([np.inf, -np.inf], np.nan).fillna(0.0) < 0).sum().sum())
    normalized = _normalize_with_unassigned(raw_numeric)
    normalized.index = normalized.index.astype(str)
    normalized.columns = normalized.columns.astype(str)
    csv_path = out_dir / "deconvolution_result.v1.csv"
    json_path = out_dir / "deconvolution_result.v1.json"
    normalized.to_csv(csv_path)
    row_sums = normalized.sum(axis=1)
    payload: dict[str, Any] = {
        "schema_version": DECONVOLUTION_RESULT_SCHEMA_VERSION,
        "tool": tool,
        "spatial_dataset": Path(spatial_dataset).as_posix() if isinstance(spatial_dataset, Path) else spatial_dataset,
        "reference_dataset": (
            Path(reference_dataset).as_posix() if isinstance(reference_dataset, Path) else reference_dataset
        ),
        "mode": mode,
        "label_column": label_column,
        "matrix_orientation": "spots_by_cell_types",
        "n_reference_items": int(normalized.shape[1]),
        "n_spots": int(normalized.shape[0]),
        "n_cell_types": int(normalized.shape[1]),
        "cell_type_names": [str(col) for col in normalized.columns],
        "n_genes": int(n_genes) if n_genes is not None else None,
        "output_csv": csv_path.as_posix(),
        "row_sum_min": float(row_sums.min()),
        "row_sum_median": float(row_sums.median()),
        "row_sum_max": float(row_sums.max()),
        "negative_entry_count": negative_entry_count,
        "nonfinite_entry_count": nonfinite_entry_count,
        "warnings": list(warnings),
    }
    if bool((normalized.sum(axis=1) <= 0).any()):
        payload["warnings"].append("zero-composition rows were assigned to explicit unassigned column")
    if nonfinite_entry_count:
        payload["warnings"].append(f"replaced {nonfinite_entry_count} non-finite entries with zero before normalization")
    if negative_entry_count:
        payload["warnings"].append(f"clipped {negative_entry_count} negative entries to zero before normalization")
    if extra_payload:
        payload.update(extra_payload)
    return _write_json(json_path, payload)


def _select_common_bounded_spatial_reference(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path,
    label_column: str,
    max_spots: int,
    max_reference_cells: int,
    max_genes: int,
    seed: int,
) -> tuple[Any, Any]:
    import anndata as ad

    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()
    reference = _filter_positive_expression_axes(reference)
    spatial = spatial[:, reference.var_names].copy()
    spatial = _filter_positive_expression_axes(spatial)
    reference = reference[:, spatial.var_names].copy()

    rng = np.random.default_rng(seed)
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        labels = reference.obs[label_column].astype(str).to_numpy()
        selected: list[int] = []
        per_type_min = int(os.environ.get("SPATIAL_EXPLORER_DECONV_ORIGINAL_MIN_CELLS_PER_TYPE", "2"))
        for label in sorted(set(labels)):
            label_idx = np.flatnonzero(labels == label)
            take = min(per_type_min, len(label_idx))
            selected.extend(rng.choice(label_idx, size=take, replace=False).tolist())
        selected_set = set(selected)
        remaining = np.array([idx for idx in range(reference.n_obs) if idx not in selected_set])
        n_remaining = max_reference_cells - len(selected)
        if n_remaining > 0 and len(remaining) > 0:
            selected.extend(rng.choice(remaining, size=min(n_remaining, len(remaining)), replace=False).tolist())
        keep = np.sort(np.array(selected, dtype=int))
        reference = reference[keep, :].copy()
    if max_spots > 0 and spatial.n_obs > max_spots:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spots, replace=False))
        spatial = spatial[keep, :].copy()
    reference = _filter_positive_expression_axes(reference)
    spatial = spatial[:, reference.var_names].copy()
    spatial = _filter_positive_expression_axes(spatial)
    reference = reference[:, spatial.var_names].copy()
    return spatial, reference


def _filter_positive_expression_axes(adata: Any) -> Any:
    selected = adata.copy()
    x = _dense_matrix(selected.X)
    obs_keep = np.asarray(x.sum(axis=1)).ravel() > 0
    var_keep = np.asarray(x.sum(axis=0)).ravel() > 0
    if obs_keep.sum() == 0:
        raise ValueError("all observations have zero total expression after filtering")
    if var_keep.sum() == 0:
        raise ValueError("all genes have zero total expression after filtering")
    if obs_keep.sum() < selected.n_obs or var_keep.sum() < selected.n_vars:
        selected = selected[obs_keep, var_keep].copy()
    return selected


def run_retained_prediction_deconvolution_adapter(
    *,
    tool: str,
    prediction_csv: Path,
    out_dir: Path,
    spatial_dataset_label: str = "retained_prediction",
) -> Path:
    """Normalize a retained prediction CSV into the deconvolution_result.v1 contract."""
    tool_id = str(tool).strip().lower().replace("-", "_")
    if not tool_id:
        raise ValueError("retained deconvolution prediction tool id is required")
    if not prediction_csv.exists():
        raise FileNotFoundError(f"retained deconvolution prediction CSV not found: {prediction_csv}")

    out_dir.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(prediction_csv, index_col=0)
    if raw.empty:
        raise ValueError(f"retained deconvolution prediction CSV is empty: {prediction_csv}")
    numeric = raw.apply(pd.to_numeric, errors="coerce")
    nonfinite_entry_count = int((~np.isfinite(numeric.to_numpy(dtype=float, na_value=np.nan))).sum())
    numeric = numeric.replace([np.inf, -np.inf], np.nan).fillna(0.0)
    negative_entry_count = int((numeric < 0).sum().sum())
    matrix = _normalize_with_unassigned(numeric)
    matrix.index = matrix.index.astype(str)
    matrix.columns = matrix.columns.astype(str)

    csv_path = out_dir / "deconvolution_result.v1.csv"
    json_path = out_dir / "deconvolution_result.v1.json"
    matrix.to_csv(csv_path)
    row_sums = matrix.sum(axis=1)
    warnings = [
        "retained prediction CSV route: validates and normalizes an existing prediction table; does not execute the original algorithm",
        "output matrix is normalized spot-by-cell-type proportions",
        "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
    ]
    if nonfinite_entry_count:
        warnings.append(f"replaced {nonfinite_entry_count} non-finite retained prediction entries with zero before normalization")
    if negative_entry_count:
        warnings.append(f"clipped {negative_entry_count} negative retained prediction entries to zero before normalization")
    payload = {
        "schema_version": DECONVOLUTION_RESULT_SCHEMA_VERSION,
        "tool": tool_id,
        "spatial_dataset": spatial_dataset_label,
        "reference_dataset": None,
        "mode": "retained_prediction_contract",
        "label_column": None,
        "matrix_orientation": "spots_by_cell_types",
        "n_reference_items": int(matrix.shape[1]),
        "n_spots": int(matrix.shape[0]),
        "n_cell_types": int(matrix.shape[1]),
        "cell_type_names": [str(col) for col in matrix.columns],
        "n_genes": None,
        "source_prediction_csv": prediction_csv.as_posix(),
        "output_csv": csv_path.as_posix(),
        "row_sum_min": float(row_sums.min()),
        "row_sum_median": float(row_sums.median()),
        "row_sum_max": float(row_sums.max()),
        "negative_entry_count": negative_entry_count,
        "nonfinite_entry_count": nonfinite_entry_count,
        "warnings": warnings,
    }
    return _write_json(json_path, payload)


def _format_tangram_composition_matrix(mapped: Any, label_column: str | None) -> pd.DataFrame:
    """Convert Tangram's cluster/cell-to-spot mapping into spot-by-cell-type proportions."""
    mapping = pd.DataFrame(
        _dense_matrix(mapped.X),
        index=mapped.obs_names.astype(str),
        columns=mapped.var_names.astype(str),
    )
    composition = mapping.T
    if label_column and label_column in mapped.obs:
        labels = mapped.obs[label_column].astype(str).to_list()
        if len(labels) == mapping.shape[0]:
            composition.columns = labels
            composition = composition.T.groupby(level=0, sort=True).sum().T
    composition.index.name = "spot"
    return _row_normalize_composition(composition)


def run_destvi_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 600,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    condscvi_epochs: int | None = None,
    destvi_epochs: int | None = None,
    seed: int = 13,
) -> Path:
    """Run bounded scvi-tools DestVI deconvolution and write deconvolution_result.v1."""
    import anndata as ad
    import scvi
    import torch
    from scvi.model import CondSCVI, DestVI

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(seed)
    min_cells_per_type = int(os.environ.get("SPATIAL_EXPLORER_DECONV_DESTVI_MIN_CELLS_PER_TYPE", "2"))
    label_values = reference.obs[label_column].astype(str)
    label_counts = label_values.value_counts()
    eligible_labels = set(label_counts[label_counts >= min_cells_per_type].index.astype(str))
    reference = reference[label_values.isin(eligible_labels).to_numpy(), :].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no cell types meeting DestVI min_cells_per_type")
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        labels = reference.obs[label_column].astype(str).to_numpy()
        selected: list[int] = []
        for label in sorted(set(labels)):
            label_idx = np.flatnonzero(labels == label)
            take = min(min_cells_per_type, len(label_idx))
            selected.extend(rng.choice(label_idx, size=take, replace=False).tolist())
        selected_set = set(selected)
        remaining = np.array([idx for idx in range(reference.n_obs) if idx not in selected_set])
        n_remaining = max_reference_cells - len(selected)
        if n_remaining > 0 and len(remaining) > 0:
            selected.extend(rng.choice(remaining, size=min(n_remaining, len(remaining)), replace=False).tolist())
        keep = np.sort(np.array(selected, dtype=int))
        reference = reference[keep, :].copy()
    if max_spots > 0 and spatial.n_obs > max_spots:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spots, replace=False))
        spatial = spatial[keep, :].copy()

    label_key = "_spatial_explorer_destvi_label"
    reference.obs[label_key] = pd.Categorical(reference.obs[label_column].astype(str))
    scvi.settings.seed = int(seed)
    torch.set_float32_matmul_precision(os.environ.get("SPATIAL_EXPLORER_DECONV_DESTVI_MATMUL_PRECISION", "medium"))

    CondSCVI.setup_anndata(reference, labels_key=label_key)
    condscvi_model = CondSCVI(
        reference,
        n_hidden=int(os.environ.get("SPATIAL_EXPLORER_DECONV_DESTVI_N_HIDDEN", "64")),
        n_latent=int(os.environ.get("SPATIAL_EXPLORER_DECONV_DESTVI_N_LATENT", "5")),
        n_layers=int(os.environ.get("SPATIAL_EXPLORER_DECONV_DESTVI_N_LAYERS", "1")),
        prior=os.environ.get("SPATIAL_EXPLORER_DECONV_DESTVI_PRIOR", "mog"),
    )
    accelerator = os.environ.get("SPATIAL_EXPLORER_DECONV_DESTVI_ACCELERATOR", "cpu")
    devices = os.environ.get("SPATIAL_EXPLORER_DECONV_DESTVI_DEVICES", "1")
    batch_size = int(os.environ.get("SPATIAL_EXPLORER_DECONV_DESTVI_BATCH_SIZE", "128"))
    condscvi_epochs = int(
        condscvi_epochs
        if condscvi_epochs is not None
        else os.environ.get("SPATIAL_EXPLORER_DECONV_CONDSCVI_EPOCHS", "20")
    )
    destvi_epochs = int(
        destvi_epochs
        if destvi_epochs is not None
        else os.environ.get("SPATIAL_EXPLORER_DECONV_DESTVI_EPOCHS", "20")
    )
    condscvi_model.train(
        max_epochs=condscvi_epochs,
        accelerator=accelerator,
        devices=devices,
        batch_size=batch_size,
        train_size=1.0,
        validation_size=None,
        enable_progress_bar=False,
        logger=False,
    )

    DestVI.setup_anndata(spatial)
    destvi_model = DestVI.from_rna_model(spatial, condscvi_model)
    destvi_model.train(
        max_epochs=destvi_epochs,
        accelerator=accelerator,
        devices=devices,
        batch_size=batch_size,
        train_size=1.0,
        validation_size=None,
        n_epochs_kl_warmup=max(1, min(200, destvi_epochs)),
        enable_progress_bar=False,
        logger=False,
    )
    proportions = destvi_model.get_proportions(normalize=True)
    if not isinstance(proportions, pd.DataFrame):
        proportions = pd.DataFrame(proportions, index=spatial.obs_names.astype(str))
    proportions.index = spatial.obs_names.astype(str)
    proportions.columns = proportions.columns.astype(str)
    matrix = _normalize_with_unassigned(proportions)
    csv_path = out_dir / "deconvolution_result.v1.csv"
    json_path = out_dir / "deconvolution_result.v1.json"
    matrix.to_csv(csv_path)
    zero_rows = _row_normalize_composition(proportions).sum(axis=1) <= 0
    warnings = [
        f"bounded DestVI deconvolution trial: max_spots={max_spots}, "
        f"max_reference_cells={max_reference_cells}, max_genes={max_genes}, "
        f"condscvi_epochs={condscvi_epochs}, destvi_epochs={destvi_epochs}",
        "output matrix is normalized spot-by-cell-type proportions",
        "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
    ]
    if bool(zero_rows.any()):
        warnings.append(f"assigned {int(zero_rows.sum())} zero-composition DestVI rows to explicit unassigned column")
    payload = {
        "schema_version": DECONVOLUTION_RESULT_SCHEMA_VERSION,
        "tool": "destvi",
        "spatial_dataset": spatial_h5ad.as_posix(),
        "reference_dataset": reference_h5ad.as_posix(),
        "mode": "scvi_destvi",
        "label_column": label_column,
        "matrix_orientation": "spots_by_cell_types",
        "n_reference_items": int(matrix.shape[1]),
        "n_spots": int(matrix.shape[0]),
        "n_cell_types": int(matrix.shape[1]),
        "cell_type_names": [str(col) for col in matrix.columns],
        "n_genes": int(spatial.n_vars),
        "scvi_version": str(getattr(scvi, "__version__", "unknown")),
        "output_csv": csv_path.as_posix(),
        "warnings": warnings,
    }
    return _write_json(json_path, payload)


def _strip_cell2location_prefixes(columns: pd.Index) -> list[str]:
    cleaned = []
    prefixes = [
        "means_per_cluster_mu_fg_",
        "q05_cell_abundance_w_sf_",
        "q05cell_abundance_w_sf_",
        "means_cell_abundance_w_sf_",
        "meanscell_abundance_w_sf_",
        "cell_abundance_w_sf_",
        "cell_abundance_",
    ]
    for column in columns.astype(str):
        value = str(column)
        for prefix in prefixes:
            if value.startswith(prefix):
                value = value[len(prefix) :]
                break
        cleaned.append(value)
    return cleaned


def _export_reference_signature(regression_model: Any, reference: Any, *, num_samples: int, batch_size: int):
    """Posterior-mean cell-type signatures of a trained cell2location RegressionModel.

    Only the posterior means are used downstream, so only means are summarised. The default summary
    also computes std / q05 / q95 over the (num_samples x cell types x genes) sample array; np.quantile
    copies that whole array, which on a 128-type, 10,000-cell reference with 1000 samples drove a single
    run past 24 GB. The samples drawn are the same, so the means are identical.
    """
    reference = regression_model.export_posterior(
        reference,
        add_to_varm=["means"],
        sample_kwargs={
            "num_samples": num_samples,
            "batch_size": batch_size,
            "summary_fun": {"post_sample_means": np.mean},
        },
    )
    signature = reference.varm.get("means_per_cluster_mu_fg")
    if signature is None:
        raise ValueError("cell2location RegressionModel did not export means_per_cluster_mu_fg")
    if not isinstance(signature, pd.DataFrame):
        signature = pd.DataFrame(signature, index=reference.var_names.astype(str))
    signature = signature.loc[reference.var_names.astype(str)].copy()
    signature.columns = _strip_cell2location_prefixes(pd.Index(signature.columns))
    return reference, signature


def run_cell2location_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 600,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    regression_epochs: int | None = None,
    cell2location_epochs: int | None = None,
    seed: int = 13,
) -> Path:
    """Run bounded cell2location deconvolution and write deconvolution_result.v1."""
    import anndata as ad
    import cell2location
    from cell2location.models import Cell2location, RegressionModel

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    if os.environ.get("SPATIAL_EXPLORER_DECONV_CELL2LOCATION_GENE_FILTER", "hvg").lower() == "cell2location":
        # SpatialBenchmarking's Cell2location_pipeline.py: sc.pp.filter_genes(min_cells=1), then
        # cell2location's filter_genes(cell_count_cutoff=5, cell_percentage_cutoff2=0.03, nonz_mean_cutoff=1.12)
        from cell2location.utils.filtering import filter_genes

        reference = reference[:, np.asarray((_dense_matrix(reference.X) > 0).sum(axis=0)).ravel() >= 1].copy()
        selected = filter_genes(reference, cell_count_cutoff=5, cell_percentage_cutoff2=0.03, nonz_mean_cutoff=1.12)
        reference = reference[:, selected].copy()
    else:
        reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(seed)
    min_cells_per_type = int(os.environ.get("SPATIAL_EXPLORER_DECONV_CELL2LOCATION_MIN_CELLS_PER_TYPE", "2"))
    label_values = reference.obs[label_column].astype(str)
    label_counts = label_values.value_counts()
    eligible_labels = set(label_counts[label_counts >= min_cells_per_type].index.astype(str))
    reference = reference[label_values.isin(eligible_labels).to_numpy(), :].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no cell types meeting cell2location min_cells_per_type")
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        labels = reference.obs[label_column].astype(str).to_numpy()
        selected: list[int] = []
        for label in sorted(set(labels)):
            label_idx = np.flatnonzero(labels == label)
            take = min(min_cells_per_type, len(label_idx))
            selected.extend(rng.choice(label_idx, size=take, replace=False).tolist())
        selected_set = set(selected)
        remaining = np.array([idx for idx in range(reference.n_obs) if idx not in selected_set])
        n_remaining = max_reference_cells - len(selected)
        if n_remaining > 0 and len(remaining) > 0:
            selected.extend(rng.choice(remaining, size=min(n_remaining, len(remaining)), replace=False).tolist())
        keep = np.sort(np.array(selected, dtype=int))
        reference = reference[keep, :].copy()
    if max_spots > 0 and spatial.n_obs > max_spots:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spots, replace=False))
        spatial = spatial[keep, :].copy()

    label_key = "_spatial_explorer_cell2location_label"
    reference.obs[label_key] = pd.Categorical(reference.obs[label_column].astype(str))
    regression_epochs = int(
        regression_epochs
        if regression_epochs is not None
        else os.environ.get("SPATIAL_EXPLORER_DECONV_CELL2LOCATION_REGRESSION_EPOCHS", "20")
    )
    cell2location_epochs = int(
        cell2location_epochs
        if cell2location_epochs is not None
        else os.environ.get("SPATIAL_EXPLORER_DECONV_CELL2LOCATION_EPOCHS", "40")
    )
    accelerator = os.environ.get("SPATIAL_EXPLORER_DECONV_CELL2LOCATION_ACCELERATOR", "cpu")
    batch_size = int(os.environ.get("SPATIAL_EXPLORER_DECONV_CELL2LOCATION_BATCH_SIZE", "128"))
    sample_count = int(os.environ.get("SPATIAL_EXPLORER_DECONV_CELL2LOCATION_POSTERIOR_SAMPLES", "32"))

    RegressionModel.setup_anndata(reference, labels_key=label_key)
    regression_model = RegressionModel(reference)
    regression_model.train(
        max_epochs=regression_epochs,
        batch_size=min(batch_size, max(1, reference.n_obs)),
        train_size=1.0,
        accelerator=accelerator,
        enable_progress_bar=False,
        logger=False,
    )
    reference, signature = _export_reference_signature(
        regression_model, reference, num_samples=sample_count,
        batch_size=min(batch_size, max(1, reference.n_obs)),
    )

    Cell2location.setup_anndata(spatial)
    model = Cell2location(
        spatial,
        cell_state_df=signature,
        N_cells_per_location=float(os.environ.get("SPATIAL_EXPLORER_DECONV_CELL2LOCATION_N_CELLS_PER_LOCATION", "8")),
        detection_alpha=float(os.environ.get("SPATIAL_EXPLORER_DECONV_CELL2LOCATION_DETECTION_ALPHA", "20")),
    )
    # The spatial model is not amortised: every location has its own abundance variables, and
    # cell2location trains them on the full data (batch_size=None, as its tutorial and
    # SpatialBenchmarking do). Minibatches left them at their prior -- near-constant
    # proportions across spots (per-type std 0.003 on SB dataset3 vs 0.11-0.24 full-data).
    spatial_batch = os.environ.get("SPATIAL_EXPLORER_DECONV_CELL2LOCATION_SPATIAL_BATCH_SIZE", "").strip()
    model.train(
        max_epochs=cell2location_epochs,
        batch_size=int(spatial_batch) if spatial_batch else None,
        train_size=1.0,
        accelerator=accelerator,
        enable_progress_bar=False,
        logger=False,
    )
    spatial = model.export_posterior(
        spatial,
        sample_kwargs={
            "num_samples": sample_count,
            "batch_size": min(batch_size, max(1, spatial.n_obs)),
        },
    )
    abundance_source = "q05_cell_abundance_w_sf"
    abundance = spatial.obsm.get(abundance_source)
    if abundance is None:
        abundance_source = "means_cell_abundance_w_sf"
        abundance = spatial.obsm.get(abundance_source)
    if abundance is None:
        raise ValueError("cell2location did not export q05/means cell abundance to obsm")
    if not isinstance(abundance, pd.DataFrame):
        abundance = pd.DataFrame(abundance, index=spatial.obs_names.astype(str), columns=signature.columns)
    abundance.index = spatial.obs_names.astype(str)
    abundance.columns = _strip_cell2location_prefixes(pd.Index(abundance.columns))
    abundance = abundance.astype(float).clip(lower=0.0)

    raw_csv_path = out_dir / "cell2location_abundance_raw.v1.csv"
    abundance.to_csv(raw_csv_path)
    matrix = _normalize_with_unassigned(abundance)
    csv_path = out_dir / "deconvolution_result.v1.csv"
    json_path = out_dir / "deconvolution_result.v1.json"
    matrix.to_csv(csv_path)
    zero_rows = _row_normalize_composition(abundance).sum(axis=1) <= 0
    warnings = [
        f"bounded cell2location deconvolution trial: max_spots={max_spots}, "
        f"max_reference_cells={max_reference_cells}, max_genes={max_genes}, "
        f"regression_epochs={regression_epochs}, cell2location_epochs={cell2location_epochs}",
        "output contract CSV is row-normalized spot-by-cell-type proportions; raw posterior abundance is stored separately",
        "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
    ]
    if bool(zero_rows.any()):
        warnings.append(
            f"assigned {int(zero_rows.sum())} zero-composition cell2location rows to explicit unassigned column"
        )
    payload = {
        "schema_version": DECONVOLUTION_RESULT_SCHEMA_VERSION,
        "tool": "cell2location",
        "spatial_dataset": spatial_h5ad.as_posix(),
        "reference_dataset": reference_h5ad.as_posix(),
        "mode": "cell2location_regression_abundance",
        "label_column": label_column,
        "matrix_orientation": "spots_by_cell_types",
        "n_reference_items": int(matrix.shape[1]),
        "n_spots": int(matrix.shape[0]),
        "n_cell_types": int(matrix.shape[1]),
        "cell_type_names": [str(col) for col in matrix.columns],
        "n_genes": int(spatial.n_vars),
        "cell2location_version": str(getattr(cell2location, "__version__", "unknown")),
        "abundance_source": abundance_source,
        "raw_abundance_csv": raw_csv_path.as_posix(),
        "output_csv": csv_path.as_posix(),
        "warnings": warnings,
    }
    return _write_json(json_path, payload)


def _select_hvg(adata: Any, max_genes: int) -> Any:
    selected = adata.copy()
    x = _dense_matrix(selected.X)
    expressed = np.asarray(x.sum(axis=0)).ravel() > 0
    if expressed.sum() < len(expressed):
        selected = selected[:, expressed].copy()
        x = _dense_matrix(selected.X)
    if max_genes <= 0:
        return selected
    if selected.n_vars <= max_genes:
        return selected
    variances = np.asarray(x.var(axis=0)).ravel()
    keep = np.sort(np.argsort(variances)[::-1][:max_genes])
    return selected[:, keep].copy()


def _gini_coefficient(values: Any) -> float:
    """Gini coefficient of a non-negative vector (0 = uniform, ->1 = concentrated).

    Used per gene over its per-cell-type mean expression: a gene concentrated in a few
    cell types (high Gini) is a specific marker; a ubiquitous gene (low Gini) is not.
    """
    v = np.asarray(values, dtype=float).ravel()
    v = v[np.isfinite(v)]
    if v.size == 0:
        return 0.0
    v = np.where(v < 0, 0.0, v)
    total = float(v.sum())
    if total <= 0:
        return 0.0
    v_sorted = np.sort(v)
    n = v.size
    idx = np.arange(1, n + 1)
    gini = (2.0 * float(np.sum(idx * v_sorted)) / (n * total)) - (n + 1.0) / n
    return float(max(0.0, gini))


def select_gini_markers(
    expr: Any,
    labels: Any,
    top_n_per_type: int = 50,
    min_markers: int = 10,
) -> list[int]:
    """Select cell-type-specific marker gene indices via the Gini criterion (Giotto
    SpatialDWLS protocol), as a sharper alternative to all variance-selected HVGs.

    ``expr`` is cells x genes (raw or normalized, non-negative; dense or scipy sparse).
    Cells are library-size normalized + log1p so sequencing depth does not dominate the
    per-cell-type means; each gene's Gini across those means measures specificity; the
    per-type top-``top_n_per_type`` specific genes are unioned. Returns SORTED unique
    indices. Falls back to ALL genes when fewer than ``min_markers`` qualify or
    specificity is undefined (<2 cell types), so the downstream R signature is never
    starved below its ``min_shared_genes`` floor.
    """
    X = _dense_matrix(expr).astype(float)
    X[~np.isfinite(X)] = 0.0
    X = np.where(X < 0, 0.0, X)
    n_genes = int(X.shape[1])
    lab = np.asarray([str(x) for x in np.asarray(labels).ravel()])
    if n_genes == 0 or X.shape[0] != lab.shape[0]:
        return list(range(n_genes))
    types = sorted(set(lab.tolist()))
    if len(types) < 2:
        return list(range(n_genes))  # specificity is undefined with a single cell type
    lib = X.sum(axis=1, keepdims=True)
    lib[lib <= 0] = 1.0
    x_norm = np.log1p(X / lib * 1e4)
    means = np.vstack([x_norm[lab == t].mean(axis=0) for t in types])  # n_types x n_genes
    gini = np.array([_gini_coefficient(means[:, g]) for g in range(n_genes)])
    markers: set[int] = set()
    top_n = max(int(top_n_per_type), 1)
    for ti in range(len(types)):
        score = means[ti] * gini
        eligible = np.flatnonzero((means[ti] > 0) & (gini > 0))  # expressed here AND specific
        if eligible.size == 0:
            continue
        order = eligible[np.argsort(-score[eligible], kind="mergesort")]
        markers.update(int(g) for g in order[:top_n])
    if len(markers) < int(min_markers):
        return list(range(n_genes))
    return sorted(markers)


def _adata_to_expression_csv(adata: Any, path: Path) -> Path:
    matrix = pd.DataFrame(
        _dense_matrix(adata.X).T,
        index=adata.var_names.astype(str),
        columns=adata.obs_names.astype(str),
    )
    matrix.index.name = "gene"
    path.parent.mkdir(parents=True, exist_ok=True)
    matrix.to_csv(path)
    return path


def _adata_to_expression_tsv(adata: Any, path: Path) -> Path:
    matrix = pd.DataFrame(
        _dense_matrix(adata.X).T,
        index=adata.var_names.astype(str),
        columns=adata.obs_names.astype(str),
    )
    matrix.index.name = "gene"
    path.parent.mkdir(parents=True, exist_ok=True)
    matrix.to_csv(path, sep="\t")
    return path


def _adata_to_cells_by_genes_tsv(adata: Any, path: Path) -> Path:
    matrix = pd.DataFrame(
        _dense_matrix(adata.X),
        index=adata.obs_names.astype(str),
        columns=adata.var_names.astype(str),
    )
    matrix.index.name = "cell"
    path.parent.mkdir(parents=True, exist_ok=True)
    matrix.to_csv(path, sep="\t")
    return path


def _write_stereoscope_reference_labels_tsv(
    reference: Any,
    *,
    label_column: str,
    path: Path,
) -> Path:
    labels = pd.DataFrame(
        {"bio_celltype": reference.obs[label_column].astype(str).to_numpy()},
        index=reference.obs_names.astype(str),
    )
    labels.index.name = "cell"
    path.parent.mkdir(parents=True, exist_ok=True)
    labels.to_csv(path, sep="\t")
    return path


def _write_reference_labels_tsv(
    reference: Any,
    *,
    label_column: str,
    path: Path,
) -> Path:
    labels = pd.DataFrame(
        {
            "cell_id": reference.obs_names.astype(str),
            "label": reference.obs[label_column].astype(str).to_numpy(),
        }
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    labels.to_csv(path, sep="\t", header=False, index=False)
    return path


def _prepare_spicemix_dataset(spatial: Any, dataset_dir: Path, *, seed: int) -> Path:
    files_dir = dataset_dir / "files"
    files_dir.mkdir(parents=True, exist_ok=True)
    x = _dense_matrix(spatial.X).astype(float)
    x[x < 0] = 0.0
    totals = x.sum(axis=1)
    normalized = np.divide(x, totals[:, None], out=np.zeros_like(x, dtype=float), where=totals[:, None] > 0)
    expression = np.log1p(normalized * 10000.0)
    np.savetxt(files_dir / "expression_0.txt", expression, fmt="%.8g", delimiter="\t")
    (files_dir / "genes_0.txt").write_text(
        "\n".join(map(str, spatial.var_names.astype(str))) + "\n",
        encoding="utf-8",
    )

    coords: np.ndarray
    if "spatial" in spatial.obsm:
        coords = np.asarray(spatial.obsm["spatial"], dtype=float)
        if coords.ndim != 2 or coords.shape[0] != spatial.n_obs or coords.shape[1] < 2:
            coords = np.column_stack([np.arange(spatial.n_obs), np.zeros(spatial.n_obs)])
    else:
        coords = np.column_stack([np.arange(spatial.n_obs), np.zeros(spatial.n_obs)])
    try:
        from sklearn.neighbors import NearestNeighbors

        n_neighbors = min(max(2, int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPICEMIX_KNN", "4"))), spatial.n_obs)
        nn = NearestNeighbors(n_neighbors=n_neighbors)
        nn.fit(coords[:, :2])
        indices = nn.kneighbors(return_distance=False)
        edges = sorted({tuple(sorted((int(i), int(j)))) for i, row in enumerate(indices) for j in row if i != j})
    except Exception:  # noqa: BLE001
        edges = [(idx, idx + 1) for idx in range(max(0, spatial.n_obs - 1))]
    if not edges and spatial.n_obs > 1:
        edges = [(idx, idx + 1) for idx in range(spatial.n_obs - 1)]
    if not edges:
        edges = [(0, 0)]
    np.savetxt(files_dir / "neighborhood_0.txt", np.asarray(edges, dtype=int), fmt="%d", delimiter="\t")
    pd.DataFrame(
        {
            "spot_id": spatial.obs_names.astype(str),
            "coor X": coords[:, 0] if coords.shape[1] >= 1 else np.arange(spatial.n_obs),
            "coor Y": coords[:, 1] if coords.shape[1] >= 2 else np.zeros(spatial.n_obs),
            "cell type": ["unknown"] * spatial.n_obs,
        }
    ).to_csv(files_dir / "meta_0.csv", index=False)
    (dataset_dir / "seed.txt").write_text(str(seed), encoding="utf-8")
    return dataset_dir


def _run_spicemix(**kwargs: Any) -> None:
    source_root = Path(kwargs["source_root"])
    if not source_root.exists():
        raise FileNotFoundError(f"SpiceMix source root not found: {source_root}")
    result_h5 = Path(kwargs["result_h5"])
    result_h5.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        "main.py",
        f"-K={int(kwargs['n_factors'])}",
        "--path2dataset",
        Path(kwargs["dataset_dir"]).as_posix(),
        "--repli_list=[0]",
        "--use_spatial",
        str(kwargs.get("use_spatial", "[False]")),
        "--initialization_method",
        str(kwargs.get("initialization_method", "kmeans")),
        "--initialization_kwargs",
        str(kwargs.get("initialization_kwargs", "dict(num_pcs=None)")),
        "--max_iter",
        str(int(kwargs.get("max_iter", 10))),
        "--init_NMF_iter",
        str(int(kwargs.get("init_nmf_iter", 1))),
        "--device",
        str(kwargs.get("device", "cpu")),
        "--num_threads",
        str(int(kwargs.get("num_threads", 1))),
        "--random_seed",
        str(int(kwargs.get("seed", 13))),
        "--result_filename",
        result_h5.as_posix(),
    ]
    env = os.environ.copy()
    env.setdefault("PYTHONNOUSERSITE", "1")
    env["PYTHONPATH"] = source_root.as_posix() + (
        os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
    )
    shim = "import numpy as np; np.float=float; np.int=int; "
    env["PYTHONSTARTUP"] = env.get("PYTHONSTARTUP", "")
    completed = subprocess.run(
        [sys.executable, "-c", shim + "import runpy, sys; sys.argv=" + repr(cmd[1:]) + "; runpy.run_path('main.py', run_name='__main__')"],
        cwd=source_root,
        env=env,
        check=False,
        text=True,
        capture_output=True,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            "SpiceMix original run failed with exit "
            f"{completed.returncode}\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
        )


def _latest_h5_iteration_matrix(result_h5: Path, group_path: str) -> tuple[np.ndarray, str]:
    import h5py

    with h5py.File(result_h5, "r") as h5:
        if group_path not in h5:
            raise KeyError(f"missing H5 group {group_path!r} in {result_h5}")
        group = h5[group_path]
        keys = list(group.keys())
        numeric = sorted((int(key), key) for key in keys if str(key).isdigit())
        if not numeric:
            raise KeyError(f"no numeric iteration datasets under {group_path!r} in {result_h5}")
        _, key = numeric[-1]
        return np.asarray(group[key]), key


def _generate_pseudo_spots_from_reference(
    reference_matrix: np.ndarray,
    reference_labels: np.ndarray,
    *,
    pseudo_spots: int,
    lower_cellnum: int,
    upper_cellnum: int,
    seed: int,
) -> tuple[np.ndarray, pd.DataFrame, list[str]]:
    rng = np.random.default_rng(seed)
    labels = np.asarray(reference_labels, dtype=str)
    cell_types = sorted(set(labels))
    if not cell_types:
        raise ValueError("reference labels are empty")
    label_to_col = {label: idx for idx, label in enumerate(cell_types)}
    n_cells = reference_matrix.shape[0]
    pseudo_x = np.zeros((pseudo_spots, reference_matrix.shape[1]), dtype=float)
    pseudo_y = np.zeros((pseudo_spots, len(cell_types)), dtype=float)
    for spot_idx in range(pseudo_spots):
        n_pick = int(rng.integers(lower_cellnum, upper_cellnum + 1))
        picked = rng.choice(n_cells, size=max(1, min(n_pick, n_cells)), replace=n_pick > n_cells)
        pseudo_x[spot_idx] = reference_matrix[picked].sum(axis=0)
        for label in labels[picked]:
            pseudo_y[spot_idx, label_to_col[str(label)]] += 1.0
        total = pseudo_y[spot_idx].sum()
        if total > 0:
            pseudo_y[spot_idx] /= total
    return pseudo_x, pd.DataFrame(pseudo_y, columns=cell_types), cell_types


def _run_original_gcn_model(**kwargs: Any) -> pd.DataFrame:
    tool = str(kwargs["tool"])
    source_root = Path(kwargs["source_root"])
    if not source_root.exists():
        raise FileNotFoundError(f"{tool} source root not found: {source_root}")
    import scipy.sparse as sp
    import tensorflow as tf

    tf.compat.v1.disable_eager_execution()
    tf.compat.v1.reset_default_graph()
    # The original DSTG/SD2 sources are TensorFlow 1.x code. Patch the TF2
    # module surface locally so importing their unmodified modules works.
    tf.app = tf.compat.v1.app  # type: ignore[attr-defined]
    tf.variable_scope = tf.compat.v1.variable_scope  # type: ignore[attr-defined]
    tf.get_collection = tf.compat.v1.get_collection  # type: ignore[attr-defined]
    tf.GraphKeys = tf.compat.v1.GraphKeys  # type: ignore[attr-defined]
    tf.sparse_placeholder = tf.compat.v1.sparse_placeholder  # type: ignore[attr-defined]
    tf.placeholder = tf.compat.v1.placeholder  # type: ignore[attr-defined]
    tf.placeholder_with_default = tf.compat.v1.placeholder_with_default  # type: ignore[attr-defined]
    tf.Session = tf.compat.v1.Session  # type: ignore[attr-defined]
    tf.global_variables_initializer = tf.compat.v1.global_variables_initializer  # type: ignore[attr-defined]
    tf.random_uniform = tf.compat.v1.random_uniform  # type: ignore[attr-defined]
    tf.sparse_retain = tf.compat.v1.sparse_retain  # type: ignore[attr-defined]
    tf.sparse_tensor_dense_matmul = tf.compat.v1.sparse_tensor_dense_matmul  # type: ignore[attr-defined]
    tf.set_random_seed = tf.compat.v1.set_random_seed  # type: ignore[attr-defined]
    tf.summary = tf.compat.v1.summary  # type: ignore[attr-defined]
    tf.train.AdamOptimizer = tf.compat.v1.train.AdamOptimizer  # type: ignore[attr-defined]
    tf.train.Saver = tf.compat.v1.train.Saver  # type: ignore[attr-defined]
    tf.nn.dropout = tf.compat.v1.nn.dropout  # type: ignore[assignment]
    for name in ["models", "layers", "metrics", "utils", "gutils"]:
        sys.modules.pop(name, None)
    source_root_str = source_root.resolve().as_posix()
    sys.path.insert(0, source_root_str)
    try:
        if tool == "dstg":
            from models import DSTG as ModelClass
            from utils import construct_feed_dict, preprocess_adj, preprocess_features
        elif tool == "sd2":
            from models import SD2 as ModelClass
            from gutils import construct_feed_dict, preprocess_adj, preprocess_features
        else:
            raise ValueError(f"unsupported original GCN tool: {tool}")
    finally:
        try:
            sys.path.remove(source_root_str)
        except ValueError:
            pass

    flags_module = tf.compat.v1.app.flags
    flags = flags_module.FLAGS
    flag_values = {
        "learning_rate": float(kwargs.get("learning_rate", 0.01)),
        "epochs": int(kwargs.get("epochs", 2)),
        "hidden1": int(kwargs.get("hidden1", 16)),
        "dropout": float(kwargs.get("dropout", 0.0)),
        "weight_decay": float(kwargs.get("weight_decay", 0.0)),
        "early_stopping": int(kwargs.get("early_stopping", 10)),
    }
    for key, value in flag_values.items():
        if key not in flags:
            if isinstance(value, int):
                flags_module.DEFINE_integer(key, value, f"SpatialExplorer bounded {tool} flag")
            else:
                flags_module.DEFINE_float(key, value, f"SpatialExplorer bounded {tool} flag")
    if not flags.is_parsed():
        flags(["spatial_explorer_original_gcn"])
    for key, value in flag_values.items():
        try:
            setattr(flags, key, value)
        except Exception:  # noqa: BLE001
            pass

    reference_matrix = np.asarray(kwargs["reference_matrix"], dtype=float)
    spatial_matrix = np.asarray(kwargs["spatial_matrix"], dtype=float)
    reference_labels = np.asarray(kwargs["reference_labels"], dtype=str)
    pseudo_x, pseudo_y, cell_types = _generate_pseudo_spots_from_reference(
        reference_matrix,
        reference_labels,
        pseudo_spots=int(kwargs.get("pseudo_spots", 40)),
        lower_cellnum=int(kwargs.get("lower_cellnum", 2)),
        upper_cellnum=int(kwargs.get("upper_cellnum", 5)),
        seed=int(kwargs.get("seed", 13)),
    )
    features_dense = np.vstack([pseudo_x, spatial_matrix]).astype(float)
    features_dense[features_dense < 0] = 0.0
    features = preprocess_features(sp.csr_matrix(features_dense))
    n_train = pseudo_x.shape[0]
    n_pred = spatial_matrix.shape[0]
    labels_all = np.zeros((n_train + n_pred, len(cell_types)), dtype=float)
    labels_all[:n_train, :] = pseudo_y.to_numpy(dtype=float)
    train_mask = np.zeros(n_train + n_pred, dtype=bool)
    train_mask[:n_train] = True
    pred_mask = np.zeros(n_train + n_pred, dtype=bool)
    pred_mask[n_train:] = True
    val_mask = train_mask.copy()
    labels_binary_train = np.zeros_like(labels_all)
    labels_binary_val = np.zeros_like(labels_all)
    labels_binary_train[train_mask, :] = labels_all[train_mask, :]
    labels_binary_val[val_mask, :] = labels_all[val_mask, :]
    adj = sp.eye(n_train + n_pred, dtype=float, format="csr")
    support = [preprocess_adj(adj)]
    placeholders = {
        "support": [tf.compat.v1.sparse_placeholder(tf.float32) for _ in support],
        "features": tf.compat.v1.sparse_placeholder(tf.float32, shape=tf.constant(features[2], dtype=tf.int64)),
        "labels": tf.compat.v1.placeholder(tf.float32, shape=(None, labels_all.shape[1])),
        "labels_mask": tf.compat.v1.placeholder(tf.int32),
        "dropout": tf.compat.v1.placeholder_with_default(0.0, shape=()),
        "num_features_nonzero": tf.compat.v1.placeholder(tf.int32),
    }
    model = ModelClass(placeholders, input_dim=features[2][1], logging=False)
    with tf.compat.v1.Session() as sess:
        sess.run(tf.compat.v1.global_variables_initializer())
        for _epoch in range(int(kwargs.get("epochs", 2))):
            feed_dict = construct_feed_dict(features, support, labels_binary_train, train_mask, placeholders)
            feed_dict.update({placeholders["dropout"]: float(kwargs.get("dropout", 0.0))})
            sess.run(model.opt_op, feed_dict=feed_dict)
        feed_dict_all = construct_feed_dict(features, support, labels_all, np.ones(n_train + n_pred, dtype=bool), placeholders)
        feed_dict_all.update({placeholders["dropout"]: 0.0})
        predictions = sess.run(tf.nn.softmax(model.outputs), feed_dict=feed_dict_all)
    result = pd.DataFrame(
        predictions[pred_mask],
        index=[str(name) for name in kwargs["spot_names"]],
        columns=cell_types,
    )
    for name in ["models", "layers", "metrics", "utils", "gutils"]:
        sys.modules.pop(name, None)
    return result


def _run_dstg_original_gcn(**kwargs: Any) -> pd.DataFrame:
    kwargs["tool"] = "dstg"
    return _run_original_gcn_model(**kwargs)


def _run_sd2_original_gcn(**kwargs: Any) -> pd.DataFrame:
    kwargs["tool"] = "sd2"
    return _run_original_gcn_model(**kwargs)


def _run_berglund_std_poisson(**kwargs: Any) -> None:
    binary = _berglund_binary()
    if not binary.exists():
        raise FileNotFoundError(
            f"Berglund std-poisson binary not found: {binary}. "
            "Build it with scripts/build_berglund_std.sh before running this adapter."
        )
    output_prefix = Path(kwargs["output_prefix"])
    output_prefix.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        binary.as_posix(),
        "--file",
        Path(kwargs["counts_tsv"]).as_posix(),
        "--output",
        output_prefix.as_posix(),
        "--types",
        str(int(kwargs.get("n_factors", 3))),
        "--iter",
        str(int(kwargs.get("iterations", 10))),
        "--report",
        str(max(1, int(kwargs.get("iterations", 10)))),
        "--warm",
        "-1",
        "--top",
        str(int(kwargs.get("top", 0))),
        "--expcont",
    ]
    completed = subprocess.run(cmd, check=False, text=True, capture_output=True)
    if completed.returncode != 0:
        raise RuntimeError(
            "Berglund std-poisson original run failed with exit "
            f"{completed.returncode}\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
        )


def _read_berglund_std_output_matrix(output_prefix: Path, *, spot_names: list[str]) -> tuple[pd.DataFrame, Path]:
    candidates = [
        Path(output_prefix.as_posix() + "experiment0000-expected-mix.tsv.gz"),
        Path(output_prefix.as_posix() + "experiment0000-mix-hiergamma.tsv.gz"),
        Path(output_prefix.as_posix() + "experiment0000-contributions_spot_type.tsv.gz"),
        Path(output_prefix.as_posix() + "expected-mix.tsv.gz"),
        Path(output_prefix.as_posix() + "mix-hiergamma.tsv.gz"),
        Path(output_prefix.as_posix() + "contributions_spot_type.tsv.gz"),
        Path(output_prefix.as_posix() + "theta.txt"),
    ]
    for candidate in candidates:
        if not candidate.exists():
            continue
        matrix = pd.read_csv(candidate, sep="\t", index_col=0)
        if matrix.empty:
            raise ValueError(f"Berglund std-poisson output matrix is empty: {candidate}")
        if matrix.shape[0] == len(spot_names):
            matrix.index = [str(name) for name in spot_names]
        matrix.columns = [f"berglund_factor_{idx}" for idx in range(matrix.shape[1])]
        return matrix, candidate
    expected = ", ".join(path.name for path in candidates)
    raise FileNotFoundError(
        f"Berglund std-poisson did not produce a supported spot-factor matrix under "
        f"{output_prefix.parent}: expected one of {expected}"
    )


def _read_berglund_gene_factor_profiles(output_prefix: Path, *, factor_names: list[str]) -> pd.DataFrame:
    """std-poisson's gene x factor contributions, as factors x genes named like the spot matrix."""
    for name in ("experiment0000-contributions_gene_type.tsv.gz", "contributions_gene_type.tsv.gz"):
        path = Path(output_prefix.as_posix() + name)
        if path.exists():
            profiles = pd.read_csv(path, sep="\t", index_col=0)
            if profiles.shape[1] != len(factor_names):
                raise ValueError(f"{path.name} has {profiles.shape[1]} factors, spot matrix has {len(factor_names)}")
            profiles.columns = factor_names
            profiles.index = profiles.index.astype(str)
            return profiles.T
    raise FileNotFoundError(f"no std-poisson gene contributions under {output_prefix.parent}")


def _run_stride_deconvolve(**kwargs: Any) -> None:
    """Run the local STRIDE package entrypoint.

    Kept as a small wrapper so tests can patch the heavy original-method call
    without bypassing our input preparation and contract conversion code.
    """
    source_root = Path(kwargs.pop("source_root"))
    if not source_root.exists():
        raise FileNotFoundError(f"STRIDE source root not found: {source_root}")
    sys.path.insert(0, source_root.resolve().as_posix())
    try:
        from STRIDE.Deconvolution import Deconvolve
    finally:
        try:
            sys.path.remove(source_root.resolve().as_posix())
        except ValueError:
            pass
    _limit_gensim_coherence_processes()
    _skip_stride_cv_coherence()
    Deconvolve(**kwargs)


def _limit_gensim_coherence_processes() -> None:
    """STRIDE scores each topic number with gensim's c_v coherence, which by default forks cpu_count() - 1
    workers (23 here), each holding a share of the texts. The counts are summed, so the worker count changes
    memory and speed, not the coherence."""
    from gensim.models.coherencemodel import CoherenceModel

    if getattr(CoherenceModel.__init__, "_process_cap", None) is not None:
        return
    cap = max(1, int(os.environ.get("SPATIAL_EXPLORER_STRIDE_COHERENCE_PROCESSES", "8")))
    original = CoherenceModel.__init__

    def capped_init(self, *args, processes=-1, **kw):
        original(self, *args, processes=cap if processes is None or processes < 1 else processes, **kw)

    capped_init._process_cap = cap
    CoherenceModel.__init__ = capped_init


def _skip_stride_cv_coherence() -> None:
    """STRIDE's ModelSelect picks the model and topic number from the five accuracy columns only
    (ModelTrain.ModelSelect: ``metrics_df.iloc[:, range(4, 9)]``); the c_v coherence it computes for every topic
    number is written to Model_selection.txt and used nowhere. It is the costliest step by far (every worker gets
    every cell's gene list: +17 GB within 40 s, and SB dataset7 past 3600 s), and it draws no random numbers, so
    skipping it leaves STRIDE's output unchanged. SPATIAL_EXPLORER_STRIDE_CV_COHERENCE=compute restores it."""
    if os.environ.get("SPATIAL_EXPLORER_STRIDE_CV_COHERENCE", "skip").strip().lower() == "compute":
        return
    from gensim.models.coherencemodel import CoherenceModel

    if getattr(CoherenceModel.get_coherence, "_skips_cv", False):
        return
    original = CoherenceModel.get_coherence

    def get_coherence(self, *args, **kw):
        if self.coherence == "c_v":
            return float("nan")
        return original(self, *args, **kw)

    get_coherence._skips_cv = True
    CoherenceModel.get_coherence = get_coherence


def _run_stereoscope(**kwargs: Any) -> None:
    """Run the local stereoscope package entrypoint for bounded adapter tests."""
    source_root = Path(kwargs.pop("source_root"))
    if not source_root.exists():
        raise FileNotFoundError(f"stereoscope source root not found: {source_root}")
    source_root_str = source_root.resolve().as_posix()
    sys.path.insert(0, source_root_str)
    try:
        from stsc.parser import make_parser
        from stsc.run import run

        parser = make_parser()
        args = parser.parse_args(
            [
                "run",
                "--sc_cnt",
                Path(kwargs["sc_count_file"]).as_posix(),
                "--sc_labels",
                Path(kwargs["sc_labels_file"]).as_posix(),
                "--label_colname",
                str(kwargs.get("label_colname", "bio_celltype")),
                "--st_cnt",
                Path(kwargs["st_count_file"]).as_posix(),
                "--out_dir",
                Path(kwargs["out_dir"]).as_posix(),
                "--sc_epochs",
                str(kwargs.get("sc_epochs", 10)),
                "--st_epochs",
                str(kwargs.get("st_epochs", 10)),
                "--learning_rate",
                str(kwargs.get("learning_rate", 0.01)),
                "--min_sc_counts",
                str(kwargs.get("min_sc_counts", 0)),
                "--min_st_counts",
                str(kwargs.get("min_st_counts", 0)),
                "--min_cells",
                str(kwargs.get("min_cells", 0)),
                "--min_spots",
                str(kwargs.get("min_spots", 0)),
                "--keep_barcodes",
            ]
        )
        if kwargs.get("sc_batch_size") is not None:
            args.sc_batch_size = int(kwargs["sc_batch_size"])
        if kwargs.get("st_batch_size") is not None:
            args.st_batch_size = int(kwargs["st_batch_size"])
        if kwargs.get("topn_genes") is not None:
            args.topn_genes = int(kwargs["topn_genes"])
        run(parser, args)
    finally:
        try:
            sys.path.remove(source_root_str)
        except ValueError:
            pass


def _write_spatial_coords_csv(adata: Any, path: Path) -> Path:
    if "spatial" in adata.obsm and adata.obsm["spatial"].shape[1] >= 2:
        coords = np.asarray(adata.obsm["spatial"])[:, :2]
    elif {"center_x", "center_y"}.issubset(set(adata.obs.columns)):
        coords = adata.obs[["center_x", "center_y"]].to_numpy()
    else:
        coords = np.column_stack([np.arange(adata.n_obs), np.zeros(adata.n_obs)])
    pd.DataFrame(
        {
            "cell_id": adata.obs_names.astype(str),
            "x": coords[:, 0],
            "y": coords[:, 1],
        }
    ).to_csv(path, index=False)
    return path


def _write_spotlight_marker_csv(
    reference: Any,
    *,
    label_column: str,
    path: Path,
    top_markers_per_type: int,
) -> Path:
    x = _dense_matrix(reference.X).astype(float)
    x[x < 0] = 0
    labels = reference.obs[label_column].astype(str).to_numpy()
    genes = np.asarray(reference.var_names.astype(str))
    rows: list[dict[str, Any]] = []
    eps = 1e-9
    overall = x.mean(axis=0) + eps
    for label in sorted(set(labels)):
        mask = labels == label
        if not bool(mask.any()):
            continue
        label_mean = x[mask].mean(axis=0) + eps
        score = label_mean / overall
        expressed = label_mean > eps
        if not bool(expressed.any()):
            continue
        candidate_idx = np.flatnonzero(expressed)
        ranked = candidate_idx[np.argsort(score[candidate_idx])[::-1]]
        for idx in ranked[:top_markers_per_type]:
            rows.append(
                {
                    "gene": str(genes[idx]),
                    "cluster": str(label),
                    "weight": float(score[idx]),
                }
            )
    if not rows:
        raise ValueError("could not infer SPOTlight marker genes from reference labels")
    marker_frame = pd.DataFrame(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    marker_frame.to_csv(path, index=False)
    return path


def _name_latent_factors_by_reference(
    factor_profiles: pd.DataFrame,
    *,
    reference_h5ad: Path,
    label_column: str,
    max_reference_cells: int = 0,
    seed: int = 13,
) -> tuple[dict[str, str], pd.DataFrame]:
    """Name reference-free latent factors after the best-matching reference cell type.

    ``factor_profiles`` is factors x genes (STdeconvolve beta, std-poisson gene contributions).
    Each factor is Pearson-correlated with every reference cell type's mean expression profile on
    the shared genes and takes the best match (STdeconvolve's vignette annotates topics this way,
    getCorrMtx on beta vs reference profiles). Several factors may map to one type.
    """
    import anndata as ad

    reference = ad.read_h5ad(reference_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()]
    shared = reference.var_names.intersection(pd.Index(factor_profiles.columns.astype(str)))
    if len(shared) < 3:
        raise ValueError(f"only {len(shared)} genes shared between factor profiles and reference")
    reference = reference[:, shared]
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        keep = np.sort(np.random.default_rng(seed).choice(reference.n_obs, size=max_reference_cells, replace=False))
        reference = reference[keep]
    x = _dense_matrix(reference.X).astype(float)
    x[~np.isfinite(x)] = 0.0
    labels = reference.obs[label_column].astype(str).to_numpy()
    type_profiles = pd.DataFrame(
        {label: x[labels == label].mean(axis=0) for label in sorted(set(labels))}, index=shared
    ).T
    factors = factor_profiles.loc[:, shared].astype(float)
    corr = pd.DataFrame(
        np.corrcoef(factors.to_numpy(), type_profiles.to_numpy())[: len(factors), len(factors):],
        index=factors.index.astype(str),
        columns=type_profiles.index,
    ).fillna(-1.0)
    mapping = {str(factor): str(corr.loc[factor].idxmax()) for factor in corr.index}
    return mapping, corr


def _aggregate_factors_to_cell_types(matrix: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    """Spot x factor proportions -> spot x cell type, summing the factors named after each type."""
    named = matrix.rename(columns=mapping)
    return named.T.groupby(level=0).sum().T


def _write_reference_profile_csv(
    reference: Any,
    *,
    label_column: str,
    path: Path,
) -> Path:
    x = _dense_matrix(reference.X).astype(float)
    x[~np.isfinite(x)] = 0.0
    x[x < 0] = 0.0
    labels = reference.obs[label_column].astype(str).to_numpy()
    rows: dict[str, np.ndarray] = {}
    for label in sorted(set(labels)):
        mask = labels == label
        if bool(mask.any()):
            rows[str(label)] = x[mask].mean(axis=0)
    if not rows:
        raise ValueError("could not derive SpatialDecon profile matrix from reference labels")
    profile = pd.DataFrame(rows, index=reference.var_names.astype(str))
    profile.index.name = "gene"
    path.parent.mkdir(parents=True, exist_ok=True)
    profile.to_csv(path)
    return path


def run_tangram_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 160,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    epochs: int = 20,
    seed: int = 13,
) -> Path:
    """Run a bounded Tangram deconvolution trial and write deconvolution_result.v1."""
    import anndata as ad
    import scanpy as sc
    import tangram as tg

    out_dir.mkdir(parents=True, exist_ok=True)
    adata_sp = ad.read_h5ad(spatial_h5ad)
    adata_sc = ad.read_h5ad(reference_h5ad)

    rng = np.random.default_rng(seed)
    if max_reference_cells > 0 and adata_sc.n_obs > max_reference_cells:
        sc_idx = np.sort(rng.choice(adata_sc.n_obs, size=max_reference_cells, replace=False))
        adata_sc = adata_sc[sc_idx, :].copy()
    if max_spots > 0 and adata_sp.n_obs > max_spots:
        sp_idx = np.sort(rng.choice(adata_sp.n_obs, size=max_spots, replace=False))
        adata_sp = adata_sp[sp_idx, :].copy()

    sb_protocol = os.environ.get("SPATIAL_EXPLORER_DECONV_TANGRAM_PROTOCOL", "").strip().lower() == "spatialbenchmarking"
    if sb_protocol and label_column in adata_sc.obs:
        # SpatialBenchmarking Tangram_pipeline.py: scRNA normalize_total only (no log, no target_sum); spatial stays raw
        # counts with every gene, so the default rna_count_based density prior sees each spot's true total; training genes
        # = union of rank_genes_groups top-200 per type (t-test, use_raw=False) that the spatial data also has; cell types
        # with fewer than 2 cells are dropped
        label = label_column
        sc.pp.normalize_total(adata_sc)
        counts_per_type = adata_sc.obs[label].astype(str).value_counts()
        adata_sc = adata_sc[~adata_sc.obs[label].astype(str).isin(counts_per_type.index[counts_per_type < 2])].copy()
        adata_sc.obs[label] = adata_sc.obs[label].astype(str).astype("category")
        sc.tl.rank_genes_groups(adata_sc, groupby=label, use_raw=False)
        markers = pd.DataFrame(adata_sc.uns["rank_genes_groups"]["names"]).iloc[0:200].melt()["value"].astype(str)
        genes = sorted(set(markers) & set(adata_sp.var_names.astype(str)))
        if len(genes) < 20:
            raise ValueError("not enough shared marker genes for Tangram (SpatialBenchmarking protocol)")
        tg.pp_adatas(adata_sc, adata_sp, genes=genes)
    else:
        common = pd.Index(adata_sc.var_names.astype(str)).intersection(pd.Index(adata_sp.var_names.astype(str)))
        genes = list(common[: min(max_genes, len(common))])
        if len(genes) < 20:
            raise ValueError("not enough shared genes for Tangram deconvolution adapter")

        adata_sc = adata_sc[:, genes].copy()
        adata_sp = adata_sp[:, genes].copy()
        sc.pp.normalize_total(adata_sc, target_sum=1e4)
        sc.pp.log1p(adata_sc)
        sc.pp.normalize_total(adata_sp, target_sum=1e4)
        sc.pp.log1p(adata_sp)

        label = label_column if label_column in adata_sc.obs else None
        tg.pp_adatas(adata_sc, adata_sp, genes=genes, gene_to_lowercase=False)
    mapped = tg.map_cells_to_space(
        adata_sc,
        adata_sp,
        mode="clusters" if label else "cells",
        cluster_label=label,
        device="cpu",
        num_epochs=epochs,
        random_state=seed,
        verbose=False,
    )
    matrix = _format_tangram_composition_matrix(mapped, label)
    csv_path = out_dir / "deconvolution_result.v1.csv"
    json_path = out_dir / "deconvolution_result.v1.json"
    matrix.to_csv(csv_path)
    payload = {
        "schema_version": DECONVOLUTION_RESULT_SCHEMA_VERSION,
        "tool": "tangram",
        "spatial_dataset": spatial_h5ad.as_posix(),
        "reference_dataset": reference_h5ad.as_posix(),
        "mode": "clusters" if label else "cells",
        "label_column": label,
        "matrix_orientation": "spots_by_cell_types",
        "n_reference_items": int(matrix.shape[1]),
        "n_spots": int(matrix.shape[0]),
        "n_cell_types": int(matrix.shape[1]),
        "cell_type_names": [str(col) for col in matrix.columns],
        "n_genes": len(genes),
        "output_csv": csv_path.as_posix(),
        "warnings": [
            f"bounded Tangram deconvolution trial: max_spots={max_spots}, "
            f"max_reference_cells={max_reference_cells}, max_genes={max_genes}, epochs={epochs}",
            "output matrix is normalized spot-by-cell-type proportions",
        ],
    }
    if sb_protocol:
        payload["protocol"] = "spatialbenchmarking_tangram_pipeline"
    return _write_json(json_path, payload)


def _build_rctd_deconvolution_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(spacexr)
})

read_expression <- function(path) {
  df <- read.csv(path, check.names = FALSE, row.names = 1)
  mat <- as.matrix(df)
  storage.mode(mat) <- "numeric"
  mat <- round(mat)
  mat[mat < 0] <- 0
  mat
}

row_normalize <- function(mat) {
  mat[mat < 0] <- 0
  row_sums <- rowSums(mat)
  nonzero <- row_sums > 0
  mat[nonzero, ] <- sweep(mat[nonzero, , drop = FALSE], 1, row_sums[nonzero], "/")
  mat
}

doublet_composition <- function(results_df, weights_doublet, cell_type_names) {
  comp <- matrix(0, nrow = nrow(results_df), ncol = length(cell_type_names))
  rownames(comp) <- rownames(results_df)
  colnames(comp) <- cell_type_names
  for (barcode in rownames(results_df)) {
    spot_class <- as.character(results_df[barcode, "spot_class"])
    first_type <- as.character(results_df[barcode, "first_type"])
    second_type <- as.character(results_df[barcode, "second_type"])
    if (is.na(spot_class) || spot_class == "reject") {
      next
    }
    if (!is.na(first_type) && first_type %in% cell_type_names) {
      if (!is.null(weights_doublet) && barcode %in% rownames(weights_doublet) &&
          spot_class == "doublet_certain") {
        comp[barcode, first_type] <- as.numeric(weights_doublet[barcode, "first_type"])
      } else {
        comp[barcode, first_type] <- 1.0
      }
    }
    if (!is.na(second_type) && second_type %in% cell_type_names &&
        !is.null(weights_doublet) && barcode %in% rownames(weights_doublet) &&
        spot_class == "doublet_certain") {
      comp[barcode, second_type] <- as.numeric(weights_doublet[barcode, "second_type"])
    }
  }
  row_normalize(comp)
}

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
ref_counts <- read_expression(inputs$reference_expr_csv)
spatial_counts <- read_expression(inputs$spatial_expr_csv)
labels_df <- read.csv(inputs$reference_labels_csv, check.names = FALSE)
coords_df <- read.csv(inputs$coords_csv, check.names = FALSE)
if (!("label" %in% colnames(labels_df))) {
  stop("reference_labels_csv missing label column")
}
if (!all(c("cell_id", "x", "y") %in% colnames(coords_df))) {
  stop("coords_csv missing cell_id/x/y columns")
}
coords <- coords_df[, c("x", "y")]
rownames(coords) <- as.character(coords_df$cell_id)
coords <- coords[colnames(spatial_counts), , drop = FALSE]
cell_types <- factor(as.character(labels_df$label))
if (ncol(ref_counts) != length(cell_types)) {
  stop("reference label count does not match reference matrix columns")
}
names(cell_types) <- colnames(ref_counts)
reference <- Reference(
  counts = ref_counts,
  cell_types = cell_types,
  nUMI = colSums(ref_counts),
  require_int = FALSE,
  min_UMI = 0
)
query <- SpatialRNA(
  coords = coords,
  counts = spatial_counts,
  nUMI = colSums(spatial_counts),
  require_int = FALSE
)
rctd <- create.RCTD(
  query,
  reference,
  max_cores = as.integer(inputs$max_cores),
  gene_cutoff = as.numeric(inputs$gene_cutoff),
  fc_cutoff = as.numeric(inputs$fc_cutoff),
  gene_cutoff_reg = as.numeric(inputs$gene_cutoff_reg),
  fc_cutoff_reg = as.numeric(inputs$fc_cutoff_reg),
  CELL_MIN_INSTANCE = as.integer(inputs$cell_min_instance),
  counts_MIN = as.integer(inputs$counts_min),
  UMI_min = 0,
  UMI_min_sigma = 0
)
rctd <- run.RCTD(rctd, doublet_mode = inputs$doublet_mode)
cell_type_names <- as.character(rctd@cell_type_info$renorm[[2]])
weight_source <- inputs$doublet_mode
if (inputs$doublet_mode == "full") {
  if (is.null(rctd@results$weights)) {
    stop("RCTD full mode did not return results$weights")
  }
  composition <- row_normalize(as.matrix(rctd@results$weights))
  weight_source <- "results_weights_full_mode"
} else if (!is.null(rctd@results$results_df)) {
  weights_doublet <- NULL
  if (!is.null(rctd@results$weights_doublet)) {
    weights_doublet <- as.matrix(rctd@results$weights_doublet)
  }
  composition <- doublet_composition(rctd@results$results_df, weights_doublet, cell_type_names)
  weight_source <- "results_df_plus_weights_doublet"
} else if (!is.null(rctd@results$weights)) {
  composition <- row_normalize(as.matrix(rctd@results$weights))
  weight_source <- "results_weights_fallback"
} else {
  stop("RCTD results do not contain weights or results_df")
}
write.csv(composition, inputs$output_csv)
out <- list(
  schema_version = "deconvolution_result.v1",
  tool = "rctd",
  spatial_dataset = inputs$spatial_h5ad,
  reference_dataset = inputs$reference_h5ad,
  mode = inputs$doublet_mode,
  label_column = inputs$label_column,
  matrix_orientation = "spots_by_cell_types",
  n_reference_items = ncol(composition),
  n_spots = nrow(composition),
  n_cell_types = ncol(composition),
  cell_type_names = colnames(composition),
  n_genes = nrow(spatial_counts),
  output_csv = inputs$output_csv,
  weight_source = weight_source,
  warnings = inputs$warnings
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def run_rctd_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 1200,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    seed: int = 13,
) -> Path:
    """Run bounded RCTD/spacexr deconvolution and write deconvolution_result.v1."""
    # SpatialBenchmarking hands this tool every gene and lets it pick its own; 0 = no HVG cap
    max_genes = int(os.environ.get("SPATIAL_EXPLORER_DECONV_RCTD_MAX_GENES", max_genes))
    import anndata as ad
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(seed)
    min_cells_per_type = int(os.environ.get("SPATIAL_EXPLORER_DECONV_RCTD_MIN_CELLS_PER_TYPE", "2"))
    label_values = reference.obs[label_column].astype(str)
    label_counts = label_values.value_counts()
    eligible_labels = set(label_counts[label_counts >= min_cells_per_type].index.astype(str))
    reference = reference[label_values.isin(eligible_labels).to_numpy(), :].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no cell types meeting RCTD min_cells_per_type")
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        labels = reference.obs[label_column].astype(str).to_numpy()
        selected: list[int] = []
        for label in sorted(set(labels)):
            label_idx = np.flatnonzero(labels == label)
            take = min(min_cells_per_type, len(label_idx))
            selected.extend(rng.choice(label_idx, size=take, replace=False).tolist())
        selected_set = set(selected)
        remaining = np.array([idx for idx in range(reference.n_obs) if idx not in selected_set])
        n_remaining = max_reference_cells - len(selected)
        if n_remaining > 0 and len(remaining) > 0:
            selected.extend(rng.choice(remaining, size=min(n_remaining, len(remaining)), replace=False).tolist())
        keep = np.sort(np.array(selected, dtype=int))
        reference = reference[keep, :].copy()
    if max_spots > 0 and spatial.n_obs > max_spots:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spots, replace=False))
        spatial = spatial[keep, :].copy()

    # RCTD aborts ("need a minimum of CELL_MIN_INSTANCE cells for each cell type") when the
    # reference's smallest type is below the paper default of 25 (e.g. SpatialBenchmarking
    # dataset14: 943 reference cells). Lower the floor to the smallest type instead of
    # dropping that type, and say so in the result warnings.
    requested_min_instance = int(os.environ.get("SPATIAL_EXPLORER_DECONV_RCTD_CELL_MIN_INSTANCE", "1"))
    smallest_type = int(reference.obs[label_column].astype(str).value_counts().min())
    cell_min_instance = max(1, min(requested_min_instance, smallest_type))

    work_dir = Path(tempfile.mkdtemp(prefix="rctd_deconv_adapter_", dir=out_dir.resolve().as_posix()))
    reference_expr_csv = _adata_to_expression_csv(reference, work_dir / "reference_expr.csv")
    spatial_expr_csv = _adata_to_expression_csv(spatial, work_dir / "spatial_expr.csv")
    reference_labels_csv = work_dir / "reference_labels.csv"
    pd.DataFrame(
        {
            "cell_id": reference.obs_names.astype(str),
            "label": reference.obs[label_column].astype(str).to_numpy(),
        }
    ).to_csv(reference_labels_csv, index=False)
    coords_csv = _write_spatial_coords_csv(spatial, work_dir / "spatial_coords.csv")
    output_csv = (out_dir / "deconvolution_result.v1.csv").resolve()
    result_json = out_dir / "deconvolution_result.v1.json"
    doublet_mode = os.environ.get("SPATIAL_EXPLORER_DECONV_RCTD_DOUBLET_MODE", "doublet")
    warnings = [
        f"bounded RCTD deconvolution trial: max_spots={max_spots}, "
        f"max_reference_cells={max_reference_cells}, max_genes={max_genes}, mode={doublet_mode}",
        "output matrix is normalized spot-by-cell-type proportions",
        "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
    ]
    if cell_min_instance < requested_min_instance:
        warnings.append(
            f"RCTD CELL_MIN_INSTANCE lowered {requested_min_instance}->{cell_min_instance}: the smallest "
            f"reference cell type has {smallest_type} cells (RCTD aborts below the floor)"
        )
    payload = {
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "reference_expr_csv": reference_expr_csv.as_posix(),
        "spatial_expr_csv": spatial_expr_csv.as_posix(),
        "reference_labels_csv": reference_labels_csv.as_posix(),
        "coords_csv": coords_csv.as_posix(),
        "output_csv": output_csv.as_posix(),
        "doublet_mode": doublet_mode,
        # One core by default: RCTD's PSOCK workers die intermittently on this machine (2 of 3
        # four-core runs on SpatialBenchmarking dataset14 lost a worker at startup; the master
        # then errors or hangs until the caller's timeout). Sequential mode opens no sockets
        # and was faster on the bounded run (33 s vs 42 s). Override with the env var.
        "max_cores": int(os.environ.get("SPATIAL_EXPLORER_DECONV_RCTD_MAX_CORES", "1")),
        "cell_min_instance": cell_min_instance,
        "counts_min": int(os.environ.get("SPATIAL_EXPLORER_DECONV_RCTD_COUNTS_MIN", "0")),
        "gene_cutoff": float(os.environ.get("SPATIAL_EXPLORER_DECONV_RCTD_GENE_CUTOFF", "0")),
        "fc_cutoff": float(os.environ.get("SPATIAL_EXPLORER_DECONV_RCTD_FC_CUTOFF", "0")),
        "gene_cutoff_reg": float(os.environ.get("SPATIAL_EXPLORER_DECONV_RCTD_GENE_CUTOFF_REG", "0")),
        "fc_cutoff_reg": float(os.environ.get("SPATIAL_EXPLORER_DECONV_RCTD_FC_CUTOFF_REG", "0")),
        "warnings": warnings,
    }
    r_result = run_rscript(
        _build_rctd_deconvolution_r_body(),
        inputs=payload,
        timeout_sec=int(os.environ.get("SPATIAL_EXPLORER_DECONV_RCTD_TIMEOUT_SECONDS", "1800")),
        cwd=work_dir,
    )
    (out_dir / "rctd_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "rctd_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"RCTD deconvolution R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != DECONVOLUTION_RESULT_SCHEMA_VERSION:
        raise ValueError("RCTD deconvolution adapter returned invalid schema_version")
    if result.get("tool") != "rctd":
        raise ValueError("RCTD deconvolution adapter returned mismatched tool id")
    if not output_csv.exists():
        raise ValueError("RCTD deconvolution adapter output_csv does not exist")
    matrix = pd.read_csv(output_csv, index_col=0)
    normalized = _row_normalize_composition(matrix)
    zero_rows = normalized.sum(axis=1) <= 0
    if bool(zero_rows.any()):
        if "unassigned" not in normalized.columns:
            normalized["unassigned"] = 0.0
        normalized.loc[zero_rows, "unassigned"] = 1.0
    normalized.to_csv(output_csv)
    result["n_spots"] = int(normalized.shape[0])
    result["n_cell_types"] = int(normalized.shape[1])
    result["n_reference_items"] = int(normalized.shape[1])
    result["cell_type_names"] = [str(col) for col in normalized.columns]
    result["output_csv"] = output_csv.as_posix()
    result["warnings"] = list(result.get("warnings") or warnings)
    if bool(zero_rows.any()):
        result["warnings"].append(
            f"assigned {int(zero_rows.sum())} zero-composition RCTD reject rows to explicit unassigned column"
        )
    _write_json(result_json, result)
    return result_json


def _build_card_deconvolution_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(CARD)
})

read_expression <- function(path) {
  df <- read.csv(path, check.names = FALSE, row.names = 1)
  mat <- as.matrix(df)
  storage.mode(mat) <- "numeric"
  mat <- round(mat)
  mat[mat < 0] <- 0
  mat
}

row_normalize <- function(mat) {
  mat[mat < 0] <- 0
  row_sums <- rowSums(mat)
  nonzero <- row_sums > 0
  mat[nonzero, ] <- sweep(mat[nonzero, , drop = FALSE], 1, row_sums[nonzero], "/")
  mat
}

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
set.seed(as.integer(inputs$seed))
ref_counts <- read_expression(inputs$reference_expr_csv)
spatial_counts <- read_expression(inputs$spatial_expr_csv)
sc_meta <- read.csv(inputs$reference_meta_csv, check.names = FALSE, row.names = 1)
coords_df <- read.csv(inputs$coords_csv, check.names = FALSE)
if (!("label" %in% colnames(sc_meta))) {
  stop("reference_meta_csv missing label column")
}
if (!("sample" %in% colnames(sc_meta))) {
  sc_meta$sample <- "sample1"
}
if (ncol(ref_counts) != nrow(sc_meta)) {
  stop("reference meta row count does not match reference matrix columns")
}
sc_meta <- sc_meta[colnames(ref_counts), , drop = FALSE]
if (!all(c("cell_id", "x", "y") %in% colnames(coords_df))) {
  stop("coords_csv missing cell_id/x/y columns")
}
coords <- coords_df[, c("x", "y")]
rownames(coords) <- as.character(coords_df$cell_id)
coords <- coords[colnames(spatial_counts), , drop = FALSE]
if (any(!is.finite(as.matrix(coords)))) {
  stop("CARD spatial coordinates contain non-finite values")
}
ct_select <- sort(unique(as.character(sc_meta$label)))
card_obj <- createCARDObject(
  sc_count = ref_counts,
  sc_meta = sc_meta,
  spatial_count = spatial_counts,
  spatial_location = coords,
  ct.varname = "label",
  ct.select = ct_select,
  sample.varname = "sample",
  minCountGene = as.numeric(inputs$min_count_gene),
  minCountSpot = as.numeric(inputs$min_count_spot)
)
card_obj <- CARD_deconvolution(CARD_object = card_obj)
composition <- row_normalize(as.matrix(card_obj@Proportion_CARD))
if (nrow(composition) == 0 || ncol(composition) == 0) {
  stop("CARD returned an empty proportion matrix")
}
write.csv(composition, inputs$output_csv)
out <- list(
  schema_version = "deconvolution_result.v1",
  tool = "card",
  spatial_dataset = inputs$spatial_h5ad,
  reference_dataset = inputs$reference_h5ad,
  mode = "card_ref",
  label_column = inputs$label_column,
  matrix_orientation = "spots_by_cell_types",
  n_reference_items = ncol(composition),
  n_spots = nrow(composition),
  n_cell_types = ncol(composition),
  cell_type_names = colnames(composition),
  n_genes = nrow(card_obj@spatial_countMat),
  output_csv = inputs$output_csv,
  warnings = inputs$warnings
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def run_card_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 600,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    seed: int = 13,
) -> Path:
    """Run bounded CARD deconvolution and write deconvolution_result.v1."""
    import anndata as ad
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(seed)
    min_cells_per_type = int(os.environ.get("SPATIAL_EXPLORER_DECONV_CARD_MIN_CELLS_PER_TYPE", "2"))
    label_values = reference.obs[label_column].astype(str)
    label_counts = label_values.value_counts()
    eligible_labels = set(label_counts[label_counts >= min_cells_per_type].index.astype(str))
    reference = reference[label_values.isin(eligible_labels).to_numpy(), :].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no cell types meeting CARD min_cells_per_type")
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        labels = reference.obs[label_column].astype(str).to_numpy()
        selected: list[int] = []
        for label in sorted(set(labels)):
            label_idx = np.flatnonzero(labels == label)
            take = min(min_cells_per_type, len(label_idx))
            selected.extend(rng.choice(label_idx, size=take, replace=False).tolist())
        selected_set = set(selected)
        remaining = np.array([idx for idx in range(reference.n_obs) if idx not in selected_set])
        n_remaining = max_reference_cells - len(selected)
        if n_remaining > 0 and len(remaining) > 0:
            selected.extend(rng.choice(remaining, size=min(n_remaining, len(remaining)), replace=False).tolist())
        keep = np.sort(np.array(selected, dtype=int))
        reference = reference[keep, :].copy()
    if max_spots > 0 and spatial.n_obs > max_spots:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spots, replace=False))
        spatial = spatial[keep, :].copy()

    work_dir = Path(tempfile.mkdtemp(prefix="card_deconv_adapter_", dir=out_dir.resolve().as_posix()))
    reference_expr_csv = _adata_to_expression_csv(reference, work_dir / "reference_expr.csv")
    spatial_expr_csv = _adata_to_expression_csv(spatial, work_dir / "spatial_expr.csv")
    reference_meta_csv = work_dir / "reference_meta.csv"
    pd.DataFrame(
        {
            "label": reference.obs[label_column].astype(str).to_numpy(),
            "sample": "sample1",
        },
        index=reference.obs_names.astype(str),
    ).to_csv(reference_meta_csv)
    coords_csv = _write_spatial_coords_csv(spatial, work_dir / "spatial_coords.csv")
    output_csv = (out_dir / "deconvolution_result.v1.csv").resolve()
    result_json = out_dir / "deconvolution_result.v1.json"
    min_count_gene = float(os.environ.get("SPATIAL_EXPLORER_DECONV_CARD_MIN_COUNT_GENE", "0"))
    min_count_spot = float(os.environ.get("SPATIAL_EXPLORER_DECONV_CARD_MIN_COUNT_SPOT", "0"))
    warnings = [
        f"bounded CARD deconvolution trial: max_spots={max_spots}, "
        f"max_reference_cells={max_reference_cells}, max_genes={max_genes}",
        "CARD createCARDObject/CARD_deconvolution used with minCountGene/minCountSpot relaxed for bounded contract execution",
        "output matrix is normalized spot-by-cell-type proportions",
        "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
    ]
    payload = {
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "reference_expr_csv": reference_expr_csv.as_posix(),
        "spatial_expr_csv": spatial_expr_csv.as_posix(),
        "reference_meta_csv": reference_meta_csv.as_posix(),
        "coords_csv": coords_csv.as_posix(),
        "output_csv": output_csv.as_posix(),
        "seed": int(seed),
        "min_count_gene": min_count_gene,
        "min_count_spot": min_count_spot,
        "warnings": warnings,
    }
    r_result = run_rscript(
        _build_card_deconvolution_r_body(),
        inputs=payload,
        timeout_sec=int(os.environ.get("SPATIAL_EXPLORER_DECONV_CARD_TIMEOUT_SECONDS", "1800")),
        cwd=work_dir,
    )
    (out_dir / "card_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "card_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"CARD deconvolution R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != DECONVOLUTION_RESULT_SCHEMA_VERSION:
        raise ValueError("CARD deconvolution adapter returned invalid schema_version")
    if result.get("tool") != "card":
        raise ValueError("CARD deconvolution adapter returned mismatched tool id")
    if not output_csv.exists():
        raise ValueError("CARD deconvolution adapter output_csv does not exist")
    matrix = pd.read_csv(output_csv, index_col=0)
    normalized = _row_normalize_composition(matrix)
    zero_rows = normalized.sum(axis=1) <= 0
    if bool(zero_rows.any()):
        if "unassigned" not in normalized.columns:
            normalized["unassigned"] = 0.0
        normalized.loc[zero_rows, "unassigned"] = 1.0
    normalized.to_csv(output_csv)
    result["n_spots"] = int(normalized.shape[0])
    result["n_cell_types"] = int(normalized.shape[1])
    result["n_reference_items"] = int(normalized.shape[1])
    result["cell_type_names"] = [str(col) for col in normalized.columns]
    result["output_csv"] = output_csv.as_posix()
    result["warnings"] = list(result.get("warnings") or warnings)
    if bool(zero_rows.any()):
        result["warnings"].append(
            f"assigned {int(zero_rows.sum())} zero-composition CARD rows to explicit unassigned column"
        )
    _write_json(result_json, result)
    return result_json


def _build_spatialdwls_deconvolution_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(Giotto)
})

read_expression <- function(path) {
  df <- read.csv(path, check.names = FALSE, row.names = 1)
  mat <- as.matrix(df)
  storage.mode(mat) <- "numeric"
  mat[!is.finite(mat)] <- 0
  mat[mat < 0] <- 0
  mat
}

row_normalize <- function(mat) {
  mat[mat < 0] <- 0
  row_sums <- rowSums(mat)
  nonzero <- row_sums > 0
  mat[nonzero, ] <- sweep(mat[nonzero, , drop = FALSE], 1, row_sums[nonzero], "/")
  mat
}

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
set.seed(as.integer(inputs$seed))
ref_counts <- read_expression(inputs$reference_expr_csv)
spatial_counts <- read_expression(inputs$spatial_expr_csv)
labels_df <- read.csv(inputs$reference_labels_csv, check.names = FALSE)
if (!("label" %in% colnames(labels_df))) {
  stop("reference_labels_csv missing label column")
}
if (ncol(ref_counts) != nrow(labels_df)) {
  stop("reference label count does not match reference matrix columns")
}
labels <- as.character(labels_df$label)
names(labels) <- colnames(ref_counts)
gene_keep <- intersect(rownames(ref_counts), rownames(spatial_counts))
gene_keep <- gene_keep[rowSums(ref_counts[gene_keep, , drop = FALSE]) > 0 &
                         rowSums(spatial_counts[gene_keep, , drop = FALSE]) > 0]
if (length(gene_keep) < as.integer(inputs$min_shared_genes)) {
  stop("not enough shared expressed genes for Giotto SpatialDWLS")
}
ref_counts <- ref_counts[gene_keep, , drop = FALSE]
spatial_counts <- spatial_counts[gene_keep, , drop = FALSE]
ref_var <- apply(ref_counts, 1, stats::var)
spatial_var <- apply(spatial_counts, 1, stats::var)
gene_keep <- rownames(ref_counts)[is.finite(ref_var) & is.finite(spatial_var) & ref_var > 0 & spatial_var >= 0]
if (length(gene_keep) < as.integer(inputs$min_shared_genes)) {
  stop("not enough non-constant shared genes for Giotto SpatialDWLS")
}
ref_counts <- ref_counts[gene_keep, , drop = FALSE]
spatial_counts <- spatial_counts[gene_keep, , drop = FALSE]
sign_genes <- rownames(ref_counts)
sign_matrix <- Giotto::makeSignMatrixDWLSfromMatrix(
  matrix = ref_counts,
  sign_gene = sign_genes,
  cell_type_vector = labels
)
if (nrow(sign_matrix) == 0 || ncol(sign_matrix) == 0) {
  stop("Giotto DWLS signature matrix is empty")
}
sign_var <- apply(sign_matrix, 1, stats::var)
gene_keep <- rownames(sign_matrix)[is.finite(sign_var) & sign_var > 0]
if (length(gene_keep) < as.integer(inputs$min_shared_genes)) {
  stop("not enough variable signature genes for Giotto SpatialDWLS")
}
sign_matrix <- sign_matrix[gene_keep, , drop = FALSE]
spatial_counts <- spatial_counts[gene_keep, , drop = FALSE]
dwls_raw <- Giotto:::optimize_deconvolute_dwls(
  exp = spatial_counts,
  Signature = sign_matrix
)
dwls_raw[!is.finite(dwls_raw)] <- 0
composition <- row_normalize(t(as.matrix(dwls_raw)))
if (nrow(composition) == 0 || ncol(composition) == 0) {
  stop("Giotto DWLS returned an empty deconvolution matrix")
}
write.csv(composition, inputs$output_csv)
out <- list(
  schema_version = "deconvolution_result.v1",
  tool = "spatialdwls",
  spatial_dataset = inputs$spatial_h5ad,
  reference_dataset = inputs$reference_h5ad,
  mode = "giotto_dwls_direct",
  label_column = inputs$label_column,
  matrix_orientation = "spots_by_cell_types",
  n_reference_items = ncol(composition),
  n_spots = nrow(composition),
  n_cell_types = ncol(composition),
  cell_type_names = colnames(composition),
  n_genes = nrow(sign_matrix),
  engine = "Giotto",
  giotto_version = as.character(utils::packageVersion("Giotto")),
  output_csv = inputs$output_csv,
  warnings = inputs$warnings
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def _deconv_cap(explicit: int | None, env_var: str, default: int) -> int:
    """Resolve a deconvolution cap: explicit arg wins, else the env var (set by --benchmark /
    fidelity), else the conservative default. Lets --benchmark actually lift the SpatialDWLS caps."""
    if explicit is not None:
        return int(explicit)
    return int(os.environ.get(env_var, str(default)))


def _dwls_library_normalize(adata: Any, scale: float = 6000.0) -> Any:
    """Scale each row to ``scale`` using its full-transcriptome library size (``obs['_se_libsize']``).

    The library size is recorded before gene subsetting, so this equals normalising on all
    genes and then keeping the signature genes — the Giotto order of operations.
    """
    import scipy.sparse as sp

    lib = np.asarray(adata.obs["_se_libsize"], dtype=float)
    lib[~np.isfinite(lib) | (lib <= 0)] = 1.0
    factors = scale / lib
    x = adata.X
    adata.X = (sp.diags(factors) @ x).tocsr() if sp.issparse(x) else np.asarray(x, dtype=float) * factors[:, None]
    return adata


def _write_counts_mtx(adata: Any, prefix: Path) -> None:
    """genes x cells MatrixMarket + name files (a 10,000-cell reference as dense CSV runs to gigabytes)."""
    import scipy.io
    import scipy.sparse as sp

    scipy.io.mmwrite(f"{prefix}.mtx", sp.csr_matrix(adata.X).T.tocoo())
    Path(f"{prefix}_genes.txt").write_text("\n".join(adata.var_names.astype(str)) + "\n", encoding="utf-8")
    Path(f"{prefix}_cells.txt").write_text("\n".join(adata.obs_names.astype(str)) + "\n", encoding="utf-8")


def _run_spatialdwls_spatialbenchmarking(*, spatial_h5ad: Path, reference_h5ad: Path, out_dir: Path,
                                         label_column: str, seed: int) -> Path:
    """SpatialDWLS as SpatialBenchmarking's Codes/Deconvolution/SpatialDWLS_pipeline.r runs it (Giotto runDWLSDeconv):
    Leiden clusters of the spots restrict which cell types each spot can hold; signature = mean of 2^normalized - 1
    over scran one-vs-all markers (rank <= 100 per type); n_cell = 20. Full count matrices, as the pipeline loads."""
    import anndata as ad
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    work_dir = Path(tempfile.mkdtemp(prefix="spatialdwls_sb_", dir=out_dir.resolve().as_posix()))
    _write_counts_mtx(reference, work_dir / "sc")
    _write_counts_mtx(spatial, work_dir / "st")
    labels_csv = work_dir / "sc_labels.csv"
    pd.DataFrame({"cell_id": reference.obs_names.astype(str),
                  "label": reference.obs[label_column].astype(str).to_numpy()}).to_csv(labels_csv, index=False)
    output_csv = (out_dir / "deconvolution_result.v1.csv").resolve()
    payload = {
        "reference_prefix": (work_dir / "sc").as_posix(), "spatial_prefix": (work_dir / "st").as_posix(),
        "labels_csv": labels_csv.as_posix(), "output_csv": output_csv.as_posix(), "seed": int(seed),
        "python_path": sys.executable, "spatial_h5ad": spatial_h5ad.as_posix(), "reference_h5ad": reference_h5ad.as_posix(),
        "label_column": label_column,
        "warnings": ["SpatialBenchmarking SpatialDWLS_pipeline.r ported to Giotto "
                     "(runDWLSDeconv, Leiden res 0.4 / k 15 / PCA 1:10, scran markers rank<=100, n_cell 20); "
                     "UMAP / signPCA only drew figures there and are skipped"],
    }
    r_result = run_rscript(_build_spatialdwls_spatialbenchmarking_r_body(), inputs=payload,
                           timeout_sec=int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPATIALDWLS_TIMEOUT_SECONDS", "1800")),
                           cwd=work_dir)
    (out_dir / "spatialdwls_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "spatialdwls_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"SpatialDWLS (SpatialBenchmarking protocol) R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != DECONVOLUTION_RESULT_SCHEMA_VERSION or not output_csv.exists():
        raise ValueError("SpatialDWLS (SpatialBenchmarking protocol) returned no result")
    return _write_json(out_dir / "deconvolution_result.v1.json", result)


def _build_spatialdwls_spatialbenchmarking_r_body() -> str:
    return r"""
suppressPackageStartupMessages({ library(jsonlite); library(Matrix); library(Giotto) })
if (!requireNamespace("Rfast", quietly = TRUE)) {
  # Giotto's DWLS calls only Rfast::rowMaxs; an exact base-R stand-in in a private library for this process
  shim_lib <- file.path(tempdir(), "rfast_shim_lib"); dir.create(shim_lib, showWarnings = FALSE)
  pkg <- file.path(tempdir(), "Rfast"); dir.create(file.path(pkg, "R"), recursive = TRUE, showWarnings = FALSE)
  writeLines(c("Package: Rfast", "Version: 0.0.0.9000", "Title: rowMaxs stand-in", "Description: rowMaxs only.",
               "License: GPL-2", "Encoding: UTF-8"), file.path(pkg, "DESCRIPTION"))
  writeLines("export(rowMaxs)", file.path(pkg, "NAMESPACE"))
  writeLines("rowMaxs <- function(x, value = FALSE) if (isTRUE(value)) apply(x, 1, max) else max.col(x, ties.method = 'first')",
             file.path(pkg, "R", "rowMaxs.R"))
  install.packages(pkg, repos = NULL, type = "source", lib = shim_lib, quiet = TRUE)
  .libPaths(c(shim_lib, .libPaths()))
}
inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
set.seed(as.integer(inputs$seed))
read_mtx <- function(prefix) {
  m <- as(readMM(paste0(prefix, ".mtx")), "CsparseMatrix")
  rownames(m) <- readLines(paste0(prefix, "_genes.txt")); colnames(m) <- readLines(paste0(prefix, "_cells.txt"))
  m
}
sc_counts <- read_mtx(inputs$reference_prefix)
st_counts <- read_mtx(inputs$spatial_prefix)
lab <- read.csv(inputs$labels_csv, check.names = FALSE, colClasses = "character")
labels <- setNames(lab$label, lab$cell_id)
instrs <- createGiottoInstructions(python_path = inputs$python_path, show_plot = FALSE, return_plot = FALSE, save_plot = FALSE)
st <- createGiottoObject(expression = st_counts, instructions = instrs)
st <- normalizeGiotto(st)
st <- calculateHVF(st)
fd <- fDataDT(st)
st <- runPCA(st, feats_to_use = fd[fd$hvf == "yes", ]$feat_ID, scale_unit = FALSE)
st <- createNearestNetwork(st, dimensions_to_use = 1:10, k = 15)
st <- doLeidenCluster(st, resolution = 0.4, n_iterations = 1000)
sc <- createGiottoObject(expression = sc_counts, instructions = instrs)
sc <- normalizeGiotto(sc)
sc <- addCellMetadata(sc, new_metadata = data.frame(cell_ID = colnames(sc_counts), leiden_clus = labels[colnames(sc_counts)]),
                      by_column = TRUE, column_cell_ID = "cell_ID")
markers <- findMarkers_one_vs_all(sc, method = "scran", expression_values = "normalized", cluster_column = "leiden_clus")
sig_genes <- unique(markers$feats[markers$ranking <= 100])
norm_exp <- getExpression(sc, values = "normalized", output = "matrix")
norm_exp@x <- 2^(norm_exp@x) - 1
id <- labels[colnames(norm_exp)]
sub <- norm_exp[sig_genes, , drop = FALSE]
types <- unique(id)
sign <- sapply(types, function(t) Matrix::rowMeans(sub[, id == t, drop = FALSE]))
colnames(sign) <- types
st <- runDWLSDeconv(st, sign_matrix = sign, n_cell = 20)
res <- getSpatialEnrichment(st, name = "DWLS", output = "data.table")
comp <- as.matrix(res[, setdiff(colnames(res), "cell_ID"), with = FALSE])
rownames(comp) <- res$cell_ID
comp[!is.finite(comp)] <- 0
write.csv(comp, inputs$output_csv)
out <- list(
  schema_version = "deconvolution_result.v1", tool = "spatialdwls",
  spatial_dataset = inputs$spatial_h5ad, reference_dataset = inputs$reference_h5ad,
  mode = "giotto_runDWLSDeconv_spatialbenchmarking", label_column = inputs$label_column,
  matrix_orientation = "spots_by_cell_types", n_reference_items = ncol(comp), n_spots = nrow(comp),
  n_cell_types = ncol(comp), cell_type_names = colnames(comp), n_genes = length(sig_genes),
  n_spot_clusters = length(unique(pDataDT(st)$leiden_clus)), engine = "Giotto",
  giotto_version = as.character(utils::packageVersion("Giotto")), output_csv = inputs$output_csv,
  warnings = inputs$warnings
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
"""


def run_spatialdwls_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int | None = None,
    max_reference_cells: int | None = None,
    max_genes: int | None = None,
    label_column: str = "celltype_subset",
    seed: int = 13,
) -> Path:
    """Run Giotto SpatialDWLS and write deconvolution_result.v1.

    Caps default to the SPATIAL_EXPLORER_DECONV_MAX_* env vars (set to 100k/5k by --benchmark via
    the fidelity resolver) so a benchmark run uses the FULL reference + gene set; the prior hardcoded
    600-cell / 300-gene defaults silently bounded the signature and halved JSD quality. Explicit
    args still override. Mirrors the STAMapper env-cap wiring for cell_type."""
    if os.environ.get("SPATIAL_EXPLORER_DECONV_SPATIALDWLS_PROTOCOL", "").strip().lower() == "spatialbenchmarking":
        return _run_spatialdwls_spatialbenchmarking(spatial_h5ad=spatial_h5ad, reference_h5ad=reference_h5ad,
                                                    out_dir=out_dir, label_column=label_column, seed=seed)
    import anndata as ad
    from spatial_explorer.bridges.r_bridge import run_rscript

    max_spots = _deconv_cap(max_spots, "SPATIAL_EXPLORER_DECONV_MAX_SPOTS", 120)
    max_reference_cells = _deconv_cap(max_reference_cells, "SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS", 600)
    max_genes = _deconv_cap(max_genes, "SPATIAL_EXPLORER_DECONV_MAX_GENES", 300)
    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")
    # Library sizes over ALL genes, taken before any gene subsetting (see _dwls_library_normalize).
    reference.obs["_se_libsize"] = np.asarray(reference.X.sum(axis=1)).ravel()
    spatial.obs["_se_libsize"] = np.asarray(spatial.X.sum(axis=1)).ravel()

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(seed)
    min_cells_per_type = int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPATIALDWLS_MIN_CELLS_PER_TYPE", "2"))
    label_values = reference.obs[label_column].astype(str)
    label_counts = label_values.value_counts()
    eligible_labels = set(label_counts[label_counts >= min_cells_per_type].index.astype(str))
    reference = reference[label_values.isin(eligible_labels).to_numpy(), :].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no cell types meeting SpatialDWLS min_cells_per_type")
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        labels = reference.obs[label_column].astype(str).to_numpy()
        selected: list[int] = []
        for label in sorted(set(labels)):
            label_idx = np.flatnonzero(labels == label)
            take = min(min_cells_per_type, len(label_idx))
            selected.extend(rng.choice(label_idx, size=take, replace=False).tolist())
        selected_set = set(selected)
        remaining = np.array([idx for idx in range(reference.n_obs) if idx not in selected_set])
        n_remaining = max_reference_cells - len(selected)
        if n_remaining > 0 and len(remaining) > 0:
            selected.extend(rng.choice(remaining, size=min(n_remaining, len(remaining)), replace=False).tolist())
        keep = np.sort(np.array(selected, dtype=int))
        reference = reference[keep, :].copy()
    if max_spots > 0 and spatial.n_obs > max_spots:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spots, replace=False))
        spatial = spatial[keep, :].copy()

    # OPT-18 (1): restrict the DWLS signature to cell-type-specific Gini markers
    # (Giotto SpatialDWLS protocol) rather than all variance-selected HVGs, which
    # over-smooths the proportions. The R side is unchanged (it builds the signature
    # from sign_genes <- rownames(ref_counts)); select_gini_markers falls back to all
    # genes when too few qualify, so the R min_shared_genes floor is never starved.
    gini_top_n = int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPATIALDWLS_GINI_TOP_N", "50"))
    gini_min_markers = int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPATIALDWLS_MIN_SHARED_GENES", "10"))
    marker_idx = select_gini_markers(
        reference.X,
        reference.obs[label_column].astype(str).to_numpy(),
        top_n_per_type=gini_top_n,
        min_markers=gini_min_markers,
    )
    if 0 < len(marker_idx) < reference.n_vars:
        marker_genes = reference.var_names[marker_idx]
        reference = reference[:, marker_genes].copy()
        spatial = spatial[:, marker_genes].copy()

    # Giotto's DWLS works on library-size-normalised, non-log expression for BOTH the signature
    # and the spots (runDWLSDeconv: normalizeGiotto scalefactor 6000, then 2^x - 1). Raw counts put
    # a spot (sum of ~10 cells) an order of magnitude above the single-cell signature and the
    # quadratic program turns numerically infeasible ("constraints are inconsistent, no solution",
    # seen on SpatialBenchmarking dataset14).
    reference = _dwls_library_normalize(reference)
    spatial = _dwls_library_normalize(spatial)

    work_dir = Path(tempfile.mkdtemp(prefix="spatialdwls_deconv_adapter_", dir=out_dir.resolve().as_posix()))
    reference_expr_csv = _adata_to_expression_csv(reference, work_dir / "reference_expr.csv")
    spatial_expr_csv = _adata_to_expression_csv(spatial, work_dir / "spatial_expr.csv")
    reference_labels_csv = work_dir / "reference_labels.csv"
    pd.DataFrame(
        {
            "cell_id": reference.obs_names.astype(str),
            "label": reference.obs[label_column].astype(str).to_numpy(),
        }
    ).to_csv(reference_labels_csv, index=False)
    output_csv = (out_dir / "deconvolution_result.v1.csv").resolve()
    result_json = out_dir / "deconvolution_result.v1.json"
    warnings = [
        f"bounded Giotto SpatialDWLS deconvolution trial: max_spots={max_spots}, "
        f"max_reference_cells={max_reference_cells}, max_genes={max_genes}",
        "uses Giotto makeSignMatrixDWLSfromMatrix and internal optimize_deconvolute_dwls on matrix inputs",
        f"signature genes restricted to cell-type-specific Gini markers (top {gini_top_n}/type, "
        f"{int(reference.n_vars)} genes) per the SpatialDWLS protocol",
        "host R route is used because current Giotto Docker images lack quadprog for DWLS",
        "output matrix is normalized spot-by-cell-type proportions",
        "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
    ]
    payload = {
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "reference_expr_csv": reference_expr_csv.as_posix(),
        "spatial_expr_csv": spatial_expr_csv.as_posix(),
        "reference_labels_csv": reference_labels_csv.as_posix(),
        "output_csv": output_csv.as_posix(),
        "seed": int(seed),
        "min_shared_genes": int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPATIALDWLS_MIN_SHARED_GENES", "10")),
        "warnings": warnings,
    }
    r_result = run_rscript(
        _build_spatialdwls_deconvolution_r_body(),
        inputs=payload,
        timeout_sec=int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPATIALDWLS_TIMEOUT_SECONDS", "1800")),
        cwd=work_dir,
    )
    (out_dir / "spatialdwls_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "spatialdwls_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"SpatialDWLS deconvolution R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != DECONVOLUTION_RESULT_SCHEMA_VERSION:
        raise ValueError("SpatialDWLS deconvolution adapter returned invalid schema_version")
    if result.get("tool") != "spatialdwls":
        raise ValueError("SpatialDWLS deconvolution adapter returned mismatched tool id")
    if not output_csv.exists():
        raise ValueError("SpatialDWLS deconvolution adapter output_csv does not exist")
    matrix = pd.read_csv(output_csv, index_col=0)
    normalized = _row_normalize_composition(matrix)
    zero_rows = normalized.sum(axis=1) <= 0
    if bool(zero_rows.any()):
        if "unassigned" not in normalized.columns:
            normalized["unassigned"] = 0.0
        normalized.loc[zero_rows, "unassigned"] = 1.0
    normalized.to_csv(output_csv)
    result["n_spots"] = int(normalized.shape[0])
    result["n_cell_types"] = int(normalized.shape[1])
    result["n_reference_items"] = int(normalized.shape[1])
    result["cell_type_names"] = [str(col) for col in normalized.columns]
    result["output_csv"] = output_csv.as_posix()
    result["warnings"] = list(result.get("warnings") or warnings)
    if bool(zero_rows.any()):
        result["warnings"].append(
            f"assigned {int(zero_rows.sum())} zero-composition SpatialDWLS rows to explicit unassigned column"
        )
    _write_json(result_json, result)
    return result_json


def _build_spatialdecon_deconvolution_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
})

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
if (!requireNamespace("SpatialDecon", quietly = TRUE)) {
  source_root <- inputs$source_root
  if (!nzchar(source_root) || !dir.exists(source_root)) {
    stop("R package SpatialDecon is required, or inputs$source_root must point to local source")
  }
  source(file.path(source_root, "R/deconLNR.R"))
  source(file.path(source_root, "R/algorithm2.R"))
  source(file.path(source_root, "R/flagOutliers.R"))
  source(file.path(source_root, "R/convertCellScoresToCounts.R"))
  source(file.path(source_root, "R/convertCellTypes.R"))
  source(file.path(source_root, "R/spatialdecon.R"))
}

read_expression <- function(path) {
  df <- read.csv(path, check.names = FALSE, row.names = 1)
  mat <- as.matrix(df)
  storage.mode(mat) <- "numeric"
  mat[!is.finite(mat)] <- 0
  mat[mat < 0] <- 0
  mat
}

row_normalize <- function(mat) {
  mat[!is.finite(mat)] <- 0
  mat[mat < 0] <- 0
  row_sums <- rowSums(mat)
  nonzero <- row_sums > 0
  mat[nonzero, ] <- sweep(mat[nonzero, , drop = FALSE], 1, row_sums[nonzero], "/")
  mat
}

set.seed(as.integer(inputs$seed))
spatial_counts <- read_expression(inputs$spatial_expr_csv)
profile <- read_expression(inputs$profile_matrix_csv)
gene_keep <- intersect(rownames(profile), rownames(spatial_counts))
gene_keep <- gene_keep[rowSums(profile[gene_keep, , drop = FALSE]) > 0 &
                         rowSums(spatial_counts[gene_keep, , drop = FALSE]) > 0]
if (length(gene_keep) < as.integer(inputs$min_shared_genes)) {
  stop("not enough shared expressed genes for SpatialDecon")
}
profile <- profile[gene_keep, , drop = FALSE]
spatial_counts <- spatial_counts[gene_keep, , drop = FALSE]
profile_var <- apply(profile, 1, stats::var)
spatial_var <- apply(spatial_counts, 1, stats::var)
gene_keep <- rownames(profile)[is.finite(profile_var) & is.finite(spatial_var) & profile_var > 0 & spatial_var >= 0]
if (length(gene_keep) < as.integer(inputs$min_shared_genes)) {
  stop("not enough variable shared genes for SpatialDecon")
}
profile <- profile[gene_keep, , drop = FALSE]
spatial_counts <- spatial_counts[gene_keep, , drop = FALSE]
background <- matrix(
  as.numeric(inputs$background_floor),
  nrow = nrow(spatial_counts),
  ncol = ncol(spatial_counts),
  dimnames = dimnames(spatial_counts)
)
if (requireNamespace("SpatialDecon", quietly = TRUE)) {
  fit <- SpatialDecon::spatialdecon(
    norm = spatial_counts,
    bg = background,
    X = profile,
    resid_thresh = as.numeric(inputs$resid_thresh),
    lower_thresh = as.numeric(inputs$lower_thresh),
    align_genes = TRUE,
    maxit = as.integer(inputs$maxit)
  )
  version <- as.character(utils::packageVersion("SpatialDecon"))
} else {
  fit <- spatialdecon(
    norm = spatial_counts,
    bg = background,
    X = profile,
    resid_thresh = as.numeric(inputs$resid_thresh),
    lower_thresh = as.numeric(inputs$lower_thresh),
    align_genes = TRUE,
    maxit = as.integer(inputs$maxit)
  )
  version <- "local_source"
}
composition <- fit$prop_of_all
if (is.null(composition)) {
  composition <- row_normalize(t(as.matrix(fit$beta)))
} else {
  composition <- t(as.matrix(composition))
}
if (nrow(composition) == 0 || ncol(composition) == 0) {
  stop("SpatialDecon returned an empty deconvolution matrix")
}
composition <- row_normalize(composition)
write.csv(composition, inputs$output_csv)
out <- list(
  schema_version = "deconvolution_result.v1",
  tool = "spatialdecon",
  spatial_dataset = inputs$spatial_h5ad,
  reference_dataset = inputs$reference_h5ad,
  mode = "spatialdecon_profile_matrix",
  label_column = inputs$label_column,
  matrix_orientation = "spots_by_cell_types",
  n_reference_items = ncol(composition),
  n_spots = nrow(composition),
  n_cell_types = ncol(composition),
  cell_type_names = colnames(composition),
  n_genes = nrow(spatial_counts),
  engine = "SpatialDecon",
  spatialdecon_version = version,
  output_csv = inputs$output_csv,
  warnings = inputs$warnings
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def run_spatialdecon_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 600,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    seed: int = 13,
) -> Path:
    """Run bounded SpatialDecon and write deconvolution_result.v1."""
    import anndata as ad
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(seed)
    min_cells_per_type = int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPATIALDECON_MIN_CELLS_PER_TYPE", "2"))
    label_values = reference.obs[label_column].astype(str)
    label_counts = label_values.value_counts()
    eligible_labels = set(label_counts[label_counts >= min_cells_per_type].index.astype(str))
    reference = reference[label_values.isin(eligible_labels).to_numpy(), :].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no cell types meeting SpatialDecon min_cells_per_type")
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        labels = reference.obs[label_column].astype(str).to_numpy()
        selected: list[int] = []
        for label in sorted(set(labels)):
            label_idx = np.flatnonzero(labels == label)
            take = min(min_cells_per_type, len(label_idx))
            selected.extend(rng.choice(label_idx, size=take, replace=False).tolist())
        selected_set = set(selected)
        remaining = np.array([idx for idx in range(reference.n_obs) if idx not in selected_set])
        n_remaining = max_reference_cells - len(selected)
        if n_remaining > 0 and len(remaining) > 0:
            selected.extend(rng.choice(remaining, size=min(n_remaining, len(remaining)), replace=False).tolist())
        keep = np.sort(np.array(selected, dtype=int))
        reference = reference[keep, :].copy()
    if max_spots > 0 and spatial.n_obs > max_spots:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spots, replace=False))
        spatial = spatial[keep, :].copy()

    work_dir = Path(tempfile.mkdtemp(prefix="spatialdecon_deconv_adapter_", dir=out_dir.resolve().as_posix()))
    spatial_expr_csv = _adata_to_expression_csv(spatial, work_dir / "spatial_expr.csv")
    profile_matrix_csv = _write_reference_profile_csv(
        reference,
        label_column=label_column,
        path=work_dir / "profile_matrix.csv",
    )
    output_csv = (out_dir / "deconvolution_result.v1.csv").resolve()
    result_json = out_dir / "deconvolution_result.v1.json"
    source_root = Path(
        os.environ.get(
            "SPATIAL_EXPLORER_SPATIALDECON_SOURCE_ROOT",
            str(tool_source("deconvolution/SpatialDecon-master/SpatialDecon-master")),
        )
    )
    warnings = [
        f"bounded SpatialDecon deconvolution trial: max_spots={max_spots}, "
        f"max_reference_cells={max_reference_cells}, max_genes={max_genes}",
        "profile matrix is derived by averaging the bounded reference h5ad by label; this is not a GeoMx paper-faithful background/profile bundle",
        "uses a constant low background floor because Visium h5ad inputs do not include GeoMx negative probe background",
        "output matrix is normalized spot-by-cell-type proportions",
        "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
    ]
    payload = {
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "spatial_expr_csv": spatial_expr_csv.as_posix(),
        "profile_matrix_csv": profile_matrix_csv.as_posix(),
        "output_csv": output_csv.as_posix(),
        "seed": int(seed),
        "background_floor": float(os.environ.get("SPATIAL_EXPLORER_DECONV_SPATIALDECON_BACKGROUND_FLOOR", "0.01")),
        "resid_thresh": float(os.environ.get("SPATIAL_EXPLORER_DECONV_SPATIALDECON_RESID_THRESH", "3")),
        "lower_thresh": float(os.environ.get("SPATIAL_EXPLORER_DECONV_SPATIALDECON_LOWER_THRESH", "0.5")),
        "maxit": int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPATIALDECON_MAXIT", "200")),
        "min_shared_genes": int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPATIALDECON_MIN_SHARED_GENES", "100")),
        "warnings": warnings,
        "source_root": source_root.resolve().as_posix() if source_root.exists() else "",
    }
    r_result = run_rscript(
        _build_spatialdecon_deconvolution_r_body(),
        inputs=payload,
        timeout_sec=int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPATIALDECON_TIMEOUT_SECONDS", "1800")),
        cwd=work_dir,
    )
    (out_dir / "spatialdecon_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "spatialdecon_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"SpatialDecon R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != DECONVOLUTION_RESULT_SCHEMA_VERSION:
        raise ValueError("SpatialDecon adapter returned invalid schema_version")
    if result.get("tool") != "spatialdecon":
        raise ValueError("SpatialDecon adapter returned mismatched tool id")
    if not output_csv.exists():
        raise ValueError("SpatialDecon adapter output_csv does not exist")
    matrix = pd.read_csv(output_csv, index_col=0)
    normalized = _row_normalize_composition(matrix)
    zero_rows = normalized.sum(axis=1) <= 0
    if bool(zero_rows.any()):
        if "unassigned" not in normalized.columns:
            normalized["unassigned"] = 0.0
        normalized.loc[zero_rows, "unassigned"] = 1.0
    normalized.to_csv(output_csv)
    result["n_spots"] = int(normalized.shape[0])
    result["n_cell_types"] = int(normalized.shape[1])
    result["n_reference_items"] = int(normalized.shape[1])
    result["cell_type_names"] = [str(col) for col in normalized.columns]
    result["output_csv"] = output_csv.as_posix()
    result["warnings"] = list(result.get("warnings") or warnings)
    if bool(zero_rows.any()):
        result["warnings"].append(
            f"assigned {int(zero_rows.sum())} zero-composition SpatialDecon rows to explicit unassigned column"
        )
    _write_json(result_json, result)
    return result_json


def run_stride_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 600,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    seed: int = 13,
    ntopics: list[int] | None = None,
) -> Path:
    """Run bounded original STRIDE deconvolution and write deconvolution_result.v1."""
    # SpatialBenchmarking hands this tool every gene and lets it pick its own; 0 = no HVG cap
    max_genes = int(os.environ.get("SPATIAL_EXPLORER_DECONV_STRIDE_MAX_GENES", max_genes))
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    # SpatialBenchmarking's STRIDE_pipeline.sh hands STRIDE the full scRNA and spatial matrices: STRIDE picks
    # its markers among all scRNA genes and then keeps those the spatial data also measured (ModelTrain.scLDA).
    # Pre-intersecting changes which genes become markers, so the benchmark path keeps both full.
    full_genes = os.environ.get("SPATIAL_EXPLORER_DECONV_STRIDE_FULL_GENES", "0").strip() == "1"
    if not full_genes:
        reference = reference[:, common_genes].copy()
        spatial = spatial[:, common_genes].copy()
        reference = _select_hvg(reference, max_genes=max_genes)
        spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(seed)
    min_cells_per_type = int(os.environ.get("SPATIAL_EXPLORER_DECONV_STRIDE_MIN_CELLS_PER_TYPE", "2"))
    label_values = reference.obs[label_column].astype(str)
    label_counts = label_values.value_counts()
    eligible_labels = set(label_counts[label_counts >= min_cells_per_type].index.astype(str))
    reference = reference[label_values.isin(eligible_labels).to_numpy(), :].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no cell types meeting STRIDE min_cells_per_type")
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        labels = reference.obs[label_column].astype(str).to_numpy()
        selected: list[int] = []
        for label in sorted(set(labels)):
            label_idx = np.flatnonzero(labels == label)
            take = min(min_cells_per_type, len(label_idx))
            selected.extend(rng.choice(label_idx, size=take, replace=False).tolist())
        selected_set = set(selected)
        remaining = np.array([idx for idx in range(reference.n_obs) if idx not in selected_set])
        n_remaining = max_reference_cells - len(selected)
        if n_remaining > 0 and len(remaining) > 0:
            selected.extend(rng.choice(remaining, size=min(n_remaining, len(remaining)), replace=False).tolist())
        keep = np.sort(np.array(selected, dtype=int))
        reference = reference[keep, :].copy()
    if max_spots > 0 and spatial.n_obs > max_spots:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spots, replace=False))
        spatial = spatial[keep, :].copy()

    work_dir = Path(tempfile.mkdtemp(prefix="stride_deconv_adapter_", dir=out_dir.resolve().as_posix()))
    # STRIDE's MarkerFind reads the cell-type file with pandas index_col=0, which turns purely numeric cell IDs into
    # integers that then match none of the (string) cell names -> KeyError (SB dataset16). The IDs never reach the
    # output (spots x cell types), so give every reference cell a non-numeric name.
    reference = reference.copy()
    reference.obs_names = [f"cell_{name}" for name in reference.obs_names.astype(str)]
    reference_expr_tsv = _adata_to_expression_tsv(reference, work_dir / "sc_count.txt")
    spatial_expr_tsv = _adata_to_expression_tsv(spatial, work_dir / "st_count.txt")
    reference_labels_tsv = _write_reference_labels_tsv(
        reference,
        label_column=label_column,
        path=work_dir / "sc_celltype.txt",
    )
    source_root = Path(os.environ.get("SPATIAL_EXPLORER_STRIDE_SOURCE_ROOT", DEFAULT_STRIDE_SOURCE_ROOT.as_posix()))
    out_prefix = "stride"
    ntopics_env = os.environ.get("SPATIAL_EXPLORER_DECONV_STRIDE_NTOPICS", "").strip()
    n_cell_types = int(reference.obs[label_column].astype(str).nunique())
    if not ntopics and ntopics_env.lower() == "default":
        # STRIDE's own default (Deconvolution.py): train n_celltypes..3*n_celltypes topics, keep the best
        ntopics = list(range(max(2, n_cell_types), 3 * max(2, n_cell_types) + 1))
    ntopics = ntopics or [int(value) for value in ntopics_env.split() if value.strip().isdigit()]
    if not ntopics:
        ntopics = [max(2, n_cell_types)]
    # 'All' = every shared gene; 'default' = no --gene-use, i.e. STRIDE's own top-200 markers per cell type
    # (Deconvolution.py), which is what SpatialBenchmarking's STRIDE_pipeline.sh runs
    gene_use_env = os.environ.get("SPATIAL_EXPLORER_DECONV_STRIDE_GENE_USE", "All").strip()
    gene_use = None if gene_use_env.lower() in {"", "default", "markers"} else gene_use_env
    os.environ.setdefault("MPLBACKEND", "Agg")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    warnings = [
        f"bounded STRIDE original deconvolution trial: max_spots={max_spots}, "
        f"max_reference_cells={max_reference_cells}, max_genes={max_genes}, ntopics={ntopics}, "
        f"gene_use={gene_use or 'STRIDE markers'}, full_genes={full_genes}",
        "uses local STRIDE source package and topic-model deconvolve entrypoint, not retained prediction CSV",
        "output matrix is normalized spot-by-cell-type proportions",
        "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
    ]
    _run_stride_deconvolve(
        source_root=source_root,
        sc_count_file=reference_expr_tsv.as_posix(),
        sc_anno_file=reference_labels_tsv.as_posix(),
        st_count_file=spatial_expr_tsv.as_posix(),
        model_dir=None,
        sc_scale_factor=None,
        st_scale_factor=None,
        out_dir=work_dir.as_posix(),
        out_prefix=out_prefix,
        normalize=True,
        gene_use=gene_use,
        ntopics_list=ntopics,
    )

    stride_output = work_dir / f"{out_prefix}_spot_celltype_frac.txt"
    if not stride_output.exists():
        raise FileNotFoundError(f"STRIDE did not produce expected output: {stride_output}")
    raw = pd.read_csv(stride_output, sep="\t", index_col=0)
    if raw.empty:
        raise ValueError("STRIDE produced an empty spot_celltype_frac matrix")
    matrix = _normalize_with_unassigned(raw)
    matrix.index = matrix.index.astype(str)
    matrix.columns = matrix.columns.astype(str)
    csv_path = out_dir / "deconvolution_result.v1.csv"
    json_path = out_dir / "deconvolution_result.v1.json"
    matrix.to_csv(csv_path)
    row_sums = matrix.sum(axis=1)
    payload = {
        "schema_version": DECONVOLUTION_RESULT_SCHEMA_VERSION,
        "tool": "stride",
        "spatial_dataset": spatial_h5ad.as_posix(),
        "reference_dataset": reference_h5ad.as_posix(),
        "mode": "stride_topic_model_original",
        "label_column": label_column,
        "matrix_orientation": "spots_by_cell_types",
        "n_reference_items": int(matrix.shape[1]),
        "n_spots": int(matrix.shape[0]),
        "n_cell_types": int(matrix.shape[1]),
        "cell_type_names": [str(col) for col in matrix.columns],
        "n_genes": int(spatial.n_vars),
        "source_root": source_root.as_posix(),
        "raw_stride_output": stride_output.as_posix(),
        "output_csv": csv_path.as_posix(),
        "row_sum_min": float(row_sums.min()),
        "row_sum_median": float(row_sums.median()),
        "row_sum_max": float(row_sums.max()),
        "warnings": warnings,
    }
    return _write_json(json_path, payload)


def run_stereoscope_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 600,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    seed: int = 13,
    sc_epochs: int | None = None,
    st_epochs: int | None = None,
) -> Path:
    """Run bounded original stereoscope deconvolution and write deconvolution_result.v1."""
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()
    reference = _filter_positive_expression_axes(reference)
    spatial = spatial[:, reference.var_names].copy()
    spatial = _filter_positive_expression_axes(spatial)
    reference = reference[:, spatial.var_names].copy()

    rng = np.random.default_rng(seed)
    min_cells_per_type = int(os.environ.get("SPATIAL_EXPLORER_DECONV_STEREOSCOPE_MIN_CELLS_PER_TYPE", "2"))
    label_values = reference.obs[label_column].astype(str)
    label_counts = label_values.value_counts()
    eligible_labels = set(label_counts[label_counts >= min_cells_per_type].index.astype(str))
    reference = reference[label_values.isin(eligible_labels).to_numpy(), :].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no cell types meeting stereoscope min_cells_per_type")
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        labels = reference.obs[label_column].astype(str).to_numpy()
        selected: list[int] = []
        for label in sorted(set(labels)):
            label_idx = np.flatnonzero(labels == label)
            take = min(min_cells_per_type, len(label_idx))
            selected.extend(rng.choice(label_idx, size=take, replace=False).tolist())
        selected_set = set(selected)
        remaining = np.array([idx for idx in range(reference.n_obs) if idx not in selected_set])
        n_remaining = max_reference_cells - len(selected)
        if n_remaining > 0 and len(remaining) > 0:
            selected.extend(rng.choice(remaining, size=min(n_remaining, len(remaining)), replace=False).tolist())
        keep = np.sort(np.array(selected, dtype=int))
        reference = reference[keep, :].copy()
    if max_spots > 0 and spatial.n_obs > max_spots:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spots, replace=False))
        spatial = spatial[keep, :].copy()
    reference = _filter_positive_expression_axes(reference)
    spatial = spatial[:, reference.var_names].copy()
    spatial = _filter_positive_expression_axes(spatial)
    reference = reference[:, spatial.var_names].copy()

    work_dir = Path(tempfile.mkdtemp(prefix="stereoscope_deconv_adapter_", dir=out_dir.resolve().as_posix()))
    reference_expr_tsv = _adata_to_cells_by_genes_tsv(reference, work_dir / "sc_counts.tsv")
    spatial_expr_tsv = _adata_to_cells_by_genes_tsv(spatial, work_dir / "st_counts.tsv")
    reference_labels_tsv = _write_stereoscope_reference_labels_tsv(
        reference,
        label_column=label_column,
        path=work_dir / "sc_labels.tsv",
    )
    source_root = Path(
        os.environ.get("SPATIAL_EXPLORER_STEREOSCOPE_SOURCE_ROOT", DEFAULT_STEREOSCOPE_SOURCE_ROOT.as_posix())
    )
    sc_epochs = int(
        sc_epochs
        if sc_epochs is not None
        else os.environ.get("SPATIAL_EXPLORER_DECONV_STEREOSCOPE_SC_EPOCHS", "10")
    )
    st_epochs = int(
        st_epochs
        if st_epochs is not None
        else os.environ.get("SPATIAL_EXPLORER_DECONV_STEREOSCOPE_ST_EPOCHS", "10")
    )
    sc_batch_size_env = os.environ.get("SPATIAL_EXPLORER_DECONV_STEREOSCOPE_SC_BATCH_SIZE")
    st_batch_size_env = os.environ.get("SPATIAL_EXPLORER_DECONV_STEREOSCOPE_ST_BATCH_SIZE")
    learning_rate = float(os.environ.get("SPATIAL_EXPLORER_DECONV_STEREOSCOPE_LEARNING_RATE", "0.01"))
    warnings = [
        f"bounded stereoscope original deconvolution trial: max_spots={max_spots}, "
        f"max_reference_cells={max_reference_cells}, max_genes={max_genes}, "
        f"sc_epochs={sc_epochs}, st_epochs={st_epochs}",
        "uses local stereoscope stsc.run entrypoint, not retained prediction CSV",
        "output matrix is normalized spot-by-cell-type proportions",
        "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
    ]
    _run_stereoscope(
        source_root=source_root,
        sc_count_file=reference_expr_tsv,
        sc_labels_file=reference_labels_tsv,
        st_count_file=spatial_expr_tsv,
        out_dir=work_dir,
        label_colname="bio_celltype",
        sc_epochs=sc_epochs,
        st_epochs=st_epochs,
        sc_batch_size=int(sc_batch_size_env) if sc_batch_size_env else None,
        st_batch_size=int(st_batch_size_env) if st_batch_size_env else None,
        topn_genes=None,
        learning_rate=learning_rate,
        min_sc_counts=float(os.environ.get("SPATIAL_EXPLORER_DECONV_STEREOSCOPE_MIN_SC_COUNTS", "0")),
        min_st_counts=float(os.environ.get("SPATIAL_EXPLORER_DECONV_STEREOSCOPE_MIN_ST_COUNTS", "0")),
        min_cells=float(os.environ.get("SPATIAL_EXPLORER_DECONV_STEREOSCOPE_MIN_CELLS", "0")),
        min_spots=float(os.environ.get("SPATIAL_EXPLORER_DECONV_STEREOSCOPE_MIN_SPOTS", "0")),
    )

    section_dir = work_dir / spatial_expr_tsv.stem
    candidates = sorted(section_dir.glob("W.*.tsv"), key=lambda path: path.stat().st_mtime)
    if not candidates:
        raise FileNotFoundError(f"stereoscope did not produce W.*.tsv under {section_dir}")
    stereoscope_output = candidates[-1]
    raw = pd.read_csv(stereoscope_output, sep="\t", index_col=0)
    if raw.empty:
        raise ValueError("stereoscope produced an empty W proportion matrix")
    raw_numeric = raw.apply(pd.to_numeric, errors="coerce")
    raw_values = raw_numeric.to_numpy(dtype=float, na_value=np.nan)
    nonfinite_entry_count = int((~np.isfinite(raw_values)).sum())
    if nonfinite_entry_count:
        warnings.append(
            f"replaced {nonfinite_entry_count} non-finite stereoscope W entries with zero before normalization"
        )
    matrix = _normalize_with_unassigned(raw_numeric)
    matrix.index = matrix.index.astype(str)
    matrix.columns = matrix.columns.astype(str)
    csv_path = out_dir / "deconvolution_result.v1.csv"
    json_path = out_dir / "deconvolution_result.v1.json"
    matrix.to_csv(csv_path)
    row_sums = matrix.sum(axis=1)
    payload = {
        "schema_version": DECONVOLUTION_RESULT_SCHEMA_VERSION,
        "tool": "stereoscope",
        "spatial_dataset": spatial_h5ad.as_posix(),
        "reference_dataset": reference_h5ad.as_posix(),
        "mode": "stereoscope_original",
        "label_column": label_column,
        "matrix_orientation": "spots_by_cell_types",
        "n_reference_items": int(matrix.shape[1]),
        "n_spots": int(matrix.shape[0]),
        "n_cell_types": int(matrix.shape[1]),
        "cell_type_names": [str(col) for col in matrix.columns],
        "n_genes": int(spatial.n_vars),
        "source_root": source_root.as_posix(),
        "raw_stereoscope_output": stereoscope_output.as_posix(),
        "output_csv": csv_path.as_posix(),
        "row_sum_min": float(row_sums.min()),
        "row_sum_median": float(row_sums.median()),
        "row_sum_max": float(row_sums.max()),
        "nonfinite_entry_count": nonfinite_entry_count,
        "warnings": warnings,
    }
    return _write_json(json_path, payload)


def run_nmfreg_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 600,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    seed: int = 13,
    n_components: int | None = None,
    max_iter: int | None = None,
) -> Path:
    """Run bounded NMFreg-style NMF + NNLS deconvolution and write deconvolution_result.v1."""
    import anndata as ad
    from scipy.optimize import nnls
    from sklearn.decomposition import NMF
    from sklearn.preprocessing import StandardScaler

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()
    reference = _filter_positive_expression_axes(reference)
    spatial = spatial[:, reference.var_names].copy()
    spatial = _filter_positive_expression_axes(spatial)
    reference = reference[:, spatial.var_names].copy()

    rng = np.random.default_rng(seed)
    min_cells_per_type = int(os.environ.get("SPATIAL_EXPLORER_DECONV_NMFREG_MIN_CELLS_PER_TYPE", "2"))
    label_values = reference.obs[label_column].astype(str)
    label_counts = label_values.value_counts()
    eligible_labels = set(label_counts[label_counts >= min_cells_per_type].index.astype(str))
    reference = reference[label_values.isin(eligible_labels).to_numpy(), :].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no cell types meeting NMFreg min_cells_per_type")
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        labels = reference.obs[label_column].astype(str).to_numpy()
        selected: list[int] = []
        for label in sorted(set(labels)):
            label_idx = np.flatnonzero(labels == label)
            take = min(min_cells_per_type, len(label_idx))
            selected.extend(rng.choice(label_idx, size=take, replace=False).tolist())
        selected_set = set(selected)
        remaining = np.array([idx for idx in range(reference.n_obs) if idx not in selected_set])
        n_remaining = max_reference_cells - len(selected)
        if n_remaining > 0 and len(remaining) > 0:
            selected.extend(rng.choice(remaining, size=min(n_remaining, len(remaining)), replace=False).tolist())
        keep = np.sort(np.array(selected, dtype=int))
        reference = reference[keep, :].copy()
    if max_spots > 0 and spatial.n_obs > max_spots:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spots, replace=False))
        spatial = spatial[keep, :].copy()
    reference = _filter_positive_expression_axes(reference)
    spatial = spatial[:, reference.var_names].copy()
    spatial = _filter_positive_expression_axes(spatial)
    reference = reference[:, spatial.var_names].copy()

    reference_x = _dense_matrix(reference.X).astype(float)
    spatial_x = _dense_matrix(spatial.X).astype(float)
    reference_x[reference_x < 0] = 0
    spatial_x[spatial_x < 0] = 0

    reference_totals = reference_x.sum(axis=1)
    spatial_totals = spatial_x.sum(axis=1)
    reference_norm = np.divide(
        reference_x,
        reference_totals[:, None],
        out=np.zeros_like(reference_x, dtype=float),
        where=reference_totals[:, None] > 0,
    )
    spatial_norm = np.divide(
        spatial_x,
        spatial_totals[:, None],
        out=np.zeros_like(spatial_x, dtype=float),
        where=spatial_totals[:, None] > 0,
    )
    scaler = StandardScaler(with_mean=False)
    reference_scaled = scaler.fit_transform(reference_norm)
    spatial_scaled = scaler.transform(spatial_norm)
    reference_scaled = np.asarray(reference_scaled, dtype=float)
    spatial_scaled = np.asarray(spatial_scaled, dtype=float)
    reference_scaled[~np.isfinite(reference_scaled)] = 0.0
    spatial_scaled[~np.isfinite(spatial_scaled)] = 0.0
    reference_scaled[reference_scaled < 0] = 0.0
    spatial_scaled[spatial_scaled < 0] = 0.0

    n_cell_types = int(reference.obs[label_column].astype(str).nunique())
    n_components = int(
        n_components
        if n_components is not None
        else os.environ.get(
            "SPATIAL_EXPLORER_DECONV_NMFREG_COMPONENTS",
            str(max(2, min(20, n_cell_types * 2, reference.n_obs - 1, reference.n_vars - 1))),
        )
    )
    n_components = max(1, min(n_components, reference.n_obs, reference.n_vars))
    max_iter = int(
        max_iter
        if max_iter is not None
        else os.environ.get("SPATIAL_EXPLORER_DECONV_NMFREG_MAX_ITER", "200")
    )
    model = NMF(
        n_components=n_components,
        init="nndsvda" if min(reference_scaled.shape) >= n_components else "random",
        random_state=seed,
        max_iter=max_iter,
        solver=os.environ.get("SPATIAL_EXPLORER_DECONV_NMFREG_SOLVER", "cd"),
        beta_loss=os.environ.get("SPATIAL_EXPLORER_DECONV_NMFREG_BETA_LOSS", "frobenius"),
    )
    reference_factor_loadings = model.fit_transform(reference_scaled)
    basis = np.asarray(model.components_, dtype=float).T
    if basis.shape[0] != spatial_scaled.shape[1]:
        raise ValueError("NMFreg basis gene dimension does not match spatial matrix")

    factor_weights = np.vstack([nnls(basis, spot)[0] for spot in spatial_scaled])
    reference_factor_assignment = np.asarray(reference_factor_loadings.argmax(axis=1), dtype=int)
    labels = reference.obs[label_column].astype(str).to_numpy()
    factor_label_counts = pd.crosstab(
        pd.Series(reference_factor_assignment, name="factor"),
        pd.Series(labels, name="cell_type"),
    )
    cell_type_names = sorted(set(labels))
    for cell_type in cell_type_names:
        if cell_type not in factor_label_counts.columns:
            factor_label_counts[cell_type] = 0
    factor_label_counts = factor_label_counts.reindex(index=range(n_components), fill_value=0)
    factor_to_type = factor_label_counts[cell_type_names].to_numpy(dtype=float)
    empty_factors = factor_to_type.sum(axis=1) <= 0
    if bool(empty_factors.any()):
        factor_to_type[empty_factors, :] = 1.0 / max(1, len(cell_type_names))
    factor_to_type = factor_to_type / factor_to_type.sum(axis=1, keepdims=True)
    composition_values = factor_weights @ factor_to_type
    raw_matrix = pd.DataFrame(
        composition_values,
        index=spatial.obs_names.astype(str),
        columns=cell_type_names,
    )
    raw_values = raw_matrix.to_numpy(dtype=float, na_value=np.nan)
    nonfinite_entry_count = int((~np.isfinite(raw_values)).sum())
    matrix = _normalize_with_unassigned(raw_matrix)
    csv_path = out_dir / "deconvolution_result.v1.csv"
    json_path = out_dir / "deconvolution_result.v1.json"
    raw_factor_csv = out_dir / "nmfreg_factor_weights.v1.csv"
    factor_map_csv = out_dir / "nmfreg_factor_celltype_map.v1.csv"
    pd.DataFrame(
        factor_weights,
        index=spatial.obs_names.astype(str),
        columns=[f"factor_{idx}" for idx in range(n_components)],
    ).to_csv(raw_factor_csv)
    pd.DataFrame(
        factor_to_type,
        index=[f"factor_{idx}" for idx in range(n_components)],
        columns=cell_type_names,
    ).to_csv(factor_map_csv)
    matrix.to_csv(csv_path)
    row_sums = matrix.sum(axis=1)
    warnings = [
        f"bounded NMFreg original-style NMF+NNLS trial: max_spots={max_spots}, "
        f"max_reference_cells={max_reference_cells}, max_genes={max_genes}, "
        f"n_components={n_components}, max_iter={max_iter}",
        "implements the NMFreg tutorial core algorithm: NMF basis on labeled reference followed by NNLS regression of spatial spots",
        "factor-to-cell-type mapping is inferred from labeled reference cells assigned to each NMF factor",
        "output matrix is normalized spot-by-cell-type proportions",
        "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
    ]
    if nonfinite_entry_count:
        warnings.append(f"replaced {nonfinite_entry_count} non-finite NMFreg entries with zero before normalization")
    payload = {
        "schema_version": DECONVOLUTION_RESULT_SCHEMA_VERSION,
        "tool": "nmfreg",
        "spatial_dataset": spatial_h5ad.as_posix(),
        "reference_dataset": reference_h5ad.as_posix(),
        "mode": "nmfreg_nmf_nnls_original",
        "label_column": label_column,
        "matrix_orientation": "spots_by_cell_types",
        "n_reference_items": int(matrix.shape[1]),
        "n_spots": int(matrix.shape[0]),
        "n_cell_types": int(matrix.shape[1]),
        "cell_type_names": [str(col) for col in matrix.columns],
        "n_genes": int(spatial.n_vars),
        "n_components": int(n_components),
        "raw_factor_weights_csv": raw_factor_csv.as_posix(),
        "factor_celltype_map_csv": factor_map_csv.as_posix(),
        "output_csv": csv_path.as_posix(),
        "row_sum_min": float(row_sums.min()),
        "row_sum_median": float(row_sums.median()),
        "row_sum_max": float(row_sums.max()),
        "nonfinite_entry_count": nonfinite_entry_count,
        "warnings": warnings,
    }
    return _write_json(json_path, payload)


def run_spicemix_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 0,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    seed: int = 13,
    n_factors: int | None = None,
    max_iter: int | None = None,
    init_nmf_iter: int | None = None,
) -> Path:
    """Run bounded original SpiceMix and write deconvolution_result.v1."""
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    spatial = ad.read_h5ad(spatial_h5ad)
    if max_genes > 0:
        spatial = _select_hvg(spatial, max_genes=max_genes)
    spatial = _filter_positive_expression_axes(spatial)
    rng = np.random.default_rng(seed)
    if max_spots > 0 and spatial.n_obs > max_spots:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spots, replace=False))
        spatial = spatial[keep, :].copy()
    spatial = _filter_positive_expression_axes(spatial)
    work_dir = Path(tempfile.mkdtemp(prefix="spicemix_deconv_adapter_", dir=out_dir.resolve().as_posix()))
    dataset_dir = _prepare_spicemix_dataset(spatial, work_dir / "spicemix_dataset", seed=seed)
    result_h5 = work_dir / "results" / "SpiceMix.h5"
    source_root = Path(os.environ.get("SPATIAL_EXPLORER_SPICEMIX_SOURCE_ROOT", DEFAULT_SPICEMIX_SOURCE_ROOT.as_posix()))
    n_factors = int(
        n_factors
        if n_factors is not None
        else os.environ.get("SPATIAL_EXPLORER_DECONV_SPICEMIX_FACTORS", "3")
    )
    n_factors = max(2, min(n_factors, max(2, spatial.n_obs - 1), max(2, spatial.n_vars - 1)))
    max_iter = int(
        max_iter
        if max_iter is not None
        else os.environ.get("SPATIAL_EXPLORER_DECONV_SPICEMIX_MAX_ITER", "10")
    )
    init_nmf_iter = int(
        init_nmf_iter
        if init_nmf_iter is not None
        else os.environ.get("SPATIAL_EXPLORER_DECONV_SPICEMIX_INIT_NMF_ITER", "1")
    )
    _run_spicemix(
        source_root=source_root,
        dataset_dir=dataset_dir,
        result_h5=result_h5,
        n_factors=n_factors,
        max_iter=max_iter,
        init_nmf_iter=init_nmf_iter,
        seed=seed,
        use_spatial=os.environ.get("SPATIAL_EXPLORER_DECONV_SPICEMIX_USE_SPATIAL", "[False]"),
        device=os.environ.get("SPATIAL_EXPLORER_DECONV_SPICEMIX_DEVICE", "cpu"),
        num_threads=int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPICEMIX_NUM_THREADS", "1")),
    )
    latent, iteration_key = _latest_h5_iteration_matrix(result_h5, "latent_states/XT/0")
    if latent.shape[0] != spatial.n_obs:
        raise ValueError(f"SpiceMix latent state row count {latent.shape[0]} does not match spots {spatial.n_obs}")
    matrix = pd.DataFrame(
        latent,
        index=spatial.obs_names.astype(str),
        columns=[f"spicemix_factor_{idx}" for idx in range(latent.shape[1])],
    )
    warnings = [
        f"bounded SpiceMix original run: max_spots={max_spots}, max_genes={max_genes}, "
        f"K={n_factors}, max_iter={max_iter}, init_NMF_iter={init_nmf_iter}",
        "uses local SpiceMix original PyTorch implementation and H5 latent state output, not retained prediction CSV",
        f"bounded stability setting use_spatial={os.environ.get('SPATIAL_EXPLORER_DECONV_SPICEMIX_USE_SPATIAL', '[False]')}",
        "SpiceMix is reference-free; output columns are reference-free latent factors, not named biological cell types",
        "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
    ]
    return _write_deconvolution_contract(
        tool="spicemix",
        mode="spicemix_original_latent_factors",
        matrix=matrix,
        out_dir=out_dir,
        spatial_dataset=spatial_h5ad,
        reference_dataset=reference_h5ad if reference_h5ad else None,
        label_column=None,
        n_genes=int(spatial.n_vars),
        warnings=warnings,
        extra_payload={
            "source_root": source_root.as_posix(),
            "native_result_h5": result_h5.as_posix(),
            "native_iteration": str(iteration_key),
            "n_factors": int(latent.shape[1]),
            "use_spatial": os.environ.get("SPATIAL_EXPLORER_DECONV_SPICEMIX_USE_SPATIAL", "[False]"),
            "max_reference_cells": int(max_reference_cells),
        },
    )


def proportion_consensus(members: list[pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Element-wise MEAN of N DSTG proportion matrices (spots x cell_types) -> variance-reduced consensus.

    The deconv analog of cell_type's ``consensus_vote``. Each member is a spots x cell_types proportion
    DataFrame (rows ~sum to 1). Returns ``(consensus, confidence)``: ``consensus`` is the per-cell
    element-wise mean renormalized so rows sum to 1 (an ENSEMBLE, NEVER best-of-N — no member is selected
    by accuracy, and GT is never involved); ``confidence`` carries a per-spot ``mean_member_variance``
    column (mean over cell types of the across-member variance — low variance = high agreement = confident).
    """
    if not members:
        raise ValueError("proportion_consensus requires >=1 member")
    ref = members[0]
    aligned = [m.reindex(index=ref.index, columns=ref.columns).fillna(0.0) for m in members]
    stack = np.stack([a.to_numpy(dtype=float) for a in aligned], axis=0)  # (N, spots, types)
    mean = stack.mean(axis=0)
    row_sums = mean.sum(axis=1, keepdims=True)
    row_sums[row_sums == 0] = 1.0
    consensus = pd.DataFrame(mean / row_sums, index=ref.index, columns=ref.columns)
    variance = stack.var(axis=0).mean(axis=1)  # per-spot mean across-member variance
    confidence = pd.DataFrame({"mean_member_variance": variance}, index=ref.index)
    return consensus, confidence


def _run_original_gcn_deconvolution_adapter(
    *,
    tool: str,
    mode: str,
    runner: Any,
    source_root: Path,
    spatial_h5ad: Path,
    reference_h5ad: Path,
    out_dir: Path,
    max_spots: int,
    max_reference_cells: int,
    max_genes: int,
    label_column: str,
    seed: int,
    epochs: int | None,
    pseudo_spots: int | None,
    lower_cellnum: int | None,
    upper_cellnum: int | None,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    spatial, reference = _select_common_bounded_spatial_reference(
        spatial_h5ad=spatial_h5ad,
        reference_h5ad=reference_h5ad,
        label_column=label_column,
        max_spots=max_spots,
        max_reference_cells=max_reference_cells,
        max_genes=max_genes,
        seed=seed,
    )
    reference_matrix = _dense_matrix(reference.X).astype(float)
    spatial_matrix = _dense_matrix(spatial.X).astype(float)
    reference_matrix[reference_matrix < 0] = 0.0
    spatial_matrix[spatial_matrix < 0] = 0.0
    epochs = int(epochs if epochs is not None else os.environ.get(f"SPATIAL_EXPLORER_DECONV_{tool.upper()}_EPOCHS", "2"))
    pseudo_spots = int(
        pseudo_spots
        if pseudo_spots is not None
        else os.environ.get(f"SPATIAL_EXPLORER_DECONV_{tool.upper()}_PSEUDO_SPOTS", "40")
    )
    lower_cellnum = int(
        lower_cellnum
        if lower_cellnum is not None
        else os.environ.get(f"SPATIAL_EXPLORER_DECONV_{tool.upper()}_LOWER_CELLNUM", "2")
    )
    upper_cellnum = int(
        upper_cellnum
        if upper_cellnum is not None
        else os.environ.get(f"SPATIAL_EXPLORER_DECONV_{tool.upper()}_UPPER_CELLNUM", "5")
    )
    n_members = max(1, int(os.environ.get("SPATIAL_EXPLORER_DECONV_N_MEMBERS", "5")))
    base_seed = seed

    def _member(member_seed: int) -> pd.DataFrame:
        return runner(
            tool=tool,
            source_root=source_root,
            spatial_matrix=spatial_matrix,
            reference_matrix=reference_matrix,
            reference_labels=reference.obs[label_column].astype(str).to_numpy(),
            spot_names=spatial.obs_names.astype(str).to_list(),
            epochs=epochs,
            pseudo_spots=pseudo_spots,
            lower_cellnum=lower_cellnum,
            upper_cellnum=upper_cellnum,
            seed=member_seed,
        )

    consensus_payload: dict[str, Any] = {}
    if n_members == 1:
        # N=1 -> single run (behaviorally identical to the legacy path).
        final_prediction = _member(base_seed)
    else:
        # N>1 -> independent DSTG members; deploy the element-wise MEAN consensus (deconv_consensus opt).
        # DSTG's TensorFlow weight init is UNSEEDED, so members diverge even at a fixed seed.
        member_preds: list[pd.DataFrame] = []
        member_failures: list[str] = []
        for i in range(n_members):
            member_dir = out_dir / f"member_{i}"
            member_dir.mkdir(parents=True, exist_ok=True)
            try:
                pred = _member(base_seed + i)
            except Exception as exc:  # quorum: one member must not kill the consensus
                member_failures.append(f"member_{i} (seed={base_seed + i}): {exc}")
                continue
            pred.to_csv(member_dir / f"{tool}_original_predict_output.v1.csv")
            member_preds.append(pred)
        if len(member_preds) < 2:
            raise RuntimeError(
                f"deconv consensus needs >=2 surviving members, got {len(member_preds)}/{n_members}. "
                f"Failures: {member_failures}"
            )
        final_prediction, confidence = proportion_consensus(member_preds)
        confidence_csv = out_dir / f"{tool}_consensus_confidence.v1.csv"
        confidence.to_csv(confidence_csv)
        consensus_payload = {
            "consensus": True,
            "n_members": len(member_preds),
            "n_members_requested": n_members,
            "mean_member_variance": float(confidence["mean_member_variance"].mean()),
            "member_failures": member_failures,
            "consensus_confidence_csv": confidence_csv.as_posix(),
        }

    raw_csv = out_dir / f"{tool}_original_predict_output.v1.csv"
    final_prediction.to_csv(raw_csv)
    warnings = [
        f"bounded {tool.upper()} original TensorFlow GCN model run: max_spots={max_spots}, "
        f"max_reference_cells={max_reference_cells}, max_genes={max_genes}, epochs={epochs}, "
        f"pseudo_spots={pseudo_spots}",
        "uses local original TensorFlow GCN model code and fresh h5ad-derived pseudo-spot training data, not retained prediction CSV",
        "output matrix is normalized spot-by-cell-type proportions",
        "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
    ]
    if consensus_payload:
        warnings.append(
            f"deconv_consensus: deployed output is the element-wise MEAN of {consensus_payload['n_members']} "
            f"independent DSTG members (unseeded TF init; NOT best-of-N); "
            f"mean_member_variance={consensus_payload['mean_member_variance']:.5f}"
        )
        if consensus_payload["member_failures"]:
            warnings.append(
                f"[{len(consensus_payload['member_failures'])}/{n_members} members failed and were excluded]"
            )
    return _write_deconvolution_contract(
        tool=tool,
        mode=mode,
        matrix=final_prediction,
        out_dir=out_dir,
        spatial_dataset=spatial_h5ad,
        reference_dataset=reference_h5ad,
        label_column=label_column,
        n_genes=int(spatial.n_vars),
        warnings=warnings,
        extra_payload={
            "source_root": source_root.as_posix(),
            "raw_predict_output": raw_csv.as_posix(),
            "epochs": int(epochs),
            "pseudo_spots": int(pseudo_spots),
            **consensus_payload,
        },
    )


def run_dstg_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 600,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    seed: int = 13,
    epochs: int | None = None,
    pseudo_spots: int | None = None,
    lower_cellnum: int | None = None,
    upper_cellnum: int | None = None,
) -> Path:
    """Run bounded original DSTG TensorFlow GCN and write deconvolution_result.v1."""
    source_root = Path(os.environ.get("SPATIAL_EXPLORER_DSTG_SOURCE_ROOT", DEFAULT_DSTG_SOURCE_ROOT.as_posix()))
    return _run_original_gcn_deconvolution_adapter(
        tool="dstg",
        mode="dstg_original_gcn",
        runner=_run_dstg_original_gcn,
        source_root=source_root,
        spatial_h5ad=spatial_h5ad,
        reference_h5ad=reference_h5ad,
        out_dir=out_dir,
        max_spots=max_spots,
        max_reference_cells=max_reference_cells,
        max_genes=max_genes,
        label_column=label_column,
        seed=seed,
        epochs=epochs,
        pseudo_spots=pseudo_spots,
        lower_cellnum=lower_cellnum,
        upper_cellnum=upper_cellnum,
    )


def run_sd2_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 600,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    seed: int = 13,
    epochs: int | None = None,
    pseudo_spots: int | None = None,
    lower_cellnum: int | None = None,
    upper_cellnum: int | None = None,
) -> Path:
    """Run bounded original SD2 TensorFlow GCN and write deconvolution_result.v1."""
    source_root = Path(os.environ.get("SPATIAL_EXPLORER_SD2_SOURCE_ROOT", DEFAULT_SD2_SOURCE_ROOT.as_posix()))
    return _run_original_gcn_deconvolution_adapter(
        tool="sd2",
        mode="sd2_original_gcn",
        runner=_run_sd2_original_gcn,
        source_root=source_root,
        spatial_h5ad=spatial_h5ad,
        reference_h5ad=reference_h5ad,
        out_dir=out_dir,
        max_spots=max_spots,
        max_reference_cells=max_reference_cells,
        max_genes=max_genes,
        label_column=label_column,
        seed=seed,
        epochs=epochs,
        pseudo_spots=pseudo_spots,
        lower_cellnum=lower_cellnum,
        upper_cellnum=upper_cellnum,
    )


def run_berglund_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 0,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    seed: int = 13,
    n_factors: int | None = None,
    iterations: int | None = None,
) -> Path:
    """Run bounded Berglund std-poisson factorization and write deconvolution_result.v1."""
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    spatial = ad.read_h5ad(spatial_h5ad)
    if max_genes > 0:
        spatial = _select_hvg(spatial, max_genes=max_genes)
    spatial = _filter_positive_expression_axes(spatial)
    rng = np.random.default_rng(seed)
    if max_spots > 0 and spatial.n_obs > max_spots:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spots, replace=False))
        spatial = spatial[keep, :].copy()
    spatial = _filter_positive_expression_axes(spatial)
    work_dir = Path(tempfile.mkdtemp(prefix="berglund_deconv_adapter_", dir=out_dir.resolve().as_posix()))
    counts_tsv = work_dir / "spatial_counts.tsv"
    counts = pd.DataFrame(
        np.rint(_dense_matrix(spatial.X).astype(float).clip(min=0.0)).astype(int).T,
        index=spatial.var_names.astype(str),
        columns=[
            f"{float(idx)}x0" if "spatial" not in spatial.obsm else f"{float(np.asarray(spatial.obsm['spatial'])[i, 0])}x{float(np.asarray(spatial.obsm['spatial'])[i, 1])}"
            for i, idx in enumerate(range(spatial.n_obs))
        ],
    )
    counts.index.name = "gene"
    counts.to_csv(counts_tsv, sep="\t")
    spot_name_map = pd.DataFrame(
        {"std_spot_name": counts.columns.astype(str), "spot_id": spatial.obs_names.astype(str)}
    )
    spot_map_csv = work_dir / "std_spot_name_map.csv"
    spot_name_map.to_csv(spot_map_csv, index=False)
    output_prefix = work_dir / "std_output_"
    n_factors = int(
        n_factors
        if n_factors is not None
        else os.environ.get("SPATIAL_EXPLORER_DECONV_BERGLUND_FACTORS", "3")
    )
    n_factors = max(2, min(n_factors, max(2, spatial.n_obs - 1), max(2, spatial.n_vars - 1)))
    iterations = int(
        iterations
        if iterations is not None
        else os.environ.get("SPATIAL_EXPLORER_DECONV_BERGLUND_ITERATIONS", "10")
    )
    _run_berglund_std_poisson(
        counts_tsv=counts_tsv,
        output_prefix=output_prefix,
        n_factors=n_factors,
        iterations=iterations,
        top=max_genes,
    )
    theta, raw_matrix_path = _read_berglund_std_output_matrix(
        output_prefix,
        spot_names=spatial.obs_names.astype(str).to_list(),
    )
    warnings = [
        f"bounded Berglund std-poisson original run: max_spots={max_spots}, max_genes={max_genes}, "
        f"types={n_factors}, iterations={iterations}",
        "uses local std-poisson binary from Berglund et al. source, not retained prediction CSV",
        f"parsed native std-poisson spot-factor matrix: {raw_matrix_path.name}",
    ]
    naming: dict[str, Any] = {}
    try:
        gene_profiles = _read_berglund_gene_factor_profiles(output_prefix, factor_names=list(theta.columns))
        mapping, corr = _name_latent_factors_by_reference(
            gene_profiles,
            reference_h5ad=reference_h5ad,
            label_column=label_column,
            max_reference_cells=max_reference_cells,
            seed=seed,
        )
    except (FileNotFoundError, OSError, ValueError, KeyError) as exc:
        warnings.append(
            "Berglund/std-poisson is reference-free factorization; factors left unnamed "
            f"(no usable reference for naming: {exc})"
        )
    else:
        corr_csv = out_dir / "berglund_factor_celltype_correlation.v1.csv"
        out_dir.mkdir(parents=True, exist_ok=True)
        corr.to_csv(corr_csv)
        theta = _aggregate_factors_to_cell_types(theta, mapping)
        naming = {
            "factor_to_cell_type": mapping,
            "factor_naming": "pearson(factor gene contributions, reference cell-type mean profile), best match per factor",
            "factor_celltype_correlation_csv": corr_csv.as_posix(),
        }
        warnings.append(
            "factors named after the best-correlated reference cell type; reference types no factor "
            "matched are absent (proportion 0), several factors can share one type"
        )
    source_root = Path(os.environ.get("SPATIAL_EXPLORER_BERGLUND_SOURCE_ROOT", DEFAULT_BERGLUND_SOURCE_ROOT.as_posix()))
    return _write_deconvolution_contract(
        tool="berglund",
        mode="berglund_std_poisson_original",
        matrix=theta,
        out_dir=out_dir,
        spatial_dataset=spatial_h5ad,
        reference_dataset=reference_h5ad if reference_h5ad else None,
        label_column=label_column if naming else None,
        n_genes=int(spatial.n_vars),
        warnings=warnings,
        extra_payload={
            "source_root": source_root.as_posix(),
            "counts_tsv": counts_tsv.as_posix(),
            "raw_theta": raw_matrix_path.as_posix(),
            "raw_matrix_kind": raw_matrix_path.name,
            "spot_name_map_csv": spot_map_csv.as_posix(),
            "n_factors": int(n_factors),
            "max_reference_cells": int(max_reference_cells),
            "label_column_requested": label_column,
            **naming,
        },
    )


def _build_stdeconvolve_deconvolution_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(STdeconvolve)
})

read_expression <- function(path) {
  df <- read.csv(path, check.names = FALSE, row.names = 1)
  mat <- as.matrix(df)
  storage.mode(mat) <- "numeric"
  mat[!is.finite(mat)] <- 0
  mat <- round(mat)
  mat[mat < 0] <- 0
  mat
}

row_normalize <- function(mat) {
  mat[!is.finite(mat)] <- 0
  mat[mat < 0] <- 0
  row_sums <- rowSums(mat)
  nonzero <- row_sums > 0
  mat[nonzero, ] <- sweep(mat[nonzero, , drop = FALSE], 1, row_sums[nonzero], "/")
  mat
}

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
set.seed(as.integer(inputs$seed))
spatial_counts <- read_expression(inputs$spatial_expr_csv)
spatial_counts <- spatial_counts[rowSums(spatial_counts) > 0, colSums(spatial_counts) > 0, drop = FALSE]
if (nrow(spatial_counts) < as.integer(inputs$min_genes) || ncol(spatial_counts) < as.integer(inputs$min_spots)) {
  stop("not enough expressed genes/spots for STdeconvolve")
}
corpus <- restrictCorpus(
  spatial_counts,
  removeAbove = as.numeric(inputs$remove_above),
  removeBelow = as.numeric(inputs$remove_below),
  alpha = as.numeric(inputs$alpha),
  nTopOD = min(as.integer(inputs$n_top_od), nrow(spatial_counts)),
  plot = FALSE,
  verbose = FALSE
)
if (nrow(corpus) < as.integer(inputs$min_genes) || ncol(corpus) < as.integer(inputs$min_spots)) {
  stop("STdeconvolve corpus too small after feature filtering")
}
ks <- seq(as.integer(inputs$min_k), as.integer(inputs$max_k), by = 1)
ks <- ks[ks >= 2 & ks < ncol(corpus)]
if (length(ks) == 0) {
  ks <- min(2, max(1, ncol(corpus) - 1))
}
ldas <- fitLDA(
  t(as.matrix(corpus)),
  Ks = ks,
  seed = as.integer(inputs$seed),
  perc.rare.thresh = as.numeric(inputs$perc_rare_thresh),
  ncores = as.integer(inputs$ncores),
  plot = FALSE,
  verbose = FALSE
)
opt <- optimalModel(models = ldas, opt = "min")
bt <- getBetaTheta(
  opt,
  corpus = t(as.matrix(corpus)),
  perc.filt = as.numeric(inputs$perc_filt),
  betaScale = as.numeric(inputs$beta_scale),
  verbose = FALSE
)
theta <- as.matrix(bt$theta)
if (nrow(theta) == 0 || ncol(theta) == 0) {
  stop("STdeconvolve returned empty theta matrix")
}
colnames(theta) <- paste0("topic_", seq_len(ncol(theta)))
composition <- row_normalize(theta)
write.csv(composition, inputs$output_csv)
beta <- as.matrix(bt$beta)
rownames(beta) <- paste0("topic_", seq_len(nrow(beta)))
write.csv(beta, inputs$beta_csv)
out <- list(
  schema_version = "deconvolution_result.v1",
  tool = "stdeconvolve",
  spatial_dataset = inputs$spatial_h5ad,
  reference_dataset = NULL,
  mode = "reference_free_lda_topics",
  label_column = NULL,
  matrix_orientation = "spots_by_cell_types",
  n_reference_items = ncol(composition),
  n_spots = nrow(composition),
  n_cell_types = ncol(composition),
  cell_type_names = colnames(composition),
  n_genes = nrow(corpus),
  selected_k = ncol(composition),
  stdeconvolve_version = as.character(utils::packageVersion("STdeconvolve")),
  output_csv = inputs$output_csv,
  warnings = inputs$warnings
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def run_stdeconvolve_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 0,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    seed: int = 13,
) -> Path:
    """Run bounded reference-free STdeconvolve and write deconvolution_result.v1."""
    import anndata as ad
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    spatial = ad.read_h5ad(spatial_h5ad)
    spatial = _select_hvg(spatial, max_genes=max_genes)
    rng = np.random.default_rng(seed)
    if max_spots > 0 and spatial.n_obs > max_spots:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spots, replace=False))
        spatial = spatial[keep, :].copy()

    work_dir = Path(tempfile.mkdtemp(prefix="stdeconvolve_deconv_adapter_", dir=out_dir.resolve().as_posix()))
    spatial_expr_csv = _adata_to_expression_csv(spatial, work_dir / "spatial_expr.csv")
    output_csv = (out_dir / "deconvolution_result.v1.csv").resolve()
    result_json = out_dir / "deconvolution_result.v1.json"
    min_k = int(os.environ.get("SPATIAL_EXPLORER_DECONV_STDECONVOLVE_MIN_K", "2"))
    max_k = int(os.environ.get("SPATIAL_EXPLORER_DECONV_STDECONVOLVE_MAX_K", "4"))
    warnings = [
        f"bounded STdeconvolve reference-free trial: max_spots={max_spots}, max_genes={max_genes}, Ks={min_k}:{max_k}",
        "STdeconvolve outputs latent LDA topics; topic_* columns are not named biological cell types without downstream annotation",
        "output matrix is normalized spot-by-topic proportions under the deconvolution_result.v1 shape contract",
        "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
    ]
    payload = {
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "spatial_expr_csv": spatial_expr_csv.as_posix(),
        "output_csv": output_csv.as_posix(),
        "beta_csv": (out_dir / "stdeconvolve_topic_beta.v1.csv").resolve().as_posix(),
        "seed": int(seed),
        "min_k": min_k,
        "max_k": max(min_k, max_k),
        "ncores": int(os.environ.get("SPATIAL_EXPLORER_DECONV_STDECONVOLVE_NCORES", "1")),
        "remove_above": float(os.environ.get("SPATIAL_EXPLORER_DECONV_STDECONVOLVE_REMOVE_ABOVE", "1.0")),
        "remove_below": float(os.environ.get("SPATIAL_EXPLORER_DECONV_STDECONVOLVE_REMOVE_BELOW", "0.0")),
        "alpha": float(os.environ.get("SPATIAL_EXPLORER_DECONV_STDECONVOLVE_ALPHA", "0.05")),
        "n_top_od": int(os.environ.get("SPATIAL_EXPLORER_DECONV_STDECONVOLVE_N_TOP_OD", str(max(2, max_genes)))),
        "perc_rare_thresh": float(os.environ.get("SPATIAL_EXPLORER_DECONV_STDECONVOLVE_PERC_RARE_THRESH", "0.0")),
        "perc_filt": float(os.environ.get("SPATIAL_EXPLORER_DECONV_STDECONVOLVE_PERC_FILT", "0.0")),
        "beta_scale": float(os.environ.get("SPATIAL_EXPLORER_DECONV_STDECONVOLVE_BETA_SCALE", "1000")),
        "min_genes": int(os.environ.get("SPATIAL_EXPLORER_DECONV_STDECONVOLVE_MIN_GENES", "2")),
        "min_spots": int(os.environ.get("SPATIAL_EXPLORER_DECONV_STDECONVOLVE_MIN_SPOTS", "3")),
        "warnings": warnings,
    }
    r_result = run_rscript(
        _build_stdeconvolve_deconvolution_r_body(),
        inputs=payload,
        timeout_sec=int(os.environ.get("SPATIAL_EXPLORER_DECONV_STDECONVOLVE_TIMEOUT_SECONDS", "1800")),
        cwd=work_dir,
    )
    (out_dir / "stdeconvolve_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "stdeconvolve_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"STdeconvolve R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != DECONVOLUTION_RESULT_SCHEMA_VERSION:
        raise ValueError("STdeconvolve adapter returned invalid schema_version")
    if result.get("tool") != "stdeconvolve":
        raise ValueError("STdeconvolve adapter returned mismatched tool id")
    if not output_csv.exists():
        raise ValueError("STdeconvolve adapter output_csv does not exist")
    matrix = pd.read_csv(output_csv, index_col=0)
    result["warnings"] = list(result.get("warnings") or warnings)
    beta_csv = out_dir / "stdeconvolve_topic_beta.v1.csv"
    try:
        mapping, corr = _name_latent_factors_by_reference(
            pd.read_csv(beta_csv, index_col=0),
            reference_h5ad=reference_h5ad,
            label_column=label_column,
            max_reference_cells=max_reference_cells,
            seed=seed,
        )
    except (FileNotFoundError, OSError, ValueError, KeyError) as exc:
        result["warnings"].append(f"topics left unnamed (no usable reference for naming): {exc}")
    else:
        corr_csv = out_dir / "stdeconvolve_topic_celltype_correlation.v1.csv"
        corr.to_csv(corr_csv)
        matrix = _aggregate_factors_to_cell_types(matrix, mapping)
        result["topic_to_cell_type"] = mapping
        result["topic_naming"] = "pearson(topic beta, reference cell-type mean profile), best match per topic"
        result["topic_celltype_correlation_csv"] = corr_csv.as_posix()
        result["label_column"] = label_column
        result["reference_dataset"] = Path(reference_h5ad).as_posix()
        result["warnings"] = [w for w in result["warnings"] if "not named biological cell types" not in w]
        result["warnings"].append(
            "topics named after the best-correlated reference cell type; reference types no topic "
            "matched are absent (proportion 0), several topics can share one type"
        )
    normalized = _normalize_with_unassigned(matrix)
    normalized.to_csv(output_csv, index_label="spot_id")
    result["n_spots"] = int(normalized.shape[0])
    result["n_cell_types"] = int(normalized.shape[1])
    result["n_reference_items"] = int(normalized.shape[1])
    result["cell_type_names"] = [str(col) for col in normalized.columns]
    result["output_csv"] = output_csv.as_posix()
    zero_rows = _row_normalize_composition(matrix).sum(axis=1) <= 0
    if bool(zero_rows.any()):
        result["warnings"].append(
            f"assigned {int(zero_rows.sum())} zero-composition STdeconvolve rows to explicit unassigned column"
        )
    _write_json(result_json, result)
    return result_json


def _build_spotlight_deconvolution_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(SPOTlight)
})

read_expression <- function(path) {
  df <- read.csv(path, check.names = FALSE, row.names = 1)
  mat <- as.matrix(df)
  storage.mode(mat) <- "numeric"
  mat[mat < 0] <- 0
  rownames(mat) <- as.character(rownames(mat))
  mat
}

row_normalize <- function(mat) {
  mat[mat < 0] <- 0
  row_sums <- rowSums(mat)
  nonzero <- row_sums > 0
  mat[nonzero, ] <- sweep(mat[nonzero, , drop = FALSE], 1, row_sums[nonzero], "/")
  mat
}

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
set.seed(as.integer(inputs$seed))
ref_counts <- read_expression(inputs$reference_expr_csv)
spatial_counts <- read_expression(inputs$spatial_expr_csv)
labels_df <- read.csv(
  inputs$reference_labels_csv,
  check.names = FALSE,
  colClasses = c(cell_id = "character", label = "character")
)
mgs <- read.csv(
  inputs$marker_csv,
  check.names = FALSE,
  colClasses = c(gene = "character", cluster = "character", weight = "numeric")
)
if (!("label" %in% colnames(labels_df))) {
  stop("reference_labels_csv missing label column")
}
if (ncol(ref_counts) != nrow(labels_df)) {
  stop("reference label count does not match reference matrix columns")
}
if (!all(c("gene", "cluster", "weight") %in% colnames(mgs))) {
  stop("marker_csv must contain gene/cluster/weight columns")
}
mgs$gene <- as.character(mgs$gene)
mgs$cluster <- as.character(mgs$cluster)
mgs$weight <- as.numeric(mgs$weight)
common_genes <- intersect(intersect(rownames(ref_counts), rownames(spatial_counts)), as.character(mgs$gene))
if (length(common_genes) < as.integer(inputs$min_marker_genes)) {
  stop("not enough shared marker genes for SPOTlight deconvolution")
}
ref_counts <- ref_counts[common_genes, , drop = FALSE]
spatial_counts <- spatial_counts[common_genes, , drop = FALSE]
mgs <- mgs[mgs$gene %in% common_genes, , drop = FALSE]
groups <- as.character(labels_df$label)
names(groups) <- colnames(ref_counts)
mod_ls <- SPOTlight::trainNMF(
  x = ref_counts,
  y = rownames(spatial_counts),
  groups = groups,
  mgs = mgs,
  n_top = as.integer(inputs$n_top),
  gene_id = "gene",
  group_id = "cluster",
  weight_id = "weight",
  scale = TRUE,
  verbose = FALSE,
  maxit = as.integer(inputs$maxit),
  threads = as.integer(inputs$threads)
)
decon <- SPOTlight::runDeconvolution(
  x = spatial_counts,
  mod = mod_ls[["mod"]],
  ref = mod_ls[["topic"]],
  scale = TRUE,
  min_prop = as.numeric(inputs$min_prop),
  verbose = FALSE,
  threads = as.integer(inputs$threads)
)
composition <- row_normalize(as.matrix(decon[[1]]))
write.csv(composition, inputs$output_csv, row.names = TRUE, quote = TRUE)
out <- list(
  schema_version = "deconvolution_result.v1",
  tool = "spotlight",
  spatial_dataset = inputs$spatial_h5ad,
  reference_dataset = inputs$reference_h5ad,
  mode = "nnls_after_nmf",
  label_column = inputs$label_column,
  matrix_orientation = "spots_by_cell_types",
  n_reference_items = ncol(composition),
  n_spots = nrow(composition),
  n_cell_types = ncol(composition),
  cell_type_names = colnames(composition),
  n_genes = nrow(spatial_counts),
  n_markers = nrow(mgs),
  output_csv = inputs$output_csv,
  warnings = inputs$warnings
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def run_spotlight_deconvolution_adapter(
    *,
    spatial_h5ad: Path,
    reference_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
    out_dir: Path,
    max_spots: int = 120,
    max_reference_cells: int = 400,
    max_genes: int = 300,
    label_column: str = "celltype_subset",
    seed: int = 13,
) -> Path:
    """Run bounded SPOTlight deconvolution and write deconvolution_result.v1."""
    import anndata as ad
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(seed)
    min_cells_per_type = int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPOTLIGHT_MIN_CELLS_PER_TYPE", "2"))
    label_values = reference.obs[label_column].astype(str)
    label_counts = label_values.value_counts()
    eligible_labels = set(label_counts[label_counts >= min_cells_per_type].index.astype(str))
    reference = reference[label_values.isin(eligible_labels).to_numpy(), :].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no cell types meeting SPOTlight min_cells_per_type")
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        labels = reference.obs[label_column].astype(str).to_numpy()
        selected: list[int] = []
        for label in sorted(set(labels)):
            label_idx = np.flatnonzero(labels == label)
            take = min(min_cells_per_type, len(label_idx))
            selected.extend(rng.choice(label_idx, size=take, replace=False).tolist())
        selected_set = set(selected)
        remaining = np.array([idx for idx in range(reference.n_obs) if idx not in selected_set])
        n_remaining = max_reference_cells - len(selected)
        if n_remaining > 0 and len(remaining) > 0:
            selected.extend(rng.choice(remaining, size=min(n_remaining, len(remaining)), replace=False).tolist())
        keep = np.sort(np.array(selected, dtype=int))
        reference = reference[keep, :].copy()
    if max_spots > 0 and spatial.n_obs > max_spots:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spots, replace=False))
        spatial = spatial[keep, :].copy()

    work_dir = Path(tempfile.mkdtemp(prefix="spotlight_deconv_adapter_", dir=out_dir.resolve().as_posix()))
    reference_expr_csv = _adata_to_expression_csv(reference, work_dir / "reference_expr.csv")
    spatial_expr_csv = _adata_to_expression_csv(spatial, work_dir / "spatial_expr.csv")
    reference_labels_csv = work_dir / "reference_labels.csv"
    pd.DataFrame(
        {
            "cell_id": reference.obs_names.astype(str),
            "label": reference.obs[label_column].astype(str).to_numpy(),
        }
    ).to_csv(reference_labels_csv, index=False)
    top_markers = int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPOTLIGHT_TOP_MARKERS", "20"))
    marker_csv = _write_spotlight_marker_csv(
        reference,
        label_column=label_column,
        path=work_dir / "marker_genes.csv",
        top_markers_per_type=top_markers,
    )
    output_csv = (out_dir / "deconvolution_result.v1.csv").resolve()
    result_json = out_dir / "deconvolution_result.v1.json"
    warnings = [
        f"bounded SPOTlight deconvolution trial: max_spots={max_spots}, "
        f"max_reference_cells={max_reference_cells}, max_genes={max_genes}, top_markers_per_type={top_markers}",
        "marker genes are inferred from the bounded reference subset by label-wise mean expression enrichment",
        "output matrix is normalized spot-by-cell-type proportions",
        "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
    ]
    payload = {
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "reference_expr_csv": reference_expr_csv.as_posix(),
        "spatial_expr_csv": spatial_expr_csv.as_posix(),
        "reference_labels_csv": reference_labels_csv.as_posix(),
        "marker_csv": marker_csv.as_posix(),
        "output_csv": output_csv.as_posix(),
        "seed": int(seed),
        "n_top": int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPOTLIGHT_N_TOP", "10")),
        "maxit": int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPOTLIGHT_MAXIT", "60")),
        "threads": int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPOTLIGHT_THREADS", "4")),
        "min_prop": float(os.environ.get("SPATIAL_EXPLORER_DECONV_SPOTLIGHT_MIN_PROP", "0.01")),
        "min_marker_genes": int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPOTLIGHT_MIN_MARKER_GENES", "10")),
        "warnings": warnings,
    }
    r_result = run_rscript(
        _build_spotlight_deconvolution_r_body(),
        inputs=payload,
        timeout_sec=int(os.environ.get("SPATIAL_EXPLORER_DECONV_SPOTLIGHT_TIMEOUT_SECONDS", "1800")),
        cwd=work_dir,
    )
    (out_dir / "spotlight_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "spotlight_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"SPOTlight deconvolution R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != DECONVOLUTION_RESULT_SCHEMA_VERSION:
        raise ValueError("SPOTlight deconvolution adapter returned invalid schema_version")
    if result.get("tool") != "spotlight":
        raise ValueError("SPOTlight deconvolution adapter returned mismatched tool id")
    if not output_csv.exists():
        raise ValueError("SPOTlight deconvolution adapter output_csv does not exist")
    matrix = pd.read_csv(output_csv, index_col=0)
    normalized = _row_normalize_composition(matrix)
    zero_rows = normalized.sum(axis=1) <= 0
    if bool(zero_rows.any()):
        if "unassigned" not in normalized.columns:
            normalized["unassigned"] = 0.0
        normalized.loc[zero_rows, "unassigned"] = 1.0
    normalized.to_csv(output_csv)
    result["n_spots"] = int(normalized.shape[0])
    result["n_cell_types"] = int(normalized.shape[1])
    result["n_reference_items"] = int(normalized.shape[1])
    result["cell_type_names"] = [str(col) for col in normalized.columns]
    result["output_csv"] = output_csv.as_posix()
    result["warnings"] = list(result.get("warnings") or warnings)
    if bool(zero_rows.any()):
        result["warnings"].append(
            f"assigned {int(zero_rows.sum())} zero-composition SPOTlight rows to explicit unassigned column"
        )
    _write_json(result_json, result)
    return result_json
