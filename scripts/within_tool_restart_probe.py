#!/usr/bin/env python3
"""Does pooling ONE tool's own restarts beat reporting its PAS-best single run?

Three blind cross-tool signals have now failed (PAS, member agreement, held-out
gene CH), and the cross-tool label consensus scores 0.5403 against a best-member
mean of 0.5952. Put together they point at a mechanism:

    restarts of ONE tool   -> same bias, averaging removes variance only
                              (Breiman 1996 bagging: the members are same-distribution)
    different tools        -> different biases, averaging lands between them,
                              which can be outside both

The pipeline currently pools all of it together and reports each tool's PAS-best
single run. Pooling a tool with ITSELF has never been measured on its own.

Costs nothing in principle: those five trainings already happen every run; four
of the five results are discarded.

Rule and acceptance criteria frozen in
docs/tier2/prereg/within_tool_restart_consensus.md.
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
from scipy.cluster.hierarchy import fcluster, linkage  # noqa: E402
from scipy.spatial.distance import squareform  # noqa: E402
from sklearn.metrics import adjusted_rand_score  # noqa: E402

SLICES = ["dlpfc151507_visium", "dlpfc151669_visium", "dlpfc151673_visium"]
TOOLS = ["graphst", "stagate", "banksy", "novae"]
SEEDS = [0, 1, 2, 3, 4]          # the run's own default, frozen
RUN = ROOT / "outputs/run20_trace_st_20260913"


def _coassoc_consensus(parts: list[np.ndarray], k: int) -> np.ndarray:
    n = len(parts[0])
    C = np.zeros((n, n), dtype=np.float32)
    for p in parts:
        code = pd.factorize(pd.Series(p).astype(str))[0]
        C += (code[:, None] == code[None, :]).astype(np.float32)
    C /= float(len(parts))
    d = np.clip(1.0 - C, 0.0, 1.0)
    np.fill_diagonal(d, 0.0)
    return fcluster(linkage(squareform(d, checks=False), method="average"),
                    k, "maxclust").astype(str)


def main() -> int:
    import anndata as ad
    from baselines.runners._common import set_seed
    from score_blind_run import TRUTH_COLS
    from spatial_explorer.ground_truth import compute_pas

    units = []
    for key in SLICES:
        cache = RUN / key / "data" / "adata_cache.h5ad"
        if not cache.exists():
            print(f"{key}: no cache")
            continue
        a = ad.read_h5ad(cache)
        tcol = next((c for c in TRUTH_COLS if c in a.obs.columns), None)
        if tcol is None:
            print(f"{key}: no truth column")
            continue
        truth = a.obs[tcol].astype(str).values
        k = int(pd.Series(truth).nunique())
        sp = a.obsm["spatial"] if "spatial" in a.obsm else None
        base = a.copy()
        del a
        for tool in TOOLS:
            mod = __import__(f"baselines.runners.{tool}_runner", fromlist=["run"])
            parts, pas_vals, aris, t0 = [], [], [], time.time()
            for s in SEEDS:
                try:
                    set_seed(s)
                    ad2 = base.copy()
                    col, _ = mod.run(ad2, n_clusters=k, seed=s)
                    lab = ad2.obs[col].astype(str).values
                    parts.append(lab)
                    aris.append(float(adjusted_rand_score(truth, lab)))
                    pas_vals.append(float(compute_pas(lab, sp).get("pas"))
                                    if sp is not None else 1.0)
                    del ad2
                except Exception as e:
                    print(f"  {key} {tool} seed={s}: FAILED "
                          f"{type(e).__name__}: {str(e)[:80]}")
            if len(parts) < 2:
                print(f"  {key} {tool}: fewer than two restarts survived")
                continue
            pas_best_i = int(np.argmin(pas_vals))
            cons = _coassoc_consensus(parts, k)
            unit = dict(
                slice=key, tool=tool, k=k, n_restarts=len(parts),
                pas_best=round(aris[pas_best_i], 4),
                restart_consensus=round(float(adjusted_rand_score(truth, cons)), 4),
                restart_aris=[round(x, 4) for x in aris],
                seconds=round(time.time() - t0, 1))
            unit["delta"] = round(unit["restart_consensus"] - unit["pas_best"], 4)
            units.append(unit)
            print(f"  {key:<22}{tool:<9} pas_best={unit['pas_best']:.4f}  "
                  f"restart_consensus={unit['restart_consensus']:.4f}  "
                  f"Δ={unit['delta']:+.4f}  ({unit['seconds']}s, "
                  f"restarts={unit['restart_aris']})")
        del base

    print(f"\n{'slice':<22}{'tool':<9}{'PAS-best':>10}{'restart共识':>13}{'Δ':>9}")
    for u in units:
        print(f"{u['slice'][:22]:<22}{u['tool']:<9}{u['pas_best']:>10.4f}"
              f"{u['restart_consensus']:>13.4f}{u['delta']:>+9.4f}")
    verdict = {}
    if units:
        d = np.array([u["delta"] for u in units])
        verdict = {
            "n_units": len(units),
            "c1_two_thirds_not_worse": {"n_ge": int((d >= 0).sum()),
                                        "need": int(np.ceil(len(units) * 2 / 3)),
                                        "passed": bool((d >= 0).sum()
                                                       >= np.ceil(len(units) * 2 / 3))},
            "c2_mean_gain": {"gain": round(float(d.mean()), 4),
                             "passed": bool(d.mean() >= 0.01)},
            "c3_worst_drop": {"worst": round(float(d.min()), 4),
                              "passed": bool(d.min() > -0.05)},
        }
        verdict["STAGE1"] = ("PROCEED" if all(v["passed"] for v in verdict.values()
                                              if isinstance(v, dict)) else "STOP")
    print()
    print(json.dumps(verdict, indent=2))
    dest = ROOT / "outputs/within_tool_restart_probe.json"
    dest.write_text(json.dumps({"units": units, "verdict": verdict}, indent=2))
    print(f"written: {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
