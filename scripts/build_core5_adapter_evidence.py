#!/usr/bin/env python3
"""Build verified Core5 adapter evidence from completed contract trials."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_CSV = ROOT / "docs/tool_strategy/core5_verified_adapter_evidence.csv"
DEFAULT_OUT_MD = ROOT / "docs/tool_strategy/CORE5_VERIFIED_ADAPTER_EVIDENCE.md"

DEFAULT_SVG_OUTPUTS = [
    ROOT / "outputs/svg_contract_trial_20260603_execute_batch_moran_spanve/svg_trial_metrics.csv",
    ROOT / "outputs/svg_contract_trial_20260603_execute_batch_nnsvg_100/svg_trial_metrics.csv",
    ROOT / "outputs/svg_contract_trial_20260603_execute_batch_sparkx_100/svg_trial_metrics.csv",
    ROOT / "outputs/svg_contract_trial_20260603_execute_batch_spark_60/svg_trial_metrics.csv",
]


def _load_svg_rows(paths: list[Path]) -> pd.DataFrame:
    frames = []
    for path in paths:
        if path.exists():
            frame = pd.read_csv(path)
            frame["evidence_csv"] = path.as_posix()
            frames.append(frame)
    if not frames:
        return pd.DataFrame()
    data = pd.concat(frames, ignore_index=True)
    if "status" not in data.columns:
        data["status"] = "completed"
    data["status"] = data["status"].fillna("completed")
    return data


def build_core5_adapter_evidence(*, svg_outputs: list[Path], out_csv: Path, out_md: Path) -> tuple[Path, Path]:
    svg = _load_svg_rows(svg_outputs)
    rows: list[dict[str, object]] = []
    if not svg.empty:
        for method, group in svg.groupby("method", sort=True):
            completed = group[group["status"] == "completed"]
            rows.append(
                {
                    "function": "svg_detection",
                    "adapter_id": method,
                    "tool_family": method,
                    "n_datasets": int(len(group)),
                    "n_completed": int(len(completed)),
                    "n_failed": int((group["status"] == "failed").sum()),
                    "mean_aupr": completed["aupr"].mean(),
                    "mean_kendall": completed["kendall"].mean(),
                    "max_genes_observed": int(completed["n_genes_ranked"].max()) if not completed.empty else 0,
                    "evidence_csvs": ";".join(sorted(group["evidence_csv"].unique())),
                    "output_contract": "svg_result.v1",
                    "selection_note": _selection_note(str(method)),
                }
            )

    evidence = pd.DataFrame(rows)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    evidence.to_csv(out_csv, index=False)

    payload = {
        "schema_version": "core5_verified_adapter_evidence.v1",
        "source": "completed Core5 contract trial output CSVs",
        "csv": out_csv.as_posix(),
        "n_rows": int(len(evidence)),
    }
    lines = [
        "# Core5 Verified Adapter Evidence",
        "",
        "Updated: 2026-06-03",
        "",
        "This file is generated from completed Core5 contract-trial outputs. It is a verified evidence layer, not a replacement for the current registry-level capability matrix.",
        "",
        "```json",
        json.dumps(payload, indent=2, ensure_ascii=False),
        "```",
        "",
    ]
    if evidence.empty:
        lines.append("No completed adapter evidence found.")
    else:
        lines.extend(
            [
                "| function | adapter | completed/total | mean auPRC | mean Kendall | note |",
                "|---|---|---:|---:|---:|---|",
            ]
        )
        for row in evidence.sort_values(["function", "mean_aupr"], ascending=[True, False]).to_dict("records"):
            lines.append(
                "| {function} | `{adapter_id}` | {n_completed}/{n_datasets} | {mean_aupr:.6f} | {mean_kendall:.6f} | {selection_note} |".format(
                    **row
                )
            )
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_csv, out_md


def _selection_note(method: str) -> str:
    if method == "moran_i":
        return "fast baseline; strong bounded SVG batch performance"
    if method == "sparkx":
        return "current best execution mean auPRC and Kendall in bounded SVG batch; host R route"
    if method == "spark":
        return "original SPARK adapter connected but high timeout rate in bounded batch; not a default candidate"
    if method == "nnsvg":
        return "strong Kendall performance; higher runtime cost; Docker route"
    if method == "spanve":
        return "completed batch but weaker STARmap behavior in bounded run"
    return "completed contract-trial adapter"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--svg-output", type=Path, action="append", dest="svg_outputs")
    parser.add_argument("--out-csv", type=Path, default=DEFAULT_OUT_CSV)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()

    svg_outputs = args.svg_outputs or DEFAULT_SVG_OUTPUTS
    out_csv, out_md = build_core5_adapter_evidence(
        svg_outputs=svg_outputs,
        out_csv=args.out_csv,
        out_md=args.out_md,
    )
    print(f"Wrote {out_csv}")
    print(f"Wrote {out_md}")


if __name__ == "__main__":
    main()
