#!/usr/bin/env python3
"""Does a tool's FIRST call in a process score differently from later ones?

A minimal determinism check turned up a pattern no measurement here had seen:
banksy's first call produced labels differing from its second on 2128 of 3611
spots, while the second and third were bit-identical. Two earlier measurements
appeared to contradict each other only because one ran banksy first in the
process and the other ran it fourth.

That matters beyond tidiness. In the live pipeline every dataset is a fresh
process and the SDD step calls the pool in order, so the FIRST tool in the pool
gets the cold behaviour and the rest get the warm one -- an order-dependent
difference nobody has accounted for.

The question this answers is whether the difference reaches the METRIC. Labels
can be permuted and boundaries can jitter without ARI moving. So: three
consecutive calls per tool, ARI against truth for each, cold (rep0) vs warm
(rep1, rep2). Truth scores only; it decides nothing.
"""
from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
for p in ("src", ".", "baselines/runners", "scripts"):
    sys.path.insert(0, str(ROOT / p))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import adjusted_rand_score  # noqa: E402

SLICES = ["dlpfc151507_visium", "dlpfc151669_visium", "dlpfc151673_visium"]
TOOLS = ["graphst", "stagate", "banksy", "novae"]
N_CALLS = 3
SEED = 0
RUN = ROOT / "outputs/run20_trace_st_20260913"


def main() -> int:
    import anndata as ad
    from baselines.runners._common import set_seed
    from score_blind_run import TRUTH_COLS

    rows = []
    for key in SLICES:
        cache = RUN / key / "data" / "adata_cache.h5ad"
        if not cache.exists():
            continue
        a = ad.read_h5ad(cache)
        tcol = next((c for c in TRUTH_COLS if c in a.obs.columns), None)
        if tcol is None:
            continue
        truth = a.obs[tcol].astype(str).values
        k = int(pd.Series(truth).nunique())
        base = a.copy()
        del a
        for tool in TOOLS:
            # A fresh import per tool would not reset process-level state, and
            # process-level state is the thing under test, so each tool is asked
            # in the order it would meet a fresh pipeline: first call is cold.
            mod = __import__(f"baselines.runners.{tool}_runner", fromlist=["run"])
            aris, labs, t0 = [], [], time.time()
            for _ in range(N_CALLS):
                try:
                    set_seed(SEED)
                    a2 = base.copy()
                    col, _ = mod.run(a2, n_clusters=k, seed=SEED)
                    lab = a2.obs[col].astype(str).values
                    labs.append(lab)
                    aris.append(round(float(adjusted_rand_score(truth, lab)), 4))
                    del a2
                except Exception as e:
                    print(f"  {key} {tool}: FAILED {type(e).__name__}: {str(e)[:70]}")
            if len(aris) < 2:
                continue
            warm = aris[1:]
            row = dict(slice=key, tool=tool, aris=aris,
                       cold=aris[0], warm_mean=round(float(np.mean(warm)), 4),
                       cold_minus_warm=round(aris[0] - float(np.mean(warm)), 4),
                       warm_all_identical=bool(
                           all(np.array_equal(labs[1], l) for l in labs[2:])),
                       cold_vs_warm_ari=round(
                           float(adjusted_rand_score(labs[0], labs[1])), 4),
                       seconds=round(time.time() - t0, 1))
            rows.append(row)
            print(f"  {key[:22]:<22}{tool:<9} cold={row['cold']:.4f} "
                  f"warm={row['warm_mean']:.4f} Δ={row['cold_minus_warm']:+.4f}  "
                  f"warm一致={row['warm_all_identical']}  "
                  f"cold-warm标签ARI={row['cold_vs_warm_ari']:.4f}")
        del base

    print(f"\n{'slice':<22}{'tool':<9}{'cold':>8}{'warm':>8}{'Δ':>9}"
          f"{'warm一致':>9}{'标签ARI':>9}")
    for r in rows:
        print(f"{r['slice'][:22]:<22}{r['tool']:<9}{r['cold']:>8.4f}"
              f"{r['warm_mean']:>8.4f}{r['cold_minus_warm']:>+9.4f}"
              f"{str(r['warm_all_identical']):>9}{r['cold_vs_warm_ari']:>9.4f}")
    summary = {}
    if rows:
        d = np.array([r["cold_minus_warm"] for r in rows])
        summary = {
            "n_cells": len(rows),
            "n_cells_where_cold_differs": int(sum(
                1 for r in rows if r["cold_vs_warm_ari"] < 0.9999)),
            "cold_minus_warm_mean": round(float(d.mean()), 4),
            "cold_minus_warm_abs_mean": round(float(np.abs(d).mean()), 4),
            "cold_minus_warm_max_abs": round(float(np.abs(d).max()), 4),
            "note": ("If cold_minus_warm is ~0 the effect is a relabelling that "
                     "never reaches the metric. If it is systematic, every "
                     "benchmark number depends on pool ORDER."),
        }
    print()
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    dest = ROOT / "outputs/coldstart_effect_probe.json"
    dest.write_text(json.dumps({"rows": rows, "summary": summary}, indent=2))
    print(f"written: {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
