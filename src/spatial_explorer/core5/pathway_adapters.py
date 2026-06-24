"""Pathway enrichment adapters for bounded contract trials."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from spatial_explorer.resources import bundled_resource


# Bundled gene-set DB (tool, not data); legacy data/ path kept as optional fallback.
DEFAULT_GMT = bundled_resource(
    "pathway",
    "h.all.v7.0.symbols.gmt",
    legacy="vendor/core5_tools/pathway/GSEApy-master/GSEApy-master/tests/extdata/h.all.v7.0.symbols.gmt",
)
# OPT-20-B: native mouse Hallmark (MSigDB mh.all) so mouse data enriches against species-correct
# gene sets instead of human h.all + lossy uppercase normalization.
MOUSE_HALLMARK_GMT = bundled_resource("pathway", "mh.all.v2024.1.Mm.symbols.gmt")
# R2-D wiring: enrichr KEGG_2016 gene sets (terms carry the KEGG pathway number, hsaNNNNN) — the
# universe for paper-aligned CCI pathway-F1 (KEGG enrichment of detected LR genes vs Tables S2/S3).
KEGG_2016_GMT = bundled_resource(
    "pathway",
    "enrichr.KEGG_2016.gmt",
    legacy="vendor/core5_tools/pathway/GSEApy-master/GSEApy-master/tests/extdata/enrichr.KEGG_2016.gmt",
)


def _write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _normalize_warnings(value: Any, default: list[str]) -> list[str]:
    if value is None:
        return list(default)
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value]
    return [str(value)]


def _gmt_genes(gmt_path: Path) -> set[str]:
    genes: set[str] = set()
    with gmt_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            genes.update(part for part in parts[2:] if part)
    return genes


def _select_pathway_gmt(ranking, human_gmt: Path, mouse_gmt: Path) -> Path:
    """OPT-20-B: pick the species-appropriate Hallmark GMT by exact gene-symbol overlap.

    Mouse-style symbols (e.g. ``Tgfb1``) overlap the native mouse GMT but not the upper-cased
    human GMT; human symbols (``TGFB1``) overlap the human GMT. Returns whichever the ranking
    overlaps more (case-sensitive), so mouse data enriches against mouse Hallmark instead of
    human + uppercase. Falls back to ``human_gmt`` on a tie / no overlap / any error.
    """
    try:
        if ranking is None or len(ranking) == 0 or not Path(mouse_gmt).exists():
            return human_gmt
        rgenes = set(ranking["gene"].astype(str))
        human_hits = len(rgenes & _gmt_genes(Path(human_gmt))) if Path(human_gmt).exists() else 0
        mouse_hits = len(rgenes & _gmt_genes(Path(mouse_gmt)))
        return mouse_gmt if mouse_hits > human_hits else human_gmt
    except Exception:
        return human_gmt


def _gmt_to_decoupler_net(gmt_path: Path) -> tuple[pd.DataFrame, int]:
    rows: list[dict[str, str]] = []
    with gmt_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 3:
                continue
            pathway = parts[0]
            for gene in parts[2:]:
                if gene:
                    rows.append({"source": pathway, "target": gene})
    net = pd.DataFrame(rows, columns=["source", "target"])
    duplicate_rows = int(net.duplicated(subset=["source", "target"]).sum()) if not net.empty else 0
    if duplicate_rows:
        net = net.drop_duplicates(subset=["source", "target"]).copy()
    return net, duplicate_rows


def _maybe_normalize_gene_case_for_gmt(
    ranking: pd.DataFrame,
    *,
    gmt_path: Path,
    min_overlap: int = 3,
) -> tuple[pd.DataFrame, list[str], str]:
    """Uppercase gene symbols when a mouse-style case mismatch is obvious."""
    if ranking.empty or not gmt_path.exists():
        return ranking, [], "none"

    gmt_genes = _gmt_genes(gmt_path)
    if not gmt_genes:
        return ranking, [], "none"

    ranking_genes = set(ranking["gene"].astype(str))
    exact_overlap = len(ranking_genes.intersection(gmt_genes))
    if exact_overlap >= min_overlap:
        return ranking, [], "none"

    upper_gmt_genes = {gene.upper() for gene in gmt_genes}
    upper_overlap = len({gene.upper() for gene in ranking_genes}.intersection(upper_gmt_genes))
    if upper_overlap < min_overlap:
        return ranking, [], "none"

    normalized = ranking.copy()
    normalized["gene"] = normalized["gene"].astype(str).str.upper()
    normalized = (
        normalized.groupby("gene", as_index=False)["score"]
        .max()
        .sort_values("score", ascending=False)
    )
    warning = (
        "gene symbols were uppercased before pathway enrichment because exact "
        f"GMT overlap was {exact_overlap} and uppercase overlap was {upper_overlap}; "
        "treat this as bounded cross-species symbol normalization, not ortholog validation"
    )
    return normalized, [warning], "uppercase"


def _ranked_gene_quality_warnings(
    *,
    input_rows: int,
    n_ranked_genes: int,
    min_size: int = 3,
) -> list[str]:
    warnings: list[str] = []
    min_recommended = max(2 * int(min_size), 6)
    if n_ranked_genes < min_recommended:
        warnings.append(
            "pathway ranking has only "
            f"{n_ranked_genes} unique genes after grouping from {input_rows} input rows; "
            "treat this as input-quality-limited pathway evidence"
        )
    if input_rows >= 20 and n_ranked_genes / max(input_rows, 1) < 0.25:
        warnings.append(
            "pathway ranking collapsed many rows onto repeated gene symbols "
            f"({n_ranked_genes} unique genes from {input_rows} rows); "
            "verify that the input is a biological gene-level ranking, not a simulation feature ranking"
        )
    return warnings


def _sort_by_significance(df: pd.DataFrame, candidate_cols: list[str]) -> pd.DataFrame:
    """Sort an enrichment result table by adjusted p-value (ascending) so ``head()``
    surfaces the MOST-significant terms.

    ``gp.enrichr(...).results`` is returned in input/alphabetical order; the code
    previously did ``ora.head(10)`` with no sort, dropping the #1 hit (e.g.
    HALLMARK_OXIDATIVE_PHOSPHORYLATION) from ``top_ora_pathways`` (OPT-8②). Stable
    (ties keep original order) and lossless; a no-op when no p-value column exists.
    """
    for c in candidate_cols:
        if c in df.columns:
            vals = pd.to_numeric(df[c], errors="coerce").fillna(float("inf")).to_numpy()
            order = np.argsort(vals, kind="mergesort")
            return df.iloc[order].reset_index(drop=True)
    return df


def run_gseapy_dual_pathway_trial(
    *,
    svg_csv: Path,
    out_dir: Path,
    gmt_path: Path = DEFAULT_GMT,
    top_n: int = 100,
    permutations: int = 20,
    background_genes=None,
) -> Path:
    """Run gseapy prerank and local ORA on the same SVG ranking.

    ``background_genes`` is the FULL measured gene universe (e.g. all
    ``adata.var_names``). It is the statistically correct ORA background —
    without it, using only the pre-filtered SVG genes as the background makes
    every hypergeometric test underpowered (all adjusted p-values -> 1.0, a
    spurious null). Verified on DLPFC 151669: background=500 SVG -> 0/33
    significant, background=full 33538 -> 8/33 significant.
    """
    import gseapy as gp

    out_dir.mkdir(parents=True, exist_ok=True)
    svg = pd.read_csv(svg_csv)
    gene_col = "gene" if "gene" in svg.columns else svg.columns[0]
    score_col = "I" if "I" in svg.columns else svg.select_dtypes(include=[np.number]).columns[0]
    ranking = svg[[gene_col, score_col]].dropna().copy()
    ranking.columns = ["gene", "score"]
    ranking = ranking.groupby("gene", as_index=False)["score"].max().sort_values("score", ascending=False)
    quality_warnings = _ranked_gene_quality_warnings(
        input_rows=int(len(svg)),
        n_ranked_genes=int(len(ranking)),
        min_size=3,
    )
    # OPT-20-B: when the caller used the default (human) Hallmark, auto-pick the native mouse
    # Hallmark for mouse-style rankings so enrichment is species-correct instead of uppercased.
    if Path(gmt_path) == Path(DEFAULT_GMT):
        gmt_path = _select_pathway_gmt(ranking, DEFAULT_GMT, MOUSE_HALLMARK_GMT)
    ranking, case_warnings, gene_symbol_transform = _maybe_normalize_gene_case_for_gmt(
        ranking,
        gmt_path=gmt_path,
    )

    prerank = gp.prerank(
        rnk=ranking,
        gene_sets=gmt_path.as_posix(),
        outdir=(out_dir / "gseapy_prerank").as_posix(),
        min_size=3,
        max_size=5000,
        permutation_num=permutations,
        seed=13,
        verbose=False,
    ).res2d.copy()
    # ORA background = the full measured gene universe (normalised the SAME way
    # as the ranking so it matches the GMT namespace). Falls back to the SVG
    # genes only when no universe was supplied (backward compatible).
    if background_genes:
        _bg = [str(g) for g in background_genes]
        if gene_symbol_transform == "uppercase":
            _bg = [g.upper() for g in _bg]
        # the foreground must be contained in the background
        ora_background = sorted(set(_bg) | set(ranking["gene"].astype(str)))
    else:
        ora_background = ranking["gene"].tolist()

    ora = gp.enrichr(
        gene_list=ranking.head(top_n)["gene"].tolist(),
        gene_sets=gmt_path.as_posix(),
        background=ora_background,
        outdir=(out_dir / "gseapy_ora").as_posix(),
        cutoff=1.0,
        no_plot=True,
        verbose=False,
    ).results.copy()

    # OPT-8②: enrichr returns input/alphabetical order; sort by adjusted p-value so the
    # saved CSV, top20_overlap and top_ora_pathways surface the MOST-significant terms
    # (e.g. the #1 hit OXIDATIVE_PHOSPHORYLATION) instead of the alphabetically-first ones.
    ora = _sort_by_significance(ora, ["Adjusted P-value", "adjusted_p_value", "padj", "FDR"])

    prerank_csv = out_dir / "pathway_prerank_result.v1.csv"
    ora_csv = out_dir / "pathway_ora_result.v1.csv"
    prerank.to_csv(prerank_csv, index=False)
    ora.to_csv(ora_csv, index=False)

    prerank_terms = set(prerank.head(20).get("Term", pd.Series(dtype=str)).astype(str))
    ora_terms = set(ora.head(20).get("Term", pd.Series(dtype=str)).astype(str))

    # C2: count statistically significant terms (FDR < 0.05) so confidence scoring
    # can honestly flag a NULL enrichment (0 significant) instead of headlining the
    # raw term counts as findings. Returns None when no FDR/adj-p column is present.
    def _count_sig(df, cols, thresh: float = 0.05):
        for c in cols:
            if c in df.columns:
                vals = pd.to_numeric(df[c], errors="coerce")
                return int((vals < thresh).sum())
        return None

    n_prerank_sig = _count_sig(prerank, ["FDR q-val", "FDR", "fdr", "padj"])
    n_ora_sig = _count_sig(ora, ["Adjusted P-value", "adjusted_p_value", "padj", "FDR"])

    payload: dict[str, Any] = {
        "schema_version": "pathway_dual_result.v1",
        "evidence_level": "bounded_bridge_smoke",
        "benchmark_scope": "biological_pathway_recovery_validation_not_direct_leaderboard",
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/datasets/targets/pathway_enrichment/pathway_enrichment_target_to_beat.csv",
        "tool": "gseapy_prerank_plus_ora",
        "input_svg_csv": svg_csv.as_posix(),
        "gene_sets": gmt_path.as_posix(),
        "n_ranked_genes": int(len(ranking)),
        "top_n_for_ora": int(top_n),
        "prerank_csv": prerank_csv.as_posix(),
        "ora_csv": ora_csv.as_posix(),
        "n_prerank_pathways": int(len(prerank)),
        "n_ora_pathways": int(len(ora)),
        "n_prerank_sig": n_prerank_sig,
        "n_ora_sig": n_ora_sig,
        "fdr_threshold": 0.05,
        "ora_background_size": int(len(ora_background)),
        "top20_overlap": sorted(prerank_terms.intersection(ora_terms)),
        "top_prerank_pathways": prerank.head(10).to_dict(orient="records"),
        "top_ora_pathways": ora.head(10).to_dict(orient="records"),
        "gene_symbol_transform": gene_symbol_transform,
        "warnings": [
            "bounded pathway contract using local GMT; biological benchmark truth still depends on dataset-specific expected pathways",
            *quality_warnings,
            *case_warnings,
        ],
    }
    return _write_json(out_dir / "pathway_dual_result.v1.json", payload)


def _prepare_svg_ranking(svg_csv: Path, *, gmt_path: Path | None = None) -> tuple[pd.DataFrame, list[str], str]:
    svg = pd.read_csv(svg_csv)
    gene_col = "gene" if "gene" in svg.columns else svg.columns[0]
    if "score" in svg.columns:
        score_col = "score"
    elif "I" in svg.columns:
        score_col = "I"
    else:
        score_col = svg.select_dtypes(include=[np.number]).columns[0]
    ranking = svg[[gene_col, score_col]].dropna().copy()
    ranking.columns = ["gene", "score"]
    ranking["gene"] = ranking["gene"].astype(str)
    ranking["score"] = pd.to_numeric(ranking["score"], errors="coerce")
    ranking = ranking.dropna()
    ranking = ranking.groupby("gene", as_index=False)["score"].max().sort_values("score", ascending=False)
    quality_warnings = _ranked_gene_quality_warnings(
        input_rows=int(len(svg)),
        n_ranked_genes=int(len(ranking)),
        min_size=3,
    )
    if gmt_path is None:
        return ranking, quality_warnings, "none"
    normalized, case_warnings, transform = _maybe_normalize_gene_case_for_gmt(ranking, gmt_path=gmt_path)
    return normalized, [*quality_warnings, *case_warnings], transform


def _build_fgsea_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(fgsea)
})

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
ranking <- read.csv(inputs$ranking_csv, check.names = FALSE)
if (!all(c("gene", "score") %in% colnames(ranking))) {
  stop("ranking_csv must contain gene and score columns")
}
ranking <- ranking[is.finite(ranking$score), ]
stats <- ranking$score
names(stats) <- as.character(ranking$gene)
stats <- sort(stats, decreasing = TRUE)
pathways <- fgsea::gmtPathways(inputs$gmt_path)
if (length(pathways) == 0) {
  stop("GMT file did not contain any pathways")
}
res <- fgsea::fgsea(
  pathways = pathways,
  stats = stats,
  minSize = as.integer(inputs$min_size),
  maxSize = as.integer(inputs$max_size),
  nperm = as.integer(inputs$permutations)
)
res_df <- as.data.frame(res)
if ("leadingEdge" %in% colnames(res_df)) {
  res_df$leadingEdge <- vapply(res_df$leadingEdge, function(x) paste(as.character(x), collapse = ";"), character(1))
}
res_df <- res_df[order(res_df$padj, res_df$pval, -abs(res_df$NES)), ]
write.csv(res_df, inputs$output_csv, row.names = FALSE, quote = TRUE)
out <- list(
  schema_version = "pathway_fgsea_result.v1",
  evidence_level = "bounded_bridge_smoke",
  benchmark_scope = "biological_pathway_recovery_validation_not_direct_leaderboard",
  not_full_paper_leaderboard = TRUE,
  canonical_target_table = "data/datasets/targets/pathway_enrichment/pathway_enrichment_target_to_beat.csv",
  tool = "fgsea_prerank",
  input_svg_csv = inputs$svg_csv,
  gene_sets = inputs$gmt_path,
  n_ranked_genes = length(stats),
  min_size = as.integer(inputs$min_size),
  max_size = as.integer(inputs$max_size),
  permutations = as.integer(inputs$permutations),
  prerank_csv = inputs$output_csv,
  n_prerank_pathways = nrow(res_df),
  top_prerank_pathways = res_df[seq_len(min(10, nrow(res_df))), ],
  warnings = inputs$warnings
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def run_fgsea_pathway_trial(
    *,
    svg_csv: Path,
    out_dir: Path,
    gmt_path: Path = DEFAULT_GMT,
    permutations: int = 100,
    min_size: int = 3,
    max_size: int = 5000,
) -> Path:
    """Run bounded fgsea prerank on a normalized SVG ranking."""
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    ranking, case_warnings, gene_symbol_transform = _prepare_svg_ranking(svg_csv, gmt_path=gmt_path)
    ranking_csv = out_dir / "fgsea_ranking.csv"
    output_csv = out_dir / "pathway_fgsea_result.v1.csv"
    ranking.to_csv(ranking_csv, index=False)
    warnings = [
        "bounded fgsea prerank contract using local GMT; biological benchmark truth still depends on dataset-specific expected pathways",
        *case_warnings,
    ]
    payload = {
        "svg_csv": svg_csv.as_posix(),
        "ranking_csv": ranking_csv.as_posix(),
        "gmt_path": gmt_path.as_posix(),
        "output_csv": output_csv.as_posix(),
        "permutations": int(permutations),
        "min_size": int(min_size),
        "max_size": int(max_size),
        "warnings": warnings,
        "gene_symbol_transform": gene_symbol_transform,
    }
    r_result = run_rscript(
        _build_fgsea_r_body(),
        inputs=payload,
        timeout_sec=1800,
        cwd=Path.cwd(),
    )
    (out_dir / "fgsea_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "fgsea_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"fgsea R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != "pathway_fgsea_result.v1":
        raise ValueError("fgsea adapter returned invalid schema_version")
    if result.get("tool") != "fgsea_prerank":
        raise ValueError("fgsea adapter returned mismatched tool id")
    if not output_csv.exists():
        raise ValueError("fgsea adapter output_csv does not exist")
    result["prerank_csv"] = output_csv.as_posix()
    result["warnings"] = _normalize_warnings(result.get("warnings"), warnings)
    result["gene_symbol_transform"] = gene_symbol_transform
    return _write_json(out_dir / "pathway_fgsea_result.v1.json", result)


def _build_clusterprofiler_gsea_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(clusterProfiler)
})

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
ranking <- read.csv(inputs$ranking_csv, check.names = FALSE)
if (!all(c("gene", "score") %in% colnames(ranking))) {
  stop("ranking_csv must contain gene and score columns")
}
ranking <- ranking[is.finite(ranking$score), ]
ranking <- ranking[!duplicated(ranking$gene), ]
gene_list <- ranking$score
names(gene_list) <- as.character(ranking$gene)
gene_list <- sort(gene_list, decreasing = TRUE)
gmt <- clusterProfiler::read.gmt(inputs$gmt_path)
if (!all(c("term", "gene") %in% colnames(gmt))) {
  stop("clusterProfiler::read.gmt returned unexpected columns")
}
res <- clusterProfiler::GSEA(
  geneList = gene_list,
  TERM2GENE = gmt,
  minGSSize = as.integer(inputs$min_size),
  maxGSSize = as.integer(inputs$max_size),
  pvalueCutoff = 1.0,
  pAdjustMethod = "BH",
  verbose = FALSE,
  seed = TRUE,
  nPerm = as.integer(inputs$permutations)
)
res_df <- as.data.frame(res)
if (nrow(res_df) == 0) {
  res_df <- data.frame(
    pathway = character(),
    ID = character(),
    Description = character(),
    setSize = integer(),
    enrichmentScore = numeric(),
    NES = numeric(),
    pvalue = numeric(),
    p.adjust = numeric(),
    qvalue = numeric(),
    core_enrichment = character()
  )
} else {
  if ("setSize" %in% colnames(res_df)) {
    res_df <- res_df[is.finite(res_df$setSize) & res_df$setSize >= as.integer(inputs$min_size), ]
  }
  if ("pvalue" %in% colnames(res_df)) {
    res_df <- res_df[is.finite(res_df$pvalue), ]
  }
  if ("p.adjust" %in% colnames(res_df)) {
    res_df <- res_df[is.finite(res_df$p.adjust), ]
  }
  res_df <- res_df[order(res_df$p.adjust, res_df$pvalue, -abs(res_df$NES)), ]
  if (!("Description" %in% colnames(res_df))) {
    res_df$Description <- res_df$ID
  }
  res_df$pathway <- as.character(res_df$Description)
  res_df <- res_df[, c("pathway", setdiff(colnames(res_df), "pathway"))]
}
write.csv(res_df, inputs$output_csv, row.names = FALSE, quote = TRUE)
out <- list(
  schema_version = "pathway_clusterprofiler_gsea_result.v1",
  evidence_level = "bounded_bridge_smoke",
  benchmark_scope = "biological_pathway_recovery_validation_not_direct_leaderboard",
  not_full_paper_leaderboard = TRUE,
  canonical_target_table = "data/datasets/targets/pathway_enrichment/pathway_enrichment_target_to_beat.csv",
  tool = "clusterprofiler_gsea",
  input_svg_csv = inputs$svg_csv,
  gene_sets = inputs$gmt_path,
  n_ranked_genes = length(gene_list),
  min_size = as.integer(inputs$min_size),
  max_size = as.integer(inputs$max_size),
  permutations = as.integer(inputs$permutations),
  prerank_csv = inputs$output_csv,
  n_prerank_pathways = nrow(res_df),
  top_prerank_pathways = res_df[seq_len(min(10, nrow(res_df))), ],
  warnings = inputs$warnings
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def run_clusterprofiler_gsea_pathway_trial(
    *,
    svg_csv: Path,
    out_dir: Path,
    gmt_path: Path = DEFAULT_GMT,
    permutations: int = 100,
    min_size: int = 3,
    max_size: int = 5000,
) -> Path:
    """Run bounded clusterProfiler GSEA on a normalized SVG ranking."""
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    ranking, case_warnings, gene_symbol_transform = _prepare_svg_ranking(svg_csv, gmt_path=gmt_path)
    ranking_csv = out_dir / "clusterprofiler_ranking.csv"
    output_csv = out_dir / "pathway_clusterprofiler_gsea_result.v1.csv"
    ranking.to_csv(ranking_csv, index=False)
    warnings = [
        "bounded clusterProfiler GSEA contract using local GMT; biological benchmark truth still depends on dataset-specific expected pathways",
        *case_warnings,
    ]
    payload = {
        "svg_csv": svg_csv.as_posix(),
        "ranking_csv": ranking_csv.as_posix(),
        "gmt_path": gmt_path.as_posix(),
        "output_csv": output_csv.as_posix(),
        "permutations": int(permutations),
        "min_size": int(min_size),
        "max_size": int(max_size),
        "warnings": warnings,
        "gene_symbol_transform": gene_symbol_transform,
    }
    r_result = run_rscript(
        _build_clusterprofiler_gsea_r_body(),
        inputs=payload,
        timeout_sec=1800,
        cwd=Path.cwd(),
    )
    (out_dir / "clusterprofiler_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "clusterprofiler_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"clusterProfiler GSEA R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != "pathway_clusterprofiler_gsea_result.v1":
        raise ValueError("clusterProfiler adapter returned invalid schema_version")
    if result.get("tool") != "clusterprofiler_gsea":
        raise ValueError("clusterProfiler adapter returned mismatched tool id")
    if not output_csv.exists():
        raise ValueError("clusterProfiler adapter output_csv does not exist")
    result["prerank_csv"] = output_csv.as_posix()
    result["warnings"] = _normalize_warnings(result.get("warnings"), warnings)
    result["gene_symbol_transform"] = gene_symbol_transform
    return _write_json(out_dir / "pathway_clusterprofiler_gsea_result.v1.json", result)


def _benjamini_hochberg(p_values: pd.Series) -> pd.Series:
    values = pd.to_numeric(p_values, errors="coerce").fillna(1.0).clip(lower=0.0, upper=1.0).to_numpy()
    n = len(values)
    if n == 0:
        return pd.Series(dtype=float)
    order = np.argsort(values)
    ranked = values[order]
    adjusted = np.empty(n, dtype=float)
    running = 1.0
    for idx in range(n - 1, -1, -1):
        running = min(running, ranked[idx] * n / float(idx + 1))
        adjusted[order[idx]] = running
    return pd.Series(np.clip(adjusted, 0.0, 1.0), index=p_values.index)


def run_decoupler_ora_pathway_trial(
    *,
    svg_csv: Path,
    out_dir: Path,
    gmt_path: Path = DEFAULT_GMT,
    top_n: int = 100,
    min_size: int = 3,
) -> Path:
    """Run bounded decoupler ORA on top-ranked SVG genes."""
    import decoupler as dc

    out_dir.mkdir(parents=True, exist_ok=True)
    ranking, case_warnings, gene_symbol_transform = _prepare_svg_ranking(svg_csv, gmt_path=gmt_path)
    net, duplicate_net_rows = _gmt_to_decoupler_net(gmt_path)
    if not {"source", "target"}.issubset(set(net.columns)):
        raise ValueError("decoupler GMT reader returned unexpected columns")
    if net.empty:
        raise ValueError(f"GMT file did not contain any decoupler source-target rows: {gmt_path}")

    top_genes = ranking.head(top_n)["gene"].astype(str).tolist()
    feature_genes = ranking["gene"].astype(str).tolist()
    if not feature_genes:
        raise ValueError("pathway ranking has no genes")
    top_set = set(top_genes)
    binary = pd.DataFrame(
        [[1.0 if gene in top_set else 0.0 for gene in feature_genes]],
        index=["svg_top_genes"],
        columns=feature_genes,
    )
    scores, pvals = dc.mt.ora(binary, net, tmin=min_size, empty=True, verbose=False)
    score_frame = scores.T.reset_index()
    score_frame.columns = ["pathway", "score"]
    pval_frame = pvals.T.reset_index()
    pval_frame.columns = ["pathway", "pvalue"]
    result = score_frame.merge(pval_frame, on="pathway", how="outer")
    result["score"] = pd.to_numeric(result["score"], errors="coerce")
    result["pvalue"] = pd.to_numeric(result["pvalue"], errors="coerce").fillna(1.0)
    result["padj"] = _benjamini_hochberg(result["pvalue"])
    result = result.sort_values(["padj", "pvalue", "score"], ascending=[True, True, False]).reset_index(drop=True)

    ora_csv = out_dir / "pathway_decoupler_ora_result.v1.csv"
    result.to_csv(ora_csv, index=False)
    warnings = [
        "bounded decoupler ORA contract using top-ranked SVG genes and local GMT; biological benchmark truth still depends on dataset-specific expected pathways",
        "decoupler ORA uses a one-row binary top-gene matrix derived from the ranking; treat this as pathway enrichment/activity proxy",
        *(
            [f"removed {duplicate_net_rows} duplicate source-target rows from GMT-derived decoupler network"]
            if duplicate_net_rows
            else []
        ),
        *case_warnings,
    ]
    payload = {
        "schema_version": "pathway_decoupler_ora_result.v1",
        "evidence_level": "bounded_bridge_smoke",
        "benchmark_scope": "biological_pathway_recovery_validation_not_direct_leaderboard",
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/datasets/targets/pathway_enrichment/pathway_enrichment_target_to_beat.csv",
        "tool": "decoupler_ora",
        "input_svg_csv": svg_csv.as_posix(),
        "gene_sets": gmt_path.as_posix(),
        "n_ranked_genes": int(len(ranking)),
        "top_n_for_ora": int(top_n),
        "min_size": int(min_size),
        "ora_csv": ora_csv.as_posix(),
        "n_ora_pathways": int(len(result)),
        "top_ora_pathways": result.head(10).to_dict(orient="records"),
        "gene_symbol_transform": gene_symbol_transform,
        "warnings": warnings,
    }
    return _write_json(out_dir / "pathway_decoupler_ora_result.v1.json", payload)


def run_decoupler_activity_pathway_trial(
    *,
    svg_csv: Path,
    out_dir: Path,
    gmt_path: Path = DEFAULT_GMT,
    method: str = "ulm",
    min_size: int = 3,
) -> Path:
    """Run bounded decoupler pathway activity scoring on SVG gene scores."""
    import decoupler as dc

    out_dir.mkdir(parents=True, exist_ok=True)
    ranking, case_warnings, gene_symbol_transform = _prepare_svg_ranking(svg_csv, gmt_path=gmt_path)
    if ranking.empty:
        raise ValueError("pathway ranking has no genes")
    net, duplicate_net_rows = _gmt_to_decoupler_net(gmt_path)
    if net.empty:
        raise ValueError(f"GMT file did not contain any decoupler source-target rows: {gmt_path}")
    method = str(method).strip().lower().replace("-", "_")
    method_map = {
        "ulm": dc.mt.ulm,
        "mlm": dc.mt.mlm,
        "zscore": dc.mt.zscore,
        "z_score": dc.mt.zscore,
        "waggr": dc.mt.waggr,
    }
    if method not in method_map:
        raise ValueError(f"unsupported decoupler activity method: {method}")

    matrix = pd.DataFrame(
        [ranking["score"].astype(float).to_numpy()],
        index=["svg_rank_score"],
        columns=ranking["gene"].astype(str).to_list(),
    )
    scores, pvalues = method_map[method](matrix, net, tmin=int(min_size), verbose=False)
    rows: list[dict[str, Any]] = []
    if not scores.empty:
        for pathway in scores.columns.astype(str):
            score = float(pd.to_numeric(pd.Series([scores.loc["svg_rank_score", pathway]]), errors="coerce").fillna(0.0).iloc[0])
            pvalue = float(pd.to_numeric(pd.Series([pvalues.loc["svg_rank_score", pathway]]), errors="coerce").fillna(1.0).iloc[0])
            rows.append({"pathway": pathway, "activity_score": score, "pvalue": pvalue})
    result = pd.DataFrame(rows, columns=["pathway", "activity_score", "pvalue"])
    if not result.empty:
        result["padj"] = _benjamini_hochberg(result["pvalue"])
        result = result.sort_values(["padj", "pvalue", "activity_score"], ascending=[True, True, False])
    else:
        result["padj"] = pd.Series(dtype=float)

    activity_csv = out_dir / "pathway_decoupler_activity_result.v1.csv"
    result.to_csv(activity_csv, index=False)
    duplicate_warning = (
        [f"GMT contained {duplicate_net_rows} duplicate source-target rows; duplicates were removed"]
        if duplicate_net_rows
        else []
    )
    warnings = [
        "bounded decoupler pathway activity contract using SVG rank scores as a one-sample gene-score matrix; biological benchmark truth still depends on dataset-specific expected pathways",
        "decoupler activity here is an interpretation score over ranked SVG genes, not a pathway paper leaderboard",
        *duplicate_warning,
        *case_warnings,
    ]
    payload: dict[str, Any] = {
        "schema_version": "pathway_decoupler_activity_result.v1",
        "evidence_level": "bounded_bridge_smoke",
        "benchmark_scope": "biological_pathway_activity_interpretation_not_direct_leaderboard",
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/datasets/targets/pathway_enrichment/pathway_enrichment_target_to_beat.csv",
        "tool": f"decoupler_activity_{method}",
        "method": method,
        "input_svg_csv": svg_csv.as_posix(),
        "gene_sets": gmt_path.as_posix(),
        "n_ranked_genes": int(len(ranking)),
        "min_size": int(min_size),
        "activity_csv": activity_csv.as_posix(),
        "n_activity_pathways": int(len(result)),
        "top_activity_pathways": result.head(10).to_dict(orient="records"),
        "gene_symbol_transform": gene_symbol_transform,
        "warnings": warnings,
    }
    return _write_json(out_dir / "pathway_decoupler_activity_result.v1.json", payload)


def _build_aucell_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(AUCell)
})

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
ranking <- read.csv(inputs$ranking_csv, check.names = FALSE)
if (!all(c("gene", "score") %in% colnames(ranking))) {
  stop("ranking_csv must contain gene and score columns")
}
ranking <- ranking[is.finite(ranking$score), ]
ranking <- ranking[!duplicated(ranking$gene), ]
if (nrow(ranking) == 0) {
  stop("ranking_csv has no finite gene scores")
}

read_gmt <- function(path) {
  lines <- readLines(path, warn = FALSE)
  sets <- list()
  for (line in lines) {
    parts <- strsplit(line, "\t", fixed = TRUE)[[1]]
    if (length(parts) >= 3) {
      genes <- unique(parts[3:length(parts)])
      genes <- genes[genes != ""]
      sets[[parts[1]]] <- genes
    }
  }
  sets
}

expr <- matrix(as.numeric(ranking$score), ncol = 1)
rownames(expr) <- as.character(ranking$gene)
colnames(expr) <- "svg_rank_score"

gene_sets <- read_gmt(inputs$gmt_path)
if (length(gene_sets) > 0) {
  gene_sets <- lapply(gene_sets, function(genes) intersect(as.character(genes), rownames(expr)))
  sizes <- vapply(gene_sets, length, integer(1))
  keep <- sizes >= as.integer(inputs$min_size) & sizes <= as.integer(inputs$max_size)
  gene_sets <- gene_sets[keep]
  sizes <- sizes[keep]
}

if (length(gene_sets) == 0) {
  res_df <- data.frame(pathway = character(), auc = numeric(), gene_set_size = integer())
} else {
  auc_max_rank <- min(as.integer(inputs$auc_max_rank), nrow(expr))
  rankings <- AUCell_buildRankings(expr, nCores = 1, plotStats = FALSE, verbose = FALSE)
  auc <- AUCell_calcAUC(gene_sets, rankings, aucMaxRank = auc_max_rank, verbose = FALSE)
  auc_mat <- getAUC(auc)
  res_df <- data.frame(
    pathway = rownames(auc_mat),
    auc = as.numeric(auc_mat[, "svg_rank_score"]),
    gene_set_size = as.integer(sizes[rownames(auc_mat)])
  )
  res_df <- res_df[order(-res_df$auc, res_df$pathway), ]
}

write.csv(res_df, inputs$output_csv, row.names = FALSE, quote = TRUE)
out <- list(
  schema_version = "pathway_aucell_result.v1",
  evidence_level = "bounded_bridge_smoke",
  benchmark_scope = "biological_pathway_activity_interpretation_not_direct_leaderboard",
  not_full_paper_leaderboard = TRUE,
  canonical_target_table = "data/datasets/targets/pathway_enrichment/pathway_enrichment_target_to_beat.csv",
  tool = "aucell",
  input_svg_csv = inputs$svg_csv,
  gene_sets = inputs$gmt_path,
  n_ranked_genes = nrow(ranking),
  min_size = as.integer(inputs$min_size),
  max_size = as.integer(inputs$max_size),
  auc_max_rank = min(as.integer(inputs$auc_max_rank), nrow(expr)),
  activity_csv = inputs$output_csv,
  auc_csv = inputs$output_csv,
  n_activity_pathways = nrow(res_df),
  top_activity_pathways = res_df[seq_len(min(10, nrow(res_df))), ],
  warnings = inputs$warnings
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def run_aucell_pathway_trial(
    *,
    svg_csv: Path,
    out_dir: Path,
    gmt_path: Path = DEFAULT_GMT,
    min_size: int = 3,
    max_size: int = 5000,
    auc_max_rank: int | None = None,
) -> Path:
    """Run bounded AUCell pathway activity scoring on SVG gene scores."""
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    ranking, case_warnings, gene_symbol_transform = _prepare_svg_ranking(svg_csv, gmt_path=gmt_path)
    if ranking.empty:
        raise ValueError("pathway ranking has no genes")
    ranking_csv = out_dir / "aucell_ranking.csv"
    output_csv = out_dir / "pathway_aucell_result.v1.csv"
    ranking.to_csv(ranking_csv, index=False)
    if auc_max_rank is None:
        auc_max_rank = max(int(min_size), int(np.ceil(len(ranking) * 0.05)))
    auc_max_rank = max(1, min(int(auc_max_rank), int(len(ranking))))
    warnings = [
        "bounded AUCell pathway activity contract using SVG rank scores as a one-sample gene-score matrix; biological benchmark truth still depends on dataset-specific expected pathways",
        "AUCell here is an interpretation score over ranked SVG genes, not a pathway paper leaderboard",
        *case_warnings,
    ]
    payload = {
        "svg_csv": svg_csv.as_posix(),
        "ranking_csv": ranking_csv.as_posix(),
        "gmt_path": gmt_path.as_posix(),
        "output_csv": output_csv.as_posix(),
        "min_size": int(min_size),
        "max_size": int(max_size),
        "auc_max_rank": int(auc_max_rank),
        "warnings": warnings,
        "gene_symbol_transform": gene_symbol_transform,
    }
    r_result = run_rscript(
        _build_aucell_r_body(),
        inputs=payload,
        timeout_sec=1800,
        cwd=Path.cwd(),
    )
    (out_dir / "aucell_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "aucell_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"AUCell R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != "pathway_aucell_result.v1":
        raise ValueError("AUCell adapter returned invalid schema_version")
    if result.get("tool") != "aucell":
        raise ValueError("AUCell adapter returned mismatched tool id")
    if not output_csv.exists():
        raise ValueError("AUCell adapter output_csv does not exist")
    result["activity_csv"] = output_csv.as_posix()
    result["auc_csv"] = output_csv.as_posix()
    result["warnings"] = _normalize_warnings(result.get("warnings"), warnings)
    result["gene_symbol_transform"] = gene_symbol_transform
    return _write_json(out_dir / "pathway_aucell_result.v1.json", result)


def _build_gsva_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(GSVA)
})

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
ranking <- read.csv(inputs$ranking_csv, check.names = FALSE)
if (!all(c("gene", "score") %in% colnames(ranking))) {
  stop("ranking_csv must contain gene and score columns")
}
ranking <- ranking[is.finite(ranking$score), ]
ranking <- ranking[!duplicated(ranking$gene), ]
if (nrow(ranking) == 0) {
  stop("ranking_csv has no finite gene scores")
}

read_gmt <- function(path) {
  lines <- readLines(path, warn = FALSE)
  sets <- list()
  for (line in lines) {
    parts <- strsplit(line, "\t", fixed = TRUE)[[1]]
    if (length(parts) >= 3) {
      genes <- unique(parts[3:length(parts)])
      genes <- genes[genes != ""]
      sets[[parts[1]]] <- genes
    }
  }
  sets
}

expr <- matrix(as.numeric(ranking$score), ncol = 1)
rownames(expr) <- as.character(ranking$gene)
colnames(expr) <- "svg_rank_score"

gene_sets <- read_gmt(inputs$gmt_path)
if (length(gene_sets) > 0) {
  gene_sets <- lapply(gene_sets, function(genes) intersect(as.character(genes), rownames(expr)))
  sizes <- vapply(gene_sets, length, integer(1))
  keep <- sizes >= as.integer(inputs$min_size) & sizes <= as.integer(inputs$max_size)
  gene_sets <- gene_sets[keep]
  sizes <- sizes[keep]
}

method <- tolower(as.character(inputs$method))
if (!(method %in% c("ssgsea", "gsva"))) {
  stop("unsupported GSVA method: ", method)
}

if (length(gene_sets) == 0) {
  res_df <- data.frame(pathway = character(), gsva_score = numeric(), gene_set_size = integer())
} else {
  if (method == "ssgsea") {
    param <- ssgseaParam(expr, gene_sets, minSize = as.integer(inputs$min_size), maxSize = as.integer(inputs$max_size))
  } else {
    if (ncol(expr) < 2) {
      stop("classic GSVA requires at least two samples; use method='ssgsea' for one SVG ranking")
    }
    param <- gsvaParam(expr, gene_sets, minSize = as.integer(inputs$min_size), maxSize = as.integer(inputs$max_size))
  }
  scores <- gsva(param, verbose = FALSE)
  res_df <- data.frame(
    pathway = rownames(scores),
    gsva_score = as.numeric(scores[, "svg_rank_score"]),
    gene_set_size = as.integer(sizes[rownames(scores)])
  )
  res_df <- res_df[order(-res_df$gsva_score, res_df$pathway), ]
}

write.csv(res_df, inputs$output_csv, row.names = FALSE, quote = TRUE)
out <- list(
  schema_version = "pathway_gsva_result.v1",
  evidence_level = "bounded_bridge_smoke",
  benchmark_scope = "biological_pathway_activity_interpretation_not_direct_leaderboard",
  not_full_paper_leaderboard = TRUE,
  canonical_target_table = "data/datasets/targets/pathway_enrichment/pathway_enrichment_target_to_beat.csv",
  tool = paste0("gsva_", method),
  method = method,
  input_svg_csv = inputs$svg_csv,
  gene_sets = inputs$gmt_path,
  n_ranked_genes = nrow(ranking),
  min_size = as.integer(inputs$min_size),
  max_size = as.integer(inputs$max_size),
  activity_csv = inputs$output_csv,
  gsva_csv = inputs$output_csv,
  n_activity_pathways = nrow(res_df),
  top_activity_pathways = res_df[seq_len(min(10, nrow(res_df))), ],
  warnings = inputs$warnings
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def run_gsva_pathway_trial(
    *,
    svg_csv: Path,
    out_dir: Path,
    gmt_path: Path = DEFAULT_GMT,
    method: str = "ssgsea",
    min_size: int = 3,
    max_size: int = 5000,
) -> Path:
    """Run bounded GSVA/ssGSEA pathway activity scoring on SVG gene scores."""
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    ranking, case_warnings, gene_symbol_transform = _prepare_svg_ranking(svg_csv, gmt_path=gmt_path)
    if ranking.empty:
        raise ValueError("pathway ranking has no genes")
    method = str(method).strip().lower().replace("-", "_")
    if method == "ss_gsea":
        method = "ssgsea"
    if method not in {"ssgsea", "gsva"}:
        raise ValueError(f"unsupported GSVA method: {method}")
    if method == "gsva":
        raise ValueError("classic GSVA requires a multi-sample expression matrix; use method='ssgsea' for SVG ranking input")
    ranking_csv = out_dir / "gsva_ranking.csv"
    output_csv = out_dir / "pathway_gsva_result.v1.csv"
    ranking.to_csv(ranking_csv, index=False)
    warnings = [
        "bounded GSVA/ssGSEA pathway activity contract using SVG rank scores as a one-sample gene-score matrix; biological benchmark truth still depends on dataset-specific expected pathways",
        "GSVA here uses ssgseaParam over ranked SVG genes, so treat it as pathway activity interpretation evidence, not a pathway paper leaderboard",
        *case_warnings,
    ]
    payload = {
        "svg_csv": svg_csv.as_posix(),
        "ranking_csv": ranking_csv.as_posix(),
        "gmt_path": gmt_path.as_posix(),
        "output_csv": output_csv.as_posix(),
        "method": method,
        "min_size": int(min_size),
        "max_size": int(max_size),
        "warnings": warnings,
        "gene_symbol_transform": gene_symbol_transform,
    }
    r_result = run_rscript(
        _build_gsva_r_body(),
        inputs=payload,
        timeout_sec=1800,
        cwd=Path.cwd(),
    )
    (out_dir / "gsva_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "gsva_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"GSVA R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != "pathway_gsva_result.v1":
        raise ValueError("GSVA adapter returned invalid schema_version")
    if result.get("tool") != f"gsva_{method}":
        raise ValueError("GSVA adapter returned mismatched tool id")
    if not output_csv.exists():
        raise ValueError("GSVA adapter output_csv does not exist")
    result["activity_csv"] = output_csv.as_posix()
    result["gsva_csv"] = output_csv.as_posix()
    result["warnings"] = _normalize_warnings(result.get("warnings"), warnings)
    result["gene_symbol_transform"] = gene_symbol_transform
    return _write_json(out_dir / "pathway_gsva_result.v1.json", result)
