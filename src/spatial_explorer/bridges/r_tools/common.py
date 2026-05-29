"""Shared registry for 22 R-tool bridges.

Each entry:
  id:             canonical tool_id used in tools.json
  r_package:      name used in library() / packageVersion()
  install_hint:   how user should install (Bioc / GitHub / CRAN)
  skill_category: applicable category
  description:   one-line human description

Per-tool bridges below extend the generic `run()` with input validation.
"""
from __future__ import annotations

from typing import Any, Callable

from spatial_explorer.bridges.r_bridge import check_r_package, run_rscript

R_TOOL_REGISTRY: dict[str, dict[str, str]] = {
    # ── CRITICAL R (11) ────────────────────────────────────────────
    "bayesspace": {
        "r_package": "BayesSpace",
        "install_hint": 'BiocManager::install("BayesSpace")',
        "skill_category": "spatial_domain_detection",
        "description": "BayesSpace — Bayesian spatial clustering (Zhao 2021)",
    },
    "card": {
        "r_package": "CARD",
        "install_hint": 'devtools::install_github("YingMa0107/CARD")',
        "skill_category": "deconvolution",
        "description": "CARD — conditional autoregressive cell-type deconvolution",
    },
    "stdeconvolve": {
        "r_package": "STdeconvolve",
        "install_hint": 'BiocManager::install("STdeconvolve")',
        "skill_category": "deconvolution",
        "description": "STdeconvolve — reference-free LDA deconvolution",
    },
    "nichenetr": {
        "r_package": "nichenetr",
        "install_hint": 'devtools::install_github("saeyslab/nichenetr")',
        "skill_category": "cell_communication",
        "description": "nichenetr — ligand-receptor-target inference",
    },
    "spark": {
        "r_package": "SPARK",
        "install_hint": 'devtools::install_github("xzhoulab/SPARK")',
        "skill_category": "svg_detection",
        "description": "SPARK / SPARK-X — spatially variable gene detection",
    },
    "giotto": {
        "r_package": "Giotto",
        "install_hint": 'devtools::install_github("drieslab/Giotto")',
        "skill_category": "spatial_framework",
        "description": "Giotto Suite — multi-task spatial analysis (Nat Methods 2025)",
    },
    "soupx": {
        "r_package": "SoupX",
        "install_hint": 'install.packages("SoupX")',
        "skill_category": "quality_control",
        "description": "SoupX — ambient RNA removal for scRNA",
    },
    "scdblfinder": {
        "r_package": "scDblFinder",
        "install_hint": 'BiocManager::install("scDblFinder")',
        "skill_category": "quality_control",
        "description": "scDblFinder — doublet detection",
    },
    "copykat": {
        "r_package": "copykat",
        "install_hint": 'devtools::install_github("navinlabcode/copykat")',
        "skill_category": "cnv_analysis",
        "description": "CopyKAT — scRNA CNV inference for tumor",
    },
    "numbat": {
        "r_package": "numbat",
        "install_hint": 'devtools::install_github("kharchenkolab/numbat")',
        "skill_category": "cnv_analysis",
        "description": "numbat — phased CNV + subclone detection",
    },
    "mistyr": {
        "r_package": "mistyR",
        "install_hint": 'BiocManager::install("mistyR")',
        "skill_category": "spatial_interaction",
        "description": "MISTy — multi-view spatial interaction inference",
    },
    # ── IMPORTANT R (8) ────────────────────────────────────────────
    "monocle3": {
        "r_package": "monocle3",
        "install_hint": 'devtools::install_github("cole-trapnell-lab/monocle3")',
        "skill_category": "trajectory_analysis",
        "description": "Monocle 3 — pseudotime + trajectory",
    },
    "slingshot": {
        "r_package": "slingshot",
        "install_hint": 'BiocManager::install("slingshot")',
        "skill_category": "trajectory_analysis",
        "description": "Slingshot — pseudotime with branching",
    },
    "rliger": {
        "r_package": "rliger",
        "install_hint": 'install.packages("rliger")',
        "skill_category": "batch_correction",
        "description": "LIGER — integration via linked inferred factorization",
    },
    "precast": {
        "r_package": "PRECAST",
        "install_hint": 'devtools::install_github("feiyoung/PRECAST")',
        "skill_category": "spatial_domain_detection",
        "description": "PRECAST — multi-sample spatial integration",
    },
    "dialogue": {
        "r_package": "DIALOGUE",
        "install_hint": 'devtools::install_github("livnatje/DIALOGUE")',
        "skill_category": "cell_communication",
        "description": "DIALOGUE — multicellular programs via CCA",
    },
    "singler": {
        "r_package": "SingleR",
        "install_hint": 'BiocManager::install("SingleR")',
        "skill_category": "cell_type_annotation",
        "description": "SingleR — reference-based cell type annotation",
    },
    "clusterprofiler": {
        "r_package": "clusterProfiler",
        "install_hint": 'BiocManager::install("clusterProfiler")',
        "skill_category": "enrichment_analysis",
        "description": "clusterProfiler — GO/KEGG/Reactome enrichment",
    },
    "dropletutils": {
        "r_package": "DropletUtils",
        "install_hint": 'BiocManager::install("DropletUtils")',
        "skill_category": "quality_control",
        "description": "DropletUtils — emptyDrops + barcoded ranks",
    },
    # ── BONUS R (3) ────────────────────────────────────────────
    "spacedeconv": {
        "r_package": "spacedeconv",
        "install_hint": 'devtools::install_github("omnideconv/spacedeconv")',
        "skill_category": "deconvolution",
        "description": "spacedeconv — 31 deconvolution methods in one pipeline",
    },
    "scevan": {
        "r_package": "SCEVAN",
        "install_hint": 'devtools::install_github("AntonioDeFalco/SCEVAN")',
        "skill_category": "cnv_analysis",
        "description": "SCEVAN — no-reference tumor CNV detection",
    },
    "singlecelltk": {
        "r_package": "singleCellTK",
        "install_hint": 'BiocManager::install("singleCellTK")',
        "skill_category": "quality_control",
        "description": "singleCellTK — integrated QC platform",
    },
    # Pending from Stage 2 (R tools that couldn't be tested without r_env)
    "cellchat": {
        "r_package": "CellChat",
        "install_hint": 'devtools::install_github("jinworks/CellChat")',
        "skill_category": "cell_communication",
        "description": "CellChat — signaling via ligand-receptor inference",
    },
    "rctd": {
        "r_package": "spacexr",
        "install_hint": 'devtools::install_github("dmcable/spacexr")',
        "skill_category": "deconvolution",
        "description": "RCTD / spacexr — robust cell type decomposition",
    },
}


