"""R3 deconvolution within-dataset config sweep (generalized) — one calibration point per dataset.

Runs DSTG at smoke vs paper EPOCHS on (spatial, reference, GT proportions); records the GT-free
recon_residual signal + true per-spot JSD + the optimization-agent accept/revert decision. Formulas
are taken from optimization_agent_deconv_demo.py, parameterized so any deconv dataset (e.g. the
SpatialBenchmarking simulated sets) becomes a calibration point. Frozen src/ untouched; GT only scores.
Checkpointed per config. Output -> outputs/r3_calibration/sweeps/deconv/<name>/.

Inputs:
  --spatial   spatial AnnData (.h5ad), spots x genes
  --reference reference scRNA AnnData (.h5ad) with a cell-type label column
  --gt        per-spot proportions CSV (rows = spot ids, cols = cell types, rows sum to ~1)
  --label     reference cell-type obs column (default: celltype)

Usage: PYTHONPATH=src python3 scripts/r3_deconv_sweep.py --name <ds> \
  --spatial <spatial.h5ad> --reference <ref.h5ad> --gt <gt_proportions.csv> --label celltype
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
from scipy.spatial.distance import jensenshannon

REPO = Path(__file__).resolve().parent.parent
SMOKE_EPOCHS, PAPER_EPOCHS = 2, 200          # fidelity axis = epochs only (everything else equal)


def _row_l1(M):
    s = M.sum(axis=1, keepdims=True)
    s[s == 0] = 1.0
    return M / s


def _dense(X):
    return np.asarray(X.todense()) if hasattr(X, "todense") else np.asarray(X)


def run_config(name, epochs, spatial, reference, label, outbase, max_spots, max_ref, max_genes):
    from spatial_explorer.core5.deconvolution_adapters import run_dstg_deconvolution_adapter
    out_dir = outbase / name
    out_dir.mkdir(parents=True, exist_ok=True)
    marker = out_dir / "deconvolution_result.v1.csv"
    if marker.exists() and marker.stat().st_size > 0:
        print(f"[{name}] checkpoint hit -> {marker}")
        return marker
    os.environ["SPATIAL_EXPLORER_DECONV_DSTG_EPOCHS"] = str(epochs)
    print(f"[{name}] DSTG epochs={epochs}")
    run_dstg_deconvolution_adapter(
        spatial_h5ad=spatial, reference_h5ad=reference, out_dir=out_dir,
        max_spots=max_spots, max_reference_cells=max_ref, max_genes=max_genes,
        label_column=label, epochs=epochs,
    )
    return marker


def analyze(spatial, reference, gt_csv, label, outbase):
    gt = pd.read_csv(gt_csv, index_col=0)
    gt.index = gt.index.astype(str)
    gt_types = list(gt.columns)
    sp = ad.read_h5ad(spatial)
    rf = ad.read_h5ad(reference)
    shared = [g for g in sp.var_names.astype(str) if g in set(rf.var_names.astype(str))]
    Xsp_l1 = _row_l1(_dense(sp[:, shared].X).astype(float))
    sp_index = sp.obs_names.astype(str)
    rf_ct = rf.obs[label].astype(str)
    Xrf = _dense(rf[:, shared].X).astype(float)
    ref_types = sorted(rf_ct.unique())
    sig = np.vstack([Xrf[(rf_ct == t).to_numpy()].mean(axis=0) for t in ref_types])  # (ref_types, genes)
    ref_prev = pd.Series(rf_ct).value_counts(normalize=True).reindex(ref_types).fillna(0.0).to_numpy()

    results = {}
    for name in ("smoke", "paper"):
        pp = pd.read_csv(outbase / name / "deconvolution_result.v1.csv", index_col=0)
        pp.index = pp.index.astype(str)
        pp = pp.reindex(index=sp_index).fillna(0.0)
        # true metric: per-spot JSD vs GT over the GT type space (GT only scores)
        pj = _row_l1(pp.reindex(columns=gt_types).fillna(0.0).to_numpy(float))
        gj = _row_l1(gt.reindex(index=sp_index).fillna(0.0).to_numpy(float))
        jvals = [jensenshannon(pj[i], gj[i], base=2.0) for i in range(len(pj))]
        jsd = float(np.mean([v for v in jvals if np.isfinite(v)]))
        # blind signal: reconstruction residual pred(ref_types) @ signatures vs observed (lower better)
        pr = _row_l1(pp.reindex(columns=ref_types).fillna(0.0).to_numpy(float))
        recon = _row_l1(pr @ sig)
        cos = [1.0 - float(np.dot(Xsp_l1[i], recon[i]) /
                           ((np.linalg.norm(Xsp_l1[i]) * np.linalg.norm(recon[i])) or 1.0))
               for i in range(len(recon))]
        # extra GT-free candidate signals from the predicted proportions (cross-dataset calibration search)
        ent = float(np.mean(-(pr * np.log2(pr + 1e-12)).sum(1) / np.log2(pr.shape[1])))
        mean_comp = pr.mean(0)
        coverage = float((mean_comp > 0.5 / pr.shape[1]).sum()) / pr.shape[1]
        ab = float(jensenshannon(mean_comp, ref_prev, base=2.0))
        results[name] = {"true_jsd": round(jsd, 4), "recon_residual": round(float(np.mean(cos)), 4),
                         "prop_entropy": round(ent, 4), "coverage": round(coverage, 4),
                         "abundance_align": round(1.0 - (ab if np.isfinite(ab) else 1.0), 4),
                         "n_spots": len(pr), "n_ref_types": len(ref_types)}
    return {"gt_types": gt_types, "ref_types": ref_types, "configs": results}


def decide(results):
    from spatial_explorer.agent_runtime.optimization_agent import (
        Candidate, ObjectiveSpec, select_optimized_candidate)
    # DEPLOYED deconv signal = prop_entropy (lower=better). R3 breadth REJECTED recon_residual
    # (inconsistent cross-dataset); prop_entropy / coverage / abundance_align generalize on all 5.
    cands = [Candidate(id=n, config={"epochs": SMOKE_EPOCHS if n == "smoke" else PAPER_EPOCHS},
                       signals={"prop_entropy": r["prop_entropy"]},
                       meta={"k": r["n_ref_types"], "true_jsd": r["true_jsd"]})
             for n, r in results["configs"].items()]
    obj = ObjectiveSpec(weights={"prop_entropy": 1.0}, directions={"prop_entropy": -1})  # lower better
    d = select_optimized_candidate(cands, default_id="smoke", objective=obj, margin=0.02)
    return {"accepted_id": d.accepted_id, "reverted": d.reverted, "basis": d.basis, "scores": d.scores}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--spatial", required=True)
    ap.add_argument("--reference", required=True)
    ap.add_argument("--gt", required=True)
    ap.add_argument("--label", default="celltype")
    ap.add_argument("--max-spots", type=int, default=0)        # 0 = all
    ap.add_argument("--max-ref", type=int, default=5000)
    ap.add_argument("--max-genes", type=int, default=2000)
    a = ap.parse_args()
    outbase = REPO / f"outputs/r3_calibration/sweeps/deconv/{a.name}"
    outbase.mkdir(parents=True, exist_ok=True)
    spatial, reference = Path(a.spatial), Path(a.reference)
    for cfg, ep in (("smoke", SMOKE_EPOCHS), ("paper", PAPER_EPOCHS)):
        run_config(cfg, ep, spatial, reference, a.label, outbase, a.max_spots, a.max_ref, a.max_genes)
    res = analyze(spatial, reference, Path(a.gt), a.label, outbase)
    dec = decide(res)
    (outbase / "deconv_demo_result.json").write_text(
        json.dumps({"analysis": res, "decision": dec, "dataset": a.name}, indent=2))
    c = res["configs"]
    print(json.dumps({"dataset": a.name, "smoke": c["smoke"], "paper": c["paper"], "decision": dec,
                      "paper_truly_better": c["paper"]["true_jsd"] < c["smoke"]["true_jsd"]}, indent=2))


if __name__ == "__main__":
    main()
