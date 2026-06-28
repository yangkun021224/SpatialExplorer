#!/usr/bin/env python3
"""Audit downloaded resources for newly collected function folders."""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIRS = [
    ROOT / "data/datasets/Cell_Type_Annotation",
    ROOT / "data/datasets/GRN",
]
DEFAULT_OUT_CSV = ROOT / "data/datasets/function_resource_collection_manifest.csv"
DEFAULT_OUT_MD = ROOT / "data/datasets/FUNCTION_RESOURCE_COLLECTION_AUDIT.md"


def _file_kind(path: Path) -> str:
    suffix = path.suffix.lower().lstrip(".")
    return suffix or "no_ext"


def _role_for(path: Path, function_dir: Path) -> str:
    rel_parts = {part.lower() for part in path.relative_to(function_dir).parts}
    name = path.name.lower()
    if "tools" in rel_parts or name.endswith(("-master.zip", "-main.zip")):
        return "tool_source"
    if "paper_information" in rel_parts or name.endswith((".pdf", ".xlsx", ".png", ".txt")):
        return "paper_or_metric_evidence"
    if name.endswith(".md"):
        return "documentation"
    if "data" in rel_parts:
        return "dataset_archive"
    return "other"


def build_manifest(function_dirs: list[Path], out_csv: Path, out_md: Path) -> tuple[Path, Path]:
    rows: list[dict[str, object]] = []
    for function_dir in function_dirs:
        if not function_dir.exists():
            continue
        function_name = function_dir.name
        for path in sorted(function_dir.rglob("*")):
            if not path.is_file():
                continue
            try:
                rel = path.relative_to(ROOT)
            except ValueError:
                rel = Path(function_name) / path.relative_to(function_dir)
            rows.append(
                {
                    "function": function_name,
                    "role": _role_for(path, function_dir),
                    "kind": _file_kind(path),
                    "path": rel.as_posix(),
                    "size_bytes": path.stat().st_size,
                }
            )

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["function", "role", "kind", "path", "size_bytes"])
        writer.writeheader()
        writer.writerows(rows)

    try:
        out_csv_label = out_csv.relative_to(ROOT).as_posix()
    except ValueError:
        out_csv_label = out_csv.as_posix()

    lines = [
        "# Function Resource Collection Audit",
        "",
        "Updated: 2026-06-03",
        "",
        "This audit covers newly downloaded function-level resource folders. It is a resource manifest, not an execution result.",
        "",
        f"CSV manifest: `{out_csv_label}`",
        "",
        "## Summary",
        "",
        "| function | files | size | tool archives | dataset archives | paper/metric evidence |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    by_function: dict[str, list[dict[str, object]]] = {}
    for row in rows:
        by_function.setdefault(str(row["function"]), []).append(row)
    for function_name, function_rows in sorted(by_function.items()):
        role_counts = Counter(str(row["role"]) for row in function_rows)
        total_size = sum(int(row["size_bytes"]) for row in function_rows)
        lines.append(
            "| {function} | {files} | {size} | {tools} | {datasets} | {papers} |".format(
                function=function_name,
                files=len(function_rows),
                size=_human_size(total_size),
                tools=role_counts["tool_source"],
                datasets=role_counts["dataset_archive"],
                papers=role_counts["paper_or_metric_evidence"],
            )
        )
    lines.extend(["", "## Files By Function", ""])
    for function_name, function_rows in sorted(by_function.items()):
        lines.extend([f"### {function_name}", "", "| role | kind | size | path |", "|---|---|---:|---|"])
        for row in sorted(function_rows, key=lambda item: (str(item["role"]), str(item["path"]))):
            lines.append(
                f"| {row['role']} | {row['kind']} | {_human_size(int(row['size_bytes']))} | `{row['path']}` |"
            )
        lines.append("")
    out_md.write_text("\n".join(lines), encoding="utf-8")
    return out_csv, out_md


def _human_size(size: int) -> str:
    value = float(size)
    for unit in ["B", "K", "M", "G", "T"]:
        if value < 1024 or unit == "T":
            return f"{value:.1f}{unit}" if unit != "B" else f"{int(value)}B"
        value /= 1024
    return f"{size}B"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--function-dir", type=Path, action="append", dest="function_dirs")
    parser.add_argument("--out-csv", type=Path, default=DEFAULT_OUT_CSV)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()
    function_dirs = args.function_dirs or DEFAULT_DIRS
    out_csv, out_md = build_manifest(function_dirs=function_dirs, out_csv=args.out_csv, out_md=args.out_md)
    print(f"Wrote {out_csv}")
    print(f"Wrote {out_md}")


if __name__ == "__main__":
    main()
