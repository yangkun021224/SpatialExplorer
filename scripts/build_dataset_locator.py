#!/usr/bin/env python3
"""Build dataset-level file locators for the four benchmark packages.

This layer connects the execution manifest to concrete files:
- matrix/count file
- coordinate or spatial metadata file
- image file, when present
- GT/annotation candidate file or H5AD obs columns

It is intentionally a derived planning artifact. It does not move data,
modify loaders, change agent/tool code, or decide final metric comparability.
"""

from __future__ import annotations

import csv
import importlib.util
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import h5py
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "derived" / "_audits" / "dataset_locator"

MANIFEST = ROOT / "data" / "derived" / "_audits" / "execution_manifest" / "dataset_manifest.csv"
REPRESENTATIVES = ROOT / "data" / "derived" / "_audits" / "execution_manifest" / "representative_run_plan.csv"
UNPACKED_REPORTS = ROOT / "data" / "derived" / "unpacked_benchmarks" / "_reports"
ARCHIVE_MANIFEST = UNPACKED_REPORTS / "archive_extraction_manifest.csv"
FILE_INDEX = UNPACKED_REPORTS / "file_index.csv"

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

TABULAR_EXTS = {".csv", ".tsv", ".txt", ".xlsx", ".mtx", ".gz"}
HDF5_EXTS = {".h5ad", ".h5", ".hdf5"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}


def rel(path: Path | str) -> str:
    p = Path(path)
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


def text(value: Any) -> str:
    if pd.isna(value):
        return ""
    return str(value)


def load_nar2025_blocked_rows() -> set[str]:
    """Load the policy-defined blocked NAR2025 DLPFC slices."""
    policy_path = ROOT / "src" / "spatial_explorer" / "nar2025_policy.py"
    spec = importlib.util.spec_from_file_location("_nar2025_policy_locator", policy_path)
    if spec is None or spec.loader is None:
        return {"151670", "151672"}
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    policy_fn = getattr(module, "nar2025_policy_map", None)
    if policy_fn is None:
        return {"151670", "151672"}
    policy = policy_fn()
    return {
        str(dataset_raw)
        for dataset_raw, policy_row in dict(policy).items()
        if text(policy_row.get("registry_status")) == "blocked_source_or_matrix"
    }


def norm_path(value: str) -> str:
    return value.replace("\\", "/")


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


def clean_path(path: Path) -> bool:
    parts = path.parts
    name = path.name
    return "__MACOSX" not in parts and not name.startswith("._") and name != ".DS_Store"


def path_rank(path: Path) -> tuple[int, int, int, str]:
    s = rel(path).casefold()
    copy_penalty = 1 if "副本" in s or "copy" in s else 0  # "副本" = "copy" in Chinese; matches duplicate filenames
    raw_penalty = 1 if "raw_feature" in s else 0
    return copy_penalty, raw_penalty, len(s), s


def unique_sorted(paths: Iterable[Path]) -> list[Path]:
    seen: set[str] = set()
    out: list[Path] = []
    for path in sorted(paths, key=path_rank):
        key = rel(path)
        if key in seen or not clean_path(path):
            continue
        seen.add(key)
        out.append(path)
    return out


def contains(path: Path, *tokens: str) -> bool:
    s = rel(path).casefold()
    return all(token.casefold() in s for token in tokens if token)


def pick(
    paths: Iterable[Path],
    *,
    name: str | None = None,
    suffix: str | None = None,
    tokens: Iterable[str] = (),
    exclude_tokens: Iterable[str] = (),
) -> Path | None:
    candidates: list[Path] = []
    for path in paths:
        if name and path.name != name:
            continue
        if suffix and not path.name.casefold().endswith(suffix.casefold()):
            continue
        if not contains(path, *tokens):
            continue
        if any(tok.casefold() in rel(path).casefold() for tok in exclude_tokens):
            continue
        candidates.append(path)
    return unique_sorted(candidates)[0] if candidates else None


def pick_any_name(paths: Iterable[Path], names: Iterable[str], *, tokens: Iterable[str] = ()) -> Path | None:
    for name in names:
        hit = pick(paths, name=name, tokens=tokens)
        if hit:
            return hit
    return None


def pick_image(paths: Iterable[Path], *, sample: str = "") -> Path | None:
    if sample:
        for name in [
            f"{sample}_annotated.png",
            f"{sample}_tissue_hires_image.png",
            f"{sample}_tissue_lowres_image.png",
            f"{sample}_full_image.tif",
        ]:
            hit = pick(paths, name=name)
            if hit:
                return hit
        if len(sample) >= 2:
            fallback = f"{sample[0]}1_annotated.png"
            hit = pick(paths, name=fallback)
            if hit:
                return hit
    for name in [
        "tissue_hires_image.png",
        "tissue_lowres_image.png",
        "detected_tissue_image.jpg",
        "aligned_fiducials.jpg",
    ]:
        hit = pick(paths, name=name)
        if hit:
            return hit
    images = [p for p in paths if p.suffix.casefold() in IMAGE_EXTS]
    return unique_sorted(images)[0] if images else None


