"""SVG adapter registry and normalized execution helpers."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import types
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

from spatial_explorer.resources import tool_source


# scGCO ships as a source tree (package ``scGCO_source``), not a pip install.
DEFAULT_SCGCO_SOURCE_ROOT = tool_source("svg/scGCO-master/scGCO-master/code/scGCO_code")


SVG_RESULT_SCHEMA_VERSION = "svg_result.v1"
SVGAdapter = Callable[[Path, Path, int, int, int], dict[str, Any]]


def _svg_r_timeout_seconds() -> int | None:
    value = os.environ.get("SPATIAL_EXPLORER_SVG_R_TIMEOUT_SECONDS", "").strip()
    if not value:
        return None
    timeout = int(value)
    return timeout if timeout > 0 else None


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
    # Spanve's result_df index carries the gene/feature ids but may be *named*
    # (e.g. 'gene'), so reset_index() yields that name, not 'index', and a
    # rename({'index': ...}) silently no-ops -> KeyError 'feature_name'. Take
    # whatever the reset index column is (always the leftmost), regardless of
    # its name.
    table = result_df.reset_index()
    table = table.rename(columns={table.columns[0]: "feature_name"})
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


def _format_spatialde2_table(result_df: pd.DataFrame, var: pd.DataFrame) -> pd.DataFrame:
    table = result_df.rename(columns={"gene": "feature_name", "index": "feature_name", "padj": "qval"}).copy()
    table["feature_name"] = table["feature_name"].astype(str)
    feature_to_gene = _feature_to_gene(var)
    table.insert(1, "gene", table["feature_name"].map(feature_to_gene).fillna(table["feature_name"]))
    if "FSV" in table.columns:
        table.insert(2, "score", pd.to_numeric(table["FSV"], errors="coerce").fillna(0.0))
        if "pval" in table.columns:
            table["pval"] = pd.to_numeric(table["pval"], errors="coerce").fillna(1.0).clip(0.0, 1.0)
        if "qval" in table.columns:
            table["qval"] = pd.to_numeric(table["qval"], errors="coerce").fillna(1.0).clip(0.0, 1.0)
    else:
        if "qval" not in table.columns:
            table["qval"] = _benjamini_hochberg_qvalues(table.get("pval", pd.Series([1.0] * len(table))))
        p_values = pd.to_numeric(table.get("pval", pd.Series([1.0] * len(table))), errors="coerce").fillna(1.0)
        q_values = pd.to_numeric(table["qval"], errors="coerce").fillna(1.0).clip(lower=1e-300)
        table.insert(2, "score", -np.log10(q_values))
        table["pval"] = p_values.clip(lower=0.0, upper=1.0)
        table["qval"] = q_values.clip(upper=1.0)
    if "spatial_var" in var.columns and "spatial_var" not in table.columns:
        table["spatial_var"] = table["feature_name"].map(var["spatial_var"])
    sort_columns = ["score"]
    ascending = [False]
    if "pval" in table.columns:
        sort_columns.append("pval")
        ascending.append(True)
    return table.sort_values(sort_columns, ascending=ascending)


def _format_gpcounts_table(result_df: pd.DataFrame, var: pd.DataFrame) -> pd.DataFrame:
    from scipy import stats

    table = result_df.copy()
    if "feature_name" not in table.columns:
        table = table.reset_index().rename(columns={"index": "feature_name"})
    table["feature_name"] = table["feature_name"].astype(str)
    feature_to_gene = _feature_to_gene(var)
    table.insert(1, "gene", table["feature_name"].map(feature_to_gene).fillna(table["feature_name"]))

    llr = pd.to_numeric(
        table.get("log_likelihood_ratio", pd.Series([0.0] * len(table), index=table.index)),
        errors="coerce",
    ).fillna(0.0)
    table["log_likelihood_ratio"] = llr
    computed_p = pd.Series(
        1.0 - stats.chi2.cdf((2.0 * llr.clip(lower=0.0)).to_numpy(), df=1),
        index=table.index,
    ).clip(lower=0.0, upper=1.0)
    table["p_value"] = pd.to_numeric(table.get("p_value", computed_p), errors="coerce").fillna(computed_p)
    table["p_value"] = table["p_value"].clip(lower=0.0, upper=1.0)
    if "q_value" not in table.columns:
        table["q_value"] = _benjamini_hochberg_qvalues(table["p_value"])
    table["q_value"] = pd.to_numeric(table["q_value"], errors="coerce").fillna(1.0).clip(lower=1e-300, upper=1.0)
    table.insert(2, "score", -np.log10(table["q_value"].clip(lower=1e-300)))
    if "spatial_var" in var.columns and "spatial_var" not in table.columns:
        table["spatial_var"] = table["feature_name"].map(var["spatial_var"])
    return table.sort_values(["score", "p_value"], ascending=[False, True])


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


_ARTIFACT_GENE_PATTERN = r"^(MT-|MT\.|MT_|MTRNR|MALAT1$)"


def _drop_artifact_genes(adata: Any) -> Any:
    """Drop mitochondrial / MALAT1 technical-artifact genes before SVG ranking.

    MT-* (mouse ``mt-*`` after upper-casing) and MALAT1 carry very high
    counts/variance reflecting dissociation and technical noise, not spatial
    biology. Left in, they dominate the top SVGs and the pathway input derived
    from them (observed on DLPFC 151508/151676: 10+ of the top-20 SVGs were
    mitochondrial). The filter is skipped when too few genes would remain so a
    small imaging panel is not gutted.

    ``SPATIAL_EXPLORER_SVG_DROP_ARTIFACT_GENES=0`` turns the filter off: the benchmark (Li & Pinello)
    scripts rank every gene, and its simulated sets include mt-/MTRNR base genes (svg_02 / 06 / 11).
    """
    if os.environ.get("SPATIAL_EXPLORER_SVG_DROP_ARTIFACT_GENES", "1").strip() == "0":
        return adata
    try:
        import numpy as _np
        mask = _np.asarray(
            adata.var_names.astype(str).str.upper().str.match(_ARTIFACT_GENE_PATTERN),
            dtype=bool,
        )
        if mask.any() and int((~mask).sum()) >= 50:
            return adata[:, ~mask].copy()
    except Exception:
        pass
    return adata


def _select_spanve_input_genes(adata: Any, max_genes: int) -> Any:
    selected = _drop_artifact_genes(adata.copy())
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
    # SVG input genes: drop technical artifacts + zero-expression genes, then keep ALL of them.
    # We deliberately do NOT rank/truncate by VARIANCE here. Variance pre-selection restricts the
    # SVG tool to the HVG pool, so a low-variance-but-spatially-coherent marker (e.g. KRT17/AQP4)
    # can never be ranked -- the SVG selection collapses to a subset of HVG and cannot outperform
    # an HVG baseline, which is the benchmark's core comparison. The SVG tool's own spatial
    # statistic must rank all expressed genes. `max_genes` is kept for signature compatibility but
    # no longer variance-filters; a purely NEUTRAL, generous safety cap is available via env only
    # (default unbounded) for pathological gene counts on slow tools.
    selected = _drop_artifact_genes(adata.copy())
    if "counts" in selected.layers:
        selected.X = selected.layers["counts"].copy()
    x = _dense_matrix(selected.X)
    expressed = np.asarray(x.sum(axis=0)).ravel() > 0
    if expressed.sum() < len(expressed):
        selected = selected[:, expressed].copy()
    import os
    cap = int(os.environ.get("SPATIAL_EXPLORER_SVG_INPUT_MAX_GENES", "0"))
    if cap > 0 and selected.n_vars > cap:
        # neutral speed escape hatch: keep genes in their original (arbitrary) order, NOT by variance
        selected = selected[:, :cap].copy()
    return selected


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

    adata = _drop_artifact_genes(adata)  # C3: exclude MT/MALAT1 technical artifacts
    if "log1p" not in adata.uns:   # an already log-normalized X (e.g. the benchmark h5ads) must not be logged twice
        sc.pp.normalize_total(adata, target_sum=1e4)
        sc.pp.log1p(adata)
    # Do NOT HVG pre-filter: restricting Moran's I to the HVG pool means it can never surface a
    # low-variance spatial marker and so can't beat an HVG baseline (the benchmark's core test).
    # Keep all expressed genes; an optional NEUTRAL env cap guards speed on very large panels.
    import os as _os
    _expressed = np.asarray(_dense_matrix(adata.X).sum(axis=0)).ravel() > 0
    if _expressed.sum() < len(_expressed):
        adata = adata[:, _expressed].copy()
    _cap = int(_os.environ.get("SPATIAL_EXPLORER_SVG_INPUT_MAX_GENES", "0"))
    if _cap > 0 and adata.n_vars > _cap:
        adata = adata[:, :_cap].copy()

    # Li & Pinello run_MoranI.py: Delaunay graph, every gene (squidpy otherwise keeps only
    # var['highly_variable'] when that column exists)
    delaunay = _os.environ.get("SPATIAL_EXPLORER_SVG_MORAN_DELAUNAY", "0").strip() == "1"
    sq.gr.spatial_neighbors(adata, coord_type="generic", delaunay=delaunay)
    sq.gr.spatial_autocorr(adata, mode="moran", genes=list(adata.var_names), n_perms=n_perms, seed=seed)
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
write.csv(out_df, file = output_csv, row.names = FALSE)
'''.lstrip(),
        encoding="utf-8",
    )


def _nnsvg_runtime() -> str:
    """Pick where nnSVG runs: SPATIAL_EXPLORER_NNSVG_RUNTIME=native|docker, or
    auto (default) — native when the local Rscript can load nnSVG, else Docker."""
    choice = os.environ.get("SPATIAL_EXPLORER_NNSVG_RUNTIME", "auto").strip().lower()
    if choice in {"native", "docker"}:
        return choice
    probe = "quit(status = if (requireNamespace('nnSVG', quietly = TRUE)) 0 else 1)"
    try:
        found = subprocess.run(["Rscript", "-e", probe], capture_output=True, timeout=120)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return "docker"
    return "native" if found.returncode == 0 else "docker"


def run_nnsvg_svg(
    h5ad_path: Path,
    out_dir: Path,
    max_genes: int = 2000,
    n_perms: int = 100,
    seed: int = 13,
) -> dict[str, Any]:
    """Run bounded nnSVG with a native Rscript, or the Core5 R Docker image."""
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    if "spatial" not in adata.obsm:
        raise ValueError(f"dataset has no obsm['spatial']: {h5ad_path}")
    adata = _select_variance_input_genes(adata, max_genes=max_genes)

    normalization = os.environ.get("SPATIAL_EXPLORER_SVG_NNSVG_NORMALIZATION", "cp10k").strip()
    threads = max(1, int(os.environ.get("SPATIAL_EXPLORER_SVG_NNSVG_THREADS", "1")))
    if normalization == "scran_library":
        # SVG_Benchmarking run_nnSVG.R: scran computeLibraryFactors + logNormCounts on layers['counts']
        x = _dense_matrix(adata.layers["counts"] if "counts" in adata.layers else adata.X).astype(float)
        libsize = x.sum(axis=1, keepdims=True)
        size_factors = libsize / libsize[libsize > 0].mean()
        size_factors[size_factors <= 0] = 1.0
        logcounts = np.log2(x / size_factors + 1.0)
    else:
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

    runtime = _nnsvg_runtime()
    if runtime == "native":
        cmd = ["Rscript"] + [p.as_posix() for p in (script_path, expr_csv, coords_csv, raw_csv)] + [str(threads)]
    else:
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
            str(threads),
        ]
    subprocess.run(cmd, check=True, timeout=_svg_r_timeout_seconds())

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
        "runtime": runtime,
        "normalization": normalization,
        "n_threads": threads,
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
write.csv(out_df, file = output_csv, row.names = FALSE)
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
        timeout=_svg_r_timeout_seconds(),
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
write.csv(out_df, file = output_csv, row.names = FALSE)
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
        timeout=_svg_r_timeout_seconds(),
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


def _write_spatialde2_python_script(path: Path) -> None:
    path.write_text(
        r'''
import argparse
import os
import sys

import anndata as ad
import numpy as np
import pandas as pd
import tensorflow as tf
import NaiveDE


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "y"}


def _total_counts(counts, mode):
    """Covariate regressed out before the fit (spots x genes raw counts in, one value per spot out).

    library_size: the raw library size. x_rowsum: Li & Pinello run_SpatialDE2.py takes total_counts from
    calculate_qc_metrics on X, which in their h5ads is log1p(normalize_total(target_sum=median)) --
    i.e. the row sum of the log-normalized matrix.
    """
    lib = counts.sum(axis=1).astype(float)
    if str(mode).strip() != "x_rowsum":
        return lib
    med = float(np.median(lib[lib > 0]))
    return np.log1p(counts.div(lib.replace(0.0, np.nan), axis=0).fillna(0.0) * med).sum(axis=1).astype(float)


parser = argparse.ArgumentParser()
parser.add_argument("--source-root", required=True)
parser.add_argument("--counts-csv", required=True)
parser.add_argument("--coords-csv", required=True)
parser.add_argument("--raw-csv", required=True)
parser.add_argument("--seed", type=int, required=True)
parser.add_argument("--mode", default="fit_fast_fsv")
parser.add_argument("--omnibus", default="false")
parser.add_argument("--obs-dist", default="NegativeBinomial")
parser.add_argument("--stack-kernels", default="auto")
args = parser.parse_args()

sys.path.insert(0, args.source_root)
import SpatialDE as sd  # noqa: E402

np.random.seed(args.seed)
tf.random.set_seed(args.seed)

counts = pd.read_csv(args.counts_csv, index_col=0)
coords = pd.read_csv(args.coords_csv, index_col=0)
if not counts.index.equals(coords.index):
    coords = coords.reindex(counts.index)
if coords.isna().any().any():
    raise ValueError("SpatialDE2 coordinates could not be aligned to count matrix rows")

adata = ad.AnnData(
    X=counts.to_numpy(dtype=float),
    obs=pd.DataFrame(index=counts.index.astype(str)),
    var=pd.DataFrame(index=counts.columns.astype(str)),
)
adata.obsm["spatial"] = coords.to_numpy(dtype=float)

mode = args.mode.strip().lower()
if mode == "fit_fast_fsv":
    adata.layers["counts"] = counts.to_numpy(dtype=float)
    adata.X = adata.layers["counts"].copy()
    total_counts = pd.DataFrame(
        {"total_counts": _total_counts(counts, os.environ.get("SPATIAL_EXPLORER_SVG_SPATIALDE2_COVARIATE", "library_size"))},
        index=counts.index,
    )
    norm_expr = NaiveDE.stabilize(counts.T).T
    adata.X = NaiveDE.regress_out(total_counts, norm_expr.T, "np.log(total_counts)").T
    results = sd.fit(adata, normalized=True, control=None)
    results = results.set_index("gene").loc[adata.var_names].reset_index()
elif mode == "score_test":
    stack_kernels = None
    if args.stack_kernels.strip().lower() != "auto":
        stack_kernels = _parse_bool(args.stack_kernels)
    results, individual_results = sd.test(
        adata,
        omnibus=_parse_bool(args.omnibus),
        obs_dist=args.obs_dist,
        stack_kernels=stack_kernels,
    )
else:
    raise ValueError(f"unknown SpatialDE2 adapter mode: {args.mode}")

results.to_csv(args.raw_csv, index=False)
'''.lstrip(),
        encoding="utf-8",
    )


def run_spatialde2_svg(
    h5ad_path: Path,
    out_dir: Path,
    max_genes: int = 2000,
    n_perms: int = 100,
    seed: int = 13,
) -> dict[str, Any]:
    """Run a bounded SpatialDE2 adapter in its isolated TensorFlow/gpflow environment."""
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    if "spatial" not in adata.obsm:
        raise ValueError(f"dataset has no obsm['spatial']: {h5ad_path}")
    adata = _select_variance_input_genes(adata, max_genes=max_genes)

    counts_layer = "counts" if "counts" in adata.layers else None
    x = _dense_matrix(adata.layers[counts_layer] if counts_layer else adata.X).astype(float)
    x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
    x[x < 0] = 0.0
    expressed = x.sum(axis=0) > 0
    variable = x.var(axis=0) > 1e-12
    keep = expressed & variable
    if keep.sum() == 0:
        raise ValueError("SpatialDE2 adapter found no expressed variable genes after preprocessing")
    if keep.sum() < len(keep):
        adata = adata[:, keep].copy()
        x = x[:, keep]

    counts = pd.DataFrame(x, index=adata.obs_names.astype(str), columns=adata.var_names.astype(str))
    coords = pd.DataFrame(
        np.asarray(adata.obsm["spatial"])[:, :2].astype(float),
        index=adata.obs_names.astype(str),
        columns=["x", "y"],
    )
    coords = coords.replace([np.inf, -np.inf], np.nan).fillna(0.0)

    counts_csv = out_dir / "spatialde2_counts_spots_by_genes.csv"
    coords_csv = out_dir / "spatialde2_coords.csv"
    raw_csv = out_dir / "spatialde2_raw.csv"
    script_path = out_dir / "run_spatialde2_adapter.py"
    counts.to_csv(counts_csv)
    coords.to_csv(coords_csv)
    _write_spatialde2_python_script(script_path)

    python_path = Path(
        os.environ.get(
            "SPATIAL_EXPLORER_SPATIALDE2_PYTHON",
            ".venvs/paperbest_tf_py310/bin/python",
        )
    )
    if not python_path.exists():
        raise FileNotFoundError(
            f"SpatialDE2 Python environment not found: {python_path}. "
            "Set SPATIAL_EXPLORER_SPATIALDE2_PYTHON to a compatible environment."
        )
    source_root = Path(
        os.environ.get("SPATIAL_EXPLORER_SPATIALDE2_SOURCE_ROOT", "baselines/tools_src/SpatialDE2")
    )
    if not source_root.exists():
        raise FileNotFoundError(f"SpatialDE2 source root not found: {source_root}")

    env = os.environ.copy()
    env.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
    env.setdefault("MPLBACKEND", "Agg")
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    threads = env.get("SPATIAL_EXPLORER_SPATIALDE2_THREADS", "").strip() or "4"
    env["NSLOTS"] = threads
    env.setdefault("OMP_NUM_THREADS", threads)
    env.setdefault("OPENBLAS_NUM_THREADS", threads)
    env.setdefault("MKL_NUM_THREADS", threads)
    env.setdefault("VECLIB_MAXIMUM_THREADS", threads)
    env.setdefault("NUMEXPR_NUM_THREADS", threads)
    env.setdefault("TF_NUM_INTEROP_THREADS", threads)
    env.setdefault("TF_NUM_INTRAOP_THREADS", threads)
    mode = env.get("SPATIAL_EXPLORER_SPATIALDE2_MODE", "fit_fast_fsv")
    omnibus = env.get("SPATIAL_EXPLORER_SPATIALDE2_OMNIBUS", "false")
    obs_dist = env.get("SPATIAL_EXPLORER_SPATIALDE2_OBS_DIST", "NegativeBinomial")
    stack_kernels = env.get("SPATIAL_EXPLORER_SPATIALDE2_STACK_KERNELS", "auto")
    timeout_value = env.get("SPATIAL_EXPLORER_SPATIALDE2_TIMEOUT_SECONDS", "").strip()
    timeout = int(timeout_value) if timeout_value else _svg_r_timeout_seconds()

    cmd = [
        python_path.as_posix(),
        script_path.as_posix(),
        "--source-root",
        source_root.as_posix(),
        "--counts-csv",
        counts_csv.as_posix(),
        "--coords-csv",
        coords_csv.as_posix(),
        "--raw-csv",
        raw_csv.as_posix(),
        "--seed",
        str(seed),
        "--mode",
        mode,
        "--omnibus",
        omnibus,
        "--obs-dist",
        obs_dist,
        "--stack-kernels",
        stack_kernels,
    ]
    completed = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=timeout, env=env)
    (out_dir / "spatialde2_stdout.txt").write_text(completed.stdout, encoding="utf-8")
    (out_dir / "spatialde2_stderr.txt").write_text(completed.stderr, encoding="utf-8")
    completed.check_returncode()

    raw = pd.read_csv(raw_csv)
    table = _format_spatialde2_table(raw, adata.var)
    csv_path = out_dir / "spatialde2.csv"
    table.to_csv(csv_path, index=False)
    return {
        "schema_version": SVG_RESULT_SCHEMA_VERSION,
        "tool": "spatialde2",
        "dataset": h5ad_path.as_posix(),
        "n_genes_ranked": int(len(table)),
        "top_genes": _normalize_top_genes(table),
        "output_csv": csv_path.as_posix(),
        "warnings": [
            f"bounded SpatialDE2 adapter: max_genes={max_genes}; mode={mode}; obs_dist={obs_dist}; omnibus={omnibus}; stack_kernels={stack_kernels}; threads={threads}",
            f"counts_layer_used={counts_layer or 'X'}; fit_fast_fsv mode ranks by FSV following the SVG benchmark wrapper",
        ],
    }


def _write_gpcounts_python_script(path: Path) -> None:
    path.write_text(
        r'''
import argparse
import os
import sys

import numpy as np
import pandas as pd
import tensorflow as tf
from sklearn.cluster import KMeans


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "y"}


parser = argparse.ArgumentParser()
parser.add_argument("--source-root", required=True)
parser.add_argument("--robustgp-source-root", required=True)
parser.add_argument("--counts-csv", required=True)
parser.add_argument("--coords-csv", required=True)
parser.add_argument("--raw-csv", required=True)
parser.add_argument("--work-dir", required=True)
parser.add_argument("--seed", type=int, required=True)
parser.add_argument("--likelihood", default="Negative_binomial")
parser.add_argument("--transform", default="true")
parser.add_argument("--safe-mode", default="false")
parser.add_argument("--sparse", default="false")
parser.add_argument("--m", type=int, default=0)
parser.add_argument("--inducing-method", default="auto")
args = parser.parse_args()

sys.path.insert(0, args.robustgp_source_root)
sys.path.insert(0, args.source_root)
from GPcounts.GPcounts_Module import Fit_GPcounts  # noqa: E402

np.random.seed(args.seed)
tf.random.set_seed(args.seed)

os.makedirs(args.work_dir, exist_ok=True)
os.chdir(args.work_dir)

counts = pd.read_csv(args.counts_csv, index_col=0)
coords = pd.read_csv(args.coords_csv, index_col=0)
if not counts.index.equals(coords.index):
    coords = coords.reindex(counts.index)
if coords.isna().any().any():
    raise ValueError("GPcounts coordinates could not be aligned to count matrix rows")

counts = counts.astype(float)
coords = coords.astype(float)
is_sparse = _parse_bool(args.sparse)
model = Fit_GPcounts(
    X=coords,
    Y=counts.T,
    sparse=is_sparse,
    M=args.m,
    safe_mode=_parse_bool(args.safe_mode),
)
if is_sparse:
    inducing_method = args.inducing_method.strip().lower().replace("-", "_")
    if inducing_method in {"", "auto"}:
        inducing_method = "kmeans"
    if inducing_method == "kmeans":
        n_points = int(model.X.shape[0])
        m_value = int(model.M or args.m or max(1, int((5 * n_points) / 100)))
        m_value = max(1, min(m_value, n_points))
        kmeans = KMeans(n_clusters=m_value, random_state=args.seed, n_init=10).fit(model.X)
        model.M = m_value
        model.Z = np.asarray(kmeans.cluster_centers_, dtype=float).reshape(m_value, model.X.shape[1])
        model.conditional_variance = False
    elif inducing_method == "conditional_variance":
        model.conditional_variance = True
    else:
        raise ValueError(f"Unsupported GPcounts inducing method: {args.inducing_method}")
results = model.One_sample_test(args.likelihood, transform=_parse_bool(args.transform))
results.index.name = "feature_name"
results.reset_index().to_csv(args.raw_csv, index=False)
'''.lstrip(),
        encoding="utf-8",
    )


def _configured_path(env_name: str, default: str) -> Path:
    value = os.environ.get(env_name, "").strip() or default
    path = Path(value)
    if not path.is_absolute():
        path = Path.cwd() / path
    return Path(os.path.abspath(path))


def run_gpcounts_svg(
    h5ad_path: Path,
    out_dir: Path,
    max_genes: int = 2000,
    n_perms: int = 100,
    seed: int = 13,
) -> dict[str, Any]:
    """Run a bounded GPcounts adapter in its isolated TensorFlow/gpflow environment."""
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    if "spatial" not in adata.obsm:
        raise ValueError(f"dataset has no obsm['spatial']: {h5ad_path}")
    adata = _select_variance_input_genes(adata, max_genes=max_genes)

    counts_layer = "counts" if "counts" in adata.layers else None
    x = _dense_matrix(adata.layers[counts_layer] if counts_layer else adata.X).astype(float)
    x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
    x[x < 0] = 0.0
    expressed = x.sum(axis=0) > 0
    variable = x.var(axis=0) > 1e-12
    keep = expressed & variable
    if keep.sum() == 0:
        raise ValueError("GPcounts adapter found no expressed variable genes after preprocessing")
    if keep.sum() < len(keep):
        adata = adata[:, keep].copy()
        x = x[:, keep]

    counts = pd.DataFrame(x, index=adata.obs_names.astype(str), columns=adata.var_names.astype(str))
    coords = pd.DataFrame(
        np.asarray(adata.obsm["spatial"])[:, :2].astype(float),
        index=adata.obs_names.astype(str),
        columns=["x", "y"],
    )
    coords = coords.replace([np.inf, -np.inf], np.nan).fillna(0.0)

    counts_csv = out_dir / "gpcounts_counts_spots_by_genes.csv"
    coords_csv = out_dir / "gpcounts_coords.csv"
    raw_csv = out_dir / "gpcounts_raw.csv"
    script_path = out_dir / "run_gpcounts_adapter.py"
    work_dir = out_dir / "gpcounts_work"
    work_dir.mkdir(parents=True, exist_ok=True)
    counts.to_csv(counts_csv)
    coords.to_csv(coords_csv)
    _write_gpcounts_python_script(script_path)

    python_path = _configured_path("SPATIAL_EXPLORER_GPCOUNTS_PYTHON", ".venvs/paperbest_tf_py310/bin/python")
    if not python_path.exists():
        raise FileNotFoundError(
            f"GPcounts Python environment not found: {python_path}. "
            "Set SPATIAL_EXPLORER_GPCOUNTS_PYTHON to a compatible environment."
        )
    source_root = _configured_path("SPATIAL_EXPLORER_GPCOUNTS_SOURCE_ROOT", "baselines/tools_src/GPcounts")
    if not source_root.exists():
        raise FileNotFoundError(f"GPcounts source root not found: {source_root}")
    robustgp_root = _configured_path("SPATIAL_EXPLORER_ROBUSTGP_SOURCE_ROOT", "baselines/tools_src/RobustGP")
    if not robustgp_root.exists():
        raise FileNotFoundError(f"RobustGP source root not found: {robustgp_root}")

    env = os.environ.copy()
    env.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
    threads = env.get("SPATIAL_EXPLORER_GPCOUNTS_THREADS", "").strip() or "2"
    env["NSLOTS"] = threads
    env.setdefault("OMP_NUM_THREADS", threads)
    env.setdefault("OPENBLAS_NUM_THREADS", threads)
    env.setdefault("MKL_NUM_THREADS", threads)
    env.setdefault("VECLIB_MAXIMUM_THREADS", threads)
    env.setdefault("NUMEXPR_NUM_THREADS", threads)
    env.setdefault("TF_NUM_INTEROP_THREADS", threads)
    env.setdefault("TF_NUM_INTRAOP_THREADS", threads)
    likelihood = env.get("SPATIAL_EXPLORER_GPCOUNTS_LIKELIHOOD", "Negative_binomial")
    transform = env.get("SPATIAL_EXPLORER_GPCOUNTS_TRANSFORM", "true")
    safe_mode = env.get("SPATIAL_EXPLORER_GPCOUNTS_SAFE_MODE", "false")
    sparse = env.get("SPATIAL_EXPLORER_GPCOUNTS_SPARSE", "false")
    m_value = env.get("SPATIAL_EXPLORER_GPCOUNTS_M", "0").strip() or "0"
    inducing_method = env.get("SPATIAL_EXPLORER_GPCOUNTS_INDUCING", "").strip() or "auto"
    timeout_value = env.get("SPATIAL_EXPLORER_GPCOUNTS_TIMEOUT_SECONDS", "").strip()
    timeout = int(timeout_value) if timeout_value else _svg_r_timeout_seconds()

    cmd = [
        python_path.as_posix(),
        script_path.resolve().as_posix(),
        "--source-root",
        source_root.as_posix(),
        "--robustgp-source-root",
        robustgp_root.as_posix(),
        "--counts-csv",
        counts_csv.resolve().as_posix(),
        "--coords-csv",
        coords_csv.resolve().as_posix(),
        "--raw-csv",
        raw_csv.resolve().as_posix(),
        "--work-dir",
        work_dir.resolve().as_posix(),
        "--seed",
        str(seed),
        "--likelihood",
        likelihood,
        "--transform",
        transform,
        "--safe-mode",
        safe_mode,
        "--sparse",
        sparse,
        "--m",
        m_value,
        "--inducing-method",
        inducing_method,
    ]
    completed = subprocess.run(
        cmd,
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
        cwd=work_dir,
    )
    (out_dir / "gpcounts_stdout.txt").write_text(completed.stdout, encoding="utf-8")
    (out_dir / "gpcounts_stderr.txt").write_text(completed.stderr, encoding="utf-8")
    completed.check_returncode()

    raw = pd.read_csv(raw_csv)
    table = _format_gpcounts_table(raw, adata.var)
    csv_path = out_dir / "gpcounts.csv"
    table.to_csv(csv_path, index=False)
    return {
        "schema_version": SVG_RESULT_SCHEMA_VERSION,
        "tool": "gpcounts",
        "dataset": h5ad_path.as_posix(),
        "n_genes_ranked": int(len(table)),
        "top_genes": _normalize_top_genes(table),
        "output_csv": csv_path.as_posix(),
        "warnings": [
            f"bounded GPcounts adapter: max_genes={max_genes}; likelihood={likelihood}; transform={transform}; safe_mode={safe_mode}; sparse={sparse}; M={m_value}; inducing_method={inducing_method}; threads={threads}",
            f"counts_layer_used={counts_layer or 'X'}; p/q values computed from GPcounts likelihood ratio via chi-square/BH",
            "default sparse=false follows the GPcounts spatial tutorial path; sparse=true is a bounded acceleration route and must be labeled separately",
            "sparse auto inducing uses k-means because the public RobustGP source in this workspace does not provide the historical ConditionalVariance.compute_initialisation API",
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


def _scgco_optimize_chunk(payload: tuple) -> tuple:
    import scGCO_source.Graph_cut as scgco_graph

    return scgco_graph.compute_spatial_genomewise_optimize(*payload)


def _scgco_optimize(coords, data_norm, cell_graph, gmm_dict, processes: int) -> tuple:
    """scGCO's per-gene optimisation, split over processes by gene like the benchmark's identify_spatial_genes.

    Genes are independent and the step draws no random numbers, so the result equals the single-process call.
    """
    import scGCO_source.Graph_cut as scgco_graph

    processes = min(processes, data_norm.shape[1] // 2)
    if processes <= 1:
        return scgco_graph.compute_spatial_genomewise_optimize(coords, data_norm, cell_graph, gmm_dict)
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor

    chunks = np.array_split(np.arange(data_norm.shape[1]), processes)
    payloads = [(coords, data_norm.iloc[:, idx], cell_graph, {g: gmm_dict[g] for g in data_norm.columns[idx]})
                for idx in chunks]
    with ProcessPoolExecutor(processes, mp_context=multiprocessing.get_context("fork")) as pool:
        parts = list(pool.map(_scgco_optimize_chunk, payloads))
    return tuple(sum((list(part[i]) for part in parts), []) for i in range(6))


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

    source_root = os.environ.get("SPATIAL_EXPLORER_SCGCO_SOURCE_ROOT", "").strip() or str(DEFAULT_SCGCO_SOURCE_ROOT)
    if source_root not in sys.path:
        sys.path.insert(0, source_root)
    import scGCO_source.Graph_cut as scgco_graph

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    if "spatial" not in adata.obsm:
        raise ValueError(f"dataset has no obsm['spatial']: {h5ad_path}")
    # scGCO weights every edge of its one cell graph by a single gene's expression. The scGCO tutorial passes the
    # normalized first gene; SVG_Benchmarking's run_scGCO.py passes the raw counts of the unfiltered first gene.
    graph_weights = os.environ.get("SPATIAL_EXPLORER_SCGCO_GRAPH_WEIGHTS", "normalized").strip()
    if graph_weights == "raw_first_gene":
        first_gene = (adata.layers["counts"] if "counts" in adata.layers else adata.X)[:, 0]
        edge_expression = pd.Series(_dense_matrix(first_gene).ravel().astype(float))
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
    if graph_weights != "raw_first_gene":
        edge_expression = pd.Series(data_norm.iloc[:, 0].to_numpy(dtype=float))
    # a Series, as both scripts pass: its .var() is the ddof=1 variance, and integer lookups are positions
    cell_graph = scgco_graph.create_graph_with_weight(coords, edge_expression)
    gmm_dict = scgco_graph.gmm_model(data_norm)
    for gmm in gmm_dict.values():
        gmm.covariances_ = np.asarray(gmm.covariances_, dtype=float).reshape(-1)

    processes = max(1, int(os.environ.get("SPATIAL_EXPLORER_SCGCO_PROCESSES", "1")))
    nodes, p_values, genes, smooth_factors, pred_labels, model_labels = _scgco_optimize(
        coords, data_norm, cell_graph, gmm_dict, processes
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
    "spatialde2": run_spatialde2_svg,
    "gpcounts": run_gpcounts_svg,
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
