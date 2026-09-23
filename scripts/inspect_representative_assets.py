#!/usr/bin/env python3
"""Inspect representative benchmark assets without bulk extraction.

This script reads data/derived/_audits/execution_manifest/representative_run_plan.csv
and performs lightweight checks:
- archives: member counts, extension counts, top-level layout, candidate files
- direct/unpacked h5ad: HDF5/AnnData-like schema via h5py only

It does not extract archives or modify benchmark datasets.
"""

from __future__ import annotations

import csv
import os
import tarfile
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import h5py
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "data" / "derived" / "_audits" / "execution_manifest" / "representative_run_plan.csv"
OUT = ROOT / "data" / "derived" / "_audits" / "asset_inspection"

FILE_EXTS = [
    ".h5ad",
    ".h5",
    ".csv",
    ".tsv",
    ".mtx",
    ".json",
    ".parquet",
    ".rds",
    ".rdata",
    ".png",
    ".jpg",
    ".jpeg",
    ".tif",
    ".tiff",
    ".pdf",
    ".txt",
    ".md",
    ".r",
    ".py",
]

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


def file_size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def ext_of(name: str) -> str:
    lower = name.casefold()
    for ext in FILE_EXTS:
        if lower.endswith(ext):
            return ext.lstrip(".")
    if "." in Path(name).name:
        return Path(name).suffix.casefold().lstrip(".")
    return "no_ext"


def archive_member_summary(members: list[tuple[str, int]]) -> dict[str, Any]:
    ext_counts: Counter[str] = Counter()
    top_levels: set[str] = set()
    h5ad_members: list[str] = []
    h5_members: list[str] = []
    tabular_members: list[str] = []
    text_members: list[str] = []
    total_uncompressed = 0
    for name, size in members:
        clean = name.replace("\\", "/").lstrip("./")
        if not clean:
            continue
        top_levels.add(clean.split("/", 1)[0])
        total_uncompressed += int(size)
        ext = ext_of(clean)
        ext_counts[ext] += 1
        if ext == "h5ad":
            h5ad_members.append(clean)
        elif ext == "h5":
            h5_members.append(clean)
        elif ext in {"csv", "tsv", "mtx", "json", "parquet", "xlsx"}:
            tabular_members.append(clean)
        elif ext in {"txt", "md"}:
            text_members.append(clean)
    return {
        "member_count": len(members),
        "total_uncompressed_bytes": total_uncompressed,
        "top_levels": ";".join(sorted(top_levels)[:30]),
        "ext_counts": ";".join(f"{k}:{v}" for k, v in sorted(ext_counts.items())),
        "h5ad_member_count": len(h5ad_members),
        "h5_member_count": len(h5_members),
        "tabular_member_count": len(tabular_members),
        "text_member_count": len(text_members),
        "h5ad_members_preview": ";".join(h5ad_members[:20]),
        "h5_members_preview": ";".join(h5_members[:20]),
        "tabular_members_preview": ";".join(tabular_members[:20]),
    }


def inspect_archive(path: Path) -> dict[str, Any]:
    lower = path.name.casefold()
    try:
        if lower.endswith(".zip"):
            with zipfile.ZipFile(path) as zf:
                members = [(info.filename, 0 if info.is_dir() else info.file_size) for info in zf.infolist()]
        elif lower.endswith((".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")):
            with tarfile.open(path) as tf:
                members = [(m.name, m.size if m.isfile() else 0) for m in tf.getmembers() if m.isfile() or m.isdir()]
        else:
            return {"archive_status": "unsupported_archive"}
    except Exception as exc:
        return {"archive_status": f"scan_failed:{type(exc).__name__}:{exc}"}

    summary = archive_member_summary(members)
    summary["archive_status"] = "ok"
    return summary


def scalar_len(obj: h5py.Dataset) -> int | str:
    try:
        if obj.shape:
            return int(obj.shape[0])
    except Exception:
        return ""
    return ""


def preview_keys(keys: Any, limit: int = 80) -> tuple[int, str]:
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


