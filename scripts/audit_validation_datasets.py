#!/usr/bin/env python3
"""Audit Hu2024/BenchmarkST and MENDER validation assets.

This script intentionally does not run benchmark tools. It only parses local
paper supplements / downloaded data and writes reproducible audit tables.
"""

from __future__ import annotations

import csv
import math
import statistics
import subprocess
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "validation_audits"

HU_SUPP = (
    ROOT
    / "docs"
    / "papers"
    / "benchmark"
    / "Hu2024_GenomeBiology_supplementary"
    / "13059_2024_3361_MOESM1_ESM.xlsx"
)
HU_ARI_DIR = (
    ROOT
    / "data"
    / "raw_external"
    / "hu2024_benchmarkst"
    / "reproducibility"
    / "BenchmarkST-main"
    / "ari_results"
)
MENDER_MERFISH = (
    ROOT
    / "data"
    / "raw_external"
    / "mender"
    / "merfish_frontal_cortex_aging"
    / "BrainAgingSpatialAtlas_MERFISH.h5ad"
)
MENDER_SODB_MERFISH_31 = (
    ROOT / "data" / "raw_external" / "mender" / "merfish_frontal_cortex_31"
)
MENDER_SODB_MANIFEST = OUT / "mender_sodb_allen2022_manifest.csv"
MENDER_BARISTASEQ = (
    ROOT / "data" / "raw_external" / "mender" / "baristaseq_primary_visual_cortex"
)
MENDER_STARMAP_RDATA = (
    ROOT
    / "data"
    / "raw_external"
    / "mender"
    / "starmap_mpfc_bass"
    / "BASS-Analysis-master"
    / "data"
    / "starmap_mpfc.RData"
)

HU_LOCAL_STATUS = {
    "DLPFC": (
        "usable",
        "12 DLPFC slices exist in canonical SDMBench/Visium inputs and Hu raw DLPFC package.",
        "data/raw_external/hu2024_benchmarkst/dlpfc/",
    ),
    "HBCA1": (
        "usable",
        "Human Breast Cancer Block A section1 matrix and annotation are present.",
        "data/raw_external/hu2024_benchmarkst/human_breast_cancer_block_a/",
    ),
    "MB2SA&P": (
        "partial",
        "Mouse Brain AP package is present; MA has metadata/GT, MP needs a strict GT policy before use.",
        "data/raw_external/hu2024_benchmarkst/mouse_brain_section2_ap/",
    ),
    "HER2BT": (
        "usable",
        "HER2st counts/spot files are present; labeled coordinate files are present for the paper subset.",
        "data/raw_external/hu2024_benchmarkst/her2st/",
    ),
    "MHPC": (
        "usable",
        "Slide-seqV2 hippocampus h5ad is present; paper-customized GT needs loader registration.",
        "data/raw_external/hu2024_benchmarkst/slideseqv2_mouse_hippocampus/",
    ),
    "Embryo": (
        "present_hdf5_pending_schema",
        (
            "New Hu2024 MOSTA Embryo package is present and extractable; "
            "Embryo.zip contains five HDF5 h5ad files: E9.5_E1S1, "
            "E10.5_E1S1, E10.5_E2S1, E11.5_E1S1, E12.5_E1S1. "
            "AnnData schema, GT/annotation column, and Hu2024 paper metric "
            "targets still need verification before formal use."
        ),
        "data/raw_external/hu2024_benchmarkst/mosta_embryo/extracted/Embryo/",
    ),
    "MVC": (
        "usable",
        "STARmap visual cortex BY3 1k h5ad and annotation are present.",
        "data/raw_external/hu2024_benchmarkst/starmap_visual_cortex/",
    ),
    "MPFC": (
        "usable",
        "STARmap MPFC 3-slice data are present via Hu files / SDMBench / BASS RData.",
        "data/raw_external/hu2024_benchmarkst/starmap_mpfc/",
    ),
    "MHypo": (
        "usable",
        "MERFISH hypothalamus expression/spatial files are present; SDMBench processed h5ad also exists.",
        "data/raw_external/hu2024_benchmarkst/merfish_hypothalamus/",
    ),
    "MB": (
        "unverified_archive",
        "Old Hu download has data.zip/scripts.zip for the 33-slice MERFISH mouse brain; not canonicalized yet.",
        "data/datasets/old Hu2024 BenchmarkST dataset/MERFISH 小鼠大脑皮层 33 切片/",
    ),
}