def join_paths(paths: Iterable[Path], limit: int = 30) -> str:
    items = [rel(p) for p in unique_sorted(paths)]
    if len(items) > limit:
        shown = items[:limit]
        shown.append(f"...({len(items) - limit} more)")
        items = shown
    return ";".join(items)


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


def hdf5_schema(path: Path) -> dict[str, Any]:
    row: dict[str, Any] = {
        "schema_status": "",
        "n_obs": "",
        "n_vars": "",
        "x_encoding": "",
        "obs_column_count": "",
        "obs_columns_preview": "",
        "obsm_keys": "",
        "spatial_present": False,
        "likely_gt_columns": "",
        "schema_note": "",
    }
    if path.suffix.casefold() not in HDF5_EXTS:
        return row
    row["schema_status"] = "ok"
    try:
        with h5py.File(path, "r") as h5:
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
                row["likely_gt_columns"] = ";".join(sorted(map(str, gt_cols)))
            if "obsm" in h5 and hasattr(h5["obsm"], "keys"):
                _, preview = preview_keys(h5["obsm"].keys())
                row["obsm_keys"] = preview
                row["spatial_present"] = "spatial" in h5["obsm"].keys()
            if "matrix" in h5 and hasattr(h5["matrix"], "keys"):
                row["schema_note"] = "10x_feature_barcode_matrix"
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


def base_record(row: pd.Series, archive_row: pd.Series | None, paths: list[Path]) -> dict[str, Any]:
    resolved_root = ""
    resolved_kind = ""
    if archive_row is not None:
        resolved_root = text(archive_row["target_dir"])
        resolved_kind = "extracted_archive_dir"
    else:
        current = ROOT / text(row["current_data_path"])
        resolved_root = rel(current)
        resolved_kind = "source_file" if current.is_file() else "source_dir"
    return {
        "canonical_dataset_id": text(row["canonical_dataset_id"]),
        "benchmark": text(row["benchmark"]),
        "dataset_raw": text(row["dataset_raw"]),
        "dataset_key": text(row["dataset_key"]),
        "comparison_key": text(row["comparison_key"]),
        "platform_family": text(row["platform_family"]),
        "slice_mode": text(row["slice_mode"]),
        "role": text(row["role"]),
        "task_family": text(row["task_family"]),
        "join_scope": text(row["join_scope"]),
        "priority_band": text(row["priority_band"]),
        "formal_use": text(row["formal_use"]),
        "evidence_tier": text(row["evidence_tier"]),
        "current_data_path": text(row["current_data_path"]),
        "current_data_path_kind": text(row["current_data_path_kind"]),
        "current_data_path_exists": (ROOT / text(row["current_data_path"])).exists(),
        "source_archive_path": text(archive_row["source_archive_path"]) if archive_row is not None else "",
        "archive_id": text(archive_row["archive_id"]) if archive_row is not None else "",
        "resolved_root": resolved_root,
        "resolved_root_kind": resolved_kind,
        "resolved_root_exists": (ROOT / resolved_root).exists(),
        "locator_strategy": "",
        "match_confidence": "",
        "sample_selector": "",
        "adapter_family": "",
        "data_format_family": "",
        "primary_matrix_path": "",
        "primary_matrix_exists": False,
        "alternate_matrix_paths": "",
        "coordinate_path": "",
        "coordinate_exists": False,
        "coordinate_source": "",
        "metadata_path": "",
        "metadata_exists": False,
        "gt_candidate_path": "",
        "gt_candidate_exists": False,
        "gt_candidate_source": "",
        "image_path": "",
        "image_exists": False,
        "benchmark_metric_path": "",
        "benchmark_metric_exists": False,
        "supporting_paths": "",
        "scope_file_count": len(paths),
        "scope_h5ad_count": sum(1 for p in paths if p.suffix.casefold() == ".h5ad"),
        "scope_h5_count": sum(1 for p in paths if p.suffix.casefold() in {".h5", ".hdf5"}),
        "scope_tabular_count": sum(1 for p in paths if p.suffix.casefold() in TABULAR_EXTS),
        "scope_image_count": sum(1 for p in paths if p.suffix.casefold() in IMAGE_EXTS),
        "schema_status": "",
        "n_obs": "",
        "n_vars": "",
        "x_encoding": "",
        "obs_column_count": "",
        "obs_columns_preview": "",
        "obsm_keys": "",
        "spatial_present": False,
        "likely_gt_columns": "",
        "schema_note": "",
        "locator_status": "",
        "block_reason": "",
        "note": "",
    }


def set_path(rec: dict[str, Any], field: str, path: Path | None) -> None:
    if path is None:
        return
    rec[field] = rel(path)
    exists_field = field.replace("_path", "_exists")
    if exists_field in rec:
        rec[exists_field] = path.exists()


def set_scope_stats(rec: dict[str, Any], scope: list[Path]) -> None:
    rec["scope_file_count"] = len(scope)
    rec["scope_h5ad_count"] = sum(1 for p in scope if p.suffix.casefold() == ".h5ad")
    rec["scope_h5_count"] = sum(1 for p in scope if p.suffix.casefold() in {".h5", ".hdf5"})
    rec["scope_tabular_count"] = sum(1 for p in scope if p.suffix.casefold() in TABULAR_EXTS)
    rec["scope_image_count"] = sum(1 for p in scope if p.suffix.casefold() in IMAGE_EXTS)


