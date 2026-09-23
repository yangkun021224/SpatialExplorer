#!/usr/bin/env python3
"""Build a registry-oriented audit table for the four benchmark lines.

This script is intentionally a planning/audit layer. It joins existing derived
artifacts into a code-facing registry draft, but it does not modify the agent,
loaders, baseline runners, or source datasets.

Inputs:
- data/derived/_audits/execution_manifest/dataset_manifest.csv
- data/derived/_audits/dataset_locator/dataset_locator.csv
- data/derived/_audits/adapter_probe/probe_summary.csv
- data/derived/_audits/crossbenchmark/target_to_beat_summary.csv
- four clean metric workbooks under data/datasets/

Outputs:
- data/derived/_audits/registry_audit/four_benchmark_registry_draft.csv
- data/derived/_audits/registry_audit/registry_status_summary.csv
- data/derived/_audits/registry_audit/workbook_manifest.csv
- data/derived/_audits/registry_audit/registry_gap_report.md
"""

from __future__ import annotations

import csv
import importlib.util
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "derived" / "_audits" / "registry_audit"

MANIFEST = ROOT / "data" / "derived" / "_audits" / "execution_manifest" / "dataset_manifest.csv"
LOCATOR = ROOT / "data" / "derived" / "_audits" / "dataset_locator" / "dataset_locator.csv"
ADAPTER_PROBE = ROOT / "data" / "derived" / "_audits" / "adapter_probe" / "probe_summary.csv"
TARGET_SUMMARY = ROOT / "data" / "derived" / "_audits" / "crossbenchmark" / "target_to_beat_summary.csv"

WORKBOOKS = {
    "SDMBench": ROOT / "data/benchmarks/sdmbench/metrics/SDMBench_ALL_metrics_clean.xlsx",
    "BenchmarkST": ROOT / "data/benchmarks/benchmarkst/metrics/BenchmarkST_ALL_metrics_clean.xlsx",
    "iSTBench": ROOT / "data/benchmarks/istbench/metrics/iSTBench_ALL_metrics_clean.xlsx",
    "NAR2025": ROOT / "data/benchmarks/nar2025/metrics/NAR2025_metrics.xlsx",
    "CrossBenchmark": ROOT / "data/benchmarks/CrossBenchmark_comparison_map.xlsx",
}

RETired_KEYS = {
    "xenium_v1_mouse_brain_section_1",
    "xenium_v1_mouse_brain_section_2",
    "xenium_v1_mouse_brain_section_3",
}


def rel(path: Path | str | None) -> str:
    if path is None:
        return ""
    p = Path(str(path))
    if not str(p):
        return ""
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


def text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except Exception:
        pass
    return str(value)


def bool_text(value: Any) -> bool:
    return text(value).strip().lower() in {"true", "1", "yes", "y"}


def merged_value(row: pd.Series, col: str) -> str:
    """Read a column from a manifest/locator outer merge."""
    return (
        text(row.get(f"{col}_manifest"))
        or text(row.get(f"{col}_locator"))
        or text(row.get(col))
    )


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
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


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(path)
    return pd.read_csv(path, keep_default_na=False)


def load_sdmbench_code_keys() -> dict[str, str]:
    """Return manifest_data_name -> current run_agent dataset key."""
    registry_path = ROOT / "src" / "spatial_explorer" / "sdmbench_registry.py"
    spec = importlib.util.spec_from_file_location("_sdmbench_registry_audit", registry_path)
    if spec is None or spec.loader is None:
        return {}
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    out: dict[str, str] = {}
    for key, value in module.build_sdmbench_datasets().items():
        out[str(value.get("manifest_data_name", ""))] = key
    return out


def load_istbench_code_keys() -> dict[str, str]:
    """Return manifest_data_name -> current iSTBench registry key."""
    registry_path = ROOT / "src" / "spatial_explorer" / "istbench_registry.py"
    spec = importlib.util.spec_from_file_location("_istbench_registry_audit", registry_path)
    if spec is None or spec.loader is None:
        return {}
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    build_fn = getattr(module, "build_istbench_datasets", None)
    if build_fn is None:
        return {}
    out: dict[str, str] = {}
    for key, value in build_fn().items():
        out[str(value.get("dataset_raw", ""))] = key
    return out


