#!/usr/bin/env python3
"""Build current cross-benchmark source and target summary tables.

This script intentionally reads only the latest benchmark assets under
`data/datasets/`. It does not touch loaders, tools, agent behavior, or legacy
docs. The generated tables are planning artifacts for later dataset adaptation
and benchmark execution.
"""

from __future__ import annotations

import csv
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATASETS = ROOT / "data" / "datasets"
OUT = ROOT / "data" / "derived" / "_audits" / "crossbenchmark"

SDM_XLSX = ROOT / "data/benchmarks/sdmbench/metrics/SDMBench_ALL_metrics_clean.xlsx"
BST_XLSX = ROOT / "data/benchmarks/benchmarkst/metrics/BenchmarkST_ALL_metrics_clean.xlsx"
IST_XLSX = ROOT / "data/benchmarks/istbench/metrics/iSTBench_ALL_metrics_clean.xlsx"
NAR_XLSX = ROOT / "data/benchmarks/nar2025/metrics/NAR2025_metrics.xlsx"
CROSSMAP_XLSX = ROOT / "data/benchmarks/CrossBenchmark_comparison_map.xlsx"


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def sha256_file(path: Path) -> str:
    if not path.is_file():
        return ""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def method_canon(raw: Any) -> str:
    value = "" if pd.isna(raw) else str(raw).strip()
    mapping = {
        "SpaGCN_with": "SpaGCN",
        "SpaGCN_without": "SpaGCN",
        "SpaGCN+": "SpaGCN",
        "SpaGCN(HE)": "SpaGCN",
        "ConST": "conST",
        "const": "conST",
        "conST_nopre": "conST",
        "Banksy": "BANKSY",
        "GraphSTwithPASTE": "GraphSTwithPASTE",
        "Spatial_MGCN": "Spatial-MGCN",
        "leiden": "Leiden",
        "louvain": "Louvain",
    }
    return mapping.get(value, value)


def dlpfc_key(raw: Any) -> str | None:
    match = re.search(r"(1515\d\d|1516\d\d)", str(raw))
    return match.group(1) if match else None


def artifact_row(
    benchmark: str,
    artifact_type: str,
    relpath: str,
    *,
    note: str = "",
) -> dict[str, Any]:
    path = ROOT / relpath
    exists = path.exists()
    is_file = path.is_file()
    stat = path.stat() if exists else None
    return {
        "benchmark": benchmark,
        "artifact_type": artifact_type,
        "path": relpath,
        "exists": exists,
        "kind": "file" if is_file else ("directory" if exists else "missing"),
        "size_bytes": stat.st_size if stat and is_file else "",
        "mtime_utc": (
            datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()
            if stat
            else ""
        ),
        "sha256": sha256_file(path) if is_file else "",
        "note": note,
    }


