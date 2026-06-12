#!/usr/bin/env python3
"""Build a unified structural index for the four current benchmark packages.

This step is intentionally conservative:
- no deletion
- no loader changes
- no tool changes
- no benchmark reruns

It creates a clean inventory of benchmark roots, archives, workbook sheets,
datasets, and methods so later adaptation work can proceed without guessing.
"""

from __future__ import annotations

import csv
import os
import tarfile
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "derived" / "benchmark_index"

BENCHMARKS = {
    "SDMBench": {
        "root": ROOT / "data" / "datasets" / "SDMBench",
        "workbook": ROOT / "data" / "datasets" / "SDMBench" / "SDMBench_ALL_metrics_clean.xlsx",
        "paper_pdf": ROOT / "data" / "datasets" / "SDMBench" / "SDMBench.pdf",
        "supplement_pdf": ROOT / "data" / "datasets" / "SDMBench" / "SDMBench补充文档.pdf",
        "code_dir": ROOT / "data" / "datasets" / "SDMBench" / "SDMBench" / "SDMBench-main",
        "dataset_dir": ROOT / "data" / "datasets" / "SDMBench" / "new SDMBench dataset",
    },
    "BenchmarkST": {
        "root": ROOT / "data" / "datasets" / "BenchmarkST",
        "workbook": ROOT / "data" / "datasets" / "BenchmarkST" / "BenchmarkST_ALL_metrics_clean.xlsx",
        "paper_pdf": ROOT / "data" / "datasets" / "BenchmarkST" / "BenchmarkST.pdf",
        "supplement_pdf": ROOT / "data" / "datasets" / "BenchmarkST" / "BenchmarkST补充文档.pdf",
        "code_dir": ROOT / "data" / "datasets" / "BenchmarkST" / "BenchmarkST" / "BenchmarkST-main",
        "dataset_dir": ROOT / "data" / "datasets" / "BenchmarkST" / "BenchmarkST_dataset",
    },
    "iSTBench": {
        "root": ROOT / "data" / "datasets" / "iSTBench",
        "workbook": ROOT / "data" / "datasets" / "iSTBench" / "iSTBench_ALL_metrics_clean.xlsx",
        "paper_pdf": ROOT / "data" / "datasets" / "iSTBench" / "iSTBench.pdf",
        "supplement_pdf": ROOT / "data" / "datasets" / "iSTBench" / "Additional file 1 Supplementary Notes Notes S1–S5 and Table S1.pdf",
        "supplement_pdf_2": ROOT / "data" / "datasets" / "iSTBench" / "Additional file 2 Supplementary Figures (Figs. S1–S26). (download PDF ).pdf",
        "code_dir": ROOT / "data" / "datasets" / "iSTBench" / "iSTBench",
        "dataset_dir": ROOT / "data" / "datasets" / "iSTBench" / "iSTBench_dataset",
    },
    "NAR2025": {
        "root": ROOT / "data" / "datasets" / "NAR2025_Benchmark",
        "workbook": ROOT / "data" / "datasets" / "NAR2025_Benchmark" / "NAR2025_metrics.xlsx",
        "paper_pdf": ROOT / "data" / "datasets" / "NAR2025_Benchmark" / "NAR2025_Benchmark.pdf",
        "supplement_tables": ROOT / "data" / "datasets" / "NAR2025_Benchmark" / "Supplementary Tables.xlsx",
        "supplement_figures": ROOT / "data" / "datasets" / "NAR2025_Benchmark" / "NAR2025 Supplementary Figures.pdf",
        "code_dir": ROOT / "data" / "datasets" / "NAR2025_Benchmark" / "NAR2025_Benchmark" / "Benchmark_ST_analysis-master",
        "dataset_dir": ROOT / "data" / "datasets" / "NAR2025_Benchmark" / "NAR2025_Benchmark_dataset",
    },
}

SDM_WORKBOOK = BENCHMARKS["SDMBench"]["workbook"]
BST_WORKBOOK = BENCHMARKS["BenchmarkST"]["workbook"]
IST_WORKBOOK = BENCHMARKS["iSTBench"]["workbook"]
NAR_WORKBOOK = BENCHMARKS["NAR2025"]["workbook"]


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def is_archive(path: Path) -> bool:
    name = path.name.lower()
    return name.endswith((".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz"))


def archive_kind(path: Path) -> str:
    name = path.name.lower()
    if name.endswith(".zip"):
        return "zip"
    if name.endswith((".tar.gz", ".tgz")):
        return "tar.gz"
    if name.endswith(".tar.bz2"):
        return "tar.bz2"
    if name.endswith(".tar.xz"):
        return "tar.xz"
    if name.endswith(".tar"):
        return "tar"
    return "archive"


