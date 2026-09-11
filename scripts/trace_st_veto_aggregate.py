#!/usr/bin/env python3
"""Collect the per-run rank-veto sidecars into one table for the figures.

The sidecars are written by ``trace_st_veto_sidecar.py``, one per retained run19
directory. This reads them back and emits a single tidy CSV plus the two counts
a figure needs: how many genes cleared their own spatial null against how many
the null predicts, and how many retained partitions the domain battery vetoed.

No truth is read here and none is read upstream. The expected count under the
null is ``n_genes / (n_null + 1)`` by exchangeability, so every row carries its
own yardstick and the comparison needs no calibration set.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
from scipy.stats import binom

ROOT = Path(__file__).resolve().parents[1]

ap = argparse.ArgumentParser()
ap.add_argument("--root", default="outputs/final_19_benchmark")
ap.add_argument("--out", default="outputs/trace_st_veto/veto_table.csv")
args = ap.parse_args()

rows: list[dict] = []
per_partition: list[dict] = []
for path in sorted((ROOT / args.root).glob("*/trace_st_rank_veto.v1.json")):
    payload = json.loads(path.read_text())
    svg = payload.get("svg") or {}
    domains = payload.get("sdd") or {}
    n_examined = int(svg.get("n_genes_examined") or svg.get("n_genes") or 0)
    n_null = int(payload.get("n_null", 0))
    supported = int(svg.get("n_supported_genes") or 0)
    rate = 1.0 / (n_null + 1) if n_null else float("nan")
    expected = n_examined * rate
    rows.append({
        "run": payload.get("run") or path.parent.name,
        "n_spots": payload.get("n_spots_used") or payload.get("n_spots_total"),
        "n_genes_total": payload.get("n_genes"),
        "n_genes_examined": n_examined,
        "n_null": n_null,
        "per_item_false_pass_rate": rate,
        "svg_supported": supported,
        "svg_expected_under_null": round(expected, 2),
        "svg_excess_ratio": round(supported / expected, 2) if expected else None,
        # One-sided binomial: could this many genes have cleared by chance alone?
        "svg_count_p": float(binom.sf(supported - 1, n_examined, rate)) if n_examined else None,
        "n_claimed": svg.get("n_claimed_examined"),
        "claimed_supported_fraction": svg.get("claimed_supported_fraction"),
        "sdd_partitions": len(domains),
        "sdd_vetoed": sum(1 for d in domains.values() if d.get("hard_veto")),
        "sdd_veto_reasons": ";".join(sorted({
            r for d in domains.values() for r in (d.get("hard_veto") or ())})),
        "sdd_columns": ";".join(sorted(domains)),
        "seconds": payload.get("seconds"),
    })
    # One row per retained partition too: run19 kept more than one tool's labels
    # on several sections, so the veto can be read per tool rather than pooled.
    for column, record in sorted(domains.items()):
        per_partition.append({
            "run": payload.get("run") or path.parent.name,
            "partition": column,
            "n_domains": record.get("n_domains"),
            "n_supported_domains": record.get("n_supported_domains"),
            "vetoed": bool(record.get("hard_veto")),
            "veto_reasons": ";".join(record.get("hard_veto") or ()),
        })

if not rows:
    raise SystemExit("no sidecars found; run trace_st_veto_sidecar.py first")

frame = pd.DataFrame(rows).sort_values("run")
out = ROOT / args.out
out.parent.mkdir(parents=True, exist_ok=True)
frame.to_csv(out, index=False)
if per_partition:
    parts = pd.DataFrame(per_partition).sort_values(["run", "partition"])
    parts.to_csv(out.with_name("veto_partitions.csv"), index=False)

print(frame[["run", "n_genes_examined", "svg_supported", "svg_expected_under_null",
             "svg_excess_ratio", "claimed_supported_fraction",
             "sdd_partitions", "sdd_vetoed"]].to_string(index=False))
print(f"\n{len(frame)} runs -> {out}")
claimed = frame["claimed_supported_fraction"].dropna()
if len(claimed):
    print(f"claimed lists fully supported: {(claimed == 1.0).sum()}/{len(claimed)}"
          f"   median fraction {claimed.median():.3f}")
print(f"partitions vetoed: {int(frame.sdd_vetoed.sum())} of {int(frame.sdd_partitions.sum())}")
if per_partition:
    print("\n--- per partition ---")
    print(pd.DataFrame(per_partition).sort_values(["run", "partition"]).to_string(index=False))
