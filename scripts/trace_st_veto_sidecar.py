"""Write a rank-veto verdict beside a retained run, changing nothing in it.

PAS scores a result and a fitted threshold turns that score into a confidence
label. This adds a second, independent reading of the same retained artifacts:
does the result beat controls generated from itself? Something with no signal
clears that with probability 1/(n_null+1) by exchangeability -- a rate known
before any data is seen and needing no calibration set, which is the one thing
the PAS cap cannot offer because tau was fitted on labelled pairs.

It runs offline over artifacts already on disk. No tool is re-run, no existing
file is touched, no confidence label moves. The verdict lands in its own sidecar
so the run's own numbers stay exactly as they were reported.

Usage: trace_st_veto_sidecar.py [--root outputs/final_19_benchmark] [--n-null 20]
"""
from __future__ import annotations

import argparse, json, os, sys, time, warnings
warnings.filterwarnings("ignore"); os.environ.setdefault("MPLBACKEND", "Agg")
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

import anndata as ad
import numpy as np
import pandas as pd

from trace_st.falsification import evaluate_spatial_domains, spatial_signal_excess

SIDECAR = "trace_st_rank_veto.v1.json"
SCHEMA = "spatial-explorer.rank-veto.v1"

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("--root", default="outputs/final_19_benchmark")
ap.add_argument("--n-null", type=int, default=20)
ap.add_argument("--top-n", type=int, default=50)
ap.add_argument("--max-spots", type=int, default=0,
                help="subsample above this many spots; 0 keeps every spot")
ap.add_argument("--max-genes", type=int, default=4000,
                help="cap the background scan; the claimed genes are always kept")
ap.add_argument("--only", default="", help="comma-separated run names")
ap.add_argument("--overwrite", action="store_true")
args = ap.parse_args()

WANT = {n.strip() for n in args.only.split(",") if n.strip()}


def claimed_genes(run: Path) -> list[str]:
    table = run / "csv" / "spatial_variable_genes.csv"
    if not table.is_file():
        return []
    frame = pd.read_csv(table)
    for column in ("gene", "feature_name"):
        if column in frame.columns:
            return [str(x) for x in frame[column]]
    return []


