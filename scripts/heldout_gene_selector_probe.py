#!/usr/bin/env python3
"""Does a partition still separate the data in genes it never saw?

PAS -- the criterion that decides which column the pipeline delivers -- measures
spatial smoothness, and banksy optimises spatial smoothness by construction. Its
three large failures on run20 were all "picked banksy". Measured over run20's
finished datasets, rho(PAS, ARI) has median -0.203: directionally right, barely
informative.

This scores each candidate partition by a different question, one that separates
the two things PAS conflates. Split the genes in half; compute the partition's
Calinski-Harabasz ratio using ONLY the half it never touched. A partition that
reflects transcriptomic structure stays separated there; one that reflects only
spatial smoothing collapses.

Rule and acceptance criteria are frozen in docs/tier2/prereg/heldout_gene_selector.md.
Truth is opened afterwards, to score the question, and feeds nothing.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

R_SPLITS = 5          # frozen by the prereg
SPLIT_SEED = 0        # frozen by the prereg
BASELINE_DLPFC12 = 0.5814
DLPFC = tuple(f"dlpfc1515{n:02d}_visium" for n in (7, 8, 9, 10)) + \
        tuple(f"dlpfc1516{n:02d}_visium" for n in (69, 70, 71, 72, 73, 74, 75, 76))


def _ch_on_heldout(X: np.ndarray, labels: np.ndarray, gene_idx: np.ndarray) -> float:
    """Calinski-Harabasz using only `gene_idx` columns. Higher = better separated."""
    Xh = X[:, gene_idx]
    n, _ = Xh.shape
    codes, uniq = pd.factorize(pd.Series(labels))
    k = len(uniq)
    if k < 2 or n <= k:
        return float("nan")
    grand = Xh.mean(axis=0)
    between = 0.0
    within = 0.0
    for c in range(k):
        m = codes == c
        nc = int(m.sum())
        if nc == 0:
            continue
        cen = Xh[m].mean(axis=0)
        between += nc * float(np.sum((cen - grand) ** 2))
        within += float(np.sum((Xh[m] - cen) ** 2))
    if within <= 0:
        return float("inf")
    return (between / (k - 1)) / (within / (n - k))


def score_partitions(cache: Path, cols: list[str]) -> dict[str, float]:
    import anndata as ad
    a = ad.read_h5ad(cache)
    X = a.X
    X = np.asarray(X.todense()) if hasattr(X, "todense") else np.asarray(X)
    X = X.astype(np.float32, copy=False)
    rng = np.random.default_rng(SPLIT_SEED)
    n_genes = X.shape[1]
    out: dict[str, list[float]] = {c: [] for c in cols}
    for _ in range(R_SPLITS):
        perm = rng.permutation(n_genes)
        heldout = perm[n_genes // 2:]          # the half no partition was fitted on
        for c in cols:
            lab = a.obs[c].astype(str).values
            out[c].append(_ch_on_heldout(X, lab, heldout))
    del a
    return {c: float(np.nanmean(v)) for c, v in out.items()}


def main() -> int:
    from run_agent import DATASETS
    from score_blind_run import score as score_run
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        ROOT / "outputs/run20_trace_st_20260913"
    rows = []
    for done in sorted(run.glob("*.DONE")):
        key = done.stem
        d = run / key
        cache = d / "data" / "adata_cache.h5ad"
        if not cache.exists():
            continue
        try:
            r = score_run(d, (DATASETS.get(key) or {}).get("h5ad_path"))
        except SystemExit:
            continue
        ari = {x["column"]: x["ari"] for x in r["rows"]}
        cols = sorted(ari)
        if len(cols) < 2:
            continue
        ch = score_partitions(cache, cols)
        pick_d = max(ch, key=lambda c: (ch[c] if np.isfinite(ch[c]) else -np.inf))
        prim = None
        res = d / "result.json"
        if res.exists():
            try:
                v = (json.loads(res.read_text()).get("report") or {}
                     ).get("partition_verdicts") or {}
                prim = next((c for c, x in v.items()
                             if isinstance(x, dict) and x.get("is_primary")), None)
            except (json.JSONDecodeError, OSError):
                pass
        rows.append(dict(dataset=key, dlpfc=key in DLPFC,
                         A=ari.get(prim), A_col=prim,
                         D=ari[pick_d], D_col=pick_d,
                         ch={c: round(ch[c], 3) for c in cols},
                         ari={c: ari[c] for c in cols}))
    print(f"{'dataset':<30}{'A(PAS)':>9} {'':<11}{'D(留出基因)':>12} {'':<11}{'D-A':>8}")
    for x in rows:
        if x["A"] is None:
            continue
        print(f"{x['dataset'][:30]:<30}{x['A']:>9.4f} {x['A_col'].replace('_domains',''):<11}"
              f"{x['D']:>12.4f} {x['D_col'].replace('_domains',''):<11}{x['D']-x['A']:>+8.4f}")
    ok = [x for x in rows if x["A"] is not None]
    A = np.array([x["A"] for x in ok]); D = np.array([x["D"] for x in ok])
    dl = [x for x in ok if x["dlpfc"]]
    nd = [x for x in ok if not x["dlpfc"]]
    verdict = {}
    if dl:
        dD = float(np.mean([x["D"] for x in dl])); dA = float(np.mean([x["A"] for x in dl]))
        verdict["c1_dlpfc12_D_vs_baseline"] = {"D": round(dD, 4),
                                               "baseline": BASELINE_DLPFC12,
                                               "passed": dD >= BASELINE_DLPFC12}
        print(f"\nDLPFC(n={len(dl)}): A={dA:.4f}  D={dD:.4f}  基准={BASELINE_DLPFC12}")
    verdict["c2_mean_gain"] = {"gain": round(float(D.mean() - A.mean()), 4),
                               "passed": bool(D.mean() - A.mean() >= 0.02)}
    verdict["c3_worst_drop"] = {"worst": round(float((D - A).min()), 4),
                                "passed": bool((D - A).min() > -0.10)}
    if nd:
        g = float(np.mean([x["D"] for x in nd]) - np.mean([x["A"] for x in nd]))
        verdict["c4_non_dlpfc"] = {"gain": round(g, 4), "n": len(nd),
                                   "passed": bool(g > -0.05)}
    verdict["VERDICT"] = ("ACCEPT" if all(v.get("passed") for v in verdict.values()
                                          if isinstance(v, dict)) else "REJECT")
    print()
    for k2, v in verdict.items():
        print(f"{k2}: {json.dumps(v) if isinstance(v, dict) else v}")
    dest = run / "heldout_gene_selector.json"
    dest.write_text(json.dumps({"rows": rows, "verdict": verdict}, indent=2))
    print(f"\nwritten: {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
