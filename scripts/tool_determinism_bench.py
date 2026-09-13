#!/usr/bin/env python3
"""Run one tool's template twice on the same cached adata and compare partitions.

A full pipeline run costs ~55 minutes, of which the tool itself is a couple.
Checking determinism does not need the other 53: this executes the emitted
template directly against a cached h5ad, twice, and reports ARI between the two
partitions. ARI = 1.0 means the same partition (cluster ids are arbitrary, so raw
label equality is the wrong test -- it read 0.0017 on a pair that were in fact
96% the same partition).

    python scripts/tool_determinism_bench.py stagate [--k 4] [--cache PATH]
"""
from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

DEFAULT_CACHE = (ROOT / "outputs/seed_variance_20260913/seed0/dlpfc151673_visium"
                      "/data/adata_cache.h5ad")


def run_once(tool: str, cache: str, k: int, seed: int) -> "object":
    import os

    import anndata as ad

    from spatial_explorer.agents.analyst_agent import AnalystAgent

    os.environ["SPATIAL_EXPLORER_TOOL_SEED"] = str(seed)
    code = AnalystAgent._verified_direct_tool_code(tool)
    if not code:
        raise SystemExit(f"no template for {tool}")
    col = AnalystAgent._DIRECT_TOOL_OUTPUT_COLUMNS[tool]

    adata = ad.read_h5ad(cache)
    for c in list(adata.obs.columns):
        if c.endswith("_domains"):
            del adata.obs[c]
    ns = {"adata": adata, "n_clusters": int(k),
          "output_h5ad_path": "/dev/null", "__name__": "__main__"}
    exec(compile(code, f"<{tool}>", "exec"), ns)
    out = ns["adata"]
    if col not in out.obs:
        raise SystemExit(f"{tool} produced no {col}")
    import pandas as pd
    return pd.Categorical(out.obs[col]).codes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tool")
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--cache", default=str(DEFAULT_CACHE))
    a = ap.parse_args()

    from sklearn.metrics import adjusted_rand_score

    print(f"{a.tool}  k={a.k}  seed={a.seed}  cache={Path(a.cache).parent.parent.name}")
    p1 = run_once(a.tool, a.cache, a.k, a.seed)
    p2 = run_once(a.tool, a.cache, a.k, a.seed)
    score = adjusted_rand_score(p1, p2)
    same = score > 0.99999
    print(f"  ARI(run1, run2) = {score:.6f}   "
          f"{'DETERMINISTIC' if same else 'NOT deterministic'}")
    return 0 if same else 1


if __name__ == "__main__":
    raise SystemExit(main())