def build_source_manifest() -> list[dict[str, Any]]:
    rows = [
        artifact_row(
            "CrossBenchmark",
            "comparison_map",
            "data/benchmarks/CrossBenchmark_comparison_map.xlsx",
            note="Frozen human-readable comparability map; do not regenerate unless source metric workbooks change.",
        ),
        artifact_row(
            "CrossBenchmark",
            "implementation_brief",
            "data/datasets/跨基准对比_codex指令版.md",
            note="Human/Codex brief describing comparison boundaries and self-checks.",
        ),
        artifact_row(
            "SDMBench",
            "benchmark_root",
            "data/datasets/SDMBench",
            note="Latest SDMBench source package directory.",
        ),
        artifact_row(
            "SDMBench",
            "metrics_workbook",
            "data/benchmarks/sdmbench/metrics/SDMBench_ALL_metrics_clean.xlsx",
            note="Primary clean metrics workbook: raw source-data means, ranks, robustness, multislice.",
        ),
        artifact_row(
            "SDMBench",
            "paper_pdf",
            "data/benchmarks/sdmbench/papers/SDMBench.pdf",
        ),
        artifact_row(
            "SDMBench",
            "supplement_pdf",
            "data/benchmarks/sdmbench/papers/SDMBench补充文档.pdf",
        ),
        artifact_row(
            "SDMBench",
            "official_code",
            "data/benchmarks/sdmbench/code/SDMBench/SDMBench-main",
        ),
        artifact_row(
            "SDMBench",
            "dataset_archives",
            "data/benchmarks/sdmbench/data/new SDMBench dataset",
            note="Current downloaded dataset archives/h5ad files; keep untouched until archive inventory is generated.",
        ),
        artifact_row(
            "BenchmarkST",
            "benchmark_root",
            "data/datasets/BenchmarkST",
        ),
        artifact_row(
            "BenchmarkST",
            "metrics_workbook",
            "data/benchmarks/benchmarkst/metrics/BenchmarkST_ALL_metrics_clean.xlsx",
            note="Primary clean metrics workbook: ARI/NMI/AMI/HOM/ASW/CHAOS/PAS matrices.",
        ),
        artifact_row(
            "BenchmarkST",
            "paper_pdf",
            "data/benchmarks/benchmarkst/papers/BenchmarkST.pdf",
        ),
        artifact_row(
            "BenchmarkST",
            "supplement_pdf",
            "data/benchmarks/benchmarkst/papers/BenchmarkST补充文档.pdf",
        ),
        artifact_row(
            "BenchmarkST",
            "official_code",
            "data/benchmarks/benchmarkst/code/BenchmarkST/BenchmarkST-main",
        ),
        artifact_row(
            "BenchmarkST",
            "dataset_archives",
            "data/benchmarks/benchmarkst/data/BenchmarkST_dataset",
        ),
        artifact_row(
            "iSTBench",
            "benchmark_root",
            "data/datasets/iSTBench",
        ),
        artifact_row(
            "iSTBench",
            "metrics_workbook",
            "data/benchmarks/istbench/metrics/iSTBench_ALL_metrics_clean.xlsx",
            note="Primary clean metrics workbook: integration, clustering, alignment, slice representation, scalability.",
        ),
        artifact_row(
            "iSTBench",
            "paper_pdf",
            "data/benchmarks/istbench/papers/iSTBench.pdf",
        ),
        artifact_row(
            "iSTBench",
            "supplement_pdf",
            "data/benchmarks/istbench/papers/Additional file 1 Supplementary Notes Notes S1–S5 and Table S1.pdf",
        ),
        artifact_row(
            "iSTBench",
            "supplement_pdf",
            "data/benchmarks/istbench/papers/Additional file 2 Supplementary Figures (Figs. S1–S26). (download PDF ).pdf",
        ),
        artifact_row(
            "iSTBench",
            "official_code_and_data",
            "data/datasets/iSTBench/iSTBench",
        ),
        artifact_row(
            "iSTBench",
            "dataset_archives",
            "data/benchmarks/istbench/data/iSTBench_dataset",
        ),
        artifact_row(
            "NAR2025",
            "benchmark_root",
            "data/datasets/NAR2025_Benchmark",
        ),
        artifact_row(
            "NAR2025",
            "metrics_workbook",
            "data/benchmarks/nar2025/metrics/NAR2025_metrics.xlsx",
            note="Primary clean ARI workbook; evidence tier is figure_verified.",
        ),
        artifact_row(
            "NAR2025",
            "paper_pdf",
            "data/benchmarks/nar2025/papers/NAR2025_Benchmark.pdf",
        ),
        artifact_row(
            "NAR2025",
            "supplement_table",
            "data/benchmarks/nar2025/metrics/Supplementary Tables.xlsx",
        ),
        artifact_row(
            "NAR2025",
            "supplement_figures",
            "data/benchmarks/nar2025/papers/NAR2025 Supplementary Figures.pdf",
        ),
        artifact_row(
            "NAR2025",
            "official_code",
            "data/benchmarks/nar2025/code/NAR2025_Benchmark/Benchmark_ST_analysis-master",
        ),
        artifact_row(
            "NAR2025",
            "dataset_archives",
            "data/benchmarks/nar2025/data/NAR2025_Benchmark_dataset",
        ),
    ]
    return rows