def load_nar2025_policy_map() -> dict[str, dict[str, str]]:
    """Load the NAR2025 GT policy without importing the full package."""
    policy_path = ROOT / "src" / "spatial_explorer" / "nar2025_policy.py"
    spec = importlib.util.spec_from_file_location("_nar2025_policy_audit", policy_path)
    if spec is None or spec.loader is None:
        return {}
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    policy_fn = getattr(module, "nar2025_policy_map", None)
    if policy_fn is None:
        return {}
    policy = policy_fn()
    return {
        str(dataset): {str(key): text(value) for key, value in dict(fields).items()}
        for dataset, fields in dict(policy).items()
    }


def workbook_manifest() -> tuple[list[dict[str, Any]], dict[str, bool]]:
    rows: list[dict[str, Any]] = []
    exists_map: dict[str, bool] = {}
    for benchmark, path in WORKBOOKS.items():
        exists = path.exists()
        exists_map[benchmark] = exists
        stat = path.stat() if exists else None
        sheet_names: list[str] = []
        sheet_count = 0
        error = ""
        if exists:
            try:
                xl = pd.ExcelFile(path)
                sheet_names = xl.sheet_names
                sheet_count = len(sheet_names)
            except Exception as exc:  # noqa: BLE001 - audit must not abort on one workbook
                error = f"{type(exc).__name__}: {exc}"
        rows.append(
            {
                "benchmark": benchmark,
                "workbook_path": rel(path),
                "exists": exists,
                "size_bytes": stat.st_size if stat else "",
                "mtime_utc": (
                    datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()
                    if stat
                    else ""
                ),
                "sheet_count": sheet_count,
                "sheet_names": ";".join(sheet_names),
                "read_error": error,
            }
        )
    return rows, exists_map


def canonical_platform(platform_family: str, adapter_family: str) -> str:
    pf = platform_family.strip().lower()
    adapter = adapter_family.strip().lower()
    if adapter == "her2st_tsv_counts_spotfile":
        return "visium"
    mapping = {
        "10x_visium": "visium",
        "spatial_transcriptomics": "visium",
        "visium": "visium",
        "merfish": "merfish",
        "starmap": "starmap",
        "stereo_seq": "stereo_seq",
        "slide_seqv2": "slide_seq",
        "baristaseq": "slide_seq",
        "osmfish": "merfish",
        "seqfish": "seqfish",
        "smi": "smi",
        "mibi_tof": "mibi_tof",
    }
    return mapping.get(pf, pf or "unknown")


def loader_kind(adapter_family: str, data_format_family: str, benchmark: str) -> str:
    adapter = adapter_family.strip()
    fmt = data_format_family.strip()
    if adapter == "her2st_tsv_counts_spotfile":
        return "benchmarkst_her2st"
    if adapter == "merfish_hypothalamus_tabular":
        return "benchmarkst_mhypo"
    if adapter == "starmap_mpfc_xlsx_multi_sample":
        return "benchmarkst_mpfc"
    if adapter == "istbench_combined_h5ad_multislice":
        return "istbench_combined_h5ad"
    if adapter == "istbench_tnbc_slice_representation_h5ad":
        return "istbench_slice_representation_h5ad"
    if fmt == "h5ad" or adapter in {"h5ad_direct", "sdmbench_h5ad_single_slice"}:
        return "direct_h5ad"
    if fmt == "10x_h5_plus_spatial" or adapter == "visium_10x_h5_spatial_dir":
        return "visium_10x_h5_spatial"
    if adapter == "sdmbench_seqfish_csv_pending":
        return "pending_csv_adapter"
    if benchmark == "NAR2025" and fmt == "10x_metadata_only":
        return "blocked_missing_matrix"
    return adapter or fmt or "unknown"