def apply_schema_and_status(rec: dict[str, Any]) -> None:
    primary = text(rec["primary_matrix_path"])
    if not primary:
        rec["locator_status"] = "blocked_missing_primary"
        rec["block_reason"] = "No primary matrix/count file was selected."
        return

    path = ROOT / primary
    schema = hdf5_schema(path)
    rec.update(schema)

    if schema["schema_status"].startswith("failed:"):
        rec["locator_status"] = "blocked_schema_failed"
        rec["block_reason"] = schema["schema_status"]
        if "truncated file" in schema["schema_status"]:
            rec["locator_status"] = "blocked_corrupt_source"
        return

    if rec["dataset_raw"] == "TNBC" and rec["benchmark"] == "iSTBench":
        rec["locator_status"] = "slice_representation_only"
        rec["note"] = (rec["note"] + " " if rec["note"] else "") + "TNBC is isolated from clustering/integration formal runs."
        return

    if rec["role"] == "legacy_or_auxiliary" or rec["formal_use"] == "auxiliary":
        rec["locator_status"] = "auxiliary_schema_probe_only"
        return

    if path.suffix.casefold() in HDF5_EXTS:
        rec["locator_status"] = "ready_for_adapter_probe"
    else:
        rec["locator_status"] = "needs_tabular_adapter_probe"


def locate_sdmbench(row: pd.Series, rec: dict[str, Any], paths: list[Path]) -> None:
    raw = text(row["dataset_raw"])
    rec["locator_strategy"] = "sdmbench_name_match"
    rec["match_confidence"] = "exact"

    if text(row["current_data_path_kind"]) == "direct_h5ad":
        primary = ROOT / text(row["current_data_path"])
        rec["adapter_family"] = "h5ad_direct"
        rec["data_format_family"] = "h5ad"
        rec["coordinate_source"] = "h5ad_obsm_or_obs"
        rec["gt_candidate_source"] = "h5ad_obs_columns"
        set_path(rec, "primary_matrix_path", primary)
        return

    if re.fullmatch(r"\d{6}", raw):
        primary = pick(paths, name=f"{raw}.h5ad")
        rec["adapter_family"] = "sdmbench_h5ad_single_slice"
        rec["data_format_family"] = "h5ad"
    elif raw.startswith("Slice_"):
        primary = pick(paths, name=f"{raw}_removed.h5ad")
        rec["adapter_family"] = "sdmbench_h5ad_single_slice"
        rec["data_format_family"] = "h5ad"
    elif raw.startswith("MERFISH_") or raw.startswith("global_z") or raw.startswith("201804"):
        primary = pick(paths, name=f"{raw}.h5ad")
        rec["adapter_family"] = "sdmbench_h5ad_single_slice"
        rec["data_format_family"] = "h5ad"
    elif raw == "mouse_VISp":
        primary = pick(paths, suffix=".csv")
        rec["adapter_family"] = "sdmbench_seqfish_csv_pending"
        rec["data_format_family"] = "single_csv"
        rec["match_confidence"] = "family_archive_only"
        rec["note"] = "Auxiliary CSV package; requires schema-specific parser before formal use."
    else:
        primary = None
        rec["match_confidence"] = "missing_rule"

    rec["coordinate_source"] = "h5ad_obsm_or_obs" if rec["data_format_family"] == "h5ad" else "tabular_columns_pending"
    rec["gt_candidate_source"] = "h5ad_obs_columns" if rec["data_format_family"] == "h5ad" else "tabular_columns_pending"
    set_path(rec, "primary_matrix_path", primary)


def benchmarkst_sample_for_raw(raw: str) -> str:
    if raw.startswith("HER2BT"):
        return raw.replace("HER2BT", "", 1)
    return raw