def h5ad_schema(path: Path, representative_id: str, source_kind: str) -> dict[str, Any]:
    row: dict[str, Any] = {
        "representative_id": representative_id,
        "source_kind": source_kind,
        "h5ad_path": rel(path),
        "size_bytes": file_size(path),
        "schema_status": "ok",
        "n_obs": "",
        "n_vars": "",
        "x_encoding": "",
        "obs_column_count": "",
        "obs_columns_preview": "",
        "var_column_count": "",
        "var_columns_preview": "",
        "obsm_keys": "",
        "layers": "",
        "uns_keys": "",
        "spatial_present": False,
        "likely_gt_columns": "",
        "note": "",
    }
    try:
        with h5py.File(path, "r") as h5:
            if "X" in h5:
                n_obs, n_vars, x_encoding = shape_from_x(h5["X"])
                row["n_obs"] = n_obs
                row["n_vars"] = n_vars
                row["x_encoding"] = x_encoding
            if "obs" in h5:
                obs = h5["obs"]
                count, preview = preview_keys(obs.keys())
                row["obs_column_count"] = count
                row["obs_columns_preview"] = preview
                if "_index" in obs and isinstance(obs["_index"], h5py.Dataset):
                    row["n_obs"] = scalar_len(obs["_index"])
                gt_cols = [k for k in obs.keys() if any(hint in k.casefold() for hint in GT_NAME_HINTS)]
                row["likely_gt_columns"] = ";".join(sorted(gt_cols))
            if "var" in h5:
                var = h5["var"]
                count, preview = preview_keys(var.keys())
                row["var_column_count"] = count
                row["var_columns_preview"] = preview
                if "_index" in var and isinstance(var["_index"], h5py.Dataset):
                    row["n_vars"] = scalar_len(var["_index"])
            if "obsm" in h5:
                _, preview = preview_keys(h5["obsm"].keys())
                row["obsm_keys"] = preview
                row["spatial_present"] = "spatial" in h5["obsm"].keys()
            if "layers" in h5:
                _, preview = preview_keys(h5["layers"].keys())
                row["layers"] = preview
            if "uns" in h5:
                _, preview = preview_keys(h5["uns"].keys())
                row["uns_keys"] = preview
            if not row["n_obs"] and "X" in h5 and hasattr(h5["X"], "shape"):
                row["n_obs"] = int(h5["X"].shape[0])
                row["n_vars"] = int(h5["X"].shape[1]) if len(h5["X"].shape) > 1 else ""
    except Exception as exc:
        row["schema_status"] = f"failed:{type(exc).__name__}:{exc}"
    return row


def candidate_h5ads_for_dir(path: Path) -> list[Path]:
    candidates: list[Path] = []
    preferred = [
        "sample_all_data/Slices_combind_data.h5ad",
        "sample_all_data/Slices_combined_data.h5ad",
    ]
    for rel_name in preferred:
        candidate = path / rel_name
        if candidate.exists():
            candidates.append(candidate)
    sample_data = path / "sample_data"
    if sample_data.exists():
        samples = sorted(sample_data.glob("*.h5ad"))
        if samples:
            candidates.append(samples[0])
    if not candidates:
        candidates.extend(sorted(path.rglob("*.h5ad"))[:2])
    # Preserve order while avoiding duplicates.
    deduped: list[Path] = []
    seen: set[Path] = set()
    for candidate in candidates:
        if candidate not in seen:
            seen.add(candidate)
            deduped.append(candidate)
    return deduped[:2]


def inspect_directory(path: Path) -> dict[str, Any]:
    ext_counts: Counter[str] = Counter()
    top_dirs: set[str] = set()
    total_files = 0
    total_dirs = 0
    total_bytes = 0
    h5ad_files: list[str] = []
    for current_root, dirs, files in os.walk(path):
        current = Path(current_root)
        if current == path:
            top_dirs.update(dirs)
        total_dirs += len(dirs)
        for name in files:
            fp = current / name
            total_files += 1
            total_bytes += file_size(fp)
            ext = ext_of(name)
            ext_counts[ext] += 1
            if ext == "h5ad":
                h5ad_files.append(rel(fp))
    return {
        "directory_status": "ok",
        "total_dirs": total_dirs,
        "total_files": total_files,
        "total_bytes": total_bytes,
        "top_dirs": ";".join(sorted(top_dirs)[:30]),
        "ext_counts": ";".join(f"{k}:{v}" for k, v in sorted(ext_counts.items())),
        "h5ad_member_count": len(h5ad_files),
        "h5ad_members_preview": ";".join(h5ad_files[:20]),
    }