def load_sdmbench() -> pd.DataFrame:
    df = pd.read_excel(SDM_XLSX, sheet_name="03_RAW_means_long", header=2)
    df = df[df["Method"].notna()].copy()
    df["method_canon"] = df["Method"].map(method_canon)
    df["dataset_key"] = df["DataName"].map(dlpfc_key)
    return df


def load_benchmarkst(metric: str) -> pd.DataFrame:
    raw = pd.read_excel(BST_XLSX, sheet_name=metric)
    ds_col = raw.columns[0]
    rows: list[dict[str, Any]] = []
    for _, row in raw.iterrows():
        dataset_key = dlpfc_key(row[ds_col])
        for method in raw.columns[1:]:
            value = row[method]
            if pd.notna(value):
                rows.append(
                    {
                        "dataset_raw": row[ds_col],
                        "dataset_key": dataset_key,
                        "method_raw": method,
                        "method_canon": method_canon(method),
                        "metric": metric,
                        "value": float(value),
                    }
                )
    return pd.DataFrame(rows)


def load_nar_ari() -> pd.DataFrame:
    raw = pd.read_excel(NAR_XLSX, sheet_name="02_ARI_matrix_full", header=2)
    raw = raw[raw["dataset"].notna()].copy()
    raw = raw[~raw["dataset"].astype(str).str.startswith("▸")]
    raw = raw[~raw["dataset"].astype(str).str.startswith("Note")]
    rows: list[dict[str, Any]] = []
    for _, row in raw.iterrows():
        dataset_key = dlpfc_key(row["dataset"])
        for method in raw.columns:
            if method in {"dataset", "platform"}:
                continue
            value = row[method]
            if pd.notna(value):
                rows.append(
                    {
                        "dataset_raw": row["dataset"],
                        "dataset_key": dataset_key,
                        "platform": row["platform"],
                        "method_raw": method,
                        "method_canon": method_canon(method),
                        "metric": "ARI",
                        "value": float(value),
                    }
                )
    return pd.DataFrame(rows)