def locate_benchmarkst(row: pd.Series, rec: dict[str, Any], paths: list[Path]) -> None:
    raw = text(row["dataset_raw"])
    rec["locator_strategy"] = "benchmarkst_family_rule"
    rec["match_confidence"] = "exact"

    if raw.startswith("DLPFC"):
        sid = raw.replace("DLPFC", "", 1)
        scope = [p for p in paths if contains(p, f"/{sid}/")]
        set_scope_stats(rec, scope)
        primary = pick_any_name(scope, [f"{sid}_filtered_feature_bc_matrix.h5", "filtered_feature_bc_matrix.h5"])
        coord = pick(scope, name="tissue_positions_list.csv", tokens=["spatial"])
        gt = pick(scope, name="tissue_positions_list_GTs.txt", tokens=["gt"])
        image = pick_image(scope, sample=sid)
        rec["sample_selector"] = sid
        rec["adapter_family"] = "visium_10x_h5_spatial_dir"
        rec["data_format_family"] = "10x_h5_plus_spatial"
        rec["coordinate_source"] = "spatial/tissue_positions_list.csv"
        rec["gt_candidate_source"] = "gt/tissue_positions_list_GTs.txt"
        set_path(rec, "primary_matrix_path", primary)
        set_path(rec, "coordinate_path", coord)
        set_path(rec, "gt_candidate_path", gt)
        set_path(rec, "image_path", image)
        return

    if raw == "HBCA1":
        scope = [p for p in paths if contains(p, "/section1/")]
        set_scope_stats(rec, scope)
        primary = pick(scope, name="section1_filtered_feature_bc_matrix.h5")
        coord = pick(scope, name="tissue_positions_list.csv", tokens=["spatial"])
        gt = pick(scope, name="gold_metadata.tsv", tokens=["gt"]) or pick(scope, name="tissue_positions_list_GTs.txt", tokens=["gt"])
        image = pick_image(scope, sample="section1")
        rec["sample_selector"] = "section1"
        rec["adapter_family"] = "visium_10x_h5_spatial_dir"
        rec["data_format_family"] = "10x_h5_plus_spatial"
        rec["coordinate_source"] = "spatial/tissue_positions_list.csv"
        rec["gt_candidate_source"] = "section1/gt"
        rec["supporting_paths"] = join_paths([p for p in scope if contains(p, "/gt/")])
        set_path(rec, "primary_matrix_path", primary)
        set_path(rec, "coordinate_path", coord)
        set_path(rec, "gt_candidate_path", gt)
        set_path(rec, "image_path", image)
        return

    if raw.startswith("HER2BT"):
        sample = benchmarkst_sample_for_raw(raw)
        primary = pick(paths, name=f"{sample}.tsv", tokens=["ST-cnts"])
        coord = pick(paths, name=f"{sample}_selection.tsv", tokens=["ST-spotfiles"])
        gt = pick(paths, name=f"{sample}_labeled_coordinates.tsv", tokens=["ST-pat", "lbl"])
        image = pick_image(paths, sample=sample)
        scope = [p for p in paths if f"/{sample}" in rel(p) or f"{sample}_" in p.name]
        set_scope_stats(rec, scope)
        rec["sample_selector"] = sample
        rec["adapter_family"] = "her2st_tsv_counts_spotfile"
        rec["data_format_family"] = "tsv_counts_plus_spotfile"
        rec["coordinate_source"] = "ST-spotfiles selection TSV"
        rec["gt_candidate_source"] = "ST-pat/lbl labeled coordinates"
        set_path(rec, "primary_matrix_path", primary)
        set_path(rec, "coordinate_path", coord)
        set_path(rec, "gt_candidate_path", gt)
        set_path(rec, "image_path", image)
        return

    if raw == "MB2SA":
        scope = [p for p in paths if contains(p, "/mMAMP/MA/")]
        set_scope_stats(rec, scope)
        primary = pick(scope, name="MA_filtered_feature_bc_matrix.h5") or pick(scope, name="MA1.h5ad")
        coord = pick(scope, name="tissue_positions_list.csv", tokens=["spatial"]) or pick(scope, name="MA1_bead_locations.csv")
        gt = pick(scope, name="tissue_positions_list_GTs.txt", tokens=["gt"]) or pick(scope, name="metadata.tsv")
        image = pick_image(scope, sample="MA")
        alt = [p for p in scope if p.name in {"MA1.h5ad", "MA1.digital_expression.txt", "MA1_bead_locations.csv"}]
        rec["sample_selector"] = "MA"
        rec["adapter_family"] = "visium_10x_h5_spatial_dir"
        rec["data_format_family"] = "10x_h5_plus_spatial"
        rec["coordinate_source"] = "spatial/tissue_positions_list.csv"
        rec["gt_candidate_source"] = "MA/gt or metadata.tsv"
        rec["alternate_matrix_paths"] = join_paths(alt)
        rec["note"] = "Metric row is MB2SA; MP files are present in the archive but not selected here."
        set_path(rec, "primary_matrix_path", primary)
        set_path(rec, "coordinate_path", coord)
        set_path(rec, "gt_candidate_path", gt)
        set_path(rec, "image_path", image)
        return

    if raw.startswith("Embryo_"):
        embryo = raw.replace("Embryo_", "", 1)
        primary = pick(paths, name=f"{embryo}_E1S1.h5ad")
        rec["sample_selector"] = f"{embryo}_E1S1"
        rec["adapter_family"] = "h5ad_direct"
        rec["data_format_family"] = "h5ad"
        rec["coordinate_source"] = "h5ad_obsm_or_obs"
        rec["gt_candidate_source"] = "h5ad_obs_columns"
        rec["note"] = "Known BenchmarkST MOSTA Embryo package is truncated; schema validation should block formal runs."
        set_path(rec, "primary_matrix_path", primary)
        return

    if raw.startswith("MHypo_"):
        suffix = raw.replace("MHypo_", "", 1)
        primary = pick(paths, name="MERFISH_Animal1_cnts.xlsx") or pick(paths, name="merfish_expression.csv")
        coord = pick(paths, name="MERFISH_Animal1_info.xlsx") or pick(paths, name="merfish_spatial.xlsx")
        meta = pick(paths, name="MERFISH_Animal1_info.xlsx")
        rec["sample_selector"] = suffix
        rec["adapter_family"] = "merfish_hypothalamus_tabular"
        rec["data_format_family"] = "xlsx_sheet_pair"
        rec["coordinate_source"] = "MERFISH_Animal1_info.xlsx sheet"
        rec["gt_candidate_source"] = "MERFISH_Animal1_info.xlsx last column"
        rec["supporting_paths"] = join_paths([
            p for p in paths
            if "mHypothalamus" in rel(p)
            and p.suffix.casefold() in {".csv", ".xlsx"}
        ])
        rec["note"] = "Formal adapter uses MERFISH_Animal1_cnts.xlsx + MERFISH_Animal1_info.xlsx sheet pairing; merfish_expression.csv and merfish_spatial.xlsx remain auxiliary references."
        set_path(rec, "primary_matrix_path", primary)
        set_path(rec, "coordinate_path", coord)
        set_path(rec, "metadata_path", meta)
        set_path(rec, "gt_candidate_path", meta)
        return

    if raw.startswith("MPFC"):
        selector = {
            "MPFC1": "20180417_BZ5_control",
            "MPFC2": "20180419_BZ9_control",
            "MPFC3": "20180424_BZ14_control",
        }.get(raw, raw)
        primary = pick(paths, name="starmap_mpfc_starmap_cnts.xlsx")
        meta = pick(paths, name="starmap_mpfc_starmap_info.xlsx")
        rec["sample_selector"] = selector
        rec["adapter_family"] = "starmap_mpfc_xlsx_multi_sample"
        rec["data_format_family"] = "xlsx_multi_sample"
        rec["coordinate_source"] = "starmap_mpfc_starmap_info.xlsx"
        rec["gt_candidate_source"] = "starmap_mpfc_starmap_info.xlsx"
        set_path(rec, "primary_matrix_path", primary)
        set_path(rec, "metadata_path", meta)
        set_path(rec, "coordinate_path", meta)
        set_path(rec, "gt_candidate_path", meta)
        return

    if raw == "MVC":
        primary = pick(paths, name="STARmap_20180505_BY3_1k.h5ad")
        gt = pick(paths, name="Annotation_STARmap_20180505_BY3_1k.txt")
        rec["sample_selector"] = "STARmap_20180505_BY3_1k"
        rec["adapter_family"] = "h5ad_with_external_gt"
        rec["data_format_family"] = "h5ad"
        rec["coordinate_source"] = "h5ad_obsm_or_obs"
        rec["gt_candidate_source"] = "gt annotation text"
        set_path(rec, "primary_matrix_path", primary)
        set_path(rec, "gt_candidate_path", gt)
        return

    rec["match_confidence"] = "missing_rule"