def nar2025_policy_for_row(
    row: pd.Series,
    nar2025_policy: dict[str, dict[str, str]] | None,
) -> dict[str, str]:
    if not nar2025_policy or merged_value(row, "benchmark") != "NAR2025":
        return {}
    return nar2025_policy.get(merged_value(row, "dataset_raw"), {})


def ground_truth_guess(
    row: pd.Series,
    nar2025_policy: dict[str, dict[str, str]] | None = None,
) -> tuple[str, str]:
    policy = nar2025_policy_for_row(row, nar2025_policy)
    if policy:
        return text(policy.get("gt_col")), text(policy.get("gt_source_kind")) or "nar2025_policy"

    likely = [x for x in text(row.get("likely_gt_columns")).split(";") if x]
    preferred = [
        "Region",
        "region",
        "annotation",
        "original_domain",
        "original_clusters",
        "ground_truth",
        "label",
        "tissue",
        "cell_type",
        "celltype",
        "clusters",
    ]
    for cand in preferred:
        if cand in likely:
            return cand, "h5ad_obs"
    adapter = text(row.get("adapter_family"))
    benchmark = merged_value(row, "benchmark")
    dataset_raw = merged_value(row, "dataset_raw")
    if adapter in {
        "her2st_tsv_counts_spotfile",
        "merfish_hypothalamus_tabular",
        "starmap_mpfc_xlsx_multi_sample",
    }:
        return "original_clusters", "loader_injected_from_tabular_gt"
    if adapter == "visium_10x_h5_spatial_dir" and bool_text(row.get("gt_candidate_exists")):
        if benchmark == "BenchmarkST" and dataset_raw.startswith("DLPFC"):
            return "ground_truth_layer", "external_gt_policy_required"
        return "original_clusters", "external_gt_policy_required"
    if bool_text(row.get("gt_candidate_exists")):
        return "external_gt_required", "external_gt_policy_required"
    return "", "missing_gt_policy"


def target_status_normalized(
    benchmark: str,
    target_status: str,
    workbook_exists: bool,
    evidence_tier: str,
) -> str:
    if benchmark == "NAR2025" and workbook_exists:
        return "ari_workbook_present_figure_verified"
    if benchmark == "iSTBench" and workbook_exists:
        return "official_repo_analysis_csv_complete"
    if workbook_exists and target_status:
        return target_status
    if workbook_exists:
        return f"workbook_present_{evidence_tier or 'unknown_evidence'}"
    return target_status or "target_missing"


