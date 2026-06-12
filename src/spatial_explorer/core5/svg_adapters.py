"""SVG adapter registry and normalized execution helpers."""

from __future__ import annotations

import json
import os
import subprocess
import types
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd


SVG_RESULT_SCHEMA_VERSION = "svg_result.v1"
SVGAdapter = Callable[[Path, Path, int, int, int], dict[str, Any]]


def _write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _workspace_relative_path(path: Path) -> Path:
    root = Path.cwd().resolve()
    absolute = path if path.is_absolute() else root / path
    return absolute.resolve().relative_to(root)


def _normalize_top_genes(table: pd.DataFrame, limit: int = 25) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for row in table.head(limit).to_dict(orient="records"):
        records.append(
            {
                "gene": str(row["gene"]),
                "score": float(row["score"]),
            }
        )
    return records


def _format_moran_table(adata: Any) -> pd.DataFrame:
    table = adata.uns["moranI"].reset_index().rename(columns={"index": "feature_name"})
    feature_to_gene = pd.Series(adata.var.index.astype(str), index=adata.var.index.astype(str))
    if "gene" in adata.var.columns:
        feature_to_gene = adata.var["gene"].astype(str)
    table["feature_name"] = table["feature_name"].astype(str)
    table.insert(1, "gene", table["feature_name"].map(feature_to_gene).fillna(table["feature_name"]))
    table.insert(2, "score", table["I"].astype(float))
    return table.sort_values("score", ascending=False)


def _feature_to_gene(var: pd.DataFrame) -> pd.Series:
    feature_to_gene = pd.Series(var.index.astype(str), index=var.index.astype(str))
    if "gene" in var.columns:
        feature_to_gene = var["gene"].astype(str)
    return feature_to_gene


def _format_spanve_table(result_df: pd.DataFrame, var: pd.DataFrame) -> pd.DataFrame:
    table = result_df.reset_index().rename(columns={"index": "feature_name"})
    table["feature_name"] = table["feature_name"].astype(str)
    feature_to_gene = _feature_to_gene(var)
    table.insert(1, "gene", table["feature_name"].map(feature_to_gene).fillna(table["feature_name"]))
    table.insert(2, "score", pd.to_numeric(table["ent"], errors="coerce").fillna(0.0))
    if "spatial_var" in var.columns and "spatial_var" not in table.columns:
        table["spatial_var"] = table["feature_name"].map(var["spatial_var"])
    return table.sort_values("score", ascending=False)


def _format_nnsvg_table(result_df: pd.DataFrame, var: pd.DataFrame) -> pd.DataFrame:
    table = result_df.reset_index().rename(columns={"index": "feature_name"})
    table["feature_name"] = table["feature_name"].astype(str)
    feature_to_gene = _feature_to_gene(var)
    table.insert(1, "gene", table["feature_name"].map(feature_to_gene).fillna(table["feature_name"]))
    table.insert(2, "score", pd.to_numeric(table["LR_stat"], errors="coerce").fillna(0.0))
    if "spatial_var" in var.columns and "spatial_var" not in table.columns:
        table["spatial_var"] = table["feature_name"].map(var["spatial_var"])
    return table.sort_values("score", ascending=False)


def _format_sparkx_table(result_df: pd.DataFrame, var: pd.DataFrame) -> pd.DataFrame:
    table = result_df.reset_index().rename(columns={"index": "feature_name"})
    table["feature_name"] = table["feature_name"].astype(str)
    feature_to_gene = _feature_to_gene(var)
    table.insert(1, "gene", table["feature_name"].map(feature_to_gene).fillna(table["feature_name"]))
    p_values = pd.to_numeric(table["combinedPval"], errors="coerce").fillna(1.0).clip(lower=1e-300)
    table.insert(2, "score", -np.log10(p_values))
    if "spatial_var" in var.columns and "spatial_var" not in table.columns:
        table["spatial_var"] = table["feature_name"].map(var["spatial_var"])
    return table.sort_values("score", ascending=False)