def locate_nar2025(row: pd.Series, rec: dict[str, Any], paths: list[Path]) -> None:
    raw = text(row["dataset_raw"])
    rec["locator_strategy"] = "nar2025_abbreviation_map"
    rec["match_confidence"] = "exact"
    rec["note"] = "Target metrics are figure_verified even when raw data files are present."

    if re.fullmatch(r"\d{6}", raw):
        scope = [p for p in paths if contains(p, f"/DLPFC/{raw}/")]
        set_scope_stats(rec, scope)
        primary = pick_any_name(scope, ["filtered_feature_bc_matrix.h5", f"{raw}_filtered_feature_bc_matrix.h5"])
        coord = pick(scope, name="tissue_positions_list.csv", tokens=["spatial"])
        meta = pick(scope, name="metadata.tsv")
        image = pick_image(scope, sample=raw)
        rec["sample_selector"] = raw
        rec["adapter_family"] = "visium_10x_h5_spatial_dir"
        rec["data_format_family"] = "10x_h5_plus_spatial"
        rec["coordinate_source"] = "spatial/tissue_positions_list.csv"
        rec["gt_candidate_source"] = "metadata.tsv"
        if primary is None:
            rec["adapter_family"] = "visium_10x_h5_spatial_dir_missing_count"
            rec["data_format_family"] = "10x_metadata_only"
            rec["note"] = "Extracted package has metadata and spatial files, but no count matrix for this DLPFC row."
        set_path(rec, "primary_matrix_path", primary)
        set_path(rec, "coordinate_path", coord)
        set_path(rec, "metadata_path", meta)
        set_path(rec, "gt_candidate_path", meta)
        set_path(rec, "image_path", image)
        return

    if raw == "10X_BC":
        scope = [p for p in paths if contains(p, "Breast_cancer")]
        set_scope_stats(rec, scope)
        primary = pick(scope, name="filtered_feature_bc_matrix.h5")
        coord = pick(scope, name="tissue_positions_list.csv", tokens=["spatial"])
        meta = pick(scope, name="metadata.tsv")
        image = pick_image(scope)
        rec["sample_selector"] = "Breast_cancer"
        rec["adapter_family"] = "visium_10x_h5_spatial_dir"
        rec["data_format_family"] = "10x_h5_plus_spatial"
        rec["coordinate_source"] = "spatial/tissue_positions_list.csv"
        rec["gt_candidate_source"] = "metadata.tsv"
        set_path(rec, "primary_matrix_path", primary)
        set_path(rec, "coordinate_path", coord)
        set_path(rec, "metadata_path", meta)
        set_path(rec, "gt_candidate_path", meta)
        set_path(rec, "image_path", image)
        return

    if raw == "10X_MB":
        primary = pick(paths, name="MouseBrain_15_squipy.h5ad")
        rec["sample_selector"] = "MouseBrain_15_squipy"
        rec["adapter_family"] = "h5ad_direct"
        rec["data_format_family"] = "h5ad"
        rec["coordinate_source"] = "h5ad_obsm_or_obs"
        rec["gt_candidate_source"] = "h5ad_obs_columns"
        set_path(rec, "primary_matrix_path", primary)
        return

    h5ad_map = {
        "STARmap_AD": "STARmap_AD.h5ad",
        "STARmap_BZ5": "STARmap_BZ5.h5ad",
        "STARmap_MPC": "STARmap_1207_1020.h5ad",
        "STARmap_MVC": "STARmap_cortex.h5ad",
        "ST_Hip_1": "ST_Hippocampus_1.h5ad",
        "ST_Hip_2": "ST_Hippocampus_2.h5ad",
        "ST_PDAC_A": "ST_PDAC_A.h5ad",
        "Stereo_AB": "Stereo_AB.h5ad",
        "Stereo_DPI": "Stereo_DPI.h5ad",
        "Stereo_MB": "Stereo_mouse_brain.h5ad",
        "SeqFish_embro_1": "SeqFish_small.h5ad",
        "SeqFish_embro_2": "SeqFish_big.h5ad",
        "SeqFish_plus_cortex": "SeqFish_plus_cortex_louvain.h5ad",
        "Slide-seqV2_MKD": "SlideV2_mouse_kidney_diabetes.h5ad",
        "Slide-seqV2_MKN": "SlideV2_mouse_kidney_normal.h5ad",
        "Slide-seqV2_embryo": "SlideV2_mouse_embryo_E8.5.h5ad",
    }
    primary = pick(paths, name=h5ad_map.get(raw, ""))
    rec["sample_selector"] = h5ad_map.get(raw, "").replace(".h5ad", "")
    rec["adapter_family"] = "h5ad_direct"
    rec["data_format_family"] = "h5ad"
    rec["coordinate_source"] = "h5ad_obsm_or_obs"
    rec["gt_candidate_source"] = "h5ad_obs_columns"
    if raw == "SeqFish_plus_cortex":
        alt = [p for p in paths if "SeqFish_plus" in rel(p) and p.suffix.casefold() == ".h5ad"]
        rec["alternate_matrix_paths"] = join_paths(alt)
    set_path(rec, "primary_matrix_path", primary)
    if primary is None:
        rec["match_confidence"] = "missing_rule"


