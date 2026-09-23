#!/usr/bin/env python3
"""Stage 1 of pool expansion: which registered tools can actually enter the pool.

Criteria and rationale: docs/tier2/prereg/pool_expansion.md (P1-P4).

This probe deliberately NEVER READS THE TRUTH COLUMN. It records only run
status, elapsed seconds, cluster count, and largest-cluster share. That is not
an act of restraint to be trusted -- the truth column is dropped from the
AnnData before any tool runs, so a score could not be computed here even by
mistake, and the decision about which tools may enter the pool is therefore
physically incapable of being shaped by accuracy.

k still comes from the truth column's class count, which is this project's
existing benchmark protocol (see the main matrix prereg §2.3); it is read once,
before the drop, and only as an integer.

    python scripts/pool_viability_probe.py            # all candidates
    python scripts/pool_viability_probe.py --tools bass,adept
"""
from __future__ import annotations

import argparse
import gc
import importlib
import json
import os
import sys
import time
import traceback
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "baselines" / "runners"))
sys.path.insert(0, str(ROOT / "scripts"))

RUN_DIR = ROOT / "outputs/run20_trace_st_20260913"
OUT = ROOT / "outputs/pool_expansion"

# Calibration slices, fixed in the prereg: one Visium, one non-Visium where a
# tool other than graphst wins. A tool must clear P1-P4 on BOTH.
CALIBRATION = ("dlpfc151673_visium", "celltype_merfish_retina")

IN_POOL = ("graphst", "stagate", "banksy", "novae")
CANDIDATES = ("adept", "bass", "ccst", "const", "deepst", "graphst_with_paste",
              "mender", "nicheformer", "sedr", "spaceflow", "spacel", "spado",
              "spagcn", "spatialmgcn", "stlearn")

P3_TIMEOUT_SEC = 1200       # prereg P3
P4_MAX_CLUSTER_SHARE = 0.95  # prereg P4
SEED = 0


def probe(tool: str, dataset: str) -> dict:
    import anndata as ad
    import numpy as np
    from score_blind_run import DOMAIN_TRUTH_COLS

    rec = {"tool": tool, "dataset": dataset, "seed": SEED}
    cache = RUN_DIR / dataset / "data" / "adata_cache.h5ad"
    if not cache.is_file():
        return {**rec, "status": "no_cache", "P1": False}

    adata = ad.read_h5ad(str(cache))
    truth_col = next((c for c in DOMAIN_TRUTH_COLS if c in adata.obs.columns), None)
    if truth_col is None:
        return {**rec, "status": "no_truth_for_k", "P1": False}

    tv = adata.obs[truth_col]
    k = int(tv[tv.notna() & (tv.astype(str) != "nan")].nunique())

    # --- the truth leaves the building, before any tool sees the object ---
    drop = [c for c in adata.obs.columns
            if c in DOMAIN_TRUTH_COLS or c.endswith("_domains")]
    adata.obs.drop(columns=drop, inplace=True)
    rec["dropped_columns"] = drop
    rec["n_clusters_target"] = k
    rec["n_obs"] = int(adata.n_obs)

    try:
        runner = importlib.import_module(f"{tool}_runner")
    except Exception as e:
        return {**rec, "status": "import_failed", "P1": False,
                "error": f"{type(e).__name__}: {e}"}

    from _common import set_seed
    t0 = time.time()
    try:
        set_seed(SEED)
        pred_col, method = runner.run(adata, k, SEED)
        elapsed = time.time() - t0
        labels = adata.obs[pred_col].astype(str)
        counts = labels.value_counts()
        rec.update({
            "status": "ok", "method": method,
            "elapsed_sec": round(elapsed, 1),
            "n_clusters_actual": int(labels.nunique()),
            "largest_cluster_share": round(float(counts.iloc[0] / len(labels)), 4),
        })
    except Exception as e:
        rec.update({"status": "run_failed", "P1": False,
                    "elapsed_sec": round(time.time() - t0, 1),
                    "error": f"{type(e).__name__}: {e}",
                    "traceback": traceback.format_exc()[-1500:]})
        return rec
    finally:
        del adata
        gc.collect()

    rec["P1"] = True
    rec["P2"] = rec["n_clusters_actual"] == k
    rec["P3"] = rec["elapsed_sec"] <= P3_TIMEOUT_SEC
    rec["P4"] = rec["largest_cluster_share"] < P4_MAX_CLUSTER_SHARE
    rec["passes_all"] = all(rec[p] for p in ("P1", "P2", "P3", "P4"))
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tools", default="")
    ap.add_argument("--datasets", default="")
    args = ap.parse_args()
    tools = [t.strip() for t in args.tools.split(",") if t.strip()] or list(CANDIDATES)
    datasets = [d.strip() for d in args.datasets.split(",") if d.strip()] or list(CALIBRATION)

    OUT.mkdir(parents=True, exist_ok=True)
    for tool in tools:
        for ds in datasets:
            f = OUT / f"{tool}__{ds}.json"
            if f.is_file():
                print(f"[skip] {tool} on {ds} (already probed)", flush=True)
                continue
            print(f"[probe] {tool} on {ds} ...", flush=True)
            try:
                rec = probe(tool, ds)
            except BaseException as e:      # a segfault-adjacent failure still gets recorded
                rec = {"tool": tool, "dataset": ds, "status": "probe_crashed",
                       "P1": False, "error": f"{type(e).__name__}: {e}"}
            f.write_text(json.dumps(rec, indent=2, ensure_ascii=False),
                         encoding="utf-8")
            print(f"    -> {rec.get('status')}  "
                  f"{rec.get('elapsed_sec','-')}s  "
                  f"k_actual={rec.get('n_clusters_actual','-')}/"
                  f"{rec.get('n_clusters_target','-')}  "
                  f"pass={rec.get('passes_all')}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