def build_benchmark_summary() -> list[dict[str, Any]]:
    sdm = load_sdmbench()
    sdm_primary = sdm[
        sdm["project_sdmbench"].astype(str).str.fullmatch(r"sdmbench_(0[1-9]|[12]\d|3[0-4])")
    ]
    bst_xl = pd.ExcelFile(BST_XLSX)
    bst_nmi = pd.read_excel(BST_XLSX, sheet_name="NMI")
    bst_ari = pd.read_excel(BST_XLSX, sheet_name="ARI")
    ist = pd.read_excel(IST_XLSX, sheet_name="01_Master_all")
    nar = load_nar_ari()
    nar_real = nar[["dataset_raw", "platform"]].drop_duplicates()
    return [
        {
            "benchmark": "SDMBench",
            "role": "main_single_slice_clustering",
            "metrics_workbook": rel(SDM_XLSX),
            "slice_mode": "single",
            "dataset_count_primary": sdm_primary["DataName"].nunique(),
            "dataset_count_in_workbook": sdm["DataName"].nunique(),
            "method_count_raw": sdm["Method"].nunique(),
            "method_count_canonical": sdm["method_canon"].nunique(),
            "primary_metrics": "NMI;HOM;COM;CHAOS;PAS;ASW;MoranI;GearyC;time;memory",
            "evidence_tier": "raw_source_data",
            "dlpfc_anchor_count": sdm[sdm["dataset_key"].notna()]["dataset_key"].nunique(),
            "note": "Main table has no ARI; use Fig6 robustness ARI only as auxiliary.",
        },
        {
            "benchmark": "BenchmarkST",
            "role": "single_slice_clustering_validation",
            "metrics_workbook": rel(BST_XLSX),
            "slice_mode": "single",
            "dataset_count_primary": bst_nmi[bst_nmi.columns[0]].nunique(),
            "dataset_count_in_workbook": bst_nmi[bst_nmi.columns[0]].nunique(),
            "method_count_raw": len([c for c in bst_nmi.columns[1:] if not str(c).startswith("Unnamed")]),
            "method_count_canonical": len(
                {method_canon(c) for c in bst_nmi.columns[1:] if not str(c).startswith("Unnamed")}
            ),
            "primary_metrics": ";".join(bst_xl.sheet_names),
            "evidence_tier": "raw_numeric_table",
            "dlpfc_anchor_count": bst_nmi[bst_nmi[bst_nmi.columns[0]].map(dlpfc_key).notna()][
                bst_nmi.columns[0]
            ].nunique(),
            "note": f"ARI sheet has {len(bst_ari.columns) - 1} methods; non-ARI sheets have {len(bst_nmi.columns) - 1}.",
        },
        {
            "benchmark": "NAR2025",
            "role": "single_slice_ari_auxiliary_validation",
            "metrics_workbook": rel(NAR_XLSX),
            "slice_mode": "single",
            "dataset_count_primary": nar_real["dataset_raw"].nunique(),
            "dataset_count_in_workbook": nar_real["dataset_raw"].nunique(),
            "method_count_raw": nar["method_raw"].nunique(),
            "method_count_canonical": nar["method_canon"].nunique(),
            "primary_metrics": "ARI",
            "evidence_tier": "figure_verified",
            "dlpfc_anchor_count": nar[nar["dataset_key"].notna()]["dataset_key"].nunique(),
            "note": "Values are complete 30 dataset x 14 method ARI but figure-verified, not raw CSV.",
        },
        {
            "benchmark": "iSTBench",
            "role": "multi_slice_integration_validation",
            "metrics_workbook": rel(IST_XLSX),
            "slice_mode": "multi",
            "dataset_count_primary": ist["datasets"].nunique(),
            "dataset_count_in_workbook": ist["datasets"].nunique(),
            "method_count_raw": ist["model"].nunique(),
            "method_count_canonical": ist["model"].map(method_canon).nunique(),
            "primary_metrics": "ARI;NMI;CHAOS;PAS;bASW;iLISI;GC;dASW;dLISI;ILL;Time;Memory",
            "evidence_tier": "official_repo_analysis_csv",
            "dlpfc_anchor_count": ist[ist["datasets"].astype(str).str.startswith("DLPFC")][
                "datasets"
            ].nunique(),
            "note": "DLPFC sample1/2/3 are patient-level multi-slice samples, not 151507-151676 slices.",
        },
    ]


def mean_by_method(df: pd.DataFrame, methods: list[str], *, higher: bool) -> pd.Series:
    sub = df[df["method_canon"].isin(methods)].copy()
    if sub.empty:
        return pd.Series(dtype=float)
    if "dataset_key" in sub.columns:
        sub = sub[sub["dataset_key"].notna()]
    grouped = sub.groupby(["dataset_key", "method_canon"], dropna=False)["value"].mean().reset_index()
    means = grouped.groupby("method_canon")["value"].mean()
    return means.sort_values(ascending=not higher)


def sdm_metric(metric: str, *, higher: bool) -> pd.DataFrame:
    sdm = load_sdmbench()
    sub = sdm[sdm["dataset_key"].notna()].copy()
    rows = []
    for _, row in sub.iterrows():
        rows.append(
            {
                "dataset_key": row["dataset_key"],
                "method_raw": row["Method"],
                "method_canon": row["method_canon"],
                "metric": metric,
                "value": float(row[metric]),
            }
        )
    df = pd.DataFrame(rows)
    # SpaGCN variants are canonicalized to one method. Average within canonical
    # method for this planning table; raw variants remain in the source workbook.
    return (
        df.groupby(["dataset_key", "method_canon"], as_index=False)["value"]
        .mean()
        .sort_values(["dataset_key", "method_canon"])
    )


