"""R3 cell_type within-dataset config sweep (generalized) — one calibration datapoint per dataset.

Runs STAMapper at smoke vs paper configs on (reference, spatial, label), records the GT-free signals
(coverage, pred_entropy, js_align) + true Accuracy + the optimization-agent accept/revert decision.
Formulas are identical to optimization_agent_fidelity_demo.py, parameterized so any cell_type dataset
(on-disk or downloaded) becomes a calibration point. The DECISION uses the CALIBRATED signals
(coverage + pred_entropy); js_align is recorded but NOT used (it Goodharts on retina — phase24).
Frozen src/ untouched; GT only scores. Checkpointed per config.

Usage: PYTHONPATH=src python3 scripts/r3_celltype_sweep.py --name starmap_cortex \
  --ref <reference.h5ad> --query <spatial.h5ad> --label celltype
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
CONFIGS = {
    "smoke": {"SPATIAL_EXPLORER_STAMAPPER_MAX_REFERENCE_CELLS": "5000",
              "SPATIAL_EXPLORER_STAMAPPER_MAX_GENES": "500",
              "SPATIAL_EXPLORER_STAMAPPER_EPOCHS": "20",
              "SPATIAL_EXPLORER_STAMAPPER_N_PASS": "5",
              "SPATIAL_EXPLORER_STAMAPPER_MAX_SPATIAL_CELLS": "20000"},
    "paper": {"SPATIAL_EXPLORER_STAMAPPER_MAX_REFERENCE_CELLS": "30000",
              "SPATIAL_EXPLORER_STAMAPPER_MAX_GENES": "2000",
              "SPATIAL_EXPLORER_STAMAPPER_EPOCHS": "60",
              "SPATIAL_EXPLORER_STAMAPPER_N_PASS": "8",
              "SPATIAL_EXPLORER_STAMAPPER_MAX_SPATIAL_CELLS": "20000"},
}


def _dist(labels, types):
    vc = pd.Series(labels).value_counts()
    p = np.array([vc.get(t, 0) for t in types], float)
    s = p.sum()
    return p / s if s > 0 else p


def run_config(name, env, ref, query, label, outbase):
    from spatial_explorer.core5.cell_type_adapters import run_stamapper_adapter
    out_dir = outbase / name
    preds = out_dir / "stamapper_predictions.csv"
    if preds.exists() and preds.stat().st_size > 0:
        print(f"[{name}] checkpoint hit -> {preds}")
        return preds
    for k, v in env.items():
        os.environ[k] = v
    print(f"[{name}] STAMapper ref={env['SPATIAL_EXPLORER_STAMAPPER_MAX_REFERENCE_CELLS']} "
          f"epochs={env['SPATIAL_EXPLORER_STAMAPPER_EPOCHS']}")
    run_stamapper_adapter(
        reference_h5ad=ref, spatial_h5ad=query, out_dir=out_dir, label_column=label,
        max_genes=int(env["SPATIAL_EXPLORER_STAMAPPER_MAX_GENES"]),
        max_reference_cells=int(env["SPATIAL_EXPLORER_STAMAPPER_MAX_REFERENCE_CELLS"]),
    )
    return preds


def analyze(ref, query, label, outbase):
    q = ad.read_h5ad(query)
    gt = q.obs[label].astype(str)
    r = ad.read_h5ad(ref, backed="r")
    ref_labels = r.obs[label].astype(str).to_numpy()
    types = sorted(set(ref_labels) | set(gt.to_numpy()))
    ref_dist = _dist(ref_labels, types)
    n_ref_types = int(pd.Series(ref_labels).nunique())
    results = {}
    for name in CONFIGS:
        preds = pd.read_csv(outbase / name / "stamapper_predictions.csv")
        pmap = dict(zip(preds["cell_id"].astype(str), preds["predicted_celltype"].astype(str)))
        ids = [c for c in gt.index.astype(str) if c in pmap]
        pred = np.array([pmap[c] for c in ids])
        truth = gt.loc[ids].to_numpy()
        acc = float(np.mean(pred == truth)) if len(pred) else 0.0
        pred_dist = _dist(pred, types)
        js = float(jensenshannon(pred_dist, ref_dist, base=2.0))
        n_pred = int(pd.Series(pred).nunique())
        ent = float(-(pred_dist[pred_dist > 0] * np.log2(pred_dist[pred_dist > 0])).sum())
        results[name] = {"true_acc": round(acc, 4), "js_align": round(1.0 - (js if np.isfinite(js) else 1.0), 4),
                         "coverage": round(n_pred / n_ref_types, 4),
                         "pred_entropy": round(ent / np.log2(len(types)) if len(types) > 1 else 0.0, 4),
                         "n_pred_types": n_pred, "n_eval": len(pred)}
    return {"n_ref_types": n_ref_types, "configs": results}


def decide(results):
    from spatial_explorer.agent_runtime.optimization_agent import (
        Candidate, ObjectiveSpec, select_optimized_candidate)
    cands = [Candidate(id=n, config=CONFIGS[n],
                       signals={"coverage": r["coverage"], "pred_entropy": r["pred_entropy"]},
                       meta={"k": r["n_pred_types"], "true_acc": r["true_acc"]})
             for n, r in results["configs"].items()]
    # CALIBRATED signals only (coverage + pred_entropy); js_align excluded (phase24 Goodhart on retina)
    obj = ObjectiveSpec(weights={"coverage": 1.0, "pred_entropy": 1.0},
                        directions={"coverage": +1, "pred_entropy": +1})
    d = select_optimized_candidate(cands, default_id="smoke", objective=obj, margin=0.05,
                                   veto={"k_min": 2, "k_max": 40})
    return {"accepted_id": d.accepted_id, "reverted": d.reverted, "basis": d.basis, "scores": d.scores}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--query", required=True)
    ap.add_argument("--label", default="celltype")
    a = ap.parse_args()
    outbase = REPO / f"outputs/r3_calibration/sweeps/cell_type/{a.name}"
    outbase.mkdir(parents=True, exist_ok=True)
    ref, query = Path(a.ref), Path(a.query)
    for name, env in CONFIGS.items():
        run_config(name, env, ref, query, a.label, outbase)
    res = analyze(ref, query, a.label, outbase)
    dec = decide(res)
    (outbase / "fidelity_demo_result.json").write_text(
        json.dumps({"analysis": res, "decision": dec, "dataset": a.name}, indent=2))
    c = res["configs"]
    a_s, a_p = c["smoke"]["true_acc"], c["paper"]["true_acc"]
    print(json.dumps({"dataset": a.name, "smoke": c["smoke"], "paper": c["paper"],
                      "decision": dec, "paper_truly_better": a_p > a_s}, indent=2))


if __name__ == "__main__":
    main()