rows = []
for run in sorted(p for p in (ROOT / args.root).iterdir() if p.is_dir()):
    if WANT and run.name not in WANT:
        continue
    out_path = run / SIDECAR
    if out_path.is_file() and not args.overwrite:
        print(f"{run.name}: sidecar exists, skipping", flush=True); continue
    cache = run / "data" / "adata_cache.h5ad"
    if not cache.is_file():
        print(f"{run.name}: no retained cache", flush=True); continue

    start = time.time()
    adata = ad.read_h5ad(cache)
    if "spatial" not in adata.obsm:
        print(f"{run.name}: no coordinates", flush=True); del adata; continue
    coords = np.asarray(adata.obsm["spatial"], dtype=float)
    keep = np.arange(adata.n_obs)
    if args.max_spots and adata.n_obs > args.max_spots:
        keep = np.sort(np.random.default_rng(0).choice(
            adata.n_obs, args.max_spots, replace=False))
        coords = coords[keep]
    matrix = adata.X[keep] if len(keep) != adata.n_obs else adata.X
    matrix = matrix.toarray() if hasattr(matrix, "toarray") else np.asarray(matrix)

    payload = {
        "schema_version": SCHEMA, "run": run.name,
        "n_spots_used": int(len(coords)), "n_spots_total": int(adata.n_obs),
        "n_genes": int(adata.n_vars), "n_null": args.n_null,
        "gene_panel_cap": int(args.max_genes), "gene_panel_seed": 0,
        "per_item_false_pass_rate": round(1.0 / (args.n_null + 1), 6),
        "truth_used": False,
        "note": "an empty veto is absence of failure evidence, never a positive "
                "finding; the rate above is what something with no signal clears "
                "by chance, known without labels",
    }

    # ---- SVG: are the genes this run claimed spatially variable?
    all_genes = [str(g) for g in adata.var_names]
    claimed = [g for g in claimed_genes(run) if g in set(all_genes)][: args.top_n]

    # Cost is spots x genes x permutations, so a 33538-gene section would run an
    # hour where a 160-gene panel runs a minute. The claimed genes are always
    # scanned; the rest are a random background, which is all the null-count
    # statistic needs. The seed is fixed and the examined count is recorded, so
    # the verdict on what the run actually claimed is exact either way.
    order = {g: i for i, g in enumerate(all_genes)}
    columns = sorted({order[g] for g in claimed})
    if args.max_genes and adata.n_vars > args.max_genes:
        background = np.random.default_rng(0).choice(
            adata.n_vars, min(args.max_genes, adata.n_vars), replace=False)
        columns = sorted(set(columns) | set(int(i) for i in background))
    else:
        columns = list(range(adata.n_vars))
    genes = [all_genes[i] for i in columns]
    # The same gene set feeds both axes. The domain battery's second axis runs
    # k-means and its geometric controls over this matrix, so handing it all
    # 33538 genes cost thirty minutes a section where the gene axis cost one.
    # Subsampling hits the observed partition and its controls alike, so it
    # spends power rather than loosening the verdict -- the conservative
    # direction. n_genes_examined records what was actually read.
    panel = matrix[:, columns]
    axis = spatial_signal_excess(panel, coords, n_null=args.n_null)
    supported = np.asarray(axis["per_gene_supported"], dtype=bool)
    index = {g: i for i, g in enumerate(genes)}
    claimed_supported = [g for g in claimed if supported[index[g]]]
    payload["svg"] = {
        "n_genes_examined": len(genes),
        "n_supported_genes": int(supported.sum()),
        "expected_under_null": round(float(axis["expected_supported_under_null"]), 1),
        "count_exceeds_null": bool(axis["count_exceeds_null"]),
        "n_claimed_examined": len(claimed),
        "n_claimed_supported": len(claimed_supported),
        "claimed_supported_fraction": (
            round(len(claimed_supported) / len(claimed), 4) if claimed else None),
        "hard_veto": [] if axis["count_exceeds_null"] else ["spatial_signal_excess"],
    }

    # ---- SDD: do the retained partitions beat their own controls?
    domains = {}
    for column in [c for c in adata.obs.columns if c.lower().endswith("_domains")]:
        labels = pd.Categorical(adata.obs[column][keep]).codes
        if len(np.unique(labels)) < 2:
            continue
        space = panel
        verdict = evaluate_spatial_domains(space, coords, labels, n_null=args.n_null)
        record = verdict.to_dict()
        domains[column] = {
            "n_domains": record["n_domains"],
            "n_supported_domains": record["resolution"]["n_supported_domains"],
            "hard_veto": record["hard_veto"],
            "coherence_exceeds": record["axis1_spatial_coherence"]["exceeds_all_random_draws"],
            "separability_exceeds": record["axis2_expression_separability"]["exceeds_all_geometric_controls"],
        }
    payload["sdd"] = domains
    payload["seconds"] = round(time.time() - start, 1)

    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    rows.append({"run": run.name, "n_spots": payload["n_spots_used"],
                 "n_genes": payload["n_genes"],
                 "svg_supported": payload["svg"]["n_supported_genes"],
                 "svg_expected": payload["svg"]["expected_under_null"],
                 "svg_veto": bool(payload["svg"]["hard_veto"]),
                 "claimed_supported": payload["svg"]["claimed_supported_fraction"],
                 "sdd_partitions": len(domains),
                 "sdd_vetoed": sum(1 for d in domains.values() if d["hard_veto"]),
                 "seconds": payload["seconds"]})
    print(f"{run.name:<44} svg {payload['svg']['n_supported_genes']:>5}"
          f"/{payload['svg']['n_genes_examined']:<6} (exp {payload['svg']['expected_under_null']:>6.1f})"
          f"  claimed {payload['svg']['claimed_supported_fraction']}"
          f"  sdd {len(domains)} partitions, {sum(1 for d in domains.values() if d['hard_veto'])} vetoed"
          f"  {payload['seconds']}s", flush=True)
    del adata, matrix

if rows:
    frame = pd.DataFrame(rows)
    summary = ROOT / "outputs/trace_st_veto/summary.csv"
    summary.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(summary, index=False)
    print(f"\nwrote {summary} ({len(rows)} runs)")
