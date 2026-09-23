#!/usr/bin/env python3
"""Can fusing the tools' EMBEDDINGS beat the best single tool?

The consensus fuses at the LABEL level, and labels are a lossy quantisation of
the representation: two tools that draw the same boundary one row of spots apart
look inconsistent to a co-association matrix and nearly identical in embedding
space. Measured on run20's twelve DLPFC slices, that late fusion scores 0.5403
against a best-member mean of 0.5952 and beats the best member on only 3 of 12 --
it is not buying an ensemble gain.

Selection cannot fix this: the per-slice oracle over the four-tool pool is
0.5952 against a 0.5814 baseline, so a perfect blind selector is worth +0.0138,
and three blind criteria have already failed (PAS, member agreement, held-out
gene CH). Only something that can EXCEED the best member raises the ceiling.

Rule and acceptance criteria frozen in docs/tier2/prereg/embedding_fusion.md.
Three slices first -- falsify cheaply before touching the architecture.
"""
from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "baselines" / "runners"))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402
from sklearn.metrics import adjusted_rand_score  # noqa: E402
from scipy.cluster.hierarchy import fcluster, linkage  # noqa: E402
from scipy.spatial.distance import squareform  # noqa: E402

SLICES = ["dlpfc151507_visium", "dlpfc151669_visium", "dlpfc151673_visium"]
TOOLS = ["graphst", "stagate", "banksy", "novae"]
RUN = ROOT / "outputs/run20_trace_st_20260913"
SEED = 0


def _embedding_after(adata, before: set[str]) -> tuple[str, np.ndarray] | None:
    """Whatever obsm key the runner added that is not the spatial coordinates."""
    new = [k for k in adata.obsm.keys() if k not in before
           and not k.startswith("spatial")]
    if not new:
        return None
    # Prefer the widest -- the representation, not a 2-D projection of it.
    key = max(new, key=lambda k: np.asarray(adata.obsm[k]).shape[1])
    v = np.asarray(adata.obsm[key], dtype=np.float32)
    return (key, v) if v.ndim == 2 and v.shape[1] >= 2 else None


def _run_tool(tool: str, adata, k: int):
    from baselines.runners._common import set_seed
    mod = __import__(f"baselines.runners.{tool}_runner", fromlist=["run"])
    set_seed(SEED)
    ad2 = adata.copy()
    before = set(ad2.obsm.keys())
    t0 = time.time()
    col, method = mod.run(ad2, n_clusters=k, seed=SEED)
    emb = _embedding_after(ad2, before)
    labels = ad2.obs[col].astype(str).values if col in ad2.obs.columns else None
    return dict(labels=labels, emb=emb, seconds=round(time.time() - t0, 1),
                method=method)


def _fuse(embs: dict[str, np.ndarray], k: int) -> np.ndarray:
    """z-score each, cut every one to the SMALLEST embedding's width, concatenate.

    d is the minimum width across the tools present, so it is set by the data
    rather than chosen. No weights: a weight would be a tunable, and the prereg
    forbids one.
    """
    d = min(v.shape[1] for v in embs.values())
    parts = []
    for name in sorted(embs):
        v = embs[name]
        v = (v - v.mean(0)) / (v.std(0) + 1e-8)
        parts.append(PCA(n_components=d, random_state=SEED).fit_transform(v)
                     if v.shape[1] > d else v)
    Z = np.hstack(parts)
    Z = (Z - Z.mean(0)) / (Z.std(0) + 1e-8)
    # Same cutter the live consensus uses, on euclidean distance in fused space.
    from scipy.spatial.distance import pdist
    return fcluster(linkage(pdist(Z), method="average"), k, "maxclust").astype(str)


def main() -> int:
    import anndata as ad
    from score_blind_run import TRUTH_COLS
    results = []
    for key in SLICES:
        cache = RUN / key / "data" / "adata_cache.h5ad"
        if not cache.exists():
            print(f"{key}: no cache, skipped")
            continue
        a = ad.read_h5ad(cache)
        truth_col = next((c for c in TRUTH_COLS if c in a.obs.columns), None)
        if truth_col is None:
            print(f"{key}: no truth column, skipped")
            continue
        truth = a.obs[truth_col].astype(str).values
        k = int(pd.Series(truth).nunique())
        base = a[:, :].copy()
        del a
        per_tool, embs = {}, {}
        for t in TOOLS:
            try:
                r = _run_tool(t, base, k)
            except Exception as e:
                print(f"  {key} {t}: FAILED {type(e).__name__}: {str(e)[:90]}")
                continue
            if r["labels"] is not None:
                per_tool[t] = round(float(adjusted_rand_score(truth, r["labels"])), 4)
            if r["emb"] is not None:
                embs[t] = r["emb"][1]
                print(f"  {key} {t}: ARI={per_tool.get(t)} emb={r['emb'][0]}"
                      f"{r['emb'][1].shape} {r['seconds']}s")
            else:
                print(f"  {key} {t}: ARI={per_tool.get(t)} NO EMBEDDING EXPOSED"
                      f" {r['seconds']}s")
        row = dict(slice=key, k=k, truth_col=truth_col, members=per_tool,
                   embedded_tools=sorted(embs))
        if len(embs) >= 2:
            fl = _fuse(embs, k)
            row["fused"] = round(float(adjusted_rand_score(truth, fl)), 4)
        row["best_member"] = max(per_tool.values()) if per_tool else None
        row["best_member_col"] = (max(per_tool, key=per_tool.get)
                                  if per_tool else None)
        results.append(row)
        print(f"  {key}: fused={row.get('fused')} best_member={row['best_member']}"
              f" ({row['best_member_col']})  members={per_tool}\n")
        del base

    ok = [r for r in results if r.get("fused") is not None]
    print(f"{'slice':<24}{'fused':>9}{'best_member':>13}{'diff':>9}")
    for r in ok:
        print(f"{r['slice'][:24]:<24}{r['fused']:>9.4f}{r['best_member']:>13.4f}"
              f"{r['fused']-r['best_member']:>+9.4f}")
    verdict = {}
    if ok:
        d = np.array([r["fused"] - r["best_member"] for r in ok])
        verdict = {
            "n": len(ok),
            "c1_at_least_2of3_not_below_best": {
                "n_ge": int((d >= 0).sum()),
                "passed": bool((d >= 0).sum() >= 2)},
            "c2_mean_ge_best_member_mean": {
                "fused_mean": round(float(np.mean([r["fused"] for r in ok])), 4),
                "best_mean": round(float(np.mean([r["best_member"] for r in ok])), 4),
                "passed": bool(np.mean([r["fused"] for r in ok])
                               >= np.mean([r["best_member"] for r in ok]))},
            "c3_no_slice_below_best_minus_010": {
                "worst": round(float(d.min()), 4),
                "passed": bool(d.min() > -0.10)},
        }
        verdict["STAGE1"] = ("PROCEED" if all(
            v["passed"] for v in verdict.values() if isinstance(v, dict)
        ) else "STOP")
    print()
    print(json.dumps(verdict, indent=2))
    dest = ROOT / "outputs/embedding_fusion_probe.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps({"results": results, "verdict": verdict}, indent=2))
    print(f"written: {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
