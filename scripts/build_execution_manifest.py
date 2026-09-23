#!/usr/bin/env python3
"""Build the execution manifest used for dataset adaptation planning.

Inputs:
- data/derived/_audits/benchmark_index/dataset_index.csv
- docs/validation_audits/dataset_readiness_matrix_20260531.csv

Outputs are deliberately derived planning tables. They do not move data,
extract archives, modify loaders, or alter agent/tool behavior.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
INDEX_DIR = ROOT / "data" / "derived" / "_audits" / "benchmark_index"
OUT = ROOT / "data" / "derived" / "_audits" / "execution_manifest"
READINESS = ROOT / "docs" / "validation_audits" / "dataset_readiness_matrix_20260531.csv"


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def text(value: Any) -> str:
    if pd.isna(value):
        return ""
    return str(value)


def lookup_key(value: Any) -> str:
    return re.sub(r"\s+", "", text(value)).casefold()


def slug(value: Any) -> str:
    s = text(value).strip().casefold()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    return s.strip("_") or "unknown"


def readiness_benchmark(label: str) -> str:
    if "SDMBench" in label:
        return "SDMBench"
    if "BenchmarkST" in label or "Hu2024" in label:
        return "BenchmarkST"
    if "iSTBench" in label:
        return "iSTBench"
    if "NAR2025" in label:
        return "NAR2025"
    return label


def benchmarkst_readiness_family(dataset_raw: str) -> str:
    if dataset_raw.startswith("DLPFC"):
        return "DLPFC"
    if dataset_raw == "HBCA1":
        return "HBCA1"
    if dataset_raw.startswith("MB2"):
        return "MB2SA&P"
    if dataset_raw.startswith("HER2BT"):
        return "HER2BT"
    if dataset_raw.startswith("Embryo"):
        return "Embryo"
    if dataset_raw.startswith("MHypo"):
        return "MHypo"
    if dataset_raw.startswith("MPFC"):
        return "MPFC"
    if dataset_raw.startswith("MVC"):
        return "MVC"
    if dataset_raw.startswith("MHPC"):
        return "MHPC"
    if dataset_raw.startswith("MB"):
        return "MB"
    return dataset_raw


def readiness_lookup_value(benchmark: str, dataset_raw: str) -> tuple[str, str]:
    if benchmark == "BenchmarkST":
        return benchmarkst_readiness_family(dataset_raw), "family"
    if benchmark == "NAR2025" and re.fullmatch(r"\d{6}", dataset_raw):
        return f"10X_{dataset_raw}", "normalized"
    return dataset_raw, "exact"


def normalize_platform(platform: str) -> str:
    s = platform.casefold()
    if "visium" in s:
        return "10x_visium"
    if "stereo" in s:
        return "stereo_seq"
    if "starmap" in s:
        return "starmap"
    if "merfish" in s:
        return "merfish"
    if "barista" in s:
        return "baristaseq"
    if "osmfish" in s:
        return "osmfish"
    if s.strip() == "smi" or "spatial molecular imager" in s:
        return "smi"
    if "seqfish" in s:
        return "seqfish"
    if "slide-seq" in s or "slideseq" in s:
        return "slide_seqv2"
    if "mibi" in s:
        return "mibi_tof"
    if "spatial transcriptomics" in s or s.strip() == "st":
        return "spatial_transcriptomics"
    if "simulated" in s:
        return "simulated"
    return slug(platform)


def comparison_key(benchmark: str, dataset_raw: str) -> str:
    if benchmark == "BenchmarkST" and dataset_raw.startswith("DLPFC"):
        return dataset_raw.replace("DLPFC", "", 1)
    return dataset_raw


def task_family(benchmark: str, role: str, slice_mode: str, task_scope: str) -> str:
    if role == "slice_representation_only" or "slice_representation" in task_scope:
        return "slice_representation"
    if benchmark == "iSTBench":
        return "multi_slice_integration_clustering"
    if benchmark == "NAR2025":
        return "single_slice_ari_auxiliary"
    if slice_mode == "single":
        return "single_slice_clustering"
    return slug(task_scope or role)


def join_scope(benchmark: str, dataset_raw: str, key: str, platform_family: str, slice_mode: str) -> str:
    if slice_mode == "single" and platform_family == "10x_visium" and re.fullmatch(r"\d{6}", key):
        return "dlpfc_single_slice"
    if benchmark == "iSTBench" and dataset_raw.startswith("DLPFC_sample"):
        return "istbench_dlpfc_multislice"
    if platform_family == "starmap":
        return "starmap_platform_only"
    if benchmark == "iSTBench":
        return "istbench_multislice_or_slice_representation"
    return "benchmark_specific"


def priority_band(
    benchmark: str,
    role: str,
    join_scope_value: str,
    local_status: str,
) -> str:
    if join_scope_value == "dlpfc_single_slice":
        return "P1_dlpfc_single_slice"
    if join_scope_value == "istbench_dlpfc_multislice":
        return "P1_istbench_dlpfc_multislice"
    if role == "primary" or "validation" in role:
        if local_status in {"ready", "usable", ""}:
            return "P2_main_format_coverage"
        return "P3_main_pending_schema"
    if role == "slice_representation_only":
        return "P3_slice_representation"
    if role == "legacy_or_auxiliary":
        return "P3_auxiliary_dataset"
    return "P4_pending_or_auxiliary"


@lru_cache(maxsize=None)
def find_named_file(root_rel: str, filename: str) -> str:
    root = ROOT / root_rel
    matches = sorted(root.rglob(filename)) if root.exists() else []
    return rel(matches[0]) if matches else ""


def existing_path(path: str) -> bool:
    return bool(path) and (ROOT / path).exists()


def path_kind(path: str) -> str:
    if not path:
        return ""
    p = ROOT / path
    lower = path.casefold()
    if p.is_dir():
        return "unpacked_dir"
    if lower.endswith(".h5ad"):
        return "direct_h5ad"
    if lower.endswith((".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")):
        return "archive"
    if p.is_file():
        return "file"
    return ""


def sdmbench_current_path(dataset_raw: str) -> str:
    base = "data/datasets/SDMBench"
    new_base = f"{base}/new SDMBench dataset"
    if re.fullmatch(r"\d{6}", dataset_raw):
        return f"{new_base}/10x visium datasets.zip"
    if dataset_raw.endswith(".MOSTA"):
        return find_named_file(base, f"{dataset_raw}.h5ad")
    if dataset_raw.startswith("Slice_"):
        return f"{new_base}/BaristaSeq datasets.zip"
    if dataset_raw.startswith("MERFISH_"):
        return f"{new_base}/MERFISH datasets.zip"
    if dataset_raw == "osmfish":
        return f"{new_base}/osmfish_remove_excluded.h5ad"
    if dataset_raw.startswith("201804"):
        return f"{new_base}/STARmap datasets.zip"
    if dataset_raw == "STARmap_20180505_BY3_1k":
        return f"{new_base}/STARmap_BY3_1k.h5ad"
    if dataset_raw.startswith("global_z"):
        return f"{new_base}/SMI datasets.zip"
    if dataset_raw == "mouse_VISp":
        return find_named_file(base, "doi_10_5061_dryad_8t8s248__v20181103.zip")
    return ""


def benchmarkst_current_path(dataset_raw: str) -> str:
    base = "data/benchmarks/benchmarkst/data/BenchmarkST_dataset"
    family = benchmarkst_readiness_family(dataset_raw)
    mapping = {
        "DLPFC": "DLPFC dataset for ST studies.zip",
        "HBCA1": "Human Breast Cancer Block A.zip",
        "MB2SA&P": "Mouse Brain Section 2 Sagittal Anterior and Posterior.zip",
        "HER2BT": "HER2 Positive Breast Tumors.zip",
        "MHPC": "Mouse Hippocampus dataset for ST studies.zip",
        "Embryo": "MOSTA Embryo dataset for ST studies.zip",
        "MVC": "Mouse Visual Cortex dataset for ST studies.zip",
        "MPFC": "Mouse Prefrontal Cortex dataset for ST studies.zip",
        "MHypo": "Mouse Hypothalamus dataset for ST studies.zip",
        "MB": "Mouse Brain Section 2 Sagittal Anterior and Posterior.zip",
    }
    name = mapping.get(family, "")
    return f"{base}/{name}" if name else ""


def nar2025_current_path(platform_family: str) -> str:
    base = "data/benchmarks/nar2025/data/NAR2025_Benchmark_dataset"
    mapping = {
        "10x_visium": "10X Visium.zip",
        "starmap": "STARmap.zip",
        "spatial_transcriptomics": "Spatial Transcript.zip",
        "seqfish": "SeqFish.zip",
        "slide_seqv2": "Slide-seqV2.zip",
        "stereo_seq": "Stereo.zip",
    }
    name = mapping.get(platform_family, "")
    return f"{base}/{name}" if name else ""


def current_data_path(benchmark: str, dataset_raw: str, platform_family: str) -> str:
    if benchmark == "SDMBench":
        return sdmbench_current_path(dataset_raw)
    if benchmark == "BenchmarkST":
        return benchmarkst_current_path(dataset_raw)
    if benchmark == "iSTBench":
        return f"data/benchmarks/istbench/data/iSTBench_dataset/Data/{dataset_raw}"
    if benchmark == "NAR2025":
        return nar2025_current_path(platform_family)
    return ""


def build_readiness_index() -> dict[tuple[str, str], pd.Series]:
    readiness = pd.read_csv(READINESS)
    rows: dict[tuple[str, str], pd.Series] = {}
    for _, row in readiness.iterrows():
        benchmark = readiness_benchmark(text(row["benchmark"]))
        for col in ["dataset_id", "dataset_name"]:
            key = lookup_key(row[col])
            if key:
                rows[(benchmark, key)] = row
    return rows


def build_manifest() -> pd.DataFrame:
    dataset_index = pd.read_csv(INDEX_DIR / "dataset_index.csv")
    readiness = build_readiness_index()

    rows: list[dict[str, Any]] = []
    for _, row in dataset_index.iterrows():
        benchmark = text(row["benchmark"])
        raw = text(row["dataset_raw"])
        role = text(row["role"])
        slice_mode = text(row["slice_mode"])
        task_scope_value = text(row["task_scope"])
        lookup_value, match_mode = readiness_lookup_value(benchmark, raw)
        ready_row = readiness.get((benchmark, lookup_key(lookup_value)))
        match_status = match_mode if ready_row is not None else "missing"
        local_status = text(ready_row["local_status"]) if ready_row is not None else ""
        target_status = text(ready_row["target_status"]) if ready_row is not None else ""
        formal_use = text(ready_row["formal_use"]) if ready_row is not None else ""
        local_path = text(ready_row["local_path"]) if ready_row is not None else ""
        ready_tasks = text(ready_row["ready_tasks"]) if ready_row is not None else ""
        available_metrics = text(ready_row["available_metrics"]) if ready_row is not None else ""
        missing_items = text(ready_row["missing_items"]) if ready_row is not None else ""
        readiness_notes = text(ready_row["notes"]) if ready_row is not None else ""
        readiness_evidence = text(ready_row["evidence"]) if ready_row is not None else ""

        platform_raw = text(row["platform"])
        platform_family = normalize_platform(platform_raw)
        key = comparison_key(benchmark, raw)
        scope = join_scope(benchmark, raw, key, platform_family, slice_mode)
        family = task_family(benchmark, role, slice_mode, task_scope_value)
        priority = priority_band(benchmark, role, scope, local_status)

        if match_status == "missing" and benchmark == "SDMBench" and role == "legacy_or_auxiliary":
            local_status = "auxiliary_not_in_readiness_matrix"
            target_status = "auxiliary_pending_schema"
            formal_use = "auxiliary"

        current_path = current_data_path(benchmark, raw, platform_family)

        rows.append(
            {
                "canonical_dataset_id": f"{benchmark}::{raw}",
                "benchmark": benchmark,
                "dataset_raw": raw,
                "dataset_key": text(row["dataset_key"]),
                "comparison_key": key,
                "dataset_id": text(row["dataset_id"]),
                "project_id": text(row.get("project_id", "")),
                "platform_raw": platform_raw,
                "platform_family": platform_family,
                "slice_mode": slice_mode,
                "role": role,
                "task_family": family,
                "task_scope": task_scope_value,
                "metric_scope": text(row["metric_scope"]),
                "method_count": row["method_count"],
                "replicate_count": row["replicate_count"],
                "source_sheet": text(row["source_sheet"]),
                "evidence_tier": text(row["evidence_tier"]),
                "join_scope": scope,
                "priority_band": priority,
                "readiness_match_status": match_status,
                "readiness_lookup_value": lookup_value,
                "local_status": local_status,
                "target_status": target_status,
                "formal_use": formal_use,
                "readiness_local_path": local_path,
                "readiness_local_path_exists": existing_path(local_path),
                "current_data_path": current_path,
                "current_data_path_kind": path_kind(current_path),
                "current_data_path_exists": existing_path(current_path),
                "available_metrics": available_metrics,
                "ready_tasks": ready_tasks,
                "missing_items": missing_items,
                "readiness_notes": readiness_notes,
                "readiness_evidence": readiness_evidence,
                "index_note": text(row["note"]),
            }
        )

    return pd.DataFrame(rows)


REPRESENTATIVES = [
    (
        "R01",
        "SDMBench",
        "151673",
        "10X Visium DLPFC single-slice anchor; overlaps SDMBench, BenchmarkST, and NAR2025.",
        "representative_format_smoke;crossbenchmark_anchor",
    ),
    (
        "R02",
        "BenchmarkST",
        "DLPFC151673",
        "BenchmarkST DLPFC naming and ARI/NMI matrix anchor for the same biological slice.",
        "target_matrix_anchor",
    ),
    (
        "R03",
        "NAR2025",
        "151673",
        "NAR2025 figure-verified ARI anchor for the same DLPFC slice.",
        "target_matrix_anchor",
    ),
    (
        "R04",
        "iSTBench",
        "DLPFC_sample1",
        "Multi-slice 10X Visium DLPFC representative; must remain separate from single-slice DLPFC.",
        "representative_format_smoke;multi_slice_axis",
    ),
    (
        "R05",
        "SDMBench",
        "E9.5_E1S1.MOSTA",
        "Stereo-seq h5ad representative from the SDMBench primary set.",
        "representative_format_smoke",
    ),
    (
        "R06",
        "BenchmarkST",
        "Embryo_E12.5",
        "BenchmarkST MOSTA/Stereo-seq archive representative.",
        "archive_schema_probe",
    ),
    (
        "R07",
        "SDMBench",
        "MERFISH_0.04",
        "MERFISH single-slice representative with complete SDMBench targets.",
        "representative_format_smoke",
    ),
    (
        "R08",
        "SDMBench",
        "20180417_BZ5_control",
        "STARmap single-slice representative; STARmap cross-paper comparison is platform-only.",
        "representative_format_smoke;platform_trend_anchor",
    ),
    (
        "R09",
        "SDMBench",
        "Slice_1",
        "BaristaSeq single-slice representative.",
        "representative_format_smoke",
    ),
    (
        "R10",
        "BenchmarkST",
        "HER2BTA1",
        "Spatial Transcriptomics/HER2 archive representative from BenchmarkST.",
        "archive_schema_probe",
    ),
    (
        "R11",
        "BenchmarkST",
        "MHypo_-0.04",
        "BenchmarkST MERFISH archive representative.",
        "archive_schema_probe",
    ),
    (
        "R12",
        "iSTBench",
        "MERFISH_Brain_S3",
        "iSTBench MERFISH multi-slice representative with clustering/integration/alignment tasks.",
        "representative_format_smoke;multi_slice_axis",
    ),
    (
        "R13",
        "iSTBench",
        "BaristaSeq",
        "iSTBench BaristaSeq multi-slice representative.",
        "representative_format_smoke;multi_slice_axis",
    ),
    (
        "R14",
        "iSTBench",
        "TNBC",
        "MIBI-TOF TNBC slice-representation-only representative; not a clustering/integration target.",
        "slice_representation_probe",
    ),
    (
        "R15",
        "SDMBench",
        "global_z0",
        "SDMBench SMI auxiliary representative; schema probe only until auxiliary targets are confirmed.",
        "auxiliary_schema_probe",
    ),
    (
        "R16",
        "SDMBench",
        "mouse_VISp",
        "SDMBench SeqFISH auxiliary representative; schema probe only until auxiliary targets are confirmed.",
        "auxiliary_schema_probe",
    ),
    (
        "R17",
        "NAR2025",
        "Slide-seqV2_MKD",
        "NAR2025 Slide-seqV2 archive representative; figure-verified ARI only.",
        "archive_schema_probe",
    ),
    (
        "R18",
        "NAR2025",
        "Stereo_MB",
        "NAR2025 Stereo archive representative; figure-verified ARI only.",
        "archive_schema_probe",
    ),
]


def build_format_summary(manifest: pd.DataFrame) -> pd.DataFrame:
    grouped = (
        manifest.groupby(["platform_family", "task_family", "slice_mode"], dropna=False)
        .agg(
            dataset_count=("canonical_dataset_id", "count"),
            benchmarks=("benchmark", lambda s: ";".join(sorted(set(s)))),
            priority_bands=("priority_band", lambda s: ";".join(sorted(set(s)))),
            local_statuses=("local_status", lambda s: ";".join(sorted(set(text(x) for x in s if text(x))))),
        )
        .reset_index()
        .sort_values(["task_family", "platform_family", "slice_mode"])
    )
    return grouped


def build_representative_plan(manifest: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    indexed = manifest.set_index(["benchmark", "dataset_raw"], drop=False)
    for rep_id, benchmark, dataset_raw, reason, run_scope in REPRESENTATIVES:
        status = "ready_to_plan"
        if (benchmark, dataset_raw) not in indexed.index:
            status = "missing_from_manifest"
            entry = {}
        else:
            entry = indexed.loc[(benchmark, dataset_raw)].to_dict()
        rows.append(
            {
                "representative_id": rep_id,
                "status": status,
                "benchmark": benchmark,
                "dataset_raw": dataset_raw,
                "canonical_dataset_id": entry.get("canonical_dataset_id", ""),
                "platform_family": entry.get("platform_family", ""),
                "task_family": entry.get("task_family", ""),
                "slice_mode": entry.get("slice_mode", ""),
                "join_scope": entry.get("join_scope", ""),
                "priority_band": entry.get("priority_band", ""),
                "local_status": entry.get("local_status", ""),
                "target_status": entry.get("target_status", ""),
                "evidence_tier": entry.get("evidence_tier", ""),
                "readiness_local_path": entry.get("readiness_local_path", ""),
                "current_data_path": entry.get("current_data_path", ""),
                "current_data_path_kind": entry.get("current_data_path_kind", ""),
                "current_data_path_exists": entry.get("current_data_path_exists", ""),
                "run_scope": run_scope,
                "reason": reason,
            }
        )
    return pd.DataFrame(rows)


def validate(manifest: pd.DataFrame, plan: pd.DataFrame) -> list[str]:
    messages: list[str] = []

    expected_count = 122
    if len(manifest) != expected_count:
        raise AssertionError(f"manifest row count mismatch: {len(manifest)} != {expected_count}")
    messages.append(f"Manifest row count passed: {expected_count}.")

    by_bench = manifest.groupby("benchmark").size().to_dict()
    expected_by_bench = {"SDMBench": 40, "BenchmarkST": 33, "iSTBench": 19, "NAR2025": 30}
    if by_bench != expected_by_bench:
        raise AssertionError(f"benchmark counts mismatch: {by_bench} != {expected_by_bench}")
    messages.append("Benchmark dataset counts match the validated structural index.")

    unexpected_missing = manifest[
        (manifest["readiness_match_status"] == "missing")
        & ~((manifest["benchmark"] == "SDMBench") & (manifest["role"] == "legacy_or_auxiliary"))
    ]
    if not unexpected_missing.empty:
        raise AssertionError(
            "unexpected readiness misses: "
            + ";".join(unexpected_missing["canonical_dataset_id"].head(10).tolist())
        )
    messages.append("Readiness mapping covers all non-auxiliary dataset rows.")

    dlpfc_single = manifest[manifest["join_scope"] == "dlpfc_single_slice"]
    if len(dlpfc_single) != 36:
        raise AssertionError(f"DLPFC single-slice join scope mismatch: {len(dlpfc_single)} != 36")
    messages.append("DLPFC single-slice join scope passed: 12 slices x 3 benchmarks = 36 rows.")

    ist_dlpfc = manifest[manifest["join_scope"] == "istbench_dlpfc_multislice"]
    if len(ist_dlpfc) != 3:
        raise AssertionError(f"iSTBench DLPFC multi-slice count mismatch: {len(ist_dlpfc)} != 3")
    messages.append("iSTBench DLPFC multi-slice scope passed: 3 patient-level samples.")

    tnbc = manifest[(manifest["benchmark"] == "iSTBench") & (manifest["dataset_raw"] == "TNBC")]
    if len(tnbc) != 1 or tnbc.iloc[0]["task_family"] != "slice_representation":
        raise AssertionError("TNBC row missing or not marked as slice_representation")
    messages.append("TNBC remains isolated as slice_representation.")

    missing_current_paths = manifest[~manifest["current_data_path_exists"].astype(bool)]
    if not missing_current_paths.empty:
        raise AssertionError(
            "current data paths missing: "
            + ";".join(missing_current_paths["canonical_dataset_id"].head(10).tolist())
        )
    messages.append("Current data path exists for every manifest row.")

    missing_reps = plan[plan["status"] != "ready_to_plan"]
    if not missing_reps.empty:
        raise AssertionError("representatives missing from manifest: " + ";".join(missing_reps["representative_id"]))
    messages.append(f"Representative run plan entries present: {len(plan)}.")

    return messages


def write_readme(messages: list[str]) -> None:
    lines = [
        "# Dataset Execution Manifest",
        "",
        "Generated from the validated structural index plus the current dataset readiness matrix.",
        "These tables are planning inputs for archive inspection, adapter work, and representative runs.",
        "",
        "## Files",
        "",
        "- `dataset_manifest.csv`: one normalized row per benchmark dataset asset.",
        "- `format_group_summary.csv`: count summary by platform family, task family, and slice mode.",
        "- `representative_run_plan.csv`: first-pass representative datasets for schema probes and smoke runs.",
        "- `validation_report.md`: self-check summary for this manifest layer.",
        "",
        "## Rules",
        "",
        "- This layer does not extract archives, edit loaders, or modify agent/tool code.",
        "- Use `current_data_path` for the next inspection step; `readiness_local_path` is retained only as historical audit context.",
        "- DLPFC 151507-151676 can join across SDMBench, BenchmarkST, and NAR2025 only after GT consistency is verified.",
        "- iSTBench DLPFC_sample1/2/3 is multi-slice and remains a separate axis.",
        "- iSTBench TNBC is slice-representation-only and must not be folded into clustering/integration comparisons.",
        "- NAR2025 remains figure_verified for ARI values.",
        "",
        "## Self-Checks",
        "",
    ]
    lines.extend(f"- {msg}" for msg in messages)
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_validation_report(messages: list[str]) -> None:
    lines = [
        "# Dataset Execution Manifest Validation",
        "",
        f"Generated at: {datetime.now(tz=timezone.utc).isoformat()}",
        "",
        "## Passed Checks",
        "",
    ]
    lines.extend(f"- {msg}" for msg in messages)
    lines += [
        "",
        "## Next Checks Before Running",
        "",
        "- Open representative archives/directories and record actual matrix, coordinate, image, and GT fields.",
        "- Verify PAS/CHAOS definitions before cross-paper metric claims.",
        "- Verify DLPFC ground-truth label source and layer handling before ARI/NMI comparison.",
    ]
    (OUT / "validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = build_manifest()
    format_summary = build_format_summary(manifest)
    plan = build_representative_plan(manifest)
    messages = validate(manifest, plan)

    manifest.to_csv(OUT / "dataset_manifest.csv", index=False)
    format_summary.to_csv(OUT / "format_group_summary.csv", index=False)
    plan.to_csv(OUT / "representative_run_plan.csv", index=False)
    write_readme(messages)
    write_validation_report(messages)

    print(f"Wrote {rel(OUT / 'dataset_manifest.csv')}")
    print(f"Wrote {rel(OUT / 'format_group_summary.csv')}")
    print(f"Wrote {rel(OUT / 'representative_run_plan.csv')}")
    print(f"Wrote {rel(OUT / 'README.md')}")
    print(f"Wrote {rel(OUT / 'validation_report.md')}")
    for msg in messages:
        print(f"CHECK: {msg}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