def status_and_action(
    row: pd.Series,
    probe_status: str,
    registered: bool,
    workbook_exists: bool,
    istbench_ready: bool = False,
    nar2025_policy: dict[str, dict[str, str]] | None = None,
) -> tuple[str, str, str]:
    benchmark = merged_value(row, "benchmark")
    locator_status = text(row.get("locator_status"))
    task_family = merged_value(row, "task_family")
    formal_use = merged_value(row, "formal_use")
    data_exists = (
        bool_text(row.get("current_data_path_exists_manifest"))
        or bool_text(row.get("current_data_path_exists_locator"))
        or bool_text(row.get("current_data_path_exists"))
    )
    primary_exists = bool_text(row.get("primary_matrix_exists"))
    adapter = text(row.get("adapter_family"))
    gt_col, gt_source = ground_truth_guess(row, nar2025_policy)

    if merged_value(row, "dataset_key") in RETired_KEYS:
        return "retired_do_not_register", "none", "Retired dataset key must not re-enter current benchmark registry."
    if locator_status.startswith("blocked") or "corrupt" in locator_status:
        return "blocked_source_or_matrix", "replace_or_exclude_source", text(row.get("block_reason")) or "Blocked by locator."
    if not data_exists:
        return "blocked_missing_data_path", "fix_data_path_before_registry", "current_data_path_exists is false."
    if registered:
        return "already_registered", "keep_and_contract_test", "Already available from current run_agent registry."
    if benchmark == "SDMBench" and formal_use == "auxiliary":
        return "auxiliary_schema_only", "do_not_formalize_until_targets_exist", "SDMBench auxiliary row, not current main matrix."
    if benchmark == "BenchmarkST":
        if adapter in {
            "her2st_tsv_counts_spotfile",
            "merfish_hypothalamus_tabular",
            "starmap_mpfc_xlsx_multi_sample",
        }:
            if probe_status == "ok":
                return "ready_for_registry", "add_benchmarkst_registry_entry", "Tabular adapter probe passed."
            return "needs_adapter_probe", "run_adapter_probe_before_registry", "Tabular family needs a passing adapter probe."
        if primary_exists and gt_col:
            if gt_source == "external_gt_policy_required":
                return "needs_gt_policy", "define_external_gt_injection_before_formal_run", "Matrix exists but GT is external."
            return "ready_for_registry", "add_benchmarkst_registry_entry", "Matrix and GT are locator-ready."
        return "needs_loader_or_gt_policy", "inspect_benchmarkst_entry", "BenchmarkST entry is not yet formalized."
    if benchmark == "iSTBench":
        if task_family == "slice_representation":
            return "slice_representation_only", "defer_until_slice_representation_evaluator", "TNBC is not a first-wave clustering/integration target."
        if istbench_ready:
            return (
                "needs_multislice_evaluator",
                "add_istbench_multislice_evaluator_contract",
                "iSTBench registry contract exists; keep it out of the single-slice runner.",
            )
        return "needs_multislice_registry", "add_istbench_registry_and_loader_contract", "Multi-slice task needs a separate evaluator path."
    if benchmark == "NAR2025":
        if not workbook_exists:
            return "metrics_pending", "normalize_nar2025_targets_first", "NAR2025 target workbook missing."
        policy = nar2025_policy_for_row(row, nar2025_policy)
        policy_status = text(policy.get("registry_status"))
        policy_note = text(policy.get("note"))
        if policy_status == "blocked_source_or_matrix":
            return (
                "blocked_source_or_matrix",
                "replace_or_exclude_source",
                policy_note or text(row.get("block_reason")) or "NAR2025 policy marks this row blocked.",
            )
        if primary_exists:
            if gt_source in {"missing_gt_policy", "external_gt_policy_required"}:
                return (
                    "auxiliary_needs_gt_policy",
                    "define_nar2025_gt_policy_before_registry",
                    f"NAR2025 local matrix is readable but GT policy is {gt_source}.",
                )
            return (
                policy_status or "auxiliary_ready_for_registry",
                "add_nar2025_auxiliary_registry_entry",
                policy_note or "Use as figure_verified auxiliary validation only.",
            )
        return "auxiliary_needs_data_locator_fix", "fix_nar2025_primary_matrix_or_exclude", "NAR2025 is target-ready but local primary matrix is missing."
    return "needs_review", "manual_review", "No benchmark-specific rule matched."


def recommended_wave(
    row: pd.Series,
    registry_status: str,
    nar2025_policy: dict[str, dict[str, str]] | None = None,
) -> str:
    benchmark = merged_value(row, "benchmark")
    priority = merged_value(row, "priority_band")
    dataset_raw = merged_value(row, "dataset_raw")
    if registry_status == "already_registered":
        return "W0_existing_sdmbench"
    if registry_status in {"blocked_source_or_matrix", "blocked_missing_data_path", "retired_do_not_register"}:
        return "blocked"
    if benchmark == "BenchmarkST":
        if dataset_raw.startswith("DLPFC") or dataset_raw in {"HER2BTA1", "MHypo_-0.04", "MPFC1", "MVC", "HBCA1", "MB2SA"}:
            return "W1_benchmarkst_representatives"
        return "W2_benchmarkst_expansion"
    if benchmark == "iSTBench":
        if "dlpfc" in text(row.get("join_scope")).lower():
            return "W2_istbench_dlpfc_multislice"
        if registry_status == "slice_representation_only":
            return "W4_slice_representation"
        return "W3_istbench_multislice"
    if benchmark == "NAR2025":
        policy_wave = text(nar2025_policy_for_row(row, nar2025_policy).get("recommended_wave"))
        if policy_wave:
            return policy_wave
        if priority == "P1_dlpfc_single_slice":
            return "W3_nar2025_dlpfc_auxiliary"
        return "W4_nar2025_auxiliary"
    return "W_review"