def file_mtime_iso(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()


def scan_root_summary(benchmark: str, root: Path) -> dict[str, Any]:
    total_files = 0
    total_dirs = 0
    total_bytes = 0
    ext_counts: Counter[str] = Counter()
    archive_count = 0
    largest: tuple[int, str] = (0, "")
    top_level_dirs: set[str] = set()
    top_level_files: set[str] = set()

    for current_root, dirs, files in os.walk(root):
        current = Path(current_root)
        rel_parts = current.relative_to(root).parts
        depth = len(rel_parts)
        total_dirs += len(dirs)
        if depth == 0:
            top_level_dirs.update(dirs)
            top_level_files.update(files)
        for name in files:
            path = current / name
            total_files += 1
            size = path.stat().st_size
            total_bytes += size
            if size > largest[0]:
                largest = (size, rel(path))
            lower = name.lower()
            if is_archive(path):
                archive_count += 1
            if lower.endswith(".xlsx"):
                ext_counts["xlsx"] += 1
            elif lower.endswith(".pdf"):
                ext_counts["pdf"] += 1
            elif lower.endswith(".md"):
                ext_counts["md"] += 1
            elif lower.endswith(".csv"):
                ext_counts["csv"] += 1
            elif lower.endswith(".h5ad"):
                ext_counts["h5ad"] += 1
            elif lower.endswith(".h5"):
                ext_counts["h5"] += 1
            elif lower.endswith(".zip"):
                ext_counts["zip"] += 1
            elif lower.endswith(".txt"):
                ext_counts["txt"] += 1
            elif lower.endswith(".json"):
                ext_counts["json"] += 1

    return {
        "benchmark": benchmark,
        "root": rel(root),
        "root_exists": root.exists(),
        "total_dirs": total_dirs,
        "total_files": total_files,
        "total_bytes": total_bytes,
        "archive_count": archive_count,
        "xlsx_count": ext_counts["xlsx"],
        "pdf_count": ext_counts["pdf"],
        "md_count": ext_counts["md"],
        "csv_count": ext_counts["csv"],
        "h5ad_count": ext_counts["h5ad"],
        "h5_count": ext_counts["h5"],
        "zip_count": ext_counts["zip"],
        "txt_count": ext_counts["txt"],
        "json_count": ext_counts["json"],
        "top_level_dirs": ";".join(sorted(top_level_dirs)),
        "top_level_files_preview": ";".join(sorted(top_level_files)[:15]),
        "largest_file_path": largest[1],
        "largest_file_size": largest[0],
    }


def archive_member_flags(members: Iterable[tuple[str, int]]) -> dict[str, Any]:
    flags = defaultdict(bool)
    top_levels: set[str] = set()
    ext_counts: Counter[str] = Counter()
    member_count = 0
    total_uncompressed = 0
    for name, size in members:
        member_count += 1
        clean = name.replace("\\", "/").lstrip("./")
        if not clean:
            continue
        top_levels.add(clean.split("/", 1)[0])
        total_uncompressed += int(size)
        lower = clean.lower()
        if lower.endswith(".h5ad"):
            flags["contains_h5ad"] = True
            ext_counts["h5ad"] += 1
        if lower.endswith(".h5"):
            flags["contains_h5"] = True
            ext_counts["h5"] += 1
        if lower.endswith(".csv"):
            flags["contains_csv"] = True
            ext_counts["csv"] += 1
        if lower.endswith(".tsv"):
            flags["contains_tsv"] = True
            ext_counts["tsv"] += 1
        if lower.endswith(".mtx"):
            flags["contains_mtx"] = True
            ext_counts["mtx"] += 1
        if lower.endswith(".json") or lower.endswith(".jsonl"):
            flags["contains_json"] = True
            ext_counts["json"] += 1
        if lower.endswith(".loom"):
            flags["contains_loom"] = True
            ext_counts["loom"] += 1
        if lower.endswith(".png"):
            flags["contains_png"] = True
            ext_counts["png"] += 1
        if lower.endswith(".pdf"):
            flags["contains_pdf"] = True
            ext_counts["pdf"] += 1
        if lower.endswith(".xlsx"):
            flags["contains_xlsx"] = True
            ext_counts["xlsx"] += 1
        if lower.endswith(".rdata") or lower.endswith(".rds"):
            flags["contains_rdata"] = True
            ext_counts["rdata"] += 1
        if lower.endswith(".txt") or lower.endswith(".md"):
            flags["contains_text"] = True
            ext_counts["text"] += 1
    return {
        "member_count": member_count,
        "total_uncompressed_bytes": total_uncompressed,
        "top_levels": ";".join(sorted(top_levels)),
        "ext_counts": ";".join(f"{k}:{v}" for k, v in sorted(ext_counts.items())),
        **flags,
    }


def scan_archive(path: Path, benchmark: str) -> dict[str, Any]:
    kind = archive_kind(path)
    result: dict[str, Any] = {
        "benchmark": benchmark,
        "archive_name": path.name,
        "archive_path": rel(path),
        "archive_kind": kind,
        "size_bytes": path.stat().st_size,
        "mtime_utc": file_mtime_iso(path),
        "top_levels": "",
        "member_count": "",
        "total_uncompressed_bytes": "",
        "contains_h5ad": False,
        "contains_h5": False,
        "contains_csv": False,
        "contains_tsv": False,
        "contains_mtx": False,
        "contains_json": False,
        "contains_loom": False,
        "contains_png": False,
        "contains_pdf": False,
        "contains_xlsx": False,
        "contains_rdata": False,
        "contains_text": False,
        "ext_counts": "",
        "note": "",
    }

    try:
        if kind == "zip":
            with zipfile.ZipFile(path) as zf:
                members = [(info.filename, 0 if info.is_dir() else info.file_size) for info in zf.infolist()]
                flags = archive_member_flags(members)
                result.update(flags)
        elif kind in {"tar", "tar.gz", "tar.bz2", "tar.xz"}:
            with tarfile.open(path) as tf:
                members = [(m.name, m.size if m.isfile() else 0) for m in tf.getmembers() if m.isfile() or m.isdir()]
                flags = archive_member_flags(members)
                result.update(flags)
        else:
            result["note"] = "unsupported archive kind"
    except Exception as exc:  # pragma: no cover - defensive inventory path
        result["note"] = f"scan_failed:{type(exc).__name__}:{exc}"
    return result


def load_sdm_dataset_index() -> list[dict[str, Any]]:
    df = pd.read_excel(SDM_WORKBOOK, sheet_name="03_RAW_means_long", header=2)
    df = df[df["Method"].notna()].copy()
    rows = []
    for data_name, group in df.groupby("DataName"):
        first = group.iloc[0]
        data_id = str(first["DataID"])
        project_sdmbench = str(first["project_sdmbench"])
        rows.append(
            {
                "benchmark": "SDMBench",
                "dataset_raw": str(data_name),
                "dataset_key": str(data_name),
                "dataset_id": data_id,
                "project_id": project_sdmbench,
                "slice_mode": "single",
                "platform": str(first["Biotech"]),
                "role": "primary" if project_sdmbench.startswith("sdmbench_") else "legacy_or_auxiliary",
                "task_scope": "single_slice_spatial_domain_clustering",
                "metric_scope": "NMI;HOM;COM;CHAOS;PAS;ASW;MoranI;GearyC;time;memory",
                "method_count": int(group["Method"].nunique()),
                "replicate_count": int(group["n_rep"].iloc[0]) if "n_rep" in group.columns else "",
                "source_sheet": "03_RAW_means_long",
                "evidence_tier": "raw_source_data",
                "note": "Primary benchmark rows use project_id sdmbench_01-34; the remaining six datasets are auxiliary Fig. 5 / robustness targets.",
            }
        )
    return rows


def infer_benchmarkst_platform(dataset_raw: str) -> str:
    s = str(dataset_raw)
    if s.startswith("DLPFC") or s in {"MB2SA", "HBCA1"}:
        return "10X Visium"
    if s.startswith("HER2BT"):
        return "Spatial Transcriptomics"
    if s.startswith("Embryo"):
        return "Stereo-seq"
    if s.startswith("MVC") or s.startswith("MPFC"):
        return "STARmap"
    if s.startswith("MHypo"):
        return "MERFISH"
    return "unknown"


def count_ist_tnbc_methods() -> int | str:
    raw = pd.read_excel(IST_WORKBOOK, sheet_name="06_SliceRep_TNBC", header=None)
    for _, row in raw.iterrows():
        if str(row.iloc[0]) == "setting":
            methods = set()
            for value in row.iloc[1:].dropna().astype(str):
                if value.startswith(("ARI_", "NMI_")):
                    methods.add(value.split("_", 1)[1])
            if methods:
                return len(methods)
    return ""


def load_benchmarkst_dataset_index() -> list[dict[str, Any]]:
    raw = pd.read_excel(BST_WORKBOOK, sheet_name="NMI")
    ds_col = raw.columns[0]
    rows = []
    for dataset_raw, group in raw.groupby(ds_col):
        dataset_raw = str(dataset_raw)
        dataset_key = dataset_raw.replace("DLPFC", "") if dataset_raw.startswith("DLPFC") else dataset_raw
        rows.append(
            {
                "benchmark": "BenchmarkST",
                "dataset_raw": dataset_raw,
                "dataset_key": dataset_key,
                "dataset_id": dataset_raw,
                "platform": infer_benchmarkst_platform(dataset_raw),
                "role": "single_slice_clustering_validation",
                "slice_mode": "single",
                "task_scope": "single_slice_spatial_clustering",
                "metric_scope": "ARI;NMI;AMI;HOM;ASW;CHAOS;PAS",
                "method_count": int(len([c for c in raw.columns[1:] if not str(c).startswith("Unnamed")])),
                "source_sheet": "NMI",
                "evidence_tier": "raw_numeric_table",
                "note": "Dataset rows are shared across the seven metric sheets; ARI sheet has a smaller method set.",
            }
        )
    return rows


def load_ist_dataset_index() -> list[dict[str, Any]]:
    master = pd.read_excel(IST_WORKBOOK, sheet_name="01_Master_all")
    readiness = pd.read_csv(ROOT / "docs" / "validation_audits" / "dataset_readiness_matrix_20260531.csv")
    readiness = readiness[readiness["benchmark"].astype(str).str.contains("iSTBench", na=False)].copy()
    readiness_map = readiness.set_index("dataset_name")
    rows = []
    task_sheet_defs = {
        "02_Clustering_matrices": "spatial_clustering",
        "03_Integration_matrices": "multi_slice_integration",
        "05_Alignment": "spatial_alignment",
        "06_SliceRep_TNBC": "slice_representation",
        "07_Scalability": "scalability",
    }
    task_presence: dict[str, set[str]] = defaultdict(set)
    for sheet, task in task_sheet_defs.items():
        df = pd.read_excel(IST_WORKBOOK, sheet_name=sheet)
        for col in df.columns:
            if str(col).lower() in {"dataset", "datasets"}:
                for ds in df[col].dropna().astype(str).unique():
                    task_presence[ds].add(task)
                break
    for dataset_raw, group in master.groupby("datasets"):
        dataset_raw = str(dataset_raw)
        platform = str(group["SRT_platform"].iloc[0]) if "SRT_platform" in group.columns else "unknown"
        tasks = ""
        if dataset_raw in readiness_map.index:
            ready_tasks = str(readiness_map.loc[dataset_raw]["ready_tasks"])
            tasks = "" if ready_tasks == "nan" else ready_tasks
        if not tasks:
            tasks = ";".join(sorted(task_presence.get(dataset_raw, set())))
        rows.append(
            {
                "benchmark": "iSTBench",
                "dataset_raw": dataset_raw,
                "dataset_key": dataset_raw,
                "dataset_id": dataset_raw,
                "platform": platform,
                "role": "multi_slice_validation",
                "slice_mode": "multi",
                "task_scope": tasks,
                "metric_scope": "ARI;NMI;CHAOS;PAS;bASW;iLISI;GC;dASW;dLISI;ILL;Time;Memory",
                "method_count": int(master["model"].nunique()),
                "source_sheet": "01_Master_all",
                "evidence_tier": "official_repo_analysis_csv",
                "note": "DLPFC_sample1/2/3 are multi-slice patient samples; TNBC is slice-representation only.",
            }
        )
    if "TNBC" in readiness_map.index and "TNBC" not in set(master["datasets"].dropna().astype(str)):
        tnbc = readiness_map.loc["TNBC"]
        rows.append(
            {
                "benchmark": "iSTBench",
                "dataset_raw": "TNBC",
                "dataset_key": "TNBC",
                "dataset_id": "TNBC",
                "platform": "MIBI-TOF",
                "role": "slice_representation_only",
                "slice_mode": "multi",
                "task_scope": str(tnbc["ready_tasks"]),
                "metric_scope": "ARI;NMI",
                "method_count": count_ist_tnbc_methods(),
                "source_sheet": "06_SliceRep_TNBC",
                "evidence_tier": "official_repo_analysis_csv",
                "note": "TNBC is not in 01_Master_all; include only for slice-representation adaptation, not single-slice clustering/integration comparisons.",
            }
        )
    return rows


def load_nar_dataset_index() -> list[dict[str, Any]]:
    raw = pd.read_excel(NAR_WORKBOOK, sheet_name="02_ARI_matrix_full", header=2)
    raw = raw[raw["dataset"].notna()].copy()
    raw = raw[~raw["dataset"].astype(str).str.startswith("▸")]
    raw = raw[~raw["dataset"].astype(str).str.startswith("Note")]
    svg = pd.read_excel(NAR_WORKBOOK, sheet_name="05_SVG_analysis")
    svg_ds = set(svg.iloc[:, 0].dropna().astype(str).tolist())
    rows = []
    for dataset_raw, group in raw.groupby("dataset"):
        dataset_raw = str(dataset_raw)
        rows.append(
            {
                "benchmark": "NAR2025",
                "dataset_raw": dataset_raw,
                "dataset_key": dataset_raw,
                "dataset_id": dataset_raw,
                "platform": str(group["platform"].iloc[0]),
                "role": "single_slice_ari_auxiliary_validation",
                "slice_mode": "single",
                "task_scope": "spatial_domain_clustering" + (";svg_auxiliary" if dataset_raw in svg_ds else ""),
                "metric_scope": "ARI;SVG_auxiliary",
                "method_count": int(len([c for c in raw.columns if c not in {"dataset", "platform"}])),
                "source_sheet": "02_ARI_matrix_full",
                "evidence_tier": "figure_verified",
                "note": "ARI is the main use-case; SVG is auxiliary and should not be mixed into clustering claims.",
            }
        )
    return rows


def build_dataset_index() -> list[dict[str, Any]]:
    return (
        load_sdm_dataset_index()
        + load_benchmarkst_dataset_index()
        + load_ist_dataset_index()
        + load_nar_dataset_index()
    )


def build_sheet_index() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    # SDMBench
    sdm_sheets = {
        "03_RAW_means_long": ("single_sheet_long_table", "raw_source_data"),
        "02_RAW_per_replicate": ("raw_replicate_table", "raw_source_data"),
        "04_RAW_matrices": ("pivot_metric_matrix", "raw_source_data"),
        "05_Leaderboard_ranks_Fig4": ("rank_only", "rank_only"),
        "06_Robustness_Fig6": ("robustness_ari_sheet", "raw_source_data"),
        "07_Multislice_Fig5": ("multi_slice_analysis", "raw_source_data"),
    }
    for sheet, (kind, evidence) in sdm_sheets.items():
        df = pd.read_excel(SDM_WORKBOOK, sheet_name=sheet, header=None)
        rows.append(
            {
                "benchmark": "SDMBench",
                "workbook": rel(SDM_WORKBOOK),
                "sheet": sheet,
                "sheet_kind": kind,
                "rows_preview": int(df.shape[0]),
                "cols_preview": int(df.shape[1]),
                "dataset_count": int(pd.read_excel(SDM_WORKBOOK, sheet_name="03_RAW_means_long", header=2)["DataName"].nunique())
                if sheet in {"03_RAW_means_long", "02_RAW_per_replicate", "04_RAW_matrices", "05_Leaderboard_ranks_Fig4"}
                else "",
                "method_count": "",
                "metrics": "NMI;HOM;COM;CHAOS;PAS;ASW;MoranI;GearyC;time;memory" if sheet in {"03_RAW_means_long", "02_RAW_per_replicate", "04_RAW_matrices"} else ("ARI;NMI" if sheet == "06_Robustness_Fig6" else ""),
                "evidence_tier": evidence,
                "note": "Main table has no ARI; Fig6 contains auxiliary ARI only.",
            }
        )

    # BenchmarkST
    bst_metrics = ["ARI", "NMI", "AMI", "HOM", "ASW", "CHAOS", "PAS"]
    for sheet in bst_metrics:
        df = pd.read_excel(BST_WORKBOOK, sheet_name=sheet)
        ds_col = df.columns[0]
        method_count = len([c for c in df.columns[1:] if not str(c).startswith("Unnamed")])
        rows.append(
            {
                "benchmark": "BenchmarkST",
                "workbook": rel(BST_WORKBOOK),
                "sheet": sheet,
                "sheet_kind": "numeric_matrix",
                "rows_preview": int(df.shape[0]),
                "cols_preview": int(df.shape[1]),
                "dataset_count": int(df[ds_col].nunique()),
                "method_count": int(method_count),
                "metrics": sheet,
                "evidence_tier": "raw_numeric_table",
                "note": "ARI sheet has fewer methods than the other six sheets.",
            }
        )

    # iSTBench
    ist_sheets = {
        "01_Master_all": ("master_task_table", "official_repo_analysis_csv"),
        "02_Clustering_matrices": ("clustering_matrix", "official_repo_analysis_csv"),
        "03_Integration_matrices": ("integration_matrix", "official_repo_analysis_csv"),
        "04_Platform_means": ("platform_means", "official_repo_analysis_csv"),
        "05_Alignment": ("alignment_matrix", "official_repo_analysis_csv"),
        "06_SliceRep_TNBC": ("slice_representation", "official_repo_analysis_csv"),
        "07_Scalability": ("scalability_matrix", "official_repo_analysis_csv"),
    }
    for sheet, (kind, evidence) in ist_sheets.items():
        df = pd.read_excel(IST_WORKBOOK, sheet_name=sheet)
        dataset_col = None
        for cand in ["datasets", "dataset", "setting", "setting_name", "setting_name "]:
            if cand in df.columns:
                dataset_col = cand
                break
        if dataset_col is None:
            dataset_count = ""
        else:
            dataset_count = int(df[dataset_col].dropna().astype(str).nunique())
        method_count = int(df["model"].nunique()) if "model" in df.columns else ""
        metrics = ""
        if sheet == "01_Master_all":
            metrics = "ARI;NMI;CHAOS;PAS;bASW;iLISI;GC;dASW;dLISI;ILL;Time;Memory"
        elif sheet == "02_Clustering_matrices":
            metrics = "ARI;NMI;CHAOS;PAS"
        elif sheet == "03_Integration_matrices":
            metrics = "bASW;iLISI;GC;dASW;dLISI;ILL"
        elif sheet == "05_Alignment":
            metrics = "Accuracy;Ratio"
        elif sheet == "06_SliceRep_TNBC":
            metrics = "ARI;NMI"
        elif sheet == "07_Scalability":
            metrics = "Time;Memory"
        rows.append(
            {
                "benchmark": "iSTBench",
                "workbook": rel(IST_WORKBOOK),
                "sheet": sheet,
                "sheet_kind": kind,
                "rows_preview": int(df.shape[0]),
                "cols_preview": int(df.shape[1]),
                "dataset_count": dataset_count,
                "method_count": method_count,
                "metrics": metrics,
                "evidence_tier": evidence,
                "note": "TNBC is slice-representation only; DLPFC_sample1/2/3 are multi-slice patient samples.",
            }
        )

    # NAR2025
    nar_sheets = {
        "02_ARI_matrix_full": ("main_ari_matrix", "figure_verified"),
        "03_DLPFC_151673_all": ("headline_dlpfc_slice", "figure_verified"),
        "04_Platform_means_ranking": ("platform_summary", "figure_verified"),
        "05_SVG_analysis": ("svg_auxiliary", "figure_verified"),
    }
    for sheet, (kind, evidence) in nar_sheets.items():
        df = pd.read_excel(NAR_WORKBOOK, sheet_name=sheet, header=2 if sheet == "02_ARI_matrix_full" else 0)
        dataset_col = df.columns[0]
        method_count = len([c for c in df.columns[1:] if not str(c).startswith("Unnamed")]) if df.shape[1] > 1 else ""
        metrics = "ARI" if sheet == "02_ARI_matrix_full" else ("ARI" if sheet == "03_DLPFC_151673_all" else ("platform_ranking" if sheet == "04_Platform_means_ranking" else "SVG"))
        rows.append(
            {
                "benchmark": "NAR2025",
                "workbook": rel(NAR_WORKBOOK),
                "sheet": sheet,
                "sheet_kind": kind,
                "rows_preview": int(df.shape[0]),
                "cols_preview": int(df.shape[1]),
                "dataset_count": int(df[dataset_col].dropna().astype(str).nunique()) if dataset_col in df.columns else "",
                "method_count": int(method_count) if method_count else "",
                "metrics": metrics,
                "evidence_tier": evidence,
                "note": "Main ARI sheet is figure_verified, not raw source data.",
            }
        )

    return rows


def build_method_index() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    # SDMBench methods, all metrics in one primary sheet
    sdm = pd.read_excel(SDM_WORKBOOK, sheet_name="03_RAW_means_long", header=2)
    sdm = sdm[sdm["Method"].notna()].copy()
    for method, group in sdm.groupby("Method"):
        rows.append(
            {
                "benchmark": "SDMBench",
                "sheet": "03_RAW_means_long",
                "metric_scope": "NMI;HOM;COM;CHAOS;PAS;ASW;MoranI;GearyC;time;memory",
                "method_raw": str(method),
                "method_canon": str(method),
                "dataset_count": int(group["DataName"].nunique()),
                "evidence_tier": "raw_source_data",
                "note": "Canonicalization happens later; raw method names preserved here.",
            }
        )

    # BenchmarkST methods by metric sheet
    for sheet in ["ARI", "NMI", "AMI", "HOM", "ASW", "CHAOS", "PAS"]:
        df = pd.read_excel(BST_WORKBOOK, sheet_name=sheet)
        for method in [c for c in df.columns[1:] if not str(c).startswith("Unnamed")]:
            rows.append(
                {
                    "benchmark": "BenchmarkST",
                    "sheet": sheet,
                    "metric_scope": sheet,
                    "method_raw": str(method),
                    "method_canon": str(method),
                    "dataset_count": int(df[df.columns[0]].nunique()),
                    "evidence_tier": "raw_numeric_table",
                    "note": "ARI sheet has a smaller method set than the other sheets.",
                }
            )

    # iSTBench methods from master table
    ist = pd.read_excel(IST_WORKBOOK, sheet_name="01_Master_all")
    for method, group in ist.groupby("model"):
        rows.append(
            {
                "benchmark": "iSTBench",
                "sheet": "01_Master_all",
                "metric_scope": "ARI;NMI;CHAOS;PAS;bASW;iLISI;GC;dASW;dLISI;ILL;Time;Memory",
                "method_raw": str(method),
                "method_canon": str(method),
                "dataset_count": int(group["datasets"].nunique()),
                "evidence_tier": "official_repo_analysis_csv",
                "note": "GraphST and GraphSTwithPASTE are kept separate here.",
            }
        )

    # NAR2025 methods from ARI matrix
    nar = pd.read_excel(NAR_WORKBOOK, sheet_name="02_ARI_matrix_full", header=2)
    nar = nar[nar["dataset"].notna()].copy()
    nar = nar[~nar["dataset"].astype(str).str.startswith("▸")]
    nar = nar[~nar["dataset"].astype(str).str.startswith("Note")]
    for method in [c for c in nar.columns if c not in {"dataset", "platform"}]:
        if nar[method].notna().any():
            rows.append(
                {
                    "benchmark": "NAR2025",
                    "sheet": "02_ARI_matrix_full",
                    "metric_scope": "ARI",
                    "method_raw": str(method),
                    "method_canon": str(method),
                    "dataset_count": int(nar["dataset"].nunique()),
                    "evidence_tier": "figure_verified",
                    "note": "Only methods present in the ARI matrix are listed.",
                }
            )

    return rows


def build_root_summary() -> list[dict[str, Any]]:
    rows = []
    for benchmark, spec in BENCHMARKS.items():
        rows.append(scan_root_summary(benchmark, spec["root"]))
    return rows


def build_archive_inventory() -> list[dict[str, Any]]:
    rows = []
    for benchmark, spec in BENCHMARKS.items():
        root = spec["root"]
        for path in sorted(root.rglob("*")):
            if path.is_file() and is_archive(path):
                rows.append(scan_archive(path, benchmark))
    return rows


def validate_rows(
    root_summary: list[dict[str, Any]],
    archive_inventory: list[dict[str, Any]],
    sheet_index: list[dict[str, Any]],
    dataset_index: list[dict[str, Any]],
    method_index: list[dict[str, Any]],
) -> list[str]:
    messages: list[str] = []

    if not root_summary:
        raise AssertionError("root summary is empty")
    if not archive_inventory:
        raise AssertionError("archive inventory is empty")
    if not sheet_index:
        raise AssertionError("sheet index is empty")
    if not dataset_index:
        raise AssertionError("dataset index is empty")
    if not method_index:
        raise AssertionError("method index is empty")

    # Structural sanity checks by benchmark.
    by_bench_dataset = defaultdict(list)
    for row in dataset_index:
        by_bench_dataset[row["benchmark"]].append(row)
    expected = {
        "SDMBench": 40,
        "BenchmarkST": 33,
        "iSTBench": 19,
        "NAR2025": 30,
    }
    for benchmark, count in expected.items():
        actual = len(by_bench_dataset[benchmark])
        if actual != count:
            raise AssertionError(f"{benchmark} dataset count mismatch: {actual} != {count}")
        messages.append(f"{benchmark} dataset index count passed: {actual}.")
    tnbc_rows = [row for row in by_bench_dataset["iSTBench"] if row["dataset_raw"] == "TNBC"]
    if len(tnbc_rows) != 1 or tnbc_rows[0]["role"] != "slice_representation_only":
        raise AssertionError("iSTBench TNBC slice-representation row missing or misclassified")
    messages.append("iSTBench TNBC slice-representation row present and excluded from main clustering/integration role.")

    # Workbook/sheet sanity checks.
    by_sheet = {(row["benchmark"], row["sheet"]): row for row in sheet_index}
    for key in [
        ("SDMBench", "03_RAW_means_long"),
        ("BenchmarkST", "ARI"),
        ("iSTBench", "01_Master_all"),
        ("NAR2025", "02_ARI_matrix_full"),
    ]:
        if key not in by_sheet:
            raise AssertionError(f"missing key sheet index row: {key}")
    messages.append("Key sheet rows present for all four benchmarks.")

    # Archive inventory should include each benchmark's dataset directory or at least one archive.
    archive_benchmarks = {row["benchmark"] for row in archive_inventory}
    root_by_bench = {row["benchmark"]: row for row in root_summary}
    for benchmark in BENCHMARKS:
        if root_by_bench[benchmark]["archive_count"] == 0:
            messages.append(f"{benchmark} has no top-level archives; unpacked source tree only.")
        elif benchmark not in archive_benchmarks:
            raise AssertionError(f"no archive entries found for {benchmark}")
    if archive_benchmarks:
        messages.append("Archive inventory includes all archive-bearing benchmark packages.")

    zero_uncompressed = [
        row["archive_path"]
        for row in archive_inventory
        if row["member_count"] and not row["note"] and int(row["total_uncompressed_bytes"] or 0) == 0
    ]
    if zero_uncompressed:
        raise AssertionError(f"archive uncompressed byte totals missing for: {zero_uncompressed[:5]}")
    messages.append("Archive uncompressed byte totals populated.")

    # Method index sanity.
    by_bench_method = defaultdict(list)
    for row in method_index:
        by_bench_method[row["benchmark"]].append(row)
    if len(by_bench_method["SDMBench"]) < 10:
        raise AssertionError("SDMBench method index unexpectedly small")
    if len(by_bench_method["BenchmarkST"]) < 50:
        raise AssertionError("BenchmarkST method index unexpectedly small")
    if len(by_bench_method["iSTBench"]) < 10:
        raise AssertionError("iSTBench method index unexpectedly small")
    if len(by_bench_method["NAR2025"]) < 10:
        raise AssertionError("NAR2025 method index unexpectedly small")
    messages.append("Method index has reasonable coverage for all four benchmarks.")

    return messages


def write_readme(messages: list[str]) -> None:
    lines = [
        "# Benchmark Structure Index",
        "",
        "Generated from the four current benchmark packages under `data/datasets/`.",
        "These tables summarize root structure, archives, workbook sheets, datasets, and methods.",
        "",
        "## Files",
        "",
        "- `root_summary.csv`: root-level counts and top-level layout for each benchmark package.",
        "- `archive_inventory.csv`: zip/tar archive inventory with member-level flags and content hints.",
        "- `sheet_index.csv`: workbook sheet index with row/column counts, dataset counts, methods, metrics, and evidence tiers.",
        "- `dataset_index.csv`: unified dataset roster across SDMBench, BenchmarkST, iSTBench, and NAR2025.",
        "- `method_index.csv`: method coverage across benchmarks and metric sheets.",
        "- `validation_report.md`: self-check summary for this structural index.",
        "",
        "## Notes",
        "",
        "- No deletion or loader changes were made.",
        "- `CrossBenchmark_comparison_map.xlsx` remains the frozen human-readable comparison map.",
        "- SDMBench main table still has no ARI; its ARI is only in Fig.6 robustness data.",
        "- iSTBench DLPFC samples are multi-slice and must not be mapped to single-slice DLPFC IDs.",
        "- iSTBench has 18 master datasets plus one TNBC slice-representation-only row; TNBC is not part of the main clustering/integration comparisons.",
        "- NAR2025 ARI is figure_verified, not raw source data.",
        "",
        "## Self-Checks",
        "",
    ]
    lines.extend(f"- {msg}" for msg in messages)
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_validation_report(messages: list[str]) -> None:
    lines = [
        "# Benchmark Structure Index Validation",
        "",
        f"Generated at: {datetime.now(tz=timezone.utc).isoformat()}",
        "",
        "## Passed Checks",
        "",
    ]
    lines.extend(f"- {msg}" for msg in messages)
    lines += [
        "",
        "## Remaining Scientific Checks",
        "",
        "- Confirm PAS/CHAOS definition compatibility before making cross-paper claims.",
        "- Confirm SpatialExplorer DLPFC GT alignment with SDMBench / BenchmarkST / NAR2025 before ARI/NMI comparison.",
        "- Keep iSTBench TNBC confined to slice-representation tasks unless a separate evaluation objective is defined.",
        "- Use this structural index to plan adaptation, not to claim benchmark wins.",
    ]
    (OUT / "validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    root_summary = build_root_summary()
    archive_inventory = build_archive_inventory()
    sheet_index = build_sheet_index()
    dataset_index = build_dataset_index()
    method_index = build_method_index()
    messages = validate_rows(root_summary, archive_inventory, sheet_index, dataset_index, method_index)

    write_csv(OUT / "root_summary.csv", root_summary)
    write_csv(OUT / "archive_inventory.csv", archive_inventory)
    write_csv(OUT / "sheet_index.csv", sheet_index)
    write_csv(OUT / "dataset_index.csv", dataset_index)
    write_csv(OUT / "method_index.csv", method_index)
    write_readme(messages)
    write_validation_report(messages)

    print(f"Wrote {rel(OUT / 'root_summary.csv')}")
    print(f"Wrote {rel(OUT / 'archive_inventory.csv')}")
    print(f"Wrote {rel(OUT / 'sheet_index.csv')}")
    print(f"Wrote {rel(OUT / 'dataset_index.csv')}")
    print(f"Wrote {rel(OUT / 'method_index.csv')}")
    print(f"Wrote {rel(OUT / 'README.md')}")
    print(f"Wrote {rel(OUT / 'validation_report.md')}")
    for msg in messages:
        print(f"CHECK: {msg}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
