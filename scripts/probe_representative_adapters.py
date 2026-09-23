#!/usr/bin/env python3
"""Probe representative adapter schemas without running benchmark tools.

The goal is narrow:
- confirm the selected representative inputs really exist
- inspect HDF5/H5AD schema with h5py
- inspect tabular families with light-weight sampling
- keep blocked rows blocked

This script does not invoke the actual SpatialExplorer toolchain.
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import load_workbook

from build_dataset_locator import GT_NAME_HINTS, hdf5_schema, rel, text


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "derived" / "_audits" / "adapter_probe"
LOCATOR = ROOT / "data" / "derived" / "_audits" / "dataset_locator" / "dataset_locator.csv"
REPS = ROOT / "data" / "derived" / "_audits" / "dataset_locator" / "representative_locator.csv"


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


def rows_from_csv(path: Path, sep: str = ",", nrows: int = 5) -> tuple[list[str], int, int, str]:
    try:
        df = pd.read_csv(path, sep=sep, nrows=nrows)
        cols = [str(c) for c in df.columns.tolist()]
        return cols, len(df), len(df.columns), "ok"
    except Exception as exc:
        return [], 0, 0, f"failed:{type(exc).__name__}:{exc}"


def probe_xlsx(path: Path) -> dict[str, Any]:
    try:
        wb = load_workbook(path, read_only=True, data_only=True)
        sheets: list[str] = wb.sheetnames
        dims: list[str] = []
        for name in sheets[:4]:
            ws = wb[name]
            dims.append(f"{name}:{ws.max_row}x{ws.max_column}")
        return {
            "probe_status": "ok",
            "sheet_count": len(sheets),
            "sheet_names_preview": ";".join(sheets[:8]),
            "sheet_dims_preview": ";".join(dims),
        }
    except Exception as exc:
        return {
            "probe_status": f"failed:{type(exc).__name__}:{exc}",
            "sheet_count": "",
            "sheet_names_preview": "",
            "sheet_dims_preview": "",
        }


def gt_hint_columns(columns: list[str]) -> str:
    cols = [
        c
        for c in columns
        if any(hint in str(c).casefold() for hint in GT_NAME_HINTS)
    ]
    return ";".join(sorted(map(str, cols)))


def probe_tabular(path: Path) -> dict[str, Any]:
    suffix = path.suffix.casefold()
    if suffix == ".csv":
        sep = ","
    elif suffix == ".tsv":
        sep = "\t"
    else:
        sep = ","
    cols, nrows, ncols, status = rows_from_csv(path, sep=sep, nrows=5)
    return {
        "probe_status": status,
        "sample_rows": nrows,
        "sample_cols": ncols,
        "header_columns_preview": ";".join(cols[:20]),
        "header_columns_count": len(cols),
        "likely_gt_columns": gt_hint_columns(cols),
    }


def probe_plan(locator: pd.DataFrame, reps: pd.DataFrame) -> pd.DataFrame:
    selected_ids: list[str] = list(reps["canonical_dataset_id"].astype(str))
    extras = [
        "BenchmarkST::HBCA1",
        "BenchmarkST::MB2SA",
        "BenchmarkST::MPFC1",
        "NAR2025::151670",
        "NAR2025::151672",
    ]
    for item in extras:
        if item not in selected_ids:
            selected_ids.append(item)
    plan = locator[locator["canonical_dataset_id"].isin(selected_ids)].copy()
    plan["probe_source"] = "representative_or_extra"
    plan.loc[plan["canonical_dataset_id"].isin(extras), "probe_source"] = "extra_variant"
    plan = plan.sort_values(["benchmark", "canonical_dataset_id"])
    return plan


def probe_row(row: pd.Series) -> dict[str, Any]:
    primary = ROOT / text(row["primary_matrix_path"]) if text(row["primary_matrix_path"]) else None
    result: dict[str, Any] = {
        "canonical_dataset_id": text(row["canonical_dataset_id"]),
        "benchmark": text(row["benchmark"]),
        "dataset_raw": text(row["dataset_raw"]),
        "probe_source": text(row.get("probe_source", "")),
        "locator_status": text(row["locator_status"]),
        "adapter_family": text(row["adapter_family"]),
        "data_format_family": text(row["data_format_family"]),
        "primary_matrix_path": text(row["primary_matrix_path"]),
        "coordinate_path": text(row["coordinate_path"]),
        "gt_candidate_path": text(row["gt_candidate_path"]),
        "probe_status": "",
        "probe_note": "",
        "primary_exists": bool(primary and primary.exists()),
    }

    if not primary or not primary.exists():
        result["probe_status"] = "blocked_missing_primary"
        result["probe_note"] = text(row.get("block_reason", "")) or "Primary file missing."
        return result

    ext = primary.suffix.casefold()
    if ext in {".h5ad", ".h5", ".hdf5"}:
        schema = hdf5_schema(primary)
        result.update(schema)
        result["probe_status"] = schema["schema_status"] or "ok"
        if text(row["locator_status"]).startswith("blocked"):
            result["probe_note"] = text(row.get("block_reason", ""))
        return result

    if ext == ".xlsx":
        result.update(probe_xlsx(primary))
        result["probe_status"] = result.get("probe_status", "ok")
        return result

    tab = probe_tabular(primary)
    result.update(tab)
    result["probe_status"] = tab["probe_status"]
    if primary.stat().st_size > 200 * 1024 * 1024:
        result["probe_note"] = "Large tabular file sampled only with nrows=5."
    return result


def build_summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in rows:
        key = (row["benchmark"], row["adapter_family"], row["probe_status"])
        if key not in grouped:
            grouped[key] = {
                "benchmark": row["benchmark"],
                "adapter_family": row["adapter_family"],
                "probe_status": row["probe_status"],
                "dataset_count": 0,
                "examples": [],
            }
        grouped[key]["dataset_count"] += 1
        if len(grouped[key]["examples"]) < 8:
            grouped[key]["examples"].append(row["dataset_raw"])
    out: list[dict[str, Any]] = []
    for row in grouped.values():
        row["examples"] = ";".join(row["examples"])
        out.append(row)
    return sorted(out, key=lambda r: (r["benchmark"], r["probe_status"], r["adapter_family"]))


def validate(rows: list[dict[str, Any]]) -> list[str]:
    messages: list[str] = []
    if not rows:
        raise AssertionError("probe plan is empty")
    messages.append(f"Probe plan rows passed: {len(rows)}.")

    blocked = [row for row in rows if row["locator_status"].startswith("blocked")]
    if not blocked:
        raise AssertionError("blocked rows were not carried into the probe plan")
    messages.append(f"Blocked rows carried into the probe plan: {len(blocked)}.")

    by_bench = Counter(row["benchmark"] for row in rows)
    for bench in ["SDMBench", "BenchmarkST", "iSTBench", "NAR2025"]:
        if by_bench[bench] == 0:
            raise AssertionError(f"missing benchmark in probe plan: {bench}")
    messages.append("All four benchmarks are represented in the probe plan.")

    return messages


def write_readme(rows: list[dict[str, Any]], messages: list[str]) -> None:
    counts = Counter(row["probe_status"] for row in rows)
    lines = [
        "# Adapter Probe",
        "",
        "This layer performs lightweight schema probes for representative inputs only.",
        "It does not execute SpatialExplorer tools or baseline runners.",
        "",
        "## Files",
        "",
        "- `adapter_probe_plan.csv`: the selected probe rows.",
        "- `probe_results.csv`: schema/probe results for those rows.",
        "- `probe_summary.csv`: grouped counts by benchmark, adapter family, and probe status.",
        "- `validation_report.md`: self-check summary.",
        "",
        "## Probe Status Counts",
        "",
    ]
    lines.extend(f"- `{k}`: {counts[k]}" for k in sorted(counts))
    lines += [
        "",
        "## Passed Checks",
        "",
    ]
    lines.extend(f"- {msg}" for msg in messages)
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_validation_report(messages: list[str]) -> None:
    lines = [
        "# Adapter Probe Validation",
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
        "- For tabular families, decide whether a dedicated parser should read the full file or a canonical subset only.",
        "- Keep blocked rows blocked until the missing count matrices or truncated H5AD files are replaced or verified.",
        "- After the parser decision, run the actual adapter paths one family at a time.",
    ]
    (OUT / "validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    locator = pd.read_csv(LOCATOR)
    reps = pd.read_csv(REPS)
    plan = probe_plan(locator, reps)

    plan_rows = plan.to_dict(orient="records")
    messages = validate(plan_rows)

    results: list[dict[str, Any]] = []
    for _, row in plan.iterrows():
        results.append(probe_row(row))

    summary = build_summary(results)

    write_csv(OUT / "adapter_probe_plan.csv", plan_rows)
    write_csv(OUT / "probe_results.csv", results)
    write_csv(OUT / "probe_summary.csv", summary)
    write_readme(results, messages)
    write_validation_report(messages)

    print(f"Wrote {rel(OUT / 'adapter_probe_plan.csv')}")
    print(f"Wrote {rel(OUT / 'probe_results.csv')}")
    print(f"Wrote {rel(OUT / 'probe_summary.csv')}")
    print(f"Wrote {rel(OUT / 'README.md')}")
    print(f"Wrote {rel(OUT / 'validation_report.md')}")
    for msg in messages:
        print(f"CHECK: {msg}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