def _format_spark_table(result_df: pd.DataFrame, var: pd.DataFrame) -> pd.DataFrame:
    table = result_df.reset_index().rename(columns={"index": "feature_name"})
    table["feature_name"] = table["feature_name"].astype(str)
    feature_to_gene = _feature_to_gene(var)
    table.insert(1, "gene", table["feature_name"].map(feature_to_gene).fillna(table["feature_name"]))
    p_values = pd.to_numeric(table["combined_pvalue"], errors="coerce").fillna(1.0).clip(lower=1e-300)
    table.insert(2, "score", -np.log10(p_values))
    if "spatial_var" in var.columns and "spatial_var" not in table.columns:
        table["spatial_var"] = table["feature_name"].map(var["spatial_var"])
    return table.sort_values("score", ascending=False)


def _benjamini_hochberg_qvalues(p_values: pd.Series) -> pd.Series:
    values = pd.to_numeric(p_values, errors="coerce").fillna(1.0).clip(lower=0.0, upper=1.0).to_numpy()
    n = len(values)
    if n == 0:
        return pd.Series([], dtype=float)
    order = np.argsort(values)
    ranked = values[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q_values = np.empty_like(ranked)
    q_values[order] = np.clip(ranked, 0.0, 1.0)
    return pd.Series(q_values, index=p_values.index)


def _format_spatialde_table(result_df: pd.DataFrame, var: pd.DataFrame) -> pd.DataFrame:
    table = result_df.rename(columns={"g": "feature_name"}).copy()
    table["feature_name"] = table["feature_name"].astype(str)
    feature_to_gene = _feature_to_gene(var)
    table.insert(1, "gene", table["feature_name"].map(feature_to_gene).fillna(table["feature_name"]))
    if "qval" not in table.columns:
        table["qval"] = _benjamini_hochberg_qvalues(table.get("pval", pd.Series([1.0] * len(table))))
    q_values = pd.to_numeric(table["qval"], errors="coerce").fillna(1.0).clip(lower=1e-300)
    p_values = pd.to_numeric(table.get("pval", pd.Series([1.0] * len(table))), errors="coerce").fillna(1.0)
    table.insert(2, "score", -np.log10(q_values))
    table["pval"] = p_values.clip(lower=0.0, upper=1.0)
    table["qval"] = q_values.clip(upper=1.0)
    if "spatial_var" in var.columns and "spatial_var" not in table.columns:
        table["spatial_var"] = table["feature_name"].map(var["spatial_var"])
    return table.sort_values(["score", "LLR"], ascending=False)


def _format_somde_table(result_df: pd.DataFrame, var: pd.DataFrame) -> pd.DataFrame:
    table = result_df.rename(columns={"g": "feature_name"}).copy()
    table["feature_name"] = table["feature_name"].astype(str)
    feature_to_gene = _feature_to_gene(var)
    table.insert(1, "gene", table["feature_name"].map(feature_to_gene).fillna(table["feature_name"]))
    if "qval" not in table.columns:
        table["qval"] = _benjamini_hochberg_qvalues(table.get("pval", pd.Series([1.0] * len(table))))
    q_values = pd.to_numeric(table["qval"], errors="coerce").fillna(1.0).clip(lower=1e-300)
    p_values = pd.to_numeric(table.get("pval", pd.Series([1.0] * len(table))), errors="coerce").fillna(1.0)
    table.insert(2, "score", -np.log10(q_values))
    table["pval"] = p_values.clip(lower=0.0, upper=1.0)
    table["qval"] = q_values.clip(upper=1.0)
    if "spatial_var" in var.columns and "spatial_var" not in table.columns:
        table["spatial_var"] = table["feature_name"].map(var["spatial_var"])
    return table.sort_values(["score", "LLR"], ascending=False)


def _format_scgco_table(result_df: pd.DataFrame, var: pd.DataFrame) -> pd.DataFrame:
    table = result_df.reset_index().rename(columns={"index": "feature_name"}).copy()
    table["feature_name"] = table["feature_name"].astype(str)
    feature_to_gene = _feature_to_gene(var)
    table.insert(1, "gene", table["feature_name"].map(feature_to_gene).fillna(table["feature_name"]))
    if "p_value" not in table.columns:
        table["p_value"] = table.get("pvalue", 1.0)
    table["p_value"] = pd.to_numeric(table["p_value"], errors="coerce").fillna(1.0).clip(0.0, 1.0)
    table["fdr"] = pd.to_numeric(table["fdr"], errors="coerce").fillna(1.0).clip(0.0, 1.0)
    score = -np.log10(table["fdr"].clip(lower=1e-300))
    table.insert(2, "score", score)
    if "spatial_var" in var.columns and "spatial_var" not in table.columns:
        table["spatial_var"] = table["feature_name"].map(var["spatial_var"])
    return table.sort_values(["score", "p_value"], ascending=[False, True])


def _dense_matrix(x: Any) -> np.ndarray:
    if hasattr(x, "toarray"):
        return np.asarray(x.toarray())
    return np.asarray(x)


def _select_spanve_input_genes(adata: Any, max_genes: int) -> Any:
    selected = adata.copy()
    if "counts" in selected.layers:
        selected.X = selected.layers["counts"].copy()
    x = _dense_matrix(selected.X)
    expressed = np.asarray(x.sum(axis=0)).ravel() > 0
    if expressed.sum() < len(expressed):
        selected = selected[:, expressed].copy()
        x = _dense_matrix(selected.X)
    if selected.n_vars <= max_genes:
        return selected
    variances = np.asarray(np.var(x, axis=0)).ravel()
    order = np.argsort(variances)[::-1]
    keep = np.sort(order[:max_genes])
    return selected[:, keep].copy()


def _select_variance_input_genes(adata: Any, max_genes: int) -> Any:
    selected = adata.copy()
    if "counts" in selected.layers:
        selected.X = selected.layers["counts"].copy()
    x = _dense_matrix(selected.X)
    expressed = np.asarray(x.sum(axis=0)).ravel() > 0
    if expressed.sum() < len(expressed):
        selected = selected[:, expressed].copy()
        x = _dense_matrix(selected.X)
    if selected.n_vars <= max_genes:
        return selected
    variances = np.asarray(np.var(x, axis=0)).ravel()
    order = np.argsort(variances)[::-1]
    keep = np.sort(order[:max_genes])
    return selected[:, keep].copy()


def _normalize_count_cellranger_frame(data: pd.DataFrame) -> pd.DataFrame:
    values = np.asarray(data.to_numpy(dtype=float), dtype=float)
    libsize = values.sum(axis=1)
    positive = libsize > 0
    median_libsize = float(np.median(libsize[positive])) if positive.any() else 1.0
    if median_libsize <= 0:
        median_libsize = 1.0
    normalizing_factor = np.where(libsize > 0, libsize / median_libsize, 1.0)
    normalized = values / normalizing_factor[:, np.newaxis]
    normalized = np.log1p(np.clip(normalized, a_min=0.0, a_max=None))
    return pd.DataFrame(normalized, index=data.index, columns=data.columns)


def run_moran_i_svg(
    h5ad_path: Path,
    out_dir: Path,
    max_genes: int = 2000,
    n_perms: int = 100,
    seed: int = 13,
) -> dict[str, Any]:
    """Run a bounded Squidpy Moran's I SVG adapter and return normalized payload."""
    import anndata as ad
    import scanpy as sc
    import squidpy as sq

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    if "spatial" not in adata.obsm:
        raise ValueError(f"dataset has no obsm['spatial']: {h5ad_path}")

    sc.pp.normalize_total(adata, target_sum=1e4)
    sc.pp.log1p(adata)
    n_top = min(max_genes, adata.n_vars)
    sc.pp.highly_variable_genes(adata, n_top_genes=n_top, flavor="seurat")
    if "highly_variable" in adata.var:
        adata = adata[:, adata.var["highly_variable"].to_numpy()].copy()

    sq.gr.spatial_neighbors(adata, coord_type="generic")
    sq.gr.spatial_autocorr(adata, mode="moran", n_perms=n_perms, seed=seed)
    table = _format_moran_table(adata)

    csv_path = out_dir / "moran_i.csv"
    table.to_csv(csv_path, index=False)
    return {
        "schema_version": SVG_RESULT_SCHEMA_VERSION,
        "tool": "moran_i",
        "dataset": h5ad_path.as_posix(),
        "n_genes_ranked": int(len(table)),
        "top_genes": _normalize_top_genes(table),
        "output_csv": csv_path.as_posix(),
        "warnings": [],
    }


def run_spanve_svg(
    h5ad_path: Path,
    out_dir: Path,
    max_genes: int = 2000,
    n_perms: int = 100,
    seed: int = 13,
) -> dict[str, Any]:
    """Run a bounded Spanve SVG adapter and return normalized payload."""
    import anndata as ad
    from Spanve import Spanve

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    if "spatial" not in adata.obsm:
        raise ValueError(f"dataset has no obsm['spatial']: {h5ad_path}")
    adata = _select_spanve_input_genes(adata, max_genes=max_genes)

    model = Spanve(adata=adata, n_jobs=1, verbose=False)
    model.fit(verbose=False)
    table = _format_spanve_table(model.result_df, adata.var)

    csv_path = out_dir / "spanve.csv"
    table.to_csv(csv_path, index=False)
    return {
        "schema_version": SVG_RESULT_SCHEMA_VERSION,
        "tool": "spanve",
        "dataset": h5ad_path.as_posix(),
        "n_genes_ranked": int(len(table)),
        "top_genes": _normalize_top_genes(table),
        "output_csv": csv_path.as_posix(),
        "warnings": [],
    }


def _write_nnsvg_r_script(path: Path) -> None:
    path.write_text(
        r'''
args <- commandArgs(trailingOnly = TRUE)
input_csv <- args[[1]]
coords_csv <- args[[2]]
output_csv <- args[[3]]
threads <- as.integer(args[[4]])

suppressMessages(library(nnSVG))

expr <- read.csv(input_csv, row.names = 1, check.names = FALSE)
coords <- read.csv(coords_csv, row.names = 1, check.names = FALSE)
expr_mat <- as.matrix(expr)
coords_mat <- as.matrix(coords)

set.seed(123)
out <- nnSVG(expr_mat, spatial_coords = coords_mat, n_threads = threads)
out_df <- as.data.frame(out)
out_df$feature_name <- rownames(out_df)
out_df <- out_df[, c("feature_name", setdiff(colnames(out_df), "feature_name"))]
write.csv(out_df, file = output_csv, quote = FALSE, row.names = FALSE)
'''.lstrip(),
        encoding="utf-8",
    )


def run_nnsvg_svg(
    h5ad_path: Path,
    out_dir: Path,
    max_genes: int = 2000,
    n_perms: int = 100,
    seed: int = 13,
) -> dict[str, Any]:
    """Run bounded nnSVG through the verified Core5 R Docker image."""
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    if "spatial" not in adata.obsm:
        raise ValueError(f"dataset has no obsm['spatial']: {h5ad_path}")
    adata = _select_variance_input_genes(adata, max_genes=max_genes)

    x = _dense_matrix(adata.X).astype(float)
    libsize = x.sum(axis=1, keepdims=True)
    libsize[libsize <= 0] = 1.0
    logcounts = np.log1p((x / libsize) * 1e4)
    expr = pd.DataFrame(logcounts.T, index=adata.var_names.astype(str), columns=adata.obs_names.astype(str))
    coords = pd.DataFrame(
        np.asarray(adata.obsm["spatial"])[:, :2],
        index=adata.obs_names.astype(str),
        columns=["x", "y"],
    )

    expr_csv = out_dir / "nnsvg_expression.csv"
    coords_csv = out_dir / "nnsvg_coords.csv"
    raw_csv = out_dir / "nnsvg_raw.csv"
    script_path = out_dir / "run_nnsvg_adapter.R"
    expr.to_csv(expr_csv)
    coords.to_csv(coords_csv)
    _write_nnsvg_r_script(script_path)

    root = Path.cwd().resolve()
    cmd = [
        "docker",
        "run",
        "--rm",
        "-v",
        f"{root}:/workspace",
        "-w",
        "/workspace",
        "spatialexplorer/core5-r-apt:latest",
        "Rscript",
        _workspace_relative_path(script_path).as_posix(),
        _workspace_relative_path(expr_csv).as_posix(),
        _workspace_relative_path(coords_csv).as_posix(),
        _workspace_relative_path(raw_csv).as_posix(),
        "1",
    ]
    subprocess.run(cmd, check=True)

    raw = pd.read_csv(raw_csv).set_index("feature_name")
    table = _format_nnsvg_table(raw, adata.var)
    csv_path = out_dir / "nnsvg.csv"
    table.to_csv(csv_path, index=False)
    return {
        "schema_version": SVG_RESULT_SCHEMA_VERSION,
        "tool": "nnsvg",
        "dataset": h5ad_path.as_posix(),
        "n_genes_ranked": int(len(table)),
        "top_genes": _normalize_top_genes(table),
        "output_csv": csv_path.as_posix(),
        "warnings": [],
    }


def _write_sparkx_r_script(path: Path) -> None:
    path.write_text(
        r'''
args <- commandArgs(trailingOnly = TRUE)
input_csv <- args[[1]]
coords_csv <- args[[2]]
output_csv <- args[[3]]
threads <- as.integer(args[[4]])

suppressMessages(library(SPARK))

counts <- read.csv(input_csv, row.names = 1, check.names = FALSE)
coords <- read.csv(coords_csv, row.names = 1, check.names = FALSE)

set.seed(123)
out <- sparkx(as.matrix(counts), as.matrix(coords), numCores = threads, option = "mixture", verbose = FALSE)
out_df <- as.data.frame(out$res_mtest)
out_df$feature_name <- rownames(out_df)
out_df <- out_df[, c("feature_name", setdiff(colnames(out_df), "feature_name"))]
write.csv(out_df, file = output_csv, quote = FALSE, row.names = FALSE)
'''.lstrip(),
        encoding="utf-8",
    )


def run_sparkx_svg(
    h5ad_path: Path,
    out_dir: Path,
    max_genes: int = 2000,
    n_perms: int = 100,
    seed: int = 13,
) -> dict[str, Any]:
    """Run bounded SPARK-X through the verified host R package."""
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    if "spatial" not in adata.obsm:
        raise ValueError(f"dataset has no obsm['spatial']: {h5ad_path}")
    adata = _select_variance_input_genes(adata, max_genes=max_genes)

    x = _dense_matrix(adata.layers["counts"] if "counts" in adata.layers else adata.X).astype(float)
    counts = pd.DataFrame(x.T, index=adata.var_names.astype(str), columns=adata.obs_names.astype(str))
    coords = pd.DataFrame(
        np.asarray(adata.obsm["spatial"])[:, :2],
        index=adata.obs_names.astype(str),
        columns=["x", "y"],
    )

    counts_csv = out_dir / "sparkx_counts_genes_by_spots.csv"
    coords_csv = out_dir / "sparkx_coords.csv"
    raw_csv = out_dir / "sparkx_raw.csv"
    script_path = out_dir / "run_sparkx_adapter.R"
    counts.to_csv(counts_csv)
    coords.to_csv(coords_csv)
    _write_sparkx_r_script(script_path)

    subprocess.run(
        [
            "Rscript",
            script_path.as_posix(),
            counts_csv.as_posix(),
            coords_csv.as_posix(),
            raw_csv.as_posix(),
            "1",
        ],
        check=True,
    )

    raw = pd.read_csv(raw_csv).set_index("feature_name")
    table = _format_sparkx_table(raw, adata.var)
    csv_path = out_dir / "sparkx.csv"
    table.to_csv(csv_path, index=False)
    return {
        "schema_version": SVG_RESULT_SCHEMA_VERSION,
        "tool": "sparkx",
        "dataset": h5ad_path.as_posix(),
        "n_genes_ranked": int(len(table)),
        "top_genes": _normalize_top_genes(table),
        "output_csv": csv_path.as_posix(),
        "warnings": [],
    }


def _write_spark_r_script(path: Path) -> None:
    path.write_text(
        r'''
args <- commandArgs(trailingOnly = TRUE)
input_csv <- args[[1]]
coords_csv <- args[[2]]
output_csv <- args[[3]]
threads <- as.integer(args[[4]])

suppressMessages(library(SPARK))

counts <- read.csv(input_csv, row.names = 1, check.names = FALSE)
coords <- read.csv(coords_csv, row.names = 1, check.names = FALSE)

spark <- CreateSPARKObject(
  counts = as.matrix(counts),
  location = coords,
  percentage = 0,
  min_total_counts = 0
)
spark@lib_size <- apply(spark@counts, 2, sum)
spark <- spark.vc(
  spark,
  covariates = NULL,
  lib_size = spark@lib_size,
  num_core = threads,
  verbose = FALSE
)
spark <- spark.test(spark, check_positive = TRUE, verbose = FALSE)
out_df <- as.data.frame(spark@res_mtest)
out_df$feature_name <- rownames(out_df)
out_df <- out_df[, c("feature_name", setdiff(colnames(out_df), "feature_name"))]
write.csv(out_df, file = output_csv, quote = FALSE, row.names = FALSE)
'''.lstrip(),
        encoding="utf-8",
    )


def run_spark_svg(
    h5ad_path: Path,
    out_dir: Path,
    max_genes: int = 2000,
    n_perms: int = 100,
    seed: int = 13,
) -> dict[str, Any]:
    """Run bounded original SPARK through the verified host R package."""
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    if "spatial" not in adata.obsm:
        raise ValueError(f"dataset has no obsm['spatial']: {h5ad_path}")
    adata = _select_variance_input_genes(adata, max_genes=max_genes)

    x = _dense_matrix(adata.layers["counts"] if "counts" in adata.layers else adata.X).astype(float)
    counts = pd.DataFrame(x.T, index=adata.var_names.astype(str), columns=adata.obs_names.astype(str))
    coords = pd.DataFrame(
        np.asarray(adata.obsm["spatial"])[:, :2],
        index=adata.obs_names.astype(str),
        columns=["x", "y"],
    )

    counts_csv = out_dir / "spark_counts_genes_by_spots.csv"
    coords_csv = out_dir / "spark_coords.csv"
    raw_csv = out_dir / "spark_raw.csv"
    script_path = out_dir / "run_spark_adapter.R"
    counts.to_csv(counts_csv)
    coords.to_csv(coords_csv)
    _write_spark_r_script(script_path)

    subprocess.run(
        [
            "Rscript",
            script_path.as_posix(),
            counts_csv.as_posix(),
            coords_csv.as_posix(),
            raw_csv.as_posix(),
            "1",
        ],
        check=True,
    )

    raw = pd.read_csv(raw_csv).set_index("feature_name")
    table = _format_spark_table(raw, adata.var)
    csv_path = out_dir / "spark.csv"
    table.to_csv(csv_path, index=False)
    return {
        "schema_version": SVG_RESULT_SCHEMA_VERSION,
        "tool": "spark",
        "dataset": h5ad_path.as_posix(),
        "n_genes_ranked": int(len(table)),
        "top_genes": _normalize_top_genes(table),
        "output_csv": csv_path.as_posix(),
        "warnings": [],
    }


def run_spatialde_svg(
    h5ad_path: Path,
    out_dir: Path,
    max_genes: int = 2000,
    n_perms: int = 100,
    seed: int = 13,
) -> dict[str, Any]:
    """Run a bounded SpatialDE adapter and return normalized SVG ranking."""
    import anndata as ad
    import SpatialDE.base as spatialde_base
    from scipy import stats

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    if "spatial" not in adata.obsm:
        raise ValueError(f"dataset has no obsm['spatial']: {h5ad_path}")
    adata = _select_variance_input_genes(adata, max_genes=max_genes)

    x = _dense_matrix(adata.layers["counts"] if "counts" in adata.layers else adata.X).astype(float)
    x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
    x[x < 0] = 0.0
    libsize = x.sum(axis=1, keepdims=True)
    libsize[libsize <= 0] = 1.0
    logcounts = np.log1p((x / libsize) * 1e4)
    variances = np.asarray(logcounts.var(axis=0)).ravel()
    keep = variances > 1e-12
    if keep.sum() == 0:
        raise ValueError("SpatialDE adapter found no variable genes after preprocessing")
    if keep.sum() < len(keep):
        adata = adata[:, keep].copy()
        logcounts = logcounts[:, keep]

    expr = pd.DataFrame(logcounts, index=adata.obs_names.astype(str), columns=adata.var_names.astype(str))
    coords = np.asarray(adata.obsm["spatial"])[:, :2].astype(float)
    coords = np.nan_to_num(coords, nan=0.0, posinf=0.0, neginf=0.0)
    l_min, l_max = spatialde_base.get_l_limits(coords)
    kernel_space = {"SE": np.logspace(np.log10(l_min), np.log10(l_max), 10), "const": 0}
    raw_results = spatialde_base.dyn_de(coords, expr, kernel_space)
    mll_results = spatialde_base.get_mll_results(raw_results)
    p_values = 1.0 - stats.chi2.cdf(mll_results["LLR"], df=1)
    mll_results["pval"] = pd.Series(p_values).clip(lower=0.0, upper=1.0).to_numpy()
    mll_results["qval"] = _benjamini_hochberg_qvalues(mll_results["pval"])
    table = _format_spatialde_table(mll_results, adata.var)

    csv_path = out_dir / "spatialde.csv"
    table.to_csv(csv_path, index=False)
    return {
        "schema_version": SVG_RESULT_SCHEMA_VERSION,
        "tool": "spatialde",
        "dataset": h5ad_path.as_posix(),
        "n_genes_ranked": int(len(table)),
        "top_genes": _normalize_top_genes(table),
        "output_csv": csv_path.as_posix(),
        "warnings": [
            f"bounded SpatialDE adapter: max_genes={max_genes}; p/q values computed with clipped chi-square and BH correction"
        ],
    }


def run_somde_svg(
    h5ad_path: Path,
    out_dir: Path,
    max_genes: int = 2000,
    n_perms: int = 100,
    seed: int = 13,
) -> dict[str, Any]:
    """Run a bounded SOMDE adapter and return normalized SVG ranking."""
    import anndata as ad
    from scipy import stats
    from somde import SomNode, dyn_de, get_l_limits, get_mll_results

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    if "spatial" not in adata.obsm:
        raise ValueError(f"dataset has no obsm['spatial']: {h5ad_path}")
    adata = _select_variance_input_genes(adata, max_genes=max_genes)

    x = _dense_matrix(adata.layers["counts"] if "counts" in adata.layers else adata.X).astype(float)
    x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
    x[x < 0] = 0.0
    expressed = x.sum(axis=0) > 0
    if expressed.sum() == 0:
        raise ValueError("SOMDE adapter found no expressed genes after preprocessing")
    if expressed.sum() < len(expressed):
        adata = adata[:, expressed].copy()
        x = x[:, expressed]

    counts = pd.DataFrame(x.T, index=adata.var_names.astype(str), columns=adata.obs_names.astype(str))
    coords = np.asarray(adata.obsm["spatial"])[:, :2].astype(np.float32)
    coords = np.nan_to_num(coords, nan=0.0, posinf=0.0, neginf=0.0)

    np.random.seed(seed)
    node_size = max(1, int(os.environ.get("SPATIAL_EXPLORER_SOMDE_NODE_SIZE", "3")))
    som = SomNode(coords, node_size)
    _, node_info = som.mtx(counts)
    normalized = som.norm()
    if normalized is None or normalized.empty:
        raise ValueError("SOMDE adapter produced empty normalized SOM expression matrix")

    som_coords = node_info[["x", "y"]].to_numpy(dtype=float)
    l_min, l_max = get_l_limits(som_coords)
    kernel_space = {"SE": np.logspace(np.log10(l_min), np.log10(l_max), 10), "const": 0}
    raw_results = dyn_de(som_coords, normalized, kernel_space)
    mll_results = get_mll_results(raw_results)
    llr = pd.to_numeric(mll_results["LLR"], errors="coerce").fillna(0.0).clip(lower=0.0)
    p_values = pd.Series(1.0 - stats.chi2.cdf(llr, df=1), index=mll_results.index).clip(lower=0.0, upper=1.0)
    mll_results["pval"] = p_values
    mll_results["qval"] = _benjamini_hochberg_qvalues(p_values)
    table = _format_somde_table(mll_results, adata.var)

    csv_path = out_dir / "somde.csv"
    table.to_csv(csv_path, index=False)
    return {
        "schema_version": SVG_RESULT_SCHEMA_VERSION,
        "tool": "somde",
        "dataset": h5ad_path.as_posix(),
        "n_genes_ranked": int(len(table)),
        "top_genes": _normalize_top_genes(table),
        "output_csv": csv_path.as_posix(),
        "warnings": [
            f"bounded SOMDE adapter: max_genes={max_genes}; SomNode node_size={node_size}; p/q values clipped after chi-square/BH scoring"
        ],
    }


def run_scgco_svg(
    h5ad_path: Path,
    out_dir: Path,
    max_genes: int = 2000,
    n_perms: int = 100,
    seed: int = 13,
) -> dict[str, Any]:
    """Run a bounded scGCO adapter and return normalized SVG ranking."""
    import anndata as ad
    import libpysal
    import scGCO_source.Graph_cut as scgco_graph

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    if "spatial" not in adata.obsm:
        raise ValueError(f"dataset has no obsm['spatial']: {h5ad_path}")
    adata = _select_variance_input_genes(adata, max_genes=max_genes)

    x = _dense_matrix(adata.layers["counts"] if "counts" in adata.layers else adata.X).astype(float)
    x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
    x[x < 0] = 0.0
    expressed = x.sum(axis=0) > 0
    variable = x.var(axis=0) > 1e-12
    keep = expressed & variable
    if keep.sum() == 0:
        raise ValueError("scGCO adapter found no expressed variable genes after preprocessing")
    if keep.sum() < len(keep):
        adata = adata[:, keep].copy()
        x = x[:, keep]

    coords = np.asarray(adata.obsm["spatial"])[:, :2].astype(float)
    coords = np.nan_to_num(coords, nan=0.0, posinf=0.0, neginf=0.0)
    if len(np.unique(coords, axis=0)) < 4:
        raise ValueError("scGCO adapter requires at least four unique spatial coordinates")

    data = pd.DataFrame(x, index=adata.obs_names.astype(str), columns=adata.var_names.astype(str))
    data_norm = _normalize_count_cellranger_frame(data)

    if not hasattr(np, "infty"):
        np.infty = np.inf  # type: ignore[attr-defined]
    if not hasattr(np, "in1d"):
        np.in1d = np.isin  # type: ignore[attr-defined]
    scgco_graph.pysal.lib = types.SimpleNamespace(weights=libpysal.weights)

    np.random.seed(seed)
    cell_graph = scgco_graph.create_graph_with_weight(coords, data_norm.iloc[:, 0].to_numpy(dtype=float))
    gmm_dict = scgco_graph.gmm_model(data_norm)
    for gmm in gmm_dict.values():
        gmm.covariances_ = np.asarray(gmm.covariances_, dtype=float).reshape(-1)

    nodes, p_values, genes, smooth_factors, pred_labels, model_labels = scgco_graph.compute_spatial_genomewise_optimize(
        coords,
        data_norm,
        cell_graph,
        gmm_dict,
    )
    if not genes:
        raise ValueError("scGCO adapter returned no ranked genes")

    best_p_values = pd.Series([min(values) if values else 1.0 for values in p_values], index=pd.Index(genes, dtype=str))
    result_df = pd.DataFrame(
        {
            "p_value": best_p_values,
            "fdr": _benjamini_hochberg_qvalues(best_p_values),
            "smooth_factor": smooth_factors,
            "n_components": [len(n) for n in nodes],
        }
    )
    table = _format_scgco_table(result_df, adata.var)

    csv_path = out_dir / "scgco.csv"
    table.to_csv(csv_path, index=False)
    return {
        "schema_version": SVG_RESULT_SCHEMA_VERSION,
        "tool": "scgco",
        "dataset": h5ad_path.as_posix(),
        "n_genes_ranked": int(len(table)),
        "top_genes": _normalize_top_genes(table),
        "output_csv": csv_path.as_posix(),
        "warnings": [
            f"bounded scGCO adapter: max_genes={max_genes}; normalized with CellRanger-style library scaling; route evidence only"
        ],
    }


SVG_ADAPTERS: dict[str, SVGAdapter] = {
    "moran_i": run_moran_i_svg,
    "spanve": run_spanve_svg,
    "nnsvg": run_nnsvg_svg,
    "scgco": run_scgco_svg,
    "sparkx": run_sparkx_svg,
    "spark": run_spark_svg,
    "spatialde": run_spatialde_svg,
    "somde": run_somde_svg,
}


def run_svg_adapter(
    *,
    tool_id: str,
    h5ad_path: Path,
    out_dir: Path,
    max_genes: int = 2000,
    n_perms: int = 100,
    seed: int = 13,
) -> Path:
    """Dispatch one SVG adapter and write its normalized result JSON."""
    if tool_id not in SVG_ADAPTERS:
        known = ", ".join(sorted(SVG_ADAPTERS))
        raise ValueError(f"unknown SVG adapter {tool_id!r}; known adapters: {known}")
    payload = SVG_ADAPTERS[tool_id](h5ad_path, out_dir, max_genes, n_perms, seed)
    if payload.get("schema_version") != SVG_RESULT_SCHEMA_VERSION:
        raise ValueError(f"SVG adapter {tool_id!r} returned invalid schema_version")
    if payload.get("tool") != tool_id:
        raise ValueError(f"SVG adapter {tool_id!r} returned mismatched tool id")
    return _write_json(out_dir / f"{tool_id}_svg_result.v1.json", payload)