def build_comparison_block_summary() -> list[dict[str, Any]]:
    blocks = [
        {
            "block_id": "A",
            "name": "DLPFC ARI",
            "slice_mode": "single",
            "dataset_scope": "12 DLPFC slices",
            "metrics": "ARI",
            "benchmarks": "NAR2025;BenchmarkST",
            "methods": "CCST;conST;GraphST;SEDR;SpaGCN;STAGATE",
            "method_count": 6,
            "evidence_note": "NAR2025 figure_verified; BenchmarkST raw numeric table.",
            "status": "ready_for_target_comparison",
            "note": "SDMBench main table has no ARI.",
        },
        {
            "block_id": "B",
            "name": "DLPFC NMI",
            "slice_mode": "single",
            "dataset_scope": "12 DLPFC slices",
            "metrics": "NMI",
            "benchmarks": "SDMBench;BenchmarkST",
            "methods": "BASS;BayesSpace;CCST;DeepST;SEDR;SpaceFlow;SpaGCN;STAGATE;conST",
            "method_count": 9,
            "evidence_note": "Both are raw/source numeric tables.",
            "status": "ready_for_target_comparison",
            "note": "Primary single-slice accuracy bridge.",
        },
        {
            "block_id": "C",
            "name": "DLPFC PAS/CHAOS",
            "slice_mode": "single",
            "dataset_scope": "12 DLPFC slices",
            "metrics": "PAS;CHAOS",
            "benchmarks": "SDMBench;BenchmarkST",
            "methods": "BASS;BayesSpace;CCST;DeepST;SEDR;SpaceFlow;SpaGCN;STAGATE;conST",
            "method_count": 9,
            "evidence_note": "Metric-definition check still required before final cross-paper claims.",
            "status": "pending_metric_definition_check",
            "note": "Use only after PAS/CHAOS definitions are confirmed compatible.",
        },
        {
            "block_id": "D",
            "name": "CORE-5 ARI+NMI",
            "slice_mode": "single",
            "dataset_scope": "12 DLPFC slices",
            "metrics": "ARI;NMI",
            "benchmarks": "NAR2025;SDMBench;BenchmarkST",
            "methods": "CCST;SEDR;STAGATE;SpaGCN;conST",
            "method_count": 5,
            "evidence_note": "Cleanest cross-paper head-to-head block.",
            "status": "ready_after_gt_check",
            "note": "Best candidate for the core paper figure once GT consistency is confirmed.",
        },
        {
            "block_id": "E",
            "name": "STARmap platform trend",
            "slice_mode": "single",
            "dataset_scope": "STARmap family, non-identical slices across papers",
            "metrics": "ARI;NMI",
            "benchmarks": "SDMBench;NAR2025;BenchmarkST",
            "methods": "intersect_per_metric",
            "method_count": "",
            "evidence_note": "Slices differ, so do not run cell-exact joins.",
            "status": "platform_trend_only",
            "note": "Use aggregated/platform-level trend, not direct per-slice comparison.",
        },
        {
            "block_id": "F",
            "name": "Multi-slice DLPFC",
            "slice_mode": "multi",
            "dataset_scope": "iSTBench DLPFC_sample1/2/3",
            "metrics": "ARI;NMI;CHAOS;PAS;bASW;iLISI;GC",
            "benchmarks": "iSTBench",
            "methods": "Banksy;CellCharter;CN;GraphST;GraphSTwithPASTE;MENDER;NicheCompass;PRECAST;SPIRAL;STAIG;STAligner;Spado",
            "method_count": 12,
            "evidence_note": "Official repo analysis CSV.",
            "status": "separate_multi_slice_axis",
            "note": "Do not map to 151507-151676 single slices.",
        },
    ]
    return blocks