def target_blocks_by_benchmark() -> dict[str, str]:
    if not TARGET_SUMMARY.exists():
        return {}
    df = read_csv(TARGET_SUMMARY)
    out: dict[str, list[str]] = {}
    for _, row in df.iterrows():
        benchmark = text(row.get("benchmark"))
        block = text(row.get("block_id"))
        metric = text(row.get("metric"))
        scope = text(row.get("dataset_scope"))
        if not benchmark:
            continue
        out.setdefault(benchmark, []).append(f"{block}:{metric}:{scope}")
    return {k: "; ".join(v) for k, v in out.items()}


def build_registry_draft() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], str]:
    manifest = read_csv(MANIFEST)
    locator = read_csv(LOCATOR)
    probe = read_csv(ADAPTER_PROBE) if ADAPTER_PROBE.exists() else pd.DataFrame()
    workbook_rows, workbook_exists = workbook_manifest()
    sdmbench_keys = load_sdmbench_code_keys()
    istbench_keys = load_istbench_code_keys()
    nar2025_policy = load_nar2025_policy_map()
    target_blocks = target_blocks_by_benchmark()

    probe_key = {
        (text(row.get("benchmark")), text(row.get("adapter_family"))): text(row.get("probe_status"))
        for _, row in probe.iterrows()
    }

    merged = manifest.merge(
        locator,
        on="canonical_dataset_id",
        suffixes=("_manifest", "_locator"),
        how="outer",
    )

    rows: list[dict[str, Any]] = []
    for _, row in merged.iterrows():
        benchmark = text(row.get("benchmark_manifest")) or text(row.get("benchmark_locator"))
        if benchmark not in {"SDMBench", "BenchmarkST", "iSTBench", "NAR2025"}:
            continue
        dataset_raw = text(row.get("dataset_raw_manifest")) or text(row.get("dataset_raw_locator"))
        dataset_key = text(row.get("dataset_key_manifest")) or text(row.get("dataset_key_locator"))
        adapter = text(row.get("adapter_family"))
        platform_family = text(row.get("platform_family_manifest")) or text(row.get("platform_family_locator"))
        code_key = ""
        if benchmark == "SDMBench":
            code_key = sdmbench_keys.get(dataset_raw, "")
        registered = bool(code_key)
        probe_status = probe_key.get((benchmark, adapter), "")
        gt_col, gt_source = ground_truth_guess(row, nar2025_policy)
        policy = nar2025_policy_for_row(row, nar2025_policy)
        evidence_tier = text(row.get("evidence_tier_manifest")) or text(row.get("evidence_tier_locator"))
        original_target_status = text(row.get("target_status"))
        normalized_target_status = target_status_normalized(
            benchmark,
            original_target_status,
            workbook_exists.get(benchmark, False),
            evidence_tier,
        )
        registry_status, recommended_action, status_reason = status_and_action(
            row,
            probe_status,
            registered,
            workbook_exists.get(benchmark, False),
            benchmark == "iSTBench" and dataset_raw in istbench_keys,
            nar2025_policy,
        )

        draft_row = {
            "canonical_dataset_id": text(row.get("canonical_dataset_id")),
            "benchmark": benchmark,
            "dataset_raw": dataset_raw,
            "dataset_key": dataset_key,
            "current_code_key": code_key,
            "registered_in_run_agent": registered,
            "comparison_key": text(row.get("comparison_key_manifest")) or text(row.get("comparison_key_locator")),
            "platform_family": platform_family,
            "canonical_platform": canonical_platform(platform_family, adapter),
            "task_family": text(row.get("task_family_manifest")) or text(row.get("task_family_locator")),
            "slice_mode": text(row.get("slice_mode_manifest")) or text(row.get("slice_mode_locator")),
            "role": text(row.get("role_manifest")) or text(row.get("role_locator")),
            "join_scope": text(row.get("join_scope_manifest")) or text(row.get("join_scope_locator")),
            "priority_band": text(row.get("priority_band_manifest")) or text(row.get("priority_band_locator")),
            "formal_use": text(row.get("formal_use_manifest")) or text(row.get("formal_use_locator")),
            "evidence_tier": evidence_tier,
            "local_status": text(row.get("local_status")),
            "target_status_original": original_target_status,
            "target_status_normalized": normalized_target_status,
            "available_metrics": text(row.get("available_metrics")),
            "target_blocks_to_beat": target_blocks.get(benchmark, ""),
            "workbook_exists": workbook_exists.get(benchmark, False),
            "current_data_path": text(row.get("current_data_path_manifest")) or text(row.get("current_data_path_locator")),
            "current_data_path_kind": text(row.get("current_data_path_kind_manifest")) or text(row.get("current_data_path_kind_locator")),
            "current_data_path_exists": bool_text(row.get("current_data_path_exists_manifest")) or bool_text(row.get("current_data_path_exists_locator")),
            "source_archive_path": text(row.get("source_archive_path")),
            "resolved_root": text(row.get("resolved_root")),
            "locator_status": text(row.get("locator_status")),
            "adapter_family": adapter,
            "loader_kind_guess": loader_kind(adapter, text(row.get("data_format_family")), benchmark),
            "data_format_family": text(row.get("data_format_family")),
            "primary_matrix_path": text(row.get("primary_matrix_path")),
            "primary_matrix_exists": bool_text(row.get("primary_matrix_exists")),
            "coordinate_path": text(row.get("coordinate_path")),
            "coordinate_exists": bool_text(row.get("coordinate_exists")),
            "metadata_path": text(row.get("metadata_path")),
            "metadata_exists": bool_text(row.get("metadata_exists")),
            "gt_candidate_path": text(row.get("gt_candidate_path")),
            "gt_candidate_exists": bool_text(row.get("gt_candidate_exists")),
            "ground_truth_col_guess": gt_col,
            "ground_truth_source_guess": gt_source,
            "ground_truth_policy_status": text(policy.get("registry_status")),
            "ground_truth_policy_wave": text(policy.get("recommended_wave")),
            "ground_truth_policy_note": text(policy.get("note")),
            "schema_status": text(row.get("schema_status")),
            "n_obs": text(row.get("n_obs")),
            "n_vars": text(row.get("n_vars")),
            "obsm_keys": text(row.get("obsm_keys")),
            "spatial_present": bool_text(row.get("spatial_present")),
            "likely_gt_columns": text(row.get("likely_gt_columns")),
            "adapter_probe_status": probe_status,
            "registry_status": registry_status,
            "recommended_action": recommended_action,
            "recommended_wave": recommended_wave(row, registry_status, nar2025_policy),
            "status_reason": status_reason,
            "source_note": text(row.get("note")) or text(row.get("readiness_notes")),
        }
        rows.append(draft_row)

    summary_counter = Counter(
        (
            row["benchmark"],
            row["registry_status"],
            row["recommended_wave"],
        )
        for row in rows
    )
    summary_rows = [
        {
            "benchmark": benchmark,
            "registry_status": status,
            "recommended_wave": wave,
            "dataset_count": count,
        }
        for (benchmark, status, wave), count in sorted(summary_counter.items())
    ]
    return rows, summary_rows, workbook_rows, render_report(rows, summary_rows, workbook_rows)


