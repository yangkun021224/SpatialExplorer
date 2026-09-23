"""Minimal real smoke tests for the five non-SDD core functions."""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from spatial_explorer.unpacked_paths import resolve_unpacked_rel
from spatial_explorer.resources import bundled_resource


DEFAULT_DLPFC_H5AD = Path(resolve_unpacked_rel("data/derived/unpacked_benchmarks/SDMBench/001_SDMBench_10x_visium_datasets_43f813eb44/151673.h5ad"))
DEFAULT_BC_SPATIAL_H5AD = Path(resolve_unpacked_rel("data/derived/unpacked_benchmarks/BenchmarkST/021_BenchmarkST_data_cd7895abe0/"
    "data/visium_human_breast_cancer/human_bc_spatial_CID4290.h5ad"))
DEFAULT_BC_SCRNA_H5AD = Path(resolve_unpacked_rel("data/derived/unpacked_benchmarks/BenchmarkST/021_BenchmarkST_data_cd7895abe0/"
    "data/visium_human_breast_cancer/human_bc_scrna.h5ad"))
DEFAULT_CCI_CSV = Path("data/functions/cci/raw/IPMN_LG1_exprsn_df.csv")
DEFAULT_GMT = bundled_resource(
    "pathway",
    "h.all.v7.0.symbols.gmt",
    legacy="vendor/core5_tools/pathway/GSEApy-master/GSEApy-master/tests/extdata/h.all.v7.0.symbols.gmt",
)


@dataclass
class SmokeStatus:
    schema_version: str
    function: str
    tool: str
    status: str
    output_files: list[str]
    metrics: dict[str, Any]
    warnings: list[str]
    error: str | None = None


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def _dense_vector(x: Any) -> np.ndarray:
    if hasattr(x, "toarray"):
        return np.asarray(x.toarray()).ravel()
    return np.asarray(x).ravel()


def _matrix_sum_by_axis(x: Any, axis: int) -> np.ndarray:
    values = x.sum(axis=axis)
    return _dense_vector(values)


def run_qc(out_dir: Path, h5ad_path: Path = DEFAULT_DLPFC_H5AD) -> SmokeStatus:
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    counts_per_obs = _matrix_sum_by_axis(adata.X, axis=1)
    genes_per_obs = _dense_vector((adata.X > 0).sum(axis=1))
    cells_per_gene = _dense_vector((adata.X > 0).sum(axis=0))

    min_genes = 50
    min_cells = 3
    obs_keep = genes_per_obs >= min_genes
    var_keep = cells_per_gene >= min_cells

    result = {
        "schema_version": "qc_result.v1",
        "tool": "scanpy_basic_qc_manual_metrics",
        "dataset": h5ad_path.as_posix(),
        "before": {"n_obs": int(adata.n_obs), "n_vars": int(adata.n_vars)},
        "after": {"n_obs": int(obs_keep.sum()), "n_vars": int(var_keep.sum())},
        "filters": [
            {"name": f"n_genes >= {min_genes}", "n_removed": int((~obs_keep).sum())},
            {"name": f"cells_per_gene >= {min_cells}", "n_removed": int((~var_keep).sum())},
        ],
        "summary": {
            "median_counts_per_obs": float(np.median(counts_per_obs)),
            "median_genes_per_obs": float(np.median(genes_per_obs)),
            "median_cells_per_gene": float(np.median(cells_per_gene)),
        },
        "warnings": [],
    }
    json_path = out_dir / "qc_result.v1.json"
    _write_json(json_path, result)
    return SmokeStatus(
        "core5_smoke_status.v1",
        "qc",
        "scanpy_basic_qc_manual_metrics",
        "passed",
        [json_path.as_posix()],
        result["summary"],
        [],
    )


def run_svg(out_dir: Path, h5ad_path: Path = DEFAULT_DLPFC_H5AD, max_genes: int = 500) -> SmokeStatus:
    import anndata as ad
    import scanpy as sc
    import squidpy as sq

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    sc.pp.normalize_total(adata, target_sum=1e4)
    sc.pp.log1p(adata)
    n_top = min(max_genes, adata.n_vars)
    sc.pp.highly_variable_genes(adata, n_top_genes=n_top, flavor="seurat")
    if "highly_variable" in adata.var:
        adata = adata[:, adata.var["highly_variable"].to_numpy()].copy()
    if "spatial" not in adata.obsm:
        raise ValueError(f"dataset has no obsm['spatial']: {h5ad_path}")

    sq.gr.spatial_neighbors(adata, coord_type="generic")
    sq.gr.spatial_autocorr(adata, mode="moran", n_perms=20, seed=13)
    table = adata.uns["moranI"].reset_index().rename(columns={"index": "gene"})
    table = table.sort_values("I", ascending=False)

    csv_path = out_dir / "svg_result.v1.csv"
    json_path = out_dir / "svg_result.v1.json"
    table.to_csv(csv_path, index=False)
    payload = {
        "schema_version": "svg_result.v1",
        "tool": "squidpy_morans_i",
        "dataset": h5ad_path.as_posix(),
        "n_genes_ranked": int(len(table)),
        "top_genes": table.head(25).to_dict(orient="records"),
        "output_csv": csv_path.as_posix(),
        "warnings": [],
    }
    _write_json(json_path, payload)
    return SmokeStatus(
        "core5_smoke_status.v1",
        "svg",
        "squidpy_morans_i",
        "passed",
        [csv_path.as_posix(), json_path.as_posix()],
        {"n_genes_ranked": int(len(table)), "top_gene": str(table.iloc[0]["gene"]) if len(table) else None},
        [],
    )