def target_summary_row(
    *,
    block_id: str,
    benchmark: str,
    metric: str,
    direction: str,
    means: pd.Series,
    method_scope: list[str],
    evidence_tier: str,
    note: str = "",
) -> dict[str, Any]:
    if means.empty:
        best_method = ""
        best_mean = ""
        median = ""
        method_means = ""
    else:
        best_method = str(means.index[0])
        best_mean = round(float(means.iloc[0]), 6)
        median = round(float(means.median()), 6)
        method_means = ";".join(f"{idx}:{float(val):.6g}" for idx, val in means.items())
    return {
        "block_id": block_id,
        "benchmark": benchmark,
        "metric": metric,
        "direction": direction,
        "dataset_scope": "DLPFC 12 slices" if block_id != "F" else "iSTBench DLPFC_sample1/2/3",
        "method_scope": ";".join(method_scope),
        "best_method": best_method,
        "best_mean": best_mean,
        "median_method_mean": median,
        "method_means": method_means,
        "evidence_tier": evidence_tier,
        "note": note,
    }


def build_target_to_beat_summary() -> list[dict[str, Any]]:
    block_a = ["CCST", "conST", "GraphST", "SEDR", "SpaGCN", "STAGATE"]
    block_b = ["BASS", "BayesSpace", "CCST", "DeepST", "SEDR", "SpaceFlow", "SpaGCN", "STAGATE", "conST"]

    nar_ari = load_nar_ari()
    bst_ari = load_benchmarkst("ARI")
    bst_nmi = load_benchmarkst("NMI")
    bst_pas = load_benchmarkst("PAS")
    bst_chaos = load_benchmarkst("CHAOS")
    rows = [
        target_summary_row(
            block_id="A",
            benchmark="NAR2025",
            metric="ARI",
            direction="higher",
            means=mean_by_method(nar_ari, block_a, higher=True),
            method_scope=block_a,
            evidence_tier="figure_verified",
        ),
        target_summary_row(
            block_id="A",
            benchmark="BenchmarkST",
            metric="ARI",
            direction="higher",
            means=mean_by_method(bst_ari, block_a, higher=True),
            method_scope=block_a,
            evidence_tier="raw_numeric_table",
        ),
        target_summary_row(
            block_id="B",
            benchmark="SDMBench",
            metric="NMI",
            direction="higher",
            means=mean_by_method(sdm_metric("NMI", higher=True), block_b, higher=True),
            method_scope=block_b,
            evidence_tier="raw_source_data",
            note="SpaGCN variants are averaged after canonicalization in this planning table.",
        ),
        target_summary_row(
            block_id="B",
            benchmark="BenchmarkST",
            metric="NMI",
            direction="higher",
            means=mean_by_method(bst_nmi, block_b, higher=True),
            method_scope=block_b,
            evidence_tier="raw_numeric_table",
        ),
        target_summary_row(
            block_id="C",
            benchmark="SDMBench",
            metric="PAS",
            direction="lower",
            means=mean_by_method(sdm_metric("PAS", higher=False), block_b, higher=False),
            method_scope=block_b,
            evidence_tier="raw_source_data",
            note="Metric-definition compatibility with BenchmarkST still must be checked.",
        ),
        target_summary_row(
            block_id="C",
            benchmark="BenchmarkST",
            metric="PAS",
            direction="lower",
            means=mean_by_method(bst_pas, block_b, higher=False),
            method_scope=block_b,
            evidence_tier="raw_numeric_table",
            note="Metric-definition compatibility with SDMBench still must be checked.",
        ),
        target_summary_row(
            block_id="C",
            benchmark="SDMBench",
            metric="CHAOS",
            direction="lower",
            means=mean_by_method(sdm_metric("CHAOS", higher=False), block_b, higher=False),
            method_scope=block_b,
            evidence_tier="raw_source_data",
            note="Metric-definition compatibility with BenchmarkST still must be checked.",
        ),
        target_summary_row(
            block_id="C",
            benchmark="BenchmarkST",
            metric="CHAOS",
            direction="lower",
            means=mean_by_method(bst_chaos, block_b, higher=False),
            method_scope=block_b,
            evidence_tier="raw_numeric_table",
            note="Metric-definition compatibility with SDMBench still must be checked.",
        ),
    ]

    ist = pd.read_excel(IST_XLSX, sheet_name="01_Master_all")
    ist = ist[ist["datasets"].astype(str).str.startswith("DLPFC")].copy()
    ist["method_canon"] = ist["model"].map(method_canon)
    ist_methods = sorted(ist["method_canon"].dropna().unique())
    for metric, direction, higher in [
        ("ARI", "higher", True),
        ("NMI", "higher", True),
        ("PAS", "lower", False),
        ("CHAOS", "lower", False),
        ("bASW", "higher", True),
        ("iLISI", "higher", True),
        ("GC", "higher", True),
    ]:
        means = ist.groupby("method_canon")[metric].mean().dropna().sort_values(ascending=not higher)
        rows.append(
            target_summary_row(
                block_id="F",
                benchmark="iSTBench",
                metric=metric,
                direction=direction,
                means=means,
                method_scope=ist_methods,
                evidence_tier="official_repo_analysis_csv",
                note="Multi-slice DLPFC; keep separate from single-slice 151507-151676.",
            )
        )
    return rows