HU_ARI_FILES = {
    "CCST.txt": "CCST",
    "DeepST.txt": "DeepST",
    "GraphST.txt": "GraphST",
    "SEDR.txt": "SEDR",
    "STAGATE.txt": "STAGATE",
    "SpaGCN.txt": "SpaGCN",
    "adept_aris.txt": "ADEPT",
    "congi_aris.txt": "ConGI",
    "const_aris.txt": "conST",
}

MENDER_EXPECTED_MERFISH_EXPERIMENTS = [
    "MsBrainAgingSpatialDonor_10_0",
    "MsBrainAgingSpatialDonor_10_1",
    "MsBrainAgingSpatialDonor_10_2",
    "MsBrainAgingSpatialDonor_11_0",
    "MsBrainAgingSpatialDonor_11_1",
    "MsBrainAgingSpatialDonor_11_2",
    "MsBrainAgingSpatialDonor_12_0",
    "MsBrainAgingSpatialDonor_12_1",
    "MsBrainAgingSpatialDonor_1_0",
    "MsBrainAgingSpatialDonor_2_0",
    "MsBrainAgingSpatialDonor_2_1",
    "MsBrainAgingSpatialDonor_3_0",
    "MsBrainAgingSpatialDonor_3_1",
    "MsBrainAgingSpatialDonor_4_0",
    "MsBrainAgingSpatialDonor_4_1",
    "MsBrainAgingSpatialDonor_4_2",
    "MsBrainAgingSpatialDonor_5_0",
    "MsBrainAgingSpatialDonor_5_1",
    "MsBrainAgingSpatialDonor_5_2",
    "MsBrainAgingSpatialDonor_6_0",
    "MsBrainAgingSpatialDonor_6_1",
    "MsBrainAgingSpatialDonor_6_2",
    "MsBrainAgingSpatialDonor_7_0",
    "MsBrainAgingSpatialDonor_7_1",
    "MsBrainAgingSpatialDonor_7_2",
    "MsBrainAgingSpatialDonor_8_0",
    "MsBrainAgingSpatialDonor_8_1",
    "MsBrainAgingSpatialDonor_8_2",
    "MsBrainAgingSpatialDonor_9_0",
    "MsBrainAgingSpatialDonor_9_1",
    "MsBrainAgingSpatialDonor_9_2",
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
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def parse_hu_table_s1() -> list[dict[str, Any]]:
    import pandas as pd

    df = pd.read_excel(HU_SUPP, sheet_name="Table S1", header=None)
    header_idx = None
    for idx, value in enumerate(df.iloc[:, 0].tolist()):
        if str(value).strip() == "ST Dataset":
            header_idx = idx
            break
    if header_idx is None:
        raise RuntimeError("Could not find Hu2024 Table S1 header row")

    headers = [str(x).strip() for x in df.iloc[header_idx].tolist()]
    rename = {
        "ST Dataset": "paper_dataset",
        "Abbreviations": "abbreviation",
        "Protocol": "protocol",
        "what the ground truth is": "ground_truth",
        "what information is used in deriving the ground truth": "gt_derivation",
        "whether the ground truth enables a quantitative (Q) comparison or a visual (V) one": "comparison_type",
        "annotation source": "annotation_source",
    }

    rows: list[dict[str, Any]] = []
    for _, raw in df.iloc[header_idx + 1 :].iterrows():
        first = raw.iloc[0]
        if first is None or (isinstance(first, float) and math.isnan(first)):
            continue
        item = dict(zip(headers, raw.tolist()))
        abbreviation = str(item.get("Abbreviations", "")).strip()
        local_status, local_note, local_path = HU_LOCAL_STATUS.get(
            abbreviation,
            ("unknown", "No local status rule in audit script.", ""),
        )
        out: dict[str, Any] = {}
        for src, dst in rename.items():
            value = item.get(src, "")
            out[dst] = "" if value is None else str(value).replace("\n", " ").strip()
        out["local_status"] = local_status
        out["local_note"] = local_note
        out["local_path"] = local_path
        rows.append(out)
    return rows


def hu_dataset_group(dataset_key: str) -> str:
    if dataset_key.startswith("DLPFC"):
        return "DLPFC"
    if dataset_key in {"HBRC1", "BCsection1", "section1"}:
        return "HBCA1"
    # BenchmarkST result files use both mABC and mABMA for Mouse Brain
    # Section 2 / mMAMP-style Visium runs. Keep them in the Table S1
    # MB2SA&P group instead of reporting a false unknown dataset group.
    if dataset_key in {"mABC", "mABMA"}:
        return "MB2SA&P"
    if dataset_key.startswith("Her2tumor"):
        return "HER2BT"
    if dataset_key == "mVC":
        return "MVC"
    if dataset_key.startswith("mPFC"):
        return "MPFC"
    if dataset_key.startswith("mHypothalamus"):
        return "MHypo"
    if dataset_key.startswith("Embryo") or dataset_key.startswith("MOSTA"):
        return "Embryo"
    if dataset_key.startswith("MHPC"):
        return "MHPC"
    return "unknown"


def parse_hu_ari() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    replicate_rows: list[dict[str, Any]] = []
    summary_rows: list[dict[str, Any]] = []

    for filename, method in HU_ARI_FILES.items():
        path = HU_ARI_DIR / filename
        if not path.exists():
            continue
        for source_line, line in enumerate(path.read_text(errors="replace").splitlines(), start=1):
            parts = line.split()
            if len(parts) < 2:
                continue
            dataset_key = parts[0]
            values: list[float] = []
            for part in parts[1:]:
                try:
                    values.append(float(part))
                except ValueError:
                    pass
            if not values:
                continue
            group = hu_dataset_group(dataset_key)
            for idx, value in enumerate(values, start=1):
                replicate_rows.append(
                    {
                        "method": method,
                        "dataset_key": dataset_key,
                        "dataset_group": group,
                        "replicate": idx,
                        "ari": value,
                        "source_file": rel(path),
                        "source_line": source_line,
                    }
                )
            mean = statistics.fmean(values)
            summary_rows.append(
                {
                    "method": method,
                    "dataset_key": dataset_key,
                    "dataset_group": group,
                    "n_replicates": len(values),
                    "mean_ari": round(mean, 6),
                    "median_ari": round(statistics.median(values), 6),
                    "min_ari": round(min(values), 6),
                    "max_ari": round(max(values), 6),
                    "source_file": rel(path),
                    "source_line": source_line,
                }
            )

    best_by_dataset: dict[str, dict[str, Any]] = {}
    for row in summary_rows:
        current = best_by_dataset.get(row["dataset_key"])
        if current is None or row["mean_ari"] > current["mean_ari"]:
            best_by_dataset[row["dataset_key"]] = row

    leaderboard = []
    for dataset_key, row in sorted(best_by_dataset.items()):
        leaderboard.append(
            {
                "dataset_key": dataset_key,
                "dataset_group": row["dataset_group"],
                "best_method_by_mean_ari": row["method"],
                "best_mean_ari": row["mean_ari"],
                "n_replicates": row["n_replicates"],
                "source_file": row["source_file"],
                "source_line": row["source_line"],
            }
        )

    return replicate_rows, summary_rows, leaderboard


def csv_row_count(path: Path) -> tuple[int, list[str]]:
    import pandas as pd

    df_head = pd.read_csv(path, nrows=0)
    # Count lines without loading the full file into memory.
    with path.open("rb") as fh:
        line_count = sum(1 for _ in fh)
    return max(0, line_count - 1), list(df_head.columns)


def inspect_mender() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    for name in [
        "s3_cell_by_gene.csv",
        "s3_mapped_cell_table.csv",
        "s3_spot_table.csv",
    ]:
        path = MENDER_BARISTASEQ / name
        if path.exists():
            n_rows, columns = csv_row_count(path)
            rows.append(
                {
                    "dataset": "BaristaSeq primary visual cortex",
                    "asset": name,
                    "status": "usable",
                    "shape_or_count": f"{n_rows} rows, {len(columns)} columns",
                    "key_detail": ";".join(columns[:8]),
                    "local_path": rel(path),
                }
            )
        else:
            rows.append(
                {
                    "dataset": "BaristaSeq primary visual cortex",
                    "asset": name,
                    "status": "missing",
                    "shape_or_count": "",
                    "key_detail": "",
                    "local_path": rel(path),
                }
            )

    if MENDER_MERFISH.exists():
        import scanpy as sc

        adata = sc.read_h5ad(MENDER_MERFISH, backed="r")
        shape = f"{adata.n_obs} x {adata.n_vars}"
        slice_counts = {}
        age_counts = {}
        tissue_counts = {}
        if "slice" in adata.obs:
            slice_counts = adata.obs["slice"].value_counts(dropna=False).to_dict()
        if "age" in adata.obs:
            age_counts = adata.obs["age"].value_counts(dropna=False).to_dict()
        if "tissue" in adata.obs:
            tissue_counts = adata.obs["tissue"].value_counts(dropna=False).to_dict()
        obsm_keys = ",".join(list(adata.obsm.keys()))
        adata.file.close()
        status = "identity_mismatch" if len(slice_counts) != 31 else "usable"
        detail = (
            f"local slice_count={len(slice_counts)}; expected_mender_experiments=31; "
            f"age_groups={len(age_counts)}; tissue_regions={len(tissue_counts)}; obsm={obsm_keys}"
        )
        rows.append(
            {
                "dataset": "MERFISH frontal cortex aging",
                "asset": "BrainAgingSpatialAtlas_MERFISH.h5ad",
                "status": status,
                "shape_or_count": shape,
                "key_detail": detail,
                "local_path": rel(MENDER_MERFISH),
            }
        )

    if MENDER_STARMAP_RDATA.exists():
        detail = ""
        status = "present_unparsed"
        try:
            code = (
                f"load('{MENDER_STARMAP_RDATA}'); "
                "cat(length(starmap_cnts), length(starmap_info), "
                "paste(names(starmap_cnts), collapse=';'))"
            )
            proc = subprocess.run(
                ["Rscript", "-e", code],
                check=True,
                text=True,
                capture_output=True,
                timeout=30,
            )
            detail = proc.stdout.strip()
            status = "usable"
        except Exception as exc:
            detail = f"R parse failed: {exc}"
        rows.append(
            {
                "dataset": "STARmap MPFC",
                "asset": "starmap_mpfc.RData",
                "status": status,
                "shape_or_count": "3 slices expected",
                "key_detail": detail,
                "local_path": rel(MENDER_STARMAP_RDATA),
            }
        )

    sodb_files = sorted(
        path for path in MENDER_SODB_MERFISH_31.glob("*.h5ad")
        if not path.name.endswith("_combined.h5ad")
    )
    sodb_present = {path.stem for path in sodb_files}
    missing_sodb = sorted(set(MENDER_EXPECTED_MERFISH_EXPERIMENTS) - sodb_present)
    extra_sodb = sorted(sodb_present - set(MENDER_EXPECTED_MERFISH_EXPERIMENTS))
    manifest_present = MENDER_SODB_MANIFEST.exists()
    manifest_detail = ""
    if manifest_present:
        try:
            import pandas as pd

            manifest = pd.read_csv(MENDER_SODB_MANIFEST)
            manifest_present_count = int((manifest["local_status"] == "present").sum())
            manifest_error_count = int(manifest["error"].fillna("").astype(str).ne("").sum())
            manifest_detail = (
                f"manifest={rel(MENDER_SODB_MANIFEST)}; "
                f"manifest_present={manifest_present_count}; "
                f"manifest_errors={manifest_error_count}; "
            )
        except Exception as exc:
            manifest_detail = f"manifest_parse_error={type(exc).__name__}: {exc}; "
    if len(sodb_files) == len(MENDER_EXPECTED_MERFISH_EXPERIMENTS) and not missing_sodb:
        sodb_status = "usable"
    elif sodb_files:
        sodb_status = "partial"
    else:
        sodb_status = "missing_locally"
    rows.append(
        {
            "dataset": "MERFISH frontal cortex aging",
            "asset": "SODB Allen2022Molecular_aging h5ad files",
            "status": sodb_status,
            "shape_or_count": (
                f"{len(sodb_files)} local h5ad / "
                f"{len(MENDER_EXPECTED_MERFISH_EXPERIMENTS)} expected experiments"
            ),
            "key_detail": (
                manifest_detail
                + f"missing={','.join(missing_sodb)}; "
                + f"extra={','.join(extra_sodb)}; "
                + "gt=tissue; cell_state=clust_annot; obs_has_age_and_slice"
            ),
            "local_path": rel(MENDER_SODB_MERFISH_31),
        }
    )

    return rows


def write_markdown(
    hu_datasets: list[dict[str, Any]],
    hu_leaderboard: list[dict[str, Any]],
    mender_rows: list[dict[str, Any]],
) -> Path:
    path = OUT / "VALIDATION_AUDIT_20260531.md"
    usable_hu = sum(1 for r in hu_datasets if r["local_status"] == "usable")
    blocked_hu = [r for r in hu_datasets if r["local_status"] == "blocked"]
    hu_groups = sorted({r["dataset_group"] for r in hu_leaderboard})
    mender_sodb = next(
        (r for r in mender_rows if str(r.get("asset", "")).startswith("SODB Allen2022Molecular_aging")),
        None,
    )
    if mender_sodb and mender_sodb["status"] == "usable":
        mender_summary = (
            "- MENDER STARmap and BaristaSeq local assets are usable; "
            "SODB `Allen2022Molecular_aging` 31 / 31 experiment h5ad files are local and "
            "the combined validation loader/cache is now available; the separate CZI MERFISH "
            "h5ad has only 3 `slice` values and must not be used as the 31-experiment benchmark."
        )
        mender_blocking_note = (
            "- MENDER 31-slice source data are local and the loader / NMI-PAS evaluation path is now integrated; "
            "do not mix the 3-slice CZI h5ad into this benchmark."
        )
    else:
        mender_summary = (
            "- MENDER STARmap and BaristaSeq local assets are usable; local MERFISH h5ad is readable "
            "but has only 3 `slice` values, not the 31-experiment MENDER benchmark."
        )
        mender_blocking_note = (
            "- MENDER MERFISH 31-slice validation needs the SODB `Allen2022Molecular_aging` "
            "experiment set, not the current 3-slice CZI h5ad."
        )

    lines = [
        "# Validation Dataset Audit - 2026-05-31",
        "",
        "This audit covers the current Hu2024/BenchmarkST and MENDER validation assets. It does not run tools.",
        "",
        "## Executive Summary",
        "",
        f"- Hu2024 Table S1 parsed datasets: {len(hu_datasets)}; directly usable local entries: {usable_hu}.",
        f"- Hu2024 local ARI result rows parsed from BenchmarkST `ari_results`: {len(hu_leaderboard)} datasets across {len(hu_groups)} dataset groups.",
        "- Hu2024 MOSTA Embryo is present_hdf5_pending_schema: the package is extractable and five HDF5 h5ad files are local, but schema / GT / paper targets remain pending.",
        mender_summary,
        "",
        "## Hu2024 Dataset Status",
        "",
        "| Abbrev | Paper dataset | Protocol | Local status | Local note |",
        "|---|---|---|---|---|",
    ]
    for r in hu_datasets:
        lines.append(
            f"| {r['abbreviation']} | {r['paper_dataset']} | {r['protocol']} | "
            f"{r['local_status']} | {r['local_note']} |"
        )

    lines += [
        "",
        "## Hu2024 ARI Result Coverage",
        "",
        "Parsed files are machine-readable BenchmarkST reproducibility results. They are suitable as a partial Hu2024 ARI target table, but they do not cover every Table S1 dataset.",
        "",
        "| Dataset group | Number of rows in ARI leaderboard |",
        "|---|---:|",
    ]
    by_group: dict[str, int] = {}
    for row in hu_leaderboard:
        by_group[row["dataset_group"]] = by_group.get(row["dataset_group"], 0) + 1
    for group, count in sorted(by_group.items()):
        lines.append(f"| {group} | {count} |")

    lines += [
        "",
        "Top per-dataset Hu2024 ARI entries are in `hu2024_ari_leaderboard.csv`; replicate-level rows are in `hu2024_ari_replicates.csv`.",
        "",
        "## MENDER Status",
        "",
        "| Dataset | Asset | Status | Shape/count | Detail |",
        "|---|---|---|---|---|",
    ]
    for r in mender_rows:
        detail = str(r["key_detail"]).replace("|", "/")
        lines.append(
            f"| {r['dataset']} | {r['asset']} | {r['status']} | {r['shape_or_count']} | {detail} |"
        )

    lines += [
        "",
        "## Blocking Items",
        "",
    ]
    for row in blocked_hu:
        lines.append(f"- Hu2024 `{row['abbreviation']}`: {row['local_note']}")
    lines.append(mender_blocking_note)
    lines += [
        "",
        "## Sources",
        "",
        "- Hu2024 Table S1: `docs/papers/benchmark/Hu2024_GenomeBiology_supplementary/13059_2024_3361_MOESM1_ESM.xlsx`",
        "- Hu2024 reproducibility ARI files: `data/raw_external/hu2024_benchmarkst/reproducibility/BenchmarkST-main/ari_results/`",
        "- MENDER tutorial MERFISH expected dataset: https://mender-tutorial.readthedocs.io/en/latest/MERFISH_aging.html",
        "- MENDER SODB download manifest: `docs/validation_audits/mender_sodb_allen2022_manifest.csv`",
        "- MENDER paper: https://www.nature.com/articles/s41467-023-44367-9",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    hu_datasets = parse_hu_table_s1()
    hu_replicates, hu_summary, hu_leaderboard = parse_hu_ari()
    mender_rows = inspect_mender()

    write_csv(OUT / "hu2024_dataset_status.csv", hu_datasets)
    write_csv(OUT / "hu2024_ari_replicates.csv", hu_replicates)
    write_csv(OUT / "hu2024_ari_summary.csv", hu_summary)
    write_csv(OUT / "hu2024_ari_leaderboard.csv", hu_leaderboard)
    write_csv(OUT / "mender_dataset_status.csv", mender_rows)
    md = write_markdown(hu_datasets, hu_leaderboard, mender_rows)

    print(f"Wrote {rel(md)}")
    print(f"Hu2024 datasets: {len(hu_datasets)}")
    print(f"Hu2024 ARI leaderboard rows: {len(hu_leaderboard)}")
    print(f"MENDER rows: {len(mender_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