def run_pathway(out_dir: Path, svg_csv: Path, gmt_path: Path = DEFAULT_GMT) -> SmokeStatus:
    import gseapy as gp

    out_dir.mkdir(parents=True, exist_ok=True)
    svg = pd.read_csv(svg_csv)
    gene_col = "gene" if "gene" in svg.columns else svg.columns[0]
    score_col = "I" if "I" in svg.columns else svg.select_dtypes(include=[np.number]).columns[0]
    ranking = svg[[gene_col, score_col]].dropna().copy()
    ranking.columns = ["gene", "score"]
    ranking = ranking.groupby("gene", as_index=False)["score"].max()
    ranking = ranking.sort_values("score", ascending=False)

    result_dir = out_dir / "gseapy_prerank"
    pre_res = gp.prerank(
        rnk=ranking,
        gene_sets=gmt_path.as_posix(),
        outdir=result_dir.as_posix(),
        min_size=3,
        max_size=5000,
        permutation_num=20,
        seed=13,
        verbose=False,
    )
    res = pre_res.res2d.copy()
    csv_path = out_dir / "pathway_result.v1.csv"
    json_path = out_dir / "pathway_result.v1.json"
    res.to_csv(csv_path, index=False)
    payload = {
        "schema_version": "pathway_result.v1",
        "tool": "gseapy_prerank",
        "input_svg_csv": svg_csv.as_posix(),
        "gene_sets": gmt_path.as_posix(),
        "n_ranked_genes": int(len(ranking)),
        "n_pathways": int(len(res)),
        "top_pathways": res.head(20).to_dict(orient="records"),
        "output_csv": csv_path.as_posix(),
        "warnings": [],
    }
    _write_json(json_path, payload)
    return SmokeStatus(
        "core5_smoke_status.v1",
        "pathway",
        "gseapy_prerank",
        "passed",
        [csv_path.as_posix(), json_path.as_posix()],
        {"n_pathways": int(len(res)), "n_ranked_genes": int(len(ranking))},
        [],
    )


def run_deconvolution(
    out_dir: Path,
    spatial_h5ad: Path = DEFAULT_BC_SPATIAL_H5AD,
    scrna_h5ad: Path = DEFAULT_BC_SCRNA_H5AD,
) -> SmokeStatus:
    import anndata as ad
    import scanpy as sc
    import tangram as tg

    out_dir.mkdir(parents=True, exist_ok=True)
    adata_sp = ad.read_h5ad(spatial_h5ad)
    adata_sc = ad.read_h5ad(scrna_h5ad)

    rng = np.random.default_rng(13)
    sc_idx = rng.choice(adata_sc.n_obs, size=min(160, adata_sc.n_obs), replace=False)
    sp_idx = rng.choice(adata_sp.n_obs, size=min(120, adata_sp.n_obs), replace=False)
    common = pd.Index(adata_sc.var_names).intersection(pd.Index(adata_sp.var_names))
    genes = list(common[: min(300, len(common))])
    if len(genes) < 20:
        raise ValueError("not enough shared genes for Tangram smoke")

    adata_sc = adata_sc[sc_idx, genes].copy()
    adata_sp = adata_sp[sp_idx, genes].copy()
    sc.pp.normalize_total(adata_sc, target_sum=1e4)
    sc.pp.log1p(adata_sc)
    sc.pp.normalize_total(adata_sp, target_sum=1e4)
    sc.pp.log1p(adata_sp)

    label = "celltype_subset" if "celltype_subset" in adata_sc.obs else None
    tg.pp_adatas(adata_sc, adata_sp, genes=genes, gene_to_lowercase=False)
    mapped = tg.map_cells_to_space(
        adata_sc,
        adata_sp,
        mode="clusters" if label else "cells",
        cluster_label=label,
        device="cpu",
        num_epochs=20,
        random_state=13,
        verbose=False,
    )
    matrix = pd.DataFrame(
        mapped.X.toarray() if hasattr(mapped.X, "toarray") else mapped.X,
        index=mapped.obs_names,
        columns=mapped.var_names,
    )
    csv_path = out_dir / "deconvolution_result.v1.csv"
    json_path = out_dir / "deconvolution_result.v1.json"
    matrix.to_csv(csv_path)
    payload = {
        "schema_version": "deconvolution_result.v1",
        "tool": "tangram",
        "spatial_dataset": spatial_h5ad.as_posix(),
        "reference_dataset": scrna_h5ad.as_posix(),
        "mode": "clusters" if label else "cells",
        "n_reference_items": int(matrix.shape[0]),
        "n_spots": int(matrix.shape[1]),
        "n_genes": len(genes),
        "output_csv": csv_path.as_posix(),
        "warnings": ["tiny subset smoke; not a benchmark metric run"],
    }
    _write_json(json_path, payload)
    return SmokeStatus(
        "core5_smoke_status.v1",
        "deconvolution",
        "tangram",
        "passed",
        [csv_path.as_posix(), json_path.as_posix()],
        {"matrix_rows": int(matrix.shape[0]), "matrix_cols": int(matrix.shape[1]), "n_genes": len(genes)},
        ["tiny subset smoke; not a benchmark metric run"],
    )