def inspect_assets() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    plan = pd.read_csv(PLAN)
    asset_rows: list[dict[str, Any]] = []
    schema_rows: list[dict[str, Any]] = []
    messages: list[str] = []

    for _, row in plan.iterrows():
        rep_id = str(row["representative_id"])
        path = ROOT / str(row["current_data_path"])
        kind = str(row["current_data_path_kind"])
        base = {
            "representative_id": rep_id,
            "benchmark": str(row["benchmark"]),
            "dataset_raw": str(row["dataset_raw"]),
            "current_data_path": str(row["current_data_path"]),
            "current_data_path_kind": kind,
            "path_exists": path.exists(),
            "size_bytes": file_size(path) if path.exists() and path.is_file() else "",
        }
        if not path.exists():
            base["inspection_status"] = "missing_path"
            asset_rows.append(base)
            continue
        if kind == "archive":
            base.update(inspect_archive(path))
            base["inspection_status"] = base.get("archive_status", "")
            asset_rows.append(base)
        elif kind == "direct_h5ad":
            base["inspection_status"] = "ok"
            asset_rows.append(base)
            schema_rows.append(h5ad_schema(path, rep_id, "direct_h5ad"))
        elif kind == "unpacked_dir":
            base.update(inspect_directory(path))
            base["inspection_status"] = base.get("directory_status", "")
            asset_rows.append(base)
            for h5ad in candidate_h5ads_for_dir(path):
                schema_rows.append(h5ad_schema(h5ad, rep_id, "unpacked_dir_candidate"))
        else:
            base["inspection_status"] = "unsupported_kind"
            asset_rows.append(base)

    if len(asset_rows) != len(plan):
        raise AssertionError(f"asset row count mismatch: {len(asset_rows)} != {len(plan)}")
    messages.append(f"Representative asset rows passed: {len(asset_rows)}.")

    missing = [row["representative_id"] for row in asset_rows if not row["path_exists"]]
    if missing:
        raise AssertionError(f"representative current paths missing: {missing}")
    messages.append("All representative current paths exist.")

    failed_archives = [
        row["representative_id"]
        for row in asset_rows
        if row["current_data_path_kind"] == "archive" and row.get("archive_status") != "ok"
    ]
    if failed_archives:
        raise AssertionError(f"archive scans failed: {failed_archives}")
    messages.append("All representative archives scanned successfully.")

    schema_failures = [row["representative_id"] for row in schema_rows if str(row["schema_status"]) != "ok"]
    if schema_failures:
        raise AssertionError(f"h5ad schema scans failed: {schema_failures}")
    messages.append(f"H5AD schema scans passed: {len(schema_rows)} representative files.")

    return asset_rows, schema_rows, messages


def write_readme(messages: list[str]) -> None:
    lines = [
        "# Representative Asset Inspection",
        "",
        "Lightweight inspection of `representative_run_plan.csv` current data paths.",
        "Archives are listed but not extracted. Direct and unpacked h5ad files are inspected with h5py only.",
        "",
        "## Files",
        "",
        "- `representative_asset_inventory.csv`: archive/directory/file-level structure for each representative.",
        "- `representative_h5ad_schema.csv`: lightweight H5AD schema for direct and unpacked representative files.",
        "- `validation_report.md`: self-check summary.",
        "",
        "## Self-Checks",
        "",
    ]
    lines.extend(f"- {msg}" for msg in messages)
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_validation_report(messages: list[str]) -> None:
    lines = [
        "# Representative Asset Inspection Validation",
        "",
        f"Generated at: {datetime.now(tz=timezone.utc).isoformat()}",
        "",
        "## Passed Checks",
        "",
    ]
    lines.extend(f"- {msg}" for msg in messages)
    lines += [
        "",
        "## Remaining Checks",
        "",
        "- Selectively extract archive representatives before claiming adapter readiness.",
        "- Confirm true GT columns after full AnnData reads, not only HDF5 key hints.",
        "- Confirm metric definitions and DLPFC GT alignment before benchmark claims.",
    ]
    (OUT / "validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    asset_rows, schema_rows, messages = inspect_assets()
    write_csv(OUT / "representative_asset_inventory.csv", asset_rows)
    write_csv(OUT / "representative_h5ad_schema.csv", schema_rows)
    write_readme(messages)
    write_validation_report(messages)

    print(f"Wrote {rel(OUT / 'representative_asset_inventory.csv')}")
    print(f"Wrote {rel(OUT / 'representative_h5ad_schema.csv')}")
    print(f"Wrote {rel(OUT / 'README.md')}")
    print(f"Wrote {rel(OUT / 'validation_report.md')}")
    for msg in messages:
        print(f"CHECK: {msg}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
