"""E1 evolution — build the no-GT EXPERIENCE BASE from existing runs.

For each SDD run with a cached adata: compute a leakage-free BLIND fingerprint (from obs/obsm precomputed
columns + spatial coords — NO ground truth, NO raw-X load) + the agent's blind tool pick (from the report) +
the GT-derived per-candidate ARI ORACLE (used for EVALUATION ONLY, never in the fingerprint or pick).

Backed-mode reads (obs/obsm only) so it's fast across many large adatas. Output: a tidy CSV the evolution
analysis consumes. GT columns are read ONLY to compute the oracle label for scoring — they never enter the
fingerprint. This is the OPT-0 discipline (GT scores, never decides).

Usage: PYTHONPATH=src python scripts/evolution/build_experience_base.py
"""
from __future__ import annotations

import glob
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
BENCH = REPO / "outputs/final_19_benchmark"
OUT = REPO / "outputs/evolution_campaign/E1_evolution"
CANDS = ("graphst", "stagate", "banksy", "spagcn")


def _gt_col(obs_cols) -> str | None:
    for c in ("original_domain", "ground_truth", "layer_guess", "Region", "celltype"):
        if c in obs_cols:
            return c
    return None


def fingerprint_and_oracle(key: str, run_dir: Path) -> dict | None:
    import anndata as ad
    from sklearn.metrics import adjusted_rand_score as ari

    cache = run_dir / "data" / "adata_cache.h5ad"
    if not cache.exists():
        return None
    A = ad.read_h5ad(cache, backed="r")          # obs/obsm only, no X in RAM
    obs = A.obs
    n_spots, n_genes = A.shape
    # ── BLIND fingerprint (no GT) ──
    fp = {
        "n_spots": int(n_spots), "n_genes": int(n_genes),
        "median_counts": float(np.median(obs["total_counts"])) if "total_counts" in obs else np.nan,
        "median_genes": float(np.median(obs["n_genes_by_counts"])) if "n_genes_by_counts" in obs else np.nan,
        "mean_doublet": float(np.mean(obs["scrublet_doublet_score"])) if "scrublet_doublet_score" in obs else np.nan,
    }
    # spatial density: mean nearest-neighbour distance (blind structural signature)
    if "spatial" in A.obsm:
        from scipy.spatial import cKDTree
        xy = np.asarray(A.obsm["spatial"])[:, :2]
        d, _ = cKDTree(xy).query(xy, k=2)
        fp["mean_nn_dist"] = float(np.mean(d[:, 1]))
        fp["spatial_extent"] = float(np.hypot(*(xy.max(0) - xy.min(0))))
    # blind structure: # distinct domains each candidate produced (no GT) — laminar vs dense signature
    for t in CANDS:
        col = f"{t}_domains"
        fp[f"n_dom_{t}"] = int(obs[col].nunique()) if col in obs else -1
    A.file.close()
    # ── ORACLE (GT — EVAL ONLY): authoritative per-candidate ARI from run19 scoring artifact ──
    oracle = {"gt_col": None, "ari": {}}
    sc_csv = run_dir / "csv" / "sdd_metric_scores.csv"
    if sc_csv.exists():
        sdf = pd.read_csv(sc_csv)
        for _, r in sdf.iterrows():
            t = str(r.get("tool", "")).strip().lower()
            if t in CANDS and pd.notna(r.get("ARI")):
                oracle["ari"][t] = round(float(r["ARI"]), 4)
        oracle["gt_col"] = "sdd_metric_scores.csv"
    # agent's BLIND pick from the report
    pick = None
    rep = run_dir / "analysis_report.json"
    if rep.exists():
        r = json.loads(rep.read_text())
        for f in r.get("functions", []):
            if f.get("function") == "spatial_domain_detection":
                pick = f.get("tool_used")
                cands = f.get("tool_candidates")
    oracle_tool = max(oracle["ari"], key=oracle["ari"].get) if oracle["ari"] else None
    return {"dataset": key, **fp, "blind_pick": pick,
            "oracle_tool": oracle_tool,
            "oracle_ari": oracle["ari"].get(oracle_tool) if oracle_tool else None,
            "ari_graphst": oracle["ari"].get("graphst"), "ari_stagate": oracle["ari"].get("stagate"),
            "ari_banksy": oracle["ari"].get("banksy"), "gt_col": oracle["gt_col"]}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    keys = sorted(os.path.basename(d.rstrip("/")) for d in glob.glob(str(BENCH / "*/")))
    rows = []
    for k in keys:
        try:
            row = fingerprint_and_oracle(k, BENCH / k)
            if row:
                rows.append(row)
                print(f"  {k:28s} pick={row['blind_pick']} oracle={row['oracle_tool']} "
                      f"(g={row['ari_graphst']} s={row['ari_stagate']})", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  {k}: ERROR {type(e).__name__}: {str(e)[:80]}", flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "experience_base.csv", index=False)
    # the GT-evaluable subset (has an oracle)
    ev = df[df["oracle_tool"].notna()]
    print(f"\n{len(df)} runs fingerprinted; {len(ev)} have a GT oracle (SDD-evaluable).")
    print(f"wrote {OUT / 'experience_base.csv'}")


if __name__ == "__main__":
    main()
