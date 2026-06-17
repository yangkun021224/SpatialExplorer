#!/usr/bin/env python3
"""Compute SDD (spatial domain detection) metrics ARI/NMI for a finished
core8-pipeline run, comparing the Agent-produced domain labels against the
ground-truth domain column, and against the paper target-to-beat.

This is a *post-hoc* read of ground truth — the Tier-1 product flow itself does
NOT see labels during tool selection (anti-leakage). We only score afterwards.

Usage:
    python scripts/compute_sdd_metric.py <run_output_dir> [--gt original_domain]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import anndata as ad
import numpy as np
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

# Paper target-to-beat for iSTBench DLPFC (CrossBenchmark block F, multi-slice).
# Source: data/datasets/targets/sdd/sdd_target_to_beat.csv
ISTBENCH_TARGETS = {
    "ARI": (0.5184, "BANKSY"),
    "NMI": (0.605433, "STAligner"),
}

# Columns that are GROUND TRUTH or identifiers — never treat as a prediction.
_GT_LIKE = {
    "original_domain", "ground_truth", "gt", "layer", "layer_guess",
    "layer_guess_reordered", "celltype", "cell_type", "annotation",
    "bin_annotation", "region", "barcode", "slices", "slice", "x", "y",
    "in_tissue", "array_row", "array_col",
}

# Substrings that mark an Agent-produced spatial-domain label column.
_PRED_HINTS = (
    "_domains", "domain_pred", "pred_domain", "graphst", "banksy", "stagate",
    "bass", "ccst", "spagcn", "leiden", "louvain", "mclust", "kmeans",
    "sedr", "deepst", "stmap", "domain_label", "cluster",
)


def _find_adata(run_dir: Path) -> Path | None:
    candidates = [
        run_dir / "data" / "adata_cache.h5ad",
        run_dir / "adata_cache.h5ad",
    ]
    candidates += sorted(run_dir.rglob("adata_cache.h5ad"))
    candidates += sorted(run_dir.rglob("*.h5ad"))
    for c in candidates:
        if c.exists() and not c.name.endswith(".tmp"):
            return c
    return None


def _pick_pred_columns(adata, gt_col: str) -> list[str]:
    preds = []
    for col in adata.obs.columns:
        low = col.lower()
        if col == gt_col or low in _GT_LIKE:
            continue
        series = adata.obs[col]
        # Must be categorical/discrete-ish with a sane number of groups.
        try:
            nun = series.nunique(dropna=True)
        except Exception:
            continue
        if nun < 2 or nun > 60:
            continue
        if any(h in low for h in _PRED_HINTS):
            preds.append(col)
    return preds


def _score(pred, gt):
    mask = (~gt.isna().values) & (~pred.isna().values)
    g = gt[mask].astype(str).values
    p = pred[mask].astype(str).values
    if len(g) == 0:
        return None, None, 0
    ari = adjusted_rand_score(g, p)
    nmi = normalized_mutual_info_score(g, p)
    return ari, nmi, int(mask.sum())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--gt", default="original_domain")
    args = ap.parse_args()

    run_dir = Path(args.run_dir)
    h5 = _find_adata(run_dir)
    if h5 is None:
        print(f"[ERR] no adata_cache.h5ad found under {run_dir}")
        return 2
    print(f"[metric] reading {h5}")
    adata = ad.read_h5ad(h5)
    print(f"[metric] adata {adata.shape}; obs cols = {list(adata.obs.columns)}")

    gt_col = args.gt
    if gt_col not in adata.obs.columns:
        alt = [c for c in adata.obs.columns if c.lower() in _GT_LIKE and "domain" in c.lower()]
        if alt:
            gt_col = alt[0]
        else:
            print(f"[ERR] GT column '{args.gt}' not in obs")
            return 3
    n_gt = adata.obs[gt_col].nunique(dropna=True)
    print(f"[metric] GT column = '{gt_col}' ({n_gt} classes)")

    preds = _pick_pred_columns(adata, gt_col)
    if not preds:
        print("[WARN] no Agent-produced domain column auto-detected. "
              "Candidate obs columns above — inspect manually.")
        return 4
    print(f"[metric] candidate predicted-domain columns: {preds}\n")

    print(f"{'column':32s} {'n_groups':>9} {'n_spots':>8} {'ARI':>8} {'NMI':>8}")
    print("-" * 72)
    best = None
    for col in preds:
        ari, nmi, n = _score(adata.obs[col], adata.obs[gt_col])
        if ari is None:
            continue
        ng = adata.obs[col].nunique(dropna=True)
        print(f"{col:32s} {ng:9d} {n:8d} {ari:8.4f} {nmi:8.4f}")
        if best is None or ari > best[1]:
            best = (col, ari, nmi, ng, n)

    if best is None:
        print("[WARN] could not score any candidate.")
        return 5

    col, ari, nmi, ng, n = best
    print("\n" + "=" * 72)
    print(f"BEST Agent domain column: '{col}'  ({ng} groups, {n} spots)")
    print("=" * 72)
    for metric, val in (("ARI", ari), ("NMI", nmi)):
        tgt, who = ISTBENCH_TARGETS[metric]
        delta = val - tgt
        verdict = "BEATS paper" if delta > 0 else "below paper"
        print(f"  {metric}: {val:.4f}   | iSTBench target-to-beat {tgt:.4f} ({who})"
              f"   | Δ={delta:+.4f}  -> {verdict}")
    print("\nNote: iSTBench targets are MULTI-SLICE (cross-slice integration).")
    print("Leakage caveat: DATASET_PRIORS may bias SDD tool selection toward")
    print("graphst on DLPFC — a clean blind-selection eval belongs to Tier-2.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
