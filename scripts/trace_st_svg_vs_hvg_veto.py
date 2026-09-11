#!/usr/bin/env python3
"""Re-run the paper's central SVG-versus-HVG test without any ground truth.

The benchmark establishes "the blind SVG list beats a naive HVG list" by taking
both lists as features, clustering, and scoring the clusters against annotated
domains (``core8_figures`` around the ``beats_hvg`` record). That needs labels,
so it can be run on the twelve DLPFC sections and nowhere a reference is absent
-- which is every real deployment.

The rank veto asks a question the same two lists can answer with no labels: how
many genes in each list beat their own values with the spots shuffled? A gene
clears by chance with probability 1/(n_null+1) by exchangeability, so both arms
are measured against the same known yardstick and the comparison is a difference
of two counts with a stated false-pass rate, not a score against an annotation.

The HVG arm reproduces the benchmark's protocol exactly: the same normalisation,
scanpy's default flavour, and the same number of genes the SVG list contributed,
so what differs between the arms is the selection rule and nothing else.

Both arms are scored on the cache's own expression matrix. A gene's verdict
depends only on its own values and the shared spot permutation, which is fixed
by the seed and the spot count, so scoring the two lists together gives exactly
the verdict each gene would receive in a whole-transcriptome scan -- this is an
exact restatement of the test, not a cheaper approximation of it.
"""

from __future__ import annotations

import argparse
import csv
import json
import time
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")

import anndata  # noqa: E402
import pandas as pd  # noqa: E402
import scanpy as sc  # noqa: E402
from scipy.stats import fisher_exact  # noqa: E402

import sys  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from trace_st.falsification import spatial_signal_excess  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "spatial-explorer.svg-vs-hvg-veto.v1"

ap = argparse.ArgumentParser()
ap.add_argument("--root", default="outputs/final_19_benchmark")
ap.add_argument("--n-null", type=int, default=20)
ap.add_argument("--only", default="")
# The benchmark's own comparison takes the top 2000 SVG genes and the same count
# of HVGs (core8_figures.compute_svg_downstream_metric, top_n=2000). On a 160- or
# 500-gene targeted panel that ceiling is the whole panel, so both arms receive
# almost the same genes and the comparison has nothing left to separate. Running
# several lengths shows where the selection actually has room to differ.
ap.add_argument("--top-n", type=int, default=2000)
ap.add_argument("--out", default="")
args = ap.parse_args()
WANT = {n.strip() for n in args.only.split(",") if n.strip()}


def svg_genes(run: Path) -> list[str]:
    path = run / "csv" / "spatial_variable_genes.csv"
    if not path.exists():
        return []
    frame = pd.read_csv(path)
    column = "gene" if "gene" in frame.columns else (
        "feature_name" if "feature_name" in frame.columns else frame.columns[0])
    return [str(g) for g in frame[column].tolist()]


rows = []
for run in sorted((ROOT / args.root).iterdir()):
    if not run.is_dir() or (WANT and run.name not in WANT):
        continue
    cache = run / "data" / "adata_cache.h5ad"
    if not cache.exists():
        continue
    claimed = svg_genes(run)
    if not claimed:
        print(f"{run.name}: no SVG list", flush=True)
        continue

    start = time.time()
    adata = anndata.read_h5ad(cache)
    if "spatial" not in adata.obsm:
        print(f"{run.name}: no coordinates", flush=True)
        del adata
        continue
    coords = np.asarray(adata.obsm["spatial"], dtype=float)[:, :2]
    names = [str(g) for g in adata.var_names]
    present = [g for g in dict.fromkeys(claimed) if g in set(names)][: args.top_n]
    if len(present) < 5:
        print(f"{run.name}: fewer than five SVG genes present", flush=True)
        del adata
        continue

    # The benchmark's own HVG baseline, reproduced: normalise when the matrix
    # still looks like counts, then take as many genes as the SVG list gave.
    hv = adata.copy()
    dense = hv.X.toarray() if hasattr(hv.X, "toarray") else np.asarray(hv.X)
    if float(np.nanmax(np.asarray(dense, dtype=float))) > 50:
        sc.pp.normalize_total(hv, target_sum=1e4)
        sc.pp.log1p(hv)
    sc.pp.highly_variable_genes(hv, n_top_genes=int(min(len(present), hv.n_vars - 1)))
    hvg = [str(g) for g in hv.var_names[hv.var["highly_variable"].to_numpy()]]
    del hv

    order = {g: i for i, g in enumerate(names)}
    union = sorted({order[g] for g in present} | {order[g] for g in hvg if g in order})
    matrix = adata.X[:, union]
    matrix = matrix.toarray() if hasattr(matrix, "toarray") else np.asarray(matrix)
    index = {names[c]: i for i, c in enumerate(union)}

    axis = spatial_signal_excess(matrix, coords, n_null=args.n_null)
    supported = np.asarray(axis["per_gene_supported"], dtype=bool)
    svg_hits = int(sum(supported[index[g]] for g in present))
    hvg_hits = int(sum(supported[index[g]] for g in hvg if g in index))
    n_hvg = len([g for g in hvg if g in index])
    rate = 1.0 / (args.n_null + 1)
    overlap = len(set(present) & set(hvg))

    # Two gene lists of the same length from one section, each gene either
    # clearing its own null or not. That is a 2x2 of list against outcome, so
    # Fisher's exact test is the comparison -- a binomial on the split of the
    # combined hits would ignore the denominators and understate a difference
    # between, say, 50 of 50 and 33 of 50.
    table = [[svg_hits, len(present) - svg_hits], [hvg_hits, n_hvg - hvg_hits]]
    p_diff = float(fisher_exact(table, alternative="greater")[1]) if n_hvg else 1.0

    row = {
        "run": run.name,
        "top_n": args.top_n,
        "n_spots": int(adata.n_obs),
        "n_genes_total": int(adata.n_vars),
        "n_svg": len(present),
        "n_hvg": n_hvg,
        "overlap": overlap,
        "svg_supported": svg_hits,
        "hvg_supported": hvg_hits,
        "expected_under_null_svg": round(len(present) * rate, 2),
        "expected_under_null_hvg": round(n_hvg * rate, 2),
        "svg_fraction": round(svg_hits / len(present), 4),
        "hvg_fraction": round(hvg_hits / n_hvg, 4) if n_hvg else None,
        "svg_beats_hvg": svg_hits > hvg_hits,
        "p_fisher_svg_greater": float(f"{p_diff:.3g}"),
        "n_null": args.n_null,
        "per_item_false_pass_rate": rate,
        "truth_used": False,
        "seconds": round(time.time() - start, 1),
    }
    rows.append(row)
    (run / f"trace_st_svg_vs_hvg.top{args.top_n}.v1.json").write_text(
        json.dumps({"schema_version": SCHEMA, **row}, indent=2))
    print(f"{run.name:<44} SVG {svg_hits:>3}/{len(present):<3}"
          f"  HVG {hvg_hits:>3}/{n_hvg:<3}  (exp {len(present) * rate:.1f})"
          f"  overlap {overlap:>3}  p={p_diff:.3g}  {row['seconds']}s", flush=True)
    del adata, matrix

if rows:
    out = ROOT / (args.out or f"outputs/trace_st_veto/svg_vs_hvg_top{args.top_n}.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    wins = sum(1 for r in rows if r["svg_beats_hvg"])
    ties = sum(1 for r in rows if r["svg_supported"] == r["hvg_supported"])
    print(f"\nSVG holds up more often on {wins}/{len(rows)} sections"
          f" ({ties} tied); wrote {out}")
