#!/usr/bin/env python3
"""Index files produced by full benchmark archive extraction.

Inputs:
- data/derived/unpacked_benchmarks/
- data/derived/unpacked_benchmarks/_reports/archive_extraction_manifest.csv

Outputs:
- data/derived/unpacked_benchmarks/_reports/file_index.csv
- data/derived/unpacked_benchmarks/_reports/file_type_summary.csv
- data/derived/unpacked_benchmarks/_reports/hdf5_schema_index.csv
- data/derived/unpacked_benchmarks/_reports/file_index_validation_report.md
"""

from __future__ import annotations

import csv
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import h5py


ROOT = Path(__file__).resolve().parents[1]
UNPACKED = ROOT / "data" / "derived" / "unpacked_benchmarks"
REPORT_DIR = UNPACKED / "_reports"
ARCHIVE_MANIFEST = REPORT_DIR / "archive_extraction_manifest.csv"

GT_NAME_HINTS = [
    "region",
    "annotation",
    "layer",
    "ground",
    "truth",
    "label",
    "domain",
    "celltype",
    "cell_type",
    "cluster",
    "class",
]


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def read_csv_dicts(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                keys.append(key)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def extension(path: Path) -> str:
    lower = path.name.casefold()
    for suffix in [".tar.gz", ".tar.bz2", ".tar.xz"]:
        if lower.endswith(suffix):
            return suffix.lstrip(".")
    suffix = path.suffix.casefold().lstrip(".")
    return suffix or "no_ext"


def file_category(ext: str) -> str:
    if ext in {"h5ad"}:
        return "h5ad"
    if ext in {"h5", "hdf5"}:
        return "hdf5"
    if ext in {"csv", "tsv", "txt", "xlsx", "json", "mtx"}:
        return "tabular_or_metadata"
    if ext in {"png", "jpg", "jpeg", "tif", "tiff"}:
        return "image"
    if ext in {"pdf"}:
        return "document"
    if ext in {"py", "r", "ipynb", "md"}:
        return "code_or_note"
    if ext in {"rds", "rdata"}:
        return "r_object"
    return "other"


def archive_target_map() -> dict[str, dict[str, str]]:
    rows = read_csv_dicts(ARCHIVE_MANIFEST)
    return {row["target_dir"]: row for row in rows}


def archive_for_path(path: Path, targets: dict[str, dict[str, str]]) -> dict[str, str]:
    rel_path = rel(path)
    best_target = ""
    best_row: dict[str, str] = {}
    for target, row in targets.items():
        if rel_path == target or rel_path.startswith(target.rstrip("/") + "/"):
            if len(target) > len(best_target):
                best_target = target
                best_row = row
    return best_row


def build_file_index() -> list[dict[str, Any]]:
    targets = archive_target_map()
    rows: list[dict[str, Any]] = []
    for path in sorted(UNPACKED.rglob("*")):
        if not path.is_file():
            continue
        if REPORT_DIR in path.parents:
            continue
        rel_to_unpacked = path.relative_to(UNPACKED)
        parts = rel_to_unpacked.parts
        benchmark = parts[0] if parts else ""
        archive_row = archive_for_path(path, targets)
        ext = extension(path)
        try:
            size = path.stat().st_size
        except OSError:
            size = 0
        rows.append(
            {
                "benchmark": benchmark,
                "archive_id": archive_row.get("archive_id", ""),
                "source_archive_path": archive_row.get("source_archive_path", ""),
                "file_path": rel(path),
                "file_rel_to_unpacked": str(rel_to_unpacked),
                "file_name": path.name,
                "extension": ext,
                "category": file_category(ext),
                "size_bytes": size,
                "parent_dir": rel(path.parent),
            }
        )
    return rows


def preview_keys(keys: Any, limit: int = 60) -> tuple[int, str]:
    values = sorted(str(k) for k in keys)
    preview = values[:limit]
    if len(values) > limit:
        preview.append(f"...({len(values) - limit} more)")
    return len(values), ";".join(preview)


def shape_from_x(x_obj: Any) -> tuple[int | str, int | str, str]:
    encoding = ""
    try:
        encoding = str(x_obj.attrs.get("encoding-type", ""))
    except Exception:
        encoding = ""
    try:
        if getattr(x_obj, "shape", None):
            shape = tuple(int(v) for v in x_obj.shape)
            if len(shape) >= 2:
                return shape[0], shape[1], encoding
    except Exception:
        pass
    try:
        shape_attr = x_obj.attrs.get("shape")
        if shape_attr is not None:
            shape = tuple(int(v) for v in shape_attr)
            if len(shape) >= 2:
                return shape[0], shape[1], encoding
    except Exception:
        pass
    return "", "", encoding


def hdf5_schema_for(path: Path, benchmark: str, archive_id: str) -> dict[str, Any]:
    row: dict[str, Any] = {
        "benchmark": benchmark,
        "archive_id": archive_id,
        "file_path": rel(path),
        "file_name": path.name,
        "extension": extension(path),
        "size_bytes": path.stat().st_size,
        "schema_status": "ok",
        "top_keys": "",
        "n_obs": "",
        "n_vars": "",
        "x_encoding": "",
        "obs_column_count": "",
        "obs_columns_preview": "",
        "var_column_count": "",
        "var_columns_preview": "",
        "obsm_keys": "",
        "spatial_present": False,
        "likely_gt_columns": "",
        "note": "",
    }
    try:
        with h5py.File(path, "r") as h5:
            _, top_keys = preview_keys(h5.keys())
            row["top_keys"] = top_keys
            if "X" in h5:
                n_obs, n_vars, x_encoding = shape_from_x(h5["X"])
                row["n_obs"] = n_obs
                row["n_vars"] = n_vars
                row["x_encoding"] = x_encoding
            if "obs" in h5 and hasattr(h5["obs"], "keys"):
                count, preview = preview_keys(h5["obs"].keys())
                row["obs_column_count"] = count
                row["obs_columns_preview"] = preview
                gt_cols = [
                    key
                    for key in h5["obs"].keys()
                    if any(hint in str(key).casefold() for hint in GT_NAME_HINTS)
                ]
                row["likely_gt_columns"] = ";".join(sorted(gt_cols))
            if "var" in h5 and hasattr(h5["var"], "keys"):
                count, preview = preview_keys(h5["var"].keys())
                row["var_column_count"] = count
                row["var_columns_preview"] = preview
            if "obsm" in h5 and hasattr(h5["obsm"], "keys"):
                _, preview = preview_keys(h5["obsm"].keys())
                row["obsm_keys"] = preview
                row["spatial_present"] = "spatial" in h5["obsm"].keys()
            # 10X feature-barcode matrices store matrix metadata under matrix/.
            if "matrix" in h5 and hasattr(h5["matrix"], "keys"):
                row["note"] = "10x_feature_barcode_matrix"
                try:
                    shape = h5["matrix"]["shape"][()]
                    if len(shape) >= 2:
                        row["n_vars"] = int(shape[0])
                        row["n_obs"] = int(shape[1])
                except Exception:
                    pass
    except Exception as exc:
        row["schema_status"] = f"failed:{type(exc).__name__}:{exc}"
    return row


def build_hdf5_schema_index(file_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for row in file_rows:
        if row["extension"] not in {"h5ad", "h5", "hdf5"}:
            continue
        path = ROOT / row["file_path"]
        rows.append(hdf5_schema_for(path, row["benchmark"], row["archive_id"]))
    return rows


def build_summary(file_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in file_rows:
        key = (row["benchmark"], row["extension"], row["category"])
        if key not in grouped:
            grouped[key] = {
                "benchmark": row["benchmark"],
                "extension": row["extension"],
                "category": row["category"],
                "file_count": 0,
                "total_bytes": 0,
            }
        grouped[key]["file_count"] += 1
        grouped[key]["total_bytes"] += int(row["size_bytes"])
    return sorted(grouped.values(), key=lambda r: (r["benchmark"], r["category"], r["extension"]))


def validate(file_rows: list[dict[str, Any]], schema_rows: list[dict[str, Any]]) -> list[str]:
    messages: list[str] = []
    if not file_rows:
        raise AssertionError("file index is empty")
    messages.append(f"File index row count passed: {len(file_rows)}.")

    expected = {"BenchmarkST": 1480, "NAR2025": 168, "SDMBench": 494}
    actual = Counter(row["benchmark"] for row in file_rows)
    for benchmark, count in expected.items():
        if actual[benchmark] != count:
            raise AssertionError(f"{benchmark} file count mismatch: {actual[benchmark]} != {count}")
    messages.append("Per-benchmark extracted file counts match extraction tree summary.")

    if actual.get("_reports", 0):
        raise AssertionError("report files leaked into file index")
    messages.append("Report files are excluded from the unpacked file index.")

    hdf5_count = sum(1 for row in file_rows if row["extension"] in {"h5ad", "h5", "hdf5"})
    if hdf5_count != len(schema_rows):
        raise AssertionError(f"HDF5 schema row count mismatch: {len(schema_rows)} != {hdf5_count}")
    messages.append(f"HDF5/H5AD schema rows passed: {len(schema_rows)}.")

    failed = [row for row in schema_rows if row["schema_status"] != "ok"]
    known_truncated = [
        row
        for row in failed
        if row["benchmark"] == "BenchmarkST"
        and "MOSTA_Embryo" in row["archive_id"]
        and "truncated file" in row["schema_status"]
    ]
    unexpected = [row for row in failed if row not in known_truncated]
    if unexpected:
        raise AssertionError("unexpected HDF5 schema failures: " + ";".join(row["file_path"] for row in unexpected[:20]))
    if known_truncated:
        messages.append(
            f"HDF5 schema failures isolated: {len(known_truncated)} BenchmarkST MOSTA Embryo files are truncated in the extracted source package."
        )
    else:
        messages.append("All extracted HDF5/H5AD files opened successfully with h5py.")

    return messages


def write_validation_report(messages: list[str]) -> None:
    lines = [
        "# Unpacked File Index Validation",
        "",
        f"Generated at: {datetime.now(tz=timezone.utc).isoformat()}",
        "",
        "## Passed Checks",
        "",
    ]
    lines.extend(f"- {msg}" for msg in messages)
    lines += [
        "",
        "## Next Checks",
        "",
        "- Build dataset-level locator rows from exact filenames, folder names, and platform-specific conventions.",
        "- Verify true GT columns with AnnData reads for representative files.",
        "- Treat BenchmarkST MOSTA Embryo as blocked for formal runs until the truncated HDF5 files are replaced or independently verified.",
        "- Decide adapter classes only after the locator confirms enough schema coverage.",
    ]
    (REPORT_DIR / "file_index_validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    file_rows = build_file_index()
    schema_rows = build_hdf5_schema_index(file_rows)
    summary_rows = build_summary(file_rows)
    messages = validate(file_rows, schema_rows)

    write_csv(REPORT_DIR / "file_index.csv", file_rows)
    write_csv(REPORT_DIR / "file_type_summary.csv", summary_rows)
    write_csv(REPORT_DIR / "hdf5_schema_index.csv", schema_rows)
    write_validation_report(messages)

    print(f"Wrote {rel(REPORT_DIR / 'file_index.csv')}")
    print(f"Wrote {rel(REPORT_DIR / 'file_type_summary.csv')}")
    print(f"Wrote {rel(REPORT_DIR / 'hdf5_schema_index.csv')}")
    print(f"Wrote {rel(REPORT_DIR / 'file_index_validation_report.md')}")
    for msg in messages:
        print(f"CHECK: {msg}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