def run_self_checks() -> list[str]:
    messages: list[str] = []

    sdm_raw = pd.read_excel(SDM_XLSX, sheet_name="02_RAW_per_replicate", header=2)
    sdm_mean = pd.read_excel(SDM_XLSX, sheet_name="03_RAW_means_long", header=2)
    raw_case = sdm_raw[(sdm_raw["DataName"].astype(str) == "151673") & (sdm_raw["Method"] == "BASS")]
    mean_case = sdm_mean[(sdm_mean["DataName"].astype(str) == "151673") & (sdm_mean["Method"] == "BASS")]
    raw_nmi = round(float(raw_case["NMI"].mean()), 6)
    mean_nmi = round(float(mean_case["NMI"].iloc[0]), 6)
    if raw_nmi != mean_nmi:
        raise AssertionError(f"SDMBench replicate mean check failed: raw={raw_nmi} mean={mean_nmi}")
    messages.append(f"SDMBench replicate mean check passed: 151673/BASS NMI={raw_nmi}.")

    nar = load_nar_ari()
    nar_real = nar[nar["platform"].eq("10X Visium")]
    for method, expected in [("GraphST", 0.552), ("STAGATE", 0.515), ("CCST", 0.481)]:
        actual = round(float(nar_real[nar_real["method_canon"].eq(method)]["value"].mean()), 3)
        if abs(actual - expected) > 0.01:
            raise AssertionError(f"NAR2025 {method} mean check failed: {actual} vs expected {expected}")
        messages.append(f"NAR2025 10X Visium {method} mean check passed: {actual}.")

    nar_ari = load_nar_ari()
    bst_ari = load_benchmarkst("ARI")
    bst_nmi = load_benchmarkst("NMI")
    sdm_nmi = sdm_metric("NMI", higher=True)
    block_a = sorted(
        set(nar_ari[nar_ari["dataset_key"].notna()]["method_canon"])
        & set(bst_ari[bst_ari["dataset_key"].notna()]["method_canon"])
    )
    block_b = sorted(
        set(sdm_nmi["method_canon"])
        & set(bst_nmi[bst_nmi["dataset_key"].notna()]["method_canon"])
    )
    block_d = sorted(set(block_a) & set(block_b))
    if len(block_a) != 6 or len(block_b) != 9 or len(block_d) != 5:
        raise AssertionError(
            f"Comparable block check failed: A={len(block_a)} B={len(block_b)} D={len(block_d)}"
        )
    messages.append(f"Comparable block check passed: A={len(block_a)}, B={len(block_b)}, D={len(block_d)}.")
    return messages