def locate_istbench(row: pd.Series, rec: dict[str, Any], paths: list[Path]) -> None:
    root = ROOT / text(row["current_data_path"])
    rec["locator_strategy"] = "istbench_combined_h5ad"
    rec["match_confidence"] = "exact"
    primary = root / "sample_all_data" / "Slices_combind_data.h5ad"
    if not primary.exists():
        primary = pick(paths, name="Slices_combind_data.h5ad")

    sample_files = [
        p
        for p in paths
        if p.suffix.casefold() == ".h5ad"
        and (contains(p, "/sample_data/") or contains(p, "/sample_data_rotate/") or contains(p, "/original_data/") or contains(p, "/original_sample_data/"))
    ]
    metric = root / "IntergrationRe" / "Metric" / "model_metric.csv"
    rec["sample_selector"] = text(row["dataset_raw"])
    rec["adapter_family"] = "istbench_combined_h5ad_multislice"
    rec["data_format_family"] = "combined_h5ad_plus_slice_h5ads"
    rec["coordinate_source"] = "h5ad_obsm_spatial"
    rec["gt_candidate_source"] = "h5ad_obs_columns"
    rec["alternate_matrix_paths"] = join_paths(sample_files)
    rec["note"] = "Multi-slice benchmark axis; do not map to single-slice DLPFC IDs."
    if text(row["dataset_raw"]) == "TNBC":
        rec["adapter_family"] = "istbench_tnbc_slice_representation_h5ad"
        rec["note"] = "Slice-representation-only row; not a clustering/integration target."
    set_path(rec, "primary_matrix_path", primary)
    set_path(rec, "benchmark_metric_path", metric if metric.exists() else None)


def paths_for_current(
    row: pd.Series,
    archive_by_source: dict[str, pd.Series],
    file_index: pd.DataFrame,
    dir_cache: dict[str, list[Path]],
) -> tuple[list[Path], pd.Series | None]:
    current = norm_path(text(row["current_data_path"]))
    archive_row = archive_by_source.get(current)
    if archive_row is not None:
        archive_id = text(archive_row["archive_id"])
        rows = file_index[file_index["archive_id"].astype(str) == archive_id]
        paths = [ROOT / norm_path(text(v)) for v in rows["file_path"].tolist()]
        return unique_sorted(paths), archive_row

    path = ROOT / current
    if path.is_file():
        return [path], None
    if path.is_dir():
        key = rel(path)
        if key not in dir_cache:
            dir_cache[key] = unique_sorted(p for p in path.rglob("*") if p.is_file())
        return dir_cache[key], None
    return [], None


