#!/usr/bin/env python3
"""Build an audit manifest for SpatialExplorer dataset/tool resources."""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path


ROOT = Path("data/datasets")
CSV_OUT = ROOT / "dataset_collection_manifest.csv"
MD_OUT = ROOT / "DATASET_COLLECTION_AUDIT.md"

FUNCTION_BUCKETS = {
    "SDD": "sdd",
    "SVG": "svg",
    "Deconvolution": "deconvolution",
    "Cell_Communication": "cell_communication",
    "QC": "qc",
    "Pathway": "pathway",
}

ARCHIVE_SUFFIXES = (".zip", ".tar.gz", ".tgz", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar")
DATA_SUFFIXES = (".h5ad", ".h5", ".hdf5", ".csv", ".tsv", ".txt", ".mtx", ".rds", ".rda", ".loom")
EVIDENCE_SUFFIXES = (".pdf", ".xlsx", ".xls", ".png", ".jpg", ".jpeg")


@dataclass(frozen=True)
class ManifestRow:
    function: str
    role: str
    path: str
    size_bytes: int
    size_human: str
    extension: str
    archive: str
    runtime_relevance: str
    recommendation: str


def human_size(size: int) -> str:
    units = ["B", "K", "M", "G", "T"]
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)}B"
            return f"{value:.1f}{unit}"
        value /= 1024
    return f"{size}B"


def suffix(path: Path) -> str:
    name = path.name.lower()
    for ext in ARCHIVE_SUFFIXES:
        if name.endswith(ext):
            return ext
    return path.suffix.lower()


def function_bucket(path: Path) -> str:
    try:
        rel = path.relative_to(ROOT)
    except ValueError:
        return "unknown"
    if not rel.parts:
        return "unknown"
    return FUNCTION_BUCKETS.get(rel.parts[0], rel.parts[0].lower())


def infer_role(path: Path) -> str:
    name = path.name.lower()
    parts = [part.lower() for part in path.parts]
    ext = suffix(path)
    if ext in ARCHIVE_SUFFIXES and "tools" in parts:
        return "tool_archive"
    if ext in ARCHIVE_SUFFIXES and any(part in {"data", "sdd", "svg_benchmarking_data"} for part in parts):
        return "dataset_archive"
    if "paper_information" in parts and ext in EVIDENCE_SUFFIXES:
        return "paper_evidence"
    if ext in {".xlsx", ".xls"} and ("moesm" in name or "metric" in name or "benchmark" in name):
        return "metric_workbook"
    if ext in DATA_SUFFIXES and "data" in parts:
        return "dataset_file"
    if ext == ".md":
        return "documentation"
    if ext in EVIDENCE_SUFFIXES:
        return "evidence"
    if ext in ARCHIVE_SUFFIXES:
        return "archive"
    return "resource"


def relevance_and_recommendation(function: str, role: str, path: Path) -> tuple[str, str]:
    if function == "sdd":
        return "existing_sdd_raw_or_archive_source", "keep_until_registry_sync"
    if role in {"metric_workbook", "paper_evidence", "evidence"}:
        return "benchmark_evidence", "keep"
    if role in {"tool_archive", "dataset_archive"}:
        return "phase1_install_or_smoke_candidate", "keep_extract_to_data_derived"
    if role == "dataset_file":
        return "phase1_smoke_candidate", "keep"
    if role == "documentation":
        return "human_reference", "keep_or_merge_after_docs_sync"
    return "supporting_resource", "keep_review_later"


def scan() -> list[ManifestRow]:
    if not ROOT.exists():
        raise SystemExit(f"Resource root does not exist: {ROOT}")
    rows: list[ManifestRow] = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        function = function_bucket(path)
        role = infer_role(path)
        size = path.stat().st_size
        relevance, recommendation = relevance_and_recommendation(function, role, path)
        rows.append(
            ManifestRow(
                function=function,
                role=role,
                path=path.as_posix(),
                size_bytes=size,
                size_human=human_size(size),
                extension=suffix(path),
                archive=str(suffix(path) in ARCHIVE_SUFFIXES).lower(),
                runtime_relevance=relevance,
                recommendation=recommendation,
            )
        )
    return rows


def write_csv(rows: list[ManifestRow]) -> None:
    CSV_OUT.parent.mkdir(parents=True, exist_ok=True)
    with CSV_OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(ManifestRow.__dataclass_fields__.keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow(row.__dict__)


def write_markdown(rows: list[ManifestRow]) -> None:
    by_function: dict[str, list[ManifestRow]] = defaultdict(list)
    for row in rows:
        by_function[row.function].append(row)

    lines = [
        "# Dataset Collection Audit",
        "",
        "Generated from `data/datasets/` by `scripts/build_core5_dataset_manifest.py`.",
        "",
        "This audit treats `data/datasets/` as the immutable resource pool. Extracted tools,",
        "runtime datasets, temporary files, and smoke outputs should live under `data/derived/`",
        "or `outputs/`, not inside this resource pool.",
        "",
        "## Summary",
        "",
        "| function | files | total size | top roles | recommendations |",
        "|---|---:|---:|---|---|",
    ]

    for function in sorted(by_function):
        group = by_function[function]
        total = sum(row.size_bytes for row in group)
        roles = Counter(row.role for row in group).most_common(4)
        recs = Counter(row.recommendation for row in group).most_common(4)
        role_text = ", ".join(f"{name}={count}" for name, count in roles)
        rec_text = ", ".join(f"{name}={count}" for name, count in recs)
        lines.append(f"| `{function}` | {len(group)} | {human_size(total)} | {role_text} | {rec_text} |")

    lines.extend(
        [
            "",
            "## Function Details",
            "",
        ]
    )

    for function in sorted(by_function):
        group = sorted(by_function[function], key=lambda row: (-row.size_bytes, row.path))
        lines.extend(
            [
                f"### {function}",
                "",
                "| role | size | recommendation | path |",
                "|---|---:|---|---|",
            ]
        )
        for row in group[:80]:
            lines.append(f"| {row.role} | {row.size_human} | {row.recommendation} | `{row.path}` |")
        if len(group) > 80:
            lines.append(f"| ... | ... | ... | {len(group) - 80} additional files omitted; see CSV manifest |")
        lines.append("")

    lines.extend(
        [
            "## Cleanup Policy",
            "",
            "- Keep benchmark zips, metric workbooks, PDFs, screenshots, and OCR evidence until the Phase 2 benchmark reproductions are complete.",
            "- Extract archives only into `data/derived/core5_tools/` or `data/derived/core5_smoke_data/`.",
            "- Treat `data/datasets/SDD/` as a raw/archive bucket until SDD registry paths are synchronized and re-tested.",
            "- Candidate deletions should be limited to failed partial extractions or exact duplicate derived files after a manifest diff.",
            "",
        ]
    )
    MD_OUT.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    rows = scan()
    write_csv(rows)
    write_markdown(rows)
    print(f"Wrote {CSV_OUT} ({len(rows)} rows)")
    print(f"Wrote {MD_OUT}")


if __name__ == "__main__":
    main()