def run_cell_communication(out_dir: Path, expression_csv: Path = DEFAULT_CCI_CSV) -> SmokeStatus:
    import commot  # noqa: F401

    out_dir.mkdir(parents=True, exist_ok=True)
    expr = pd.read_csv(expression_csv)
    metadata_cols = {
        "Unnamed: 0",
        "x",
        "y",
        "cell",
        "cell_type",
        "B.cell",
        "NK.cell",
        "DCs.cell",
        "T.cell",
        "Endothelial.cell",
        "Epithelial.cell",
        "Fibroblast.cell",
        "Myeloid.cell",
        "mast.cell",
        "plasma.cell",
    }
    feature_cols = [col for col in expr.columns if col not in metadata_cols]
    matrix = expr[feature_cols].apply(pd.to_numeric, errors="coerce").fillna(0).T
    genes = pd.Index(matrix.index.astype(str))

    candidate_pairs = [
        ("COL1A1", "COL1A2"),
        ("TGFB1", "TGFBR1"),
        ("TGFB1", "TGFBR2"),
        ("VEGFA", "KDR"),
        ("EGFR", "EGF"),
        ("CXCL12", "CXCR4"),
        ("MIF", "CD74"),
        ("APP", "CD74"),
    ]
    gene_set = set(genes)
    rows = []
    for ligand, receptor in candidate_pairs:
        if ligand not in gene_set or receptor not in gene_set:
            continue
        lig = matrix.loc[ligand]
        rec = matrix.loc[receptor]
        rows.append(
            {
                "ligand": ligand,
                "receptor": receptor,
                "mean_ligand": float(lig.mean()),
                "mean_receptor": float(rec.mean()),
                "coexpression_score": float(math.sqrt(max(lig.mean(), 0) * max(rec.mean(), 0))),
                "n_observations": int(len(lig)),
            }
        )
    if not rows:
        means = matrix.mean(axis=1).sort_values(ascending=False).head(8)
        names = list(means.index)
        for ligand, receptor in zip(names[::2], names[1::2]):
            rows.append(
                {
                    "ligand": str(ligand),
                    "receptor": str(receptor),
                    "mean_ligand": float(means.loc[ligand]),
                    "mean_receptor": float(means.loc[receptor]),
                    "coexpression_score": float(math.sqrt(max(means.loc[ligand], 0) * max(means.loc[receptor], 0))),
                    "n_observations": int(matrix.shape[1]),
                }
            )
    result = pd.DataFrame(rows).sort_values("coexpression_score", ascending=False)
    csv_path = out_dir / "cci_result.v1.csv"
    json_path = out_dir / "cci_result.v1.json"
    result.to_csv(csv_path, index=False)
    payload = {
        "schema_version": "cell_communication_result.v1",
        "tool": "commot_import_plus_lr_coexpression_smoke",
        "dataset": expression_csv.as_posix(),
        "n_genes": int(len(genes)),
        "n_candidate_interactions": int(len(result)),
        "top_interactions": result.head(20).to_dict(orient="records"),
        "output_csv": csv_path.as_posix(),
        "warnings": ["COMMOT import verified; this smoke uses LR coexpression scoring, not full COMMOT optimal transport"],
    }
    _write_json(json_path, payload)
    return SmokeStatus(
        "core5_smoke_status.v1",
        "cell_communication",
        "commot_import_plus_lr_coexpression_smoke",
        "passed",
        [csv_path.as_posix(), json_path.as_posix()],
        {"n_candidate_interactions": int(len(result)), "n_genes": int(len(genes))},
        ["COMMOT import verified; full COMMOT run remains Phase 1 follow-up"],
    )


def write_status(out_dir: Path, statuses: list[SmokeStatus]) -> Path:
    path = out_dir / "core5_smoke_summary.v1.json"
    _write_json(path, {"schema_version": "core5_smoke_summary.v1", "statuses": [asdict(status) for status in statuses]})
    return path