def build_locator() -> list[dict[str, Any]]:
    manifest = pd.read_csv(MANIFEST)
    archive_manifest = pd.read_csv(ARCHIVE_MANIFEST)
    file_index = pd.read_csv(FILE_INDEX)

    archive_by_source = {
        norm_path(text(row["source_archive_path"])): row
        for _, row in archive_manifest.iterrows()
    }
    dir_cache: dict[str, list[Path]] = {}
    rows: list[dict[str, Any]] = []

    for _, manifest_row in manifest.iterrows():
        paths, archive_row = paths_for_current(manifest_row, archive_by_source, file_index, dir_cache)
        rec = base_record(manifest_row, archive_row, paths)
        bench = text(manifest_row["benchmark"])
        if bench == "SDMBench":
            locate_sdmbench(manifest_row, rec, paths)
        elif bench == "BenchmarkST":
            locate_benchmarkst(manifest_row, rec, paths)
        elif bench == "NAR2025":
            locate_nar2025(manifest_row, rec, paths)
        elif bench == "iSTBench":
            locate_istbench(manifest_row, rec, paths)
        else:
            rec["match_confidence"] = "unknown_benchmark"
        apply_schema_and_status(rec)
        rows.append(rec)
    return rows


def build_summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    for row in rows:
        key = (
            row["benchmark"],
            row["adapter_family"],
            row["data_format_family"],
            row["locator_status"],
        )
        if key not in grouped:
            grouped[key] = {
                "benchmark": row["benchmark"],
                "adapter_family": row["adapter_family"],
                "data_format_family": row["data_format_family"],
                "locator_status": row["locator_status"],
                "dataset_count": 0,
                "example_datasets": [],
            }
        grouped[key]["dataset_count"] += 1
        if len(grouped[key]["example_datasets"]) < 8:
            grouped[key]["example_datasets"].append(row["dataset_raw"])
    out: list[dict[str, Any]] = []
    for row in grouped.values():
        row["example_datasets"] = ";".join(row["example_datasets"])
        out.append(row)
    return sorted(out, key=lambda r: (r["benchmark"], r["locator_status"], r["adapter_family"]))


