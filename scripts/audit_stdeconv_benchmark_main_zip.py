#!/usr/bin/env python
"""Audit the local STdeconv benchmark repository zip without running benchmarks."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "stdeconv_benchmark_main_zip_audit.v1"
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ZIP = Path("/mnt/f/STdeconv_benchmark-main.zip")
DEFAULT_AUDIT_ROOT = ROOT / "data/derived/_audits/stdeconv_benchmark_main_zip_audit_20260610"
DEFAULT_OUT_JSON = DEFAULT_AUDIT_ROOT / "stdeconv_benchmark_main_zip_audit.v1.json"
DEFAULT_OUT_MD = DEFAULT_AUDIT_ROOT / "STDECONV_BENCHMARK_MAIN_ZIP_AUDIT.md"


def _zip_entries(zip_path: Path) -> list[str]:
    with zipfile.ZipFile(zip_path) as archive:
        return archive.namelist()


def _text_hits(unpacked_root: Path) -> list[str]:
    paths = [
        str(path)
        for path in unpacked_root.rglob("*")
        if path.is_file()
        and path.suffix.lower() in {".r", ".rmd", ".py", ".md", ".txt"}
    ]
    if not paths:
        return []
    pattern = (
        "simMERFISH|gtSpotTopics|MERFISH|Out_cell_ratio|CellGrid|"
        "Results/MERFISH|MERFISH_20|MERFISH/20|MERFISH/100|"
        "ground_truth|readRDS|setwd|write.csv|JSD|RMSE"
    )
    result = subprocess.run(
        ["rg", "-n", "-i", pattern, *paths],
        text=True,
        capture_output=True,
        check=False,
    )
    return result.stdout.splitlines()


def _csv_shape(path: Path) -> dict[str, Any]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = next(reader, [])
        row_count = sum(1 for _ in reader)
    return {"file": path.name, "rows": row_count, "cols": len(header), "columns": header}


def build_audit(*, zip_path: Path, audit_root: Path) -> dict[str, Any]:
    unpacked_root = audit_root / "unpacked"
    entries = _zip_entries(zip_path)
    files = sorted(path for path in unpacked_root.rglob("*") if path.is_file())
    dirs = sorted(path for path in unpacked_root.rglob("*") if path.is_dir())
    names = [path.name for path in files]
    lower_paths = [path.as_posix().lower() for path in files]
    seqfish_result_dir = (
        unpacked_root / "STdeconv_benchmark-main/methods/seqFISH_10000_result"
    )
    seqfish_results = (
        [_csv_shape(path) for path in sorted(seqfish_result_dir.glob("*.csv"))]
        if seqfish_result_dir.is_dir()
        else []
    )
    key_text_hits = _text_hits(unpacked_root)
    extension_counts = Counter(path.suffix.lower() or "<none>" for path in files)
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "zip_path": zip_path.as_posix(),
        "zip_exists": zip_path.exists(),
        "zip_size_bytes": zip_path.stat().st_size if zip_path.exists() else 0,
        "zip_entry_count_including_dirs": len(entries),
        "unpacked_root": unpacked_root.as_posix(),
        "unpacked_file_count": len(files),
        "unpacked_dir_count": len(dirs),
        "extension_counts": dict(sorted(extension_counts.items())),
        "has_sim_merfish_20_rds": any("simmerfish_20.rds" in path for path in lower_paths),
        "has_gt_spot_topics_file": any("gtspottopics" in name.lower() for name in names),
        "has_merfish_result_dir": any("/results/merfish/" in path for path in lower_paths),
        "has_merfish_prediction_csv": any(
            "merfish" in path and path.endswith(".csv") for path in lower_paths
        ),
        "has_merfish_metric_csv": any("merfish_20.csv" in path for path in lower_paths),
        "has_seqfish_10000_result_dir": seqfish_result_dir.is_dir(),
        "seqfish_10000_result_csv_count": len(seqfish_results),
        "seqfish_10000_results": seqfish_results,
        "key_text_hit_count": len(key_text_hits),
        "key_text_hits": key_text_hits,
        "conclusion": (
            "code_and_seqfish_example_results_only_merfish_truth_still_missing"
        ),
        "blocking_missing_items_for_merfish_figure3b": [
            "simMERFISH_20.RDS",
            "gtSpotTopics spot-level composition truth",
            "Results/MERFISH/20 method prediction CSVs",
            "MERFISH_20.csv recomputed metric table",
        ],
    }


def render_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# STdeconv Benchmark Main Zip Audit",
        "",
        f"- schema: `{payload['schema_version']}`",
        f"- zip: `{payload['zip_path']}`",
        f"- zip_size_bytes: `{payload['zip_size_bytes']}`",
        f"- zip entries including dirs: `{payload['zip_entry_count_including_dirs']}`",
        f"- unpacked files: `{payload['unpacked_file_count']}`",
        f"- conclusion: `{payload['conclusion']}`",
        "",
        "This audit only inspects repository contents. It does not run deconvolution methods, scoring, or any formal leaderboard validation.",
        "",
        "## MERFISH Evidence",
        "",
        f"- simMERFISH_20.RDS present: `{payload['has_sim_merfish_20_rds']}`",
        f"- gtSpotTopics file present: `{payload['has_gt_spot_topics_file']}`",
        f"- MERFISH result directory present: `{payload['has_merfish_result_dir']}`",
        f"- MERFISH prediction CSV present: `{payload['has_merfish_prediction_csv']}`",
        f"- MERFISH metric CSV present: `{payload['has_merfish_metric_csv']}`",
        "",
        "Missing items for paper-exact `deconv_merfish_figure3b`:",
    ]
    lines.extend(
        f"- `{item}`"
        for item in payload["blocking_missing_items_for_merfish_figure3b"]
    )
    lines.extend(
        [
            "",
            "## Provided seqFISH+ Example Results",
            "",
            f"- seqFISH_10000_result dir present: `{payload['has_seqfish_10000_result_dir']}`",
            f"- result CSV count: `{payload['seqfish_10000_result_csv_count']}`",
            "",
            "| file | rows | cols |",
            "|---|---:|---:|",
        ]
    )
    for item in payload["seqfish_10000_results"]:
        lines.append(f"| {item['file']} | {item['rows']} | {item['cols']} |")
    lines.extend(["", "## Key Text Hits", ""])
    for hit in payload["key_text_hits"][:80]:
        lines.append(f"- `{hit}`")
    if len(payload["key_text_hits"]) > 80:
        lines.append(f"- ... omitted {len(payload['key_text_hits']) - 80} additional hits")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, default=DEFAULT_ZIP)
    parser.add_argument("--audit-root", type=Path, default=DEFAULT_AUDIT_ROOT)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()

    payload = build_audit(zip_path=args.zip, audit_root=args.audit_root)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    args.out_md.write_text(render_markdown(payload), encoding="utf-8")
    print(f"wrote {args.out_json}")
    print(f"wrote {args.out_md}")
    print(
        "status={status} simMERFISH_20.RDS={rds} gtSpotTopics_file={gt} "
        "seqfish_result_csvs={seqfish}".format(
            status=payload["conclusion"],
            rds=payload["has_sim_merfish_20_rds"],
            gt=payload["has_gt_spot_topics_file"],
            seqfish=payload["seqfish_10000_result_csv_count"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