def generic_r_tool_run(
    tool_id: str,
    r_body: str,
    inputs: dict[str, Any] | None = None,
    timeout_sec: int = 600,
) -> dict[str, Any]:
    """Standard R tool entrypoint — validates package load, then runs r_body."""
    if tool_id not in R_TOOL_REGISTRY:
        return {"status": "fail", "error": f"Unknown R tool id: {tool_id}", "result": None}

    pkg = R_TOOL_REGISTRY[tool_id]["r_package"]
    preamble = f"""
suppressMessages({{
  if (!requireNamespace('jsonlite', quietly=TRUE)) stop('jsonlite missing')
  library(jsonlite)
  if (!requireNamespace('{pkg}', quietly=TRUE)) stop('{pkg} not installed')
  library({pkg})
  inputs <- fromJSON(Sys.getenv('SE_INPUT_JSON'))
}})
"""
    return run_rscript(preamble + r_body, inputs=inputs, timeout_sec=timeout_sec)


def smoke_test_all() -> dict[str, Any]:
    """Run a `library()` check for every R tool registered. Non-blocking."""
    results = {}
    for tid, info in R_TOOL_REGISTRY.items():
        r = check_r_package(info["r_package"])
        if r["status"] == "ok" and r["result"].get("loaded"):
            results[tid] = {"status": "PASS", "version": r["result"].get("version")}
        elif r["status"] == "skip":
            results[tid] = {"status": "SKIP", "reason": "Rscript not available"}
        else:
            err = r.get("error") or r["result"].get("error") if r.get("result") else "unknown"
            results[tid] = {"status": "FAIL", "error": str(err)[:200]}
    pass_n = sum(1 for v in results.values() if v["status"] == "PASS")
    return {
        "total": len(R_TOOL_REGISTRY),
        "passed": pass_n,
        "skipped": sum(1 for v in results.values() if v["status"] == "SKIP"),
        "failed": sum(1 for v in results.values() if v["status"] == "FAIL"),
        "per_tool": results,
    }