def build_representative_locator(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    reps = pd.read_csv(REPRESENTATIVES)
    by_id = {row["canonical_dataset_id"]: row for row in rows}
    out: list[dict[str, Any]] = []
    for _, rep in reps.iterrows():
        key = text(rep["canonical_dataset_id"])
        loc = by_id.get(key, {})
        out.append(
            {
                "representative_id": text(rep["representative_id"]),
                "benchmark": text(rep["benchmark"]),
                "dataset_raw": text(rep["dataset_raw"]),
                "canonical_dataset_id": key,
                "run_scope": text(rep["run_scope"]),
                "reason": text(rep["reason"]),
                "locator_status": loc.get("locator_status", "missing_from_locator"),
                "adapter_family": loc.get("adapter_family", ""),
                "data_format_family": loc.get("data_format_family", ""),
                "primary_matrix_path": loc.get("primary_matrix_path", ""),
                "coordinate_path": loc.get("coordinate_path", ""),
                "gt_candidate_path": loc.get("gt_candidate_path", ""),
                "schema_status": loc.get("schema_status", ""),
                "n_obs": loc.get("n_obs", ""),
                "n_vars": loc.get("n_vars", ""),
                "spatial_present": loc.get("spatial_present", ""),
                "likely_gt_columns": loc.get("likely_gt_columns", ""),
                "block_reason": loc.get("block_reason", ""),
            }
        )
    return out


def validate(rows: list[dict[str, Any]]) -> list[str]:
    messages: list[str] = []
    if len(rows) != 122:
        raise AssertionError(f"locator row count mismatch: {len(rows)} != 122")
    messages.append("Locator row count passed: 122 manifest rows.")

    counts = Counter(row["benchmark"] for row in rows)
    expected = {"SDMBench": 40, "BenchmarkST": 33, "iSTBench": 19, "NAR2025": 30}
    for bench, count in expected.items():
        if counts[bench] != count:
            raise AssertionError(f"{bench} count mismatch: {counts[bench]} != {count}")
    messages.append("Benchmark row counts match the execution manifest.")

    missing = [
        row
        for row in rows
        if not row["primary_matrix_exists"] and not text(row["locator_status"]).startswith("blocked")
    ]
    if missing:
        raise AssertionError("primary matrix missing: " + ";".join(row["canonical_dataset_id"] for row in missing[:20]))
    messages.append("Every non-blocked manifest row has an existing primary matrix/count file or combined data object.")

    blocked = [row for row in rows if row["locator_status"].startswith("blocked")]
    blocked_ids = sorted(row["canonical_dataset_id"] for row in blocked)
    nar_blocked = sorted(load_nar2025_blocked_rows())
    expected_blocked = sorted(
        [
            "BenchmarkST::Embryo_E11.5",
            "BenchmarkST::Embryo_E12.5",
            *[f"NAR2025::{dataset_raw}" for dataset_raw in nar_blocked],
        ]
    )
    if blocked_ids != expected_blocked:
        raise AssertionError(f"unexpected blocked rows: {blocked_ids}")
    messages.append(
        "Blocked rows are isolated to BenchmarkST MOSTA Embryo E11.5/E12.5 truncated H5AD files and NAR2025 DLPFC rows with no count matrix in the extracted package."
    )

    dlpfc = [row for row in rows if row["join_scope"] == "dlpfc_single_slice"]
    if len(dlpfc) != 36:
        raise AssertionError(f"DLPFC locator scope mismatch: {len(dlpfc)} != 36")
    dlpfc_missing = [
        row
        for row in dlpfc
        if not row["primary_matrix_exists"] and not text(row["locator_status"]).startswith("blocked")
    ]
    if dlpfc_missing:
        raise AssertionError("DLPFC locator has missing primary files: " + ";".join(row["canonical_dataset_id"] for row in dlpfc_missing[:20]))
    messages.append("DLPFC single-slice locator scope passed: 36 rows resolve to data files or explicit blocked states.")

    ist_dlpfc = [row for row in rows if row["join_scope"] == "istbench_dlpfc_multislice"]
    if len(ist_dlpfc) != 3:
        raise AssertionError(f"iSTBench DLPFC multi-slice locator mismatch: {len(ist_dlpfc)} != 3")
    if not all(row["data_format_family"] == "combined_h5ad_plus_slice_h5ads" for row in ist_dlpfc):
        raise AssertionError("iSTBench DLPFC rows did not resolve to combined H5AD format")
    messages.append("iSTBench DLPFC multi-slice rows resolve to combined H5AD objects.")

    tnbc = [row for row in rows if row["canonical_dataset_id"] == "iSTBench::TNBC"]
    if len(tnbc) != 1 or tnbc[0]["locator_status"] != "slice_representation_only":
        raise AssertionError("TNBC locator status mismatch")
    messages.append("iSTBench TNBC remains isolated as slice_representation_only.")

    reps = build_representative_locator(rows)
    if len(reps) != 18:
        raise AssertionError("representative locator row count mismatch")
    if any(row["locator_status"] == "missing_from_locator" for row in reps):
        raise AssertionError("representative row missing from locator")
    messages.append("Representative locator coverage passed: 18/18 rows mapped.")

    return messages


def write_readme(rows: list[dict[str, Any]], messages: list[str]) -> None:
    counts = Counter(row["locator_status"] for row in rows)
    lines = [
        "# Dataset Locator",
        "",
        "Generated from the execution manifest plus extracted benchmark file index.",
        "This layer locates data files for adapter planning; it does not change loaders, agents, tools, or original data.",
        "",
        "## Files",
        "",
        "- `dataset_locator.csv`: one row per manifest dataset with primary matrix/count file, coordinate source, image, and GT candidate.",
        "- `schema_readiness_summary.csv`: grouped counts by benchmark, adapter family, data format, and locator status.",
        "- `representative_locator.csv`: the 18 representative plan rows joined to concrete files.",
        "- `validation_report.md`: self-checks for this locator layer.",
        "",
        "## Locator Status Counts",
        "",
    ]
    lines.extend(f"- `{key}`: {counts[key]}" for key in sorted(counts))
    lines += [
        "",
        "## Rules",
        "",
        "- `CrossBenchmark_comparison_map.xlsx` remains frozen; this script does not regenerate it.",
        "- GT candidates are recorded for evaluation only. They must not be used for agent/tool selection.",
        "- iSTBench DLPFC samples remain multi-slice objects and are not mapped to single 6-digit DLPFC slices.",
        "- NAR2025 data files are present, but its target metrics remain `figure_verified`.",
        "- BenchmarkST MOSTA Embryo remains blocked because the extracted H5AD files are truncated.",
        "",
        "## Passed Checks",
        "",
    ]
    lines.extend(f"- {msg}" for msg in messages)
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_validation_report(messages: list[str]) -> None:
    lines = [
        "# Dataset Locator Validation",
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
        "- Run real AnnData/Scanpy adapter probes on the 18 representative locator rows.",
        "- For tabular families (HER2ST, MERFISH Hypothalamus, STARmap MPFC, SDMBench mouse_VISp), inspect columns and row orientation before formal runs.",
        "- Keep BenchmarkST MOSTA Embryo out of formal runs until source files are replaced or independently verified.",
        "- Verify DLPFC GT label policy across SDMBench, BenchmarkST, and NAR2025 before comparing ARI/NMI.",
    ]
    (OUT / "validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    rows = build_locator()
    messages = validate(rows)
    summary = build_summary(rows)
    reps = build_representative_locator(rows)

    write_csv(OUT / "dataset_locator.csv", rows)
    write_csv(OUT / "schema_readiness_summary.csv", summary)
    write_csv(OUT / "representative_locator.csv", reps)
    write_readme(rows, messages)
    write_validation_report(messages)

    print(f"Wrote {rel(OUT / 'dataset_locator.csv')}")
    print(f"Wrote {rel(OUT / 'schema_readiness_summary.csv')}")
    print(f"Wrote {rel(OUT / 'representative_locator.csv')}")
    print(f"Wrote {rel(OUT / 'README.md')}")
    print(f"Wrote {rel(OUT / 'validation_report.md')}")
    for msg in messages:
        print(f"CHECK: {msg}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
