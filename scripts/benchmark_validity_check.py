#!/usr/bin/env python3
"""Is a dataset's truth annotation a spatial-domain annotation at all?

Run this BEFORE freezing a benchmark, not after scoring it. A dataset whose
truth labels are spatially interleaved does not test spatial domain detection:
any method that assumes contiguity scores low there by construction, and the
low score says nothing about the method.

The test compares the annotation's PAS (spatial autocorrelation proxy, lower =
more contiguous) against the PAS of the SAME labels randomly permuted across
positions. A real domain annotation is far below its own shuffle; an annotation
that is barely below it is not organised in space.

This reads the truth column, so it is not blind -- but it reads only the
annotation's geometry, never any method's score. It is therefore safe to run
before any method has been evaluated, which is the only time its answer can
legitimately change what goes into a benchmark.

    python scripts/benchmark_validity_check.py
    python scripts/benchmark_validity_check.py --run-dir outputs/some_run
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

# A label set is called spatially organised when its PAS is at most this
# fraction of its own shuffled PAS. The number is not tuned against any score:
# it says "at least twice as contiguous as chance", which is the weakest claim
# that still means something. Datasets near the line are reported, not hidden.
CONTIGUITY_RATIO = 0.5
N_SHUFFLES = 5


def check(adata, col: str, rng) -> dict:
    from spatial_explorer.ground_truth import compute_pas
    if "spatial" not in adata.obsm:
        return {"column": col, "status": "no_spatial_coords"}
    lab = adata.obs[col].astype(str).to_numpy()
    keep = np.array([s not in ("nan", "NaN", "None", "") for s in lab])
    lab, xy = lab[keep], np.asarray(adata.obsm["spatial"])[keep]
    if len(set(lab)) < 2:
        return {"column": col, "status": "degenerate", "n_classes": len(set(lab))}
    pas = compute_pas(list(lab), xy).get("pas")
    shuffles = [compute_pas(list(rng.permutation(lab)), xy).get("pas")
                for _ in range(N_SHUFFLES)]
    shuffles = [s for s in shuffles if s is not None]
    if pas is None or not shuffles:
        return {"column": col, "status": "pas_unavailable"}
    sh = float(np.mean(shuffles))
    ratio = float(pas) / sh if sh else float("inf")
    return {
        "column": col, "status": "ok", "n_classes": int(len(set(lab))),
        "n_scored": int(keep.sum()),
        "pas": round(float(pas), 4), "pas_shuffled": round(sh, 4),
        "ratio": round(ratio, 3),
        "spatially_organised": bool(ratio <= CONTIGUITY_RATIO),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", default="outputs/run20_trace_st_20260913")
    ap.add_argument("--out", default="outputs/benchmark_validity.json")
    args = ap.parse_args()

    import anndata as ad
    from score_blind_run import DOMAIN_TRUTH_COLS

    run = ROOT / args.run_dir
    rng = np.random.default_rng(0)
    rows = []
    print(f"{'dataset':<32}{'truth col':<18}{'PAS':>8}{'shuffled':>10}"
          f"{'ratio':>8}  判定")
    print("-" * 88)
    for d in sorted(p.name for p in run.iterdir() if p.is_dir()):
        cache = run / d / "data" / "adata_cache.h5ad"
        if not cache.is_file():
            continue
        try:
            a = ad.read_h5ad(str(cache))
        except Exception as e:
            print(f"{d[:30]:<32}读取失败 {type(e).__name__}")
            continue
        col = next((c for c in DOMAIN_TRUTH_COLS if c in a.obs.columns), None)
        if col is None:
            continue
        r = check(a, col, rng)
        r["dataset"] = d
        rows.append(r)
        if r["status"] != "ok":
            print(f"{d[:30]:<32}{col:<18}{r['status']}")
            continue
        verdict = "空间域标注 ✅" if r["spatially_organised"] else "**不是空间域标注** ❌"
        print(f"{d[:30]:<32}{col:<18}{r['pas']:>8.4f}{r['pas_shuffled']:>10.4f}"
              f"{r['ratio']:>8.3f}  {verdict}")
        del a

    bad = [r for r in rows if r.get("status") == "ok"
           and not r["spatially_organised"]]
    print(f"\n{len(rows)} 个数据集检查完毕，{len(bad)} 个不是空间域标注")
    for r in bad:
        print(f"  {r['dataset']}: ratio {r['ratio']} "
              f"（阈值 {CONTIGUITY_RATIO}），{r['n_classes']} 个类别")
    if bad:
        print("\n注意：本检查若在冻结基准之后才跑，其结果**不得**用于移除数据集——"
              "\n看过分数之后再剔除数据集，无论理由多正当都是红线禁止的动作。"
              "\n正确做法是两种口径都报，并在下一版基准冻结之前把本检查前置。")

    out = ROOT / args.out
    out.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nwritten: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