def render_report(
    rows: list[dict[str, Any]],
    summary_rows: list[dict[str, Any]],
    workbook_rows: list[dict[str, Any]],
) -> str:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    by_benchmark = Counter(row["benchmark"] for row in rows)
    by_status = Counter(row["registry_status"] for row in rows)
    by_wave = Counter(row["recommended_wave"] for row in rows)

    def bullet_counts(counter: Counter[str]) -> list[str]:
        return [f"- `{key}`: {value}" for key, value in sorted(counter.items())]

    blocked = [
        row for row in rows
        if row["registry_status"].startswith("blocked")
        or row["registry_status"] in {"retired_do_not_register", "needs_gt_policy"}
    ]
    ready = [
        row for row in rows
        if row["registry_status"] in {
            "already_registered",
            "ready_for_registry",
            "auxiliary_ready_for_registry",
            "needs_multislice_registry",
            "needs_multislice_evaluator",
        }
    ]

    lines = [
        "# Four-Benchmark Registry Audit",
        "",
        f"Generated at: `{now}`",
        "",
        "## Scope",
        "",
        "This is a derived planning artifact. It does not modify core loaders, "
        "agent behavior, baseline runners, or raw benchmark data.",
        "",
        "## Input Workbooks",
        "",
        "| Benchmark | Exists | Sheet count | Path |",
        "|---|---:|---:|---|",
    ]
    for row in workbook_rows:
        lines.append(
            f"| {row['benchmark']} | {row['exists']} | {row['sheet_count']} | `{row['workbook_path']}` |"
        )

    lines.extend([
        "",
        "## Dataset Counts",
        "",
        *bullet_counts(by_benchmark),
        "",
        "## Registry Status Counts",
        "",
        *bullet_counts(by_status),
        "",
        "## Recommended Waves",
        "",
        *bullet_counts(by_wave),
        "",
        "## High-Signal Interpretation",
        "",
        "- `SDMBench` main rows are already represented by the current code registry; keep them as the execution template.",
        "- `BenchmarkST` has both direct/Visium-like rows and tabular rows. The tabular representative probes passed, but external-GT policy still needs care for Visium-like rows.",
        "- `iSTBench` should stay on a separate multi-slice registry/evaluator path and must not be folded into the single-slice runner.",
        "- `NAR2025` should remain auxiliary and figure-verified; it needs code registry entries only for locally readable datasets.",
        "- Blocked/corrupt rows must stay blocked until source files are replaced or a strict exclusion decision is documented.",
        "",
        "## Ready Or Near-Ready Rows",
        "",
        "| Benchmark | Status | Count |",
        "|---|---|---:|",
    ])
    ready_counter = Counter((row["benchmark"], row["registry_status"]) for row in ready)
    for (benchmark, status), count in sorted(ready_counter.items()):
        lines.append(f"| {benchmark} | {status} | {count} |")

    lines.extend([
        "",
        "## Blockers / Policy Gaps",
        "",
        "| Dataset | Status | Action | Reason |",
        "|---|---|---|---|",
    ])
    for row in blocked[:80]:
        lines.append(
            f"| `{row['canonical_dataset_id']}` | {row['registry_status']} | "
            f"{row['recommended_action']} | {row['status_reason']} |"
        )
    if len(blocked) > 80:
        lines.append(f"| ... | ... | ... | {len(blocked) - 80} more rows omitted |")

    lines.extend([
        "",
        "## Output Files",
        "",
        "- `data/derived/_audits/registry_audit/four_benchmark_registry_draft.csv`",
        "- `data/derived/_audits/registry_audit/registry_status_summary.csv`",
        "- `data/derived/_audits/registry_audit/workbook_manifest.csv`",
    ])
    return "\n".join(lines) + "\n"


def main() -> None:
    rows, summary_rows, workbook_rows, report = build_registry_draft()
    OUT.mkdir(parents=True, exist_ok=True)
    write_csv(OUT / "four_benchmark_registry_draft.csv", rows)
    write_csv(OUT / "registry_status_summary.csv", summary_rows)
    write_csv(OUT / "workbook_manifest.csv", workbook_rows)
    (OUT / "registry_gap_report.md").write_text(report, encoding="utf-8")
    print(f"wrote {len(rows)} registry draft rows to {rel(OUT / 'four_benchmark_registry_draft.csv')}")
    print(f"wrote {len(summary_rows)} summary rows to {rel(OUT / 'registry_status_summary.csv')}")


if __name__ == "__main__":
    main()