def write_readme(check_messages: list[str]) -> None:
    lines = [
        "# Cross-Benchmark Derived Tables",
        "",
        "Generated from the current source-of-truth files under `data/datasets/`.",
        "These files are planning and execution inputs; they do not replace the original benchmark workbooks.",
        "",
        "## Files",
        "",
        "- `source_manifest.csv`: key source artifacts, sizes, mtimes, and hashes for the four benchmark packages.",
        "- `benchmark_summary.csv`: one-row summary per benchmark, including task type, dataset count, method count, metrics, and evidence tier.",
        "- `comparison_block_summary.csv`: the current A-F comparability blocks from the latest four workbooks and comparison map.",
        "- `target_to_beat_summary.csv`: DLPFC / iSTBench target-to-beat summary used to plan representative runs.",
        "- `validation_report.md`: self-check output for the generated tables.",
        "",
        "## Rules",
        "",
        "- `CrossBenchmark_comparison_map.xlsx` remains the frozen human-readable comparison map.",
        "- These CSVs are the execution-layer tables and can be regenerated if any source workbook changes.",
        "- NAR2025 values remain `figure_verified`; do not report them as raw source data.",
        "- iSTBench DLPFC samples are multi-slice and must not be mapped to single-slice DLPFC IDs.",
        "- PAS/CHAOS cross-paper claims remain pending until metric definitions are verified.",
        "",
        "## Self-Checks",
        "",
    ]
    lines.extend(f"- {msg}" for msg in check_messages)
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_validation_report(check_messages: list[str]) -> None:
    lines = [
        "# Cross-Benchmark Table Validation Report",
        "",
        f"Generated at: {datetime.now(tz=timezone.utc).isoformat()}",
        "",
        "## Passed Checks",
        "",
    ]
    lines.extend(f"- {msg}" for msg in check_messages)
    lines += [
        "",
        "## Remaining Scientific Checks",
        "",
        "- Confirm that SpatialExplorer DLPFC GT labels match SDMBench / BenchmarkST / NAR2025 before ARI/NMI comparison.",
        "- Confirm PAS and CHAOS definitions across SDMBench, BenchmarkST, iSTBench, and SpatialExplorer before final cross-paper claims.",
        "- Confirm agent predicted-label locations after representative runs; this table currently contains only paper benchmark targets.",
    ]
    (OUT / "validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    source_manifest = build_source_manifest()
    benchmark_summary = build_benchmark_summary()
    comparison_blocks = build_comparison_block_summary()
    target_summary = build_target_to_beat_summary()
    check_messages = run_self_checks()

    write_csv(OUT / "source_manifest.csv", source_manifest)
    write_csv(OUT / "benchmark_summary.csv", benchmark_summary)
    write_csv(OUT / "comparison_block_summary.csv", comparison_blocks)
    write_csv(OUT / "target_to_beat_summary.csv", target_summary)
    write_readme(check_messages)
    write_validation_report(check_messages)

    print(f"Wrote {rel(OUT / 'source_manifest.csv')}")
    print(f"Wrote {rel(OUT / 'benchmark_summary.csv')}")
    print(f"Wrote {rel(OUT / 'comparison_block_summary.csv')}")
    print(f"Wrote {rel(OUT / 'target_to_beat_summary.csv')}")
    print(f"Wrote {rel(OUT / 'README.md')}")
    print(f"Wrote {rel(OUT / 'validation_report.md')}")
    for msg in check_messages:
        print(f"CHECK: {msg}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
