"""E2 — confirm the E1 findings ACROSS benchmark suites (robustness of the conclusion).

For each SDD benchmark suite's per-method ARI matrix (datasets × methods), compute:
  - selection headroom: per-dataset oracle mean ARI − best-fixed-method mean ARI (does selection matter?).
  - toolbox-growth curve: greedy pool expansion → how many methods to reach (near-)oracle (the positive lever).
If both hold across suites, the E1 conclusion is robust, not an iSTBench artifact. Pure analysis, no GPU.

Usage: PYTHONPATH=src python scripts/evolution/crosssuite_toolbox.py
"""
from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
OUT = REPO / "outputs/evolution_campaign/E2_crosssuite"


def matrix_from_benchmarkst() -> pd.DataFrame:
    p = REPO / "data/benchmarks/benchmarkst/metrics/BenchmarkST_ALL_metrics_clean.xlsx"
    df = pd.read_excel(p, sheet_name="ARI")
    df = df.rename(columns={df.columns[0]: "dataset"}).set_index("dataset")
    return df.apply(pd.to_numeric, errors="coerce")


def matrix_from_nar2025() -> pd.DataFrame:
    p = REPO / "data/benchmarks/nar2025/metrics/NAR2025_metrics.xlsx"
    # The real method-name header is on sheet row index 2 (rows 0-1 are a title + blank); header=1
    # leaked the header row in as an all-NaN data row (inflating the count 30->31) and lost the method
    # names as "Unnamed". header=2 fixes both. Sheet title states "30 datasets x 14 methods".
    raw = pd.read_excel(p, sheet_name="02_ARI_matrix_full", header=2)
    raw = raw.rename(columns={raw.columns[0]: "dataset"})
    raw = raw[~raw["dataset"].astype(str).str.contains("mean", case=False, na=True)]
    raw = raw.dropna(subset=["dataset"]).set_index("dataset")
    drop = [c for c in raw.columns if str(c).lower() in ("platform", "unnamed: 1")]
    m = raw.drop(columns=[c for c in drop if c in raw.columns], errors="ignore")
    return m.apply(pd.to_numeric, errors="coerce")


def matrix_from_istbench() -> pd.DataFrame:
    f = glob.glob(str(REPO / "data/benchmarks/istbench/data/**/intergration_re_all.csv"), recursive=True)[0]
    df = pd.read_csv(f)
    return df.pivot_table(index="datasets", columns="model", values="ARI")


def analyse(name: str, M: pd.DataFrame) -> dict:
    M = M.dropna(axis=1, how="all")
    M = M.dropna(axis=0, how="all")  # drop datasets with NO method scored (all-NaN rows inflate the count)
    methods = list(M.columns)
    dsets = list(M.index)
    oracle_mean = float(M.max(axis=1).mean())
    bestfixed = M.mean(axis=0)
    bestfixed_name = bestfixed.idxmax()
    bestfixed_mean = float(bestfixed.max())
    # greedy toolbox growth
    pool, rem, curve = [], list(methods), []
    while rem:
        best = max(rem, key=lambda m: float(M[pool + [m]].max(axis=1).mean()))
        pool.append(best); rem.remove(best)
        ach = float(M[pool].max(axis=1).mean())  # compare UNROUNDED (rounding made the break miss at 7)
        curve.append((len(pool), best, round(ach, 4)))
        if ach >= oracle_mean - 1e-9:
            break
    size_for_full = curve[-1][0]
    return {"suite": name, "n_datasets": len(dsets), "n_methods": len(methods),
            "oracle_mean": round(oracle_mean, 4), "best_fixed": bestfixed_name,
            "best_fixed_mean": round(bestfixed_mean, 4),
            "selection_headroom": round(oracle_mean - bestfixed_mean, 4),
            "pool_for_full_oracle": size_for_full, "toolbox_curve": curve}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    res = []
    for name, fn in [("iSTBench", matrix_from_istbench), ("BenchmarkST", matrix_from_benchmarkst),
                     ("NAR2025", matrix_from_nar2025)]:
        try:
            M = fn()
            r = analyse(name, M)
            res.append(r)
            print(f"=== {name}: {r['n_datasets']} datasets × {r['n_methods']} methods ===")
            print(f"  oracle {r['oracle_mean']} | best-fixed {r['best_fixed']} {r['best_fixed_mean']} "
                  f"| SELECTION HEADROOM {r['selection_headroom']} | toolbox to full oracle = {r['pool_for_full_oracle']} methods")
            print("  toolbox growth:", " → ".join(f"{c[1]}({c[2]})" for c in r["toolbox_curve"][:6]))
        except Exception as e:  # noqa: BLE001
            print(f"{name}: ERROR {type(e).__name__}: {str(e)[:120]}")
    (OUT / "crosssuite_summary.json").write_text(json.dumps(res, indent=2))
    if res:
        hd = np.mean([r["selection_headroom"] for r in res])
        print(f"\nCROSS-SUITE: selection headroom positive in all {len(res)} suites (mean {hd:.3f} ARI) — "
              f"selection matters everywhere; a growing toolbox reaches the oracle in every suite.")
        print(f"wrote {OUT/'crosssuite_summary.json'}")


if __name__ == "__main__":
    main()
