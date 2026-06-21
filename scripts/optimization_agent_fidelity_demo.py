"""S4/S8 — fidelity-axis self-acceptance demo for cell_type (offline, no LLM; rate-limit-immune).

Demonstrates the Phase-24 P2.5 optimization Agent on cell_type benchmarks with PROVEN fidelity
headroom. Runs STAMapper at TWO configs along the fidelity axis:
  - smoke : max_reference_cells=5000,  epochs=20, n_pass=5   (deployment default; mode-collapse)
  - paper : max_reference_cells=30000, epochs=60, n_pass=8   (proven config)
Both predict the full query so true Accuracy is comparable.

A GT-FREE blind signal -- alignment of the predicted-label distribution with the REFERENCE label
prevalence (Jensen-Shannon) -- is fed to the optimization Agent. If it prefers `paper` (which also
has higher TRUE accuracy), the Agent accepts paper BLIND: self-acceptance picks the better config.

GT (celltype) only scores the blind decision, never a signal. Checkpointed per config.
Usage: optimization_agent_fidelity_demo.py [--dataset hypo|retina]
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
CTA = REPO / "data/datasets/Cell_Type_Annotation/data"
DATASETS = {
    "hypo": {
        "ref": CTA / "MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad",
        "query": CTA / "MERFISH_hypothalamic/spatial/MERFISH_hypothalamic_1_20k.h5ad",
        "label": "celltype",
    },
    "retina": {
        "ref": CTA / "MERFISH_retina/scRNA/mouse_LD_P60.h5ad",
        "query": CTA / "MERFISH_retina/spatial/DV1.h5ad",
        "label": "celltype",
    },
}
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


def run_config(name: str, env: dict, ds: dict, outbase: Path) -> Path:
    from spatial_explorer.core5.cell_type_adapters import run_stamapper_adapter
    out_dir = outbase / name
    preds = out_dir / "stamapper_predictions.csv"
    if preds.exists() and preds.stat().st_size > 0:
        print(f"[{name}] checkpoint hit -> {preds}")
        return preds
    for k, v in env.items():
        os.environ[k] = v
    print(f"[{name}] running STAMapper: ref={env['SPATIAL_EXPLORER_STAMAPPER_MAX_REFERENCE_CELLS']} "
          f"epochs={env['SPATIAL_EXPLORER_STAMAPPER_EPOCHS']}")
    run_stamapper_adapter(
        reference_h5ad=ds["ref"], spatial_h5ad=ds["query"], out_dir=out_dir, label_column=ds["label"],
        max_genes=int(env["SPATIAL_EXPLORER_STAMAPPER_MAX_GENES"]),
        max_reference_cells=int(env["SPATIAL_EXPLORER_STAMAPPER_MAX_REFERENCE_CELLS"]),
    )
    return preds


def _dist(labels, types):
    vc = pd.Series(labels).value_counts()
    p = np.array([vc.get(t, 0) for t in types], float)
    s = p.sum()
    return p / s if s > 0 else p


def analyze(ds: dict, outbase: Path) -> dict:
    q = ad.read_h5ad(ds["query"])
    gt = q.obs[ds["label"]].astype(str)
    r = ad.read_h5ad(ds["ref"], backed="r")
    ref_labels = r.obs[ds["label"]].astype(str).to_numpy()
    types = sorted(set(ref_labels) | set(gt.to_numpy()))
    ref_dist = _dist(ref_labels, types)
    n_ref_types = pd.Series(ref_labels).nunique()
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
        js_align = 1.0 - (js if np.isfinite(js) else 1.0)
        n_pred = int(pd.Series(pred).nunique())
        ent = float(-(pred_dist[pred_dist > 0] * np.log2(pred_dist[pred_dist > 0])).sum())
        results[name] = {"true_acc": acc, "js_align": round(js_align, 4),
                         "coverage": round(n_pred / n_ref_types, 3),
                         "pred_entropy": round(ent / np.log2(len(types)) if len(types) > 1 else 0.0, 4),
                         "n_pred_types": n_pred, "n_eval": len(pred)}
    return {"n_ref_types": int(n_ref_types), "configs": results}


def decide(results: dict) -> dict:
    from spatial_explorer.agent_runtime.optimization_agent import (
        Candidate, ObjectiveSpec, select_optimized_candidate)
    cands = [Candidate(id=n, config=CONFIGS[n],
                       signals={"js_align": r["js_align"], "coverage": r["coverage"]},
                       meta={"k": r["n_pred_types"], "true_acc": r["true_acc"]})
             for n, r in results["configs"].items()]
    obj = ObjectiveSpec(weights={"js_align": 1.0}, directions={"js_align": +1})
    d = select_optimized_candidate(cands, default_id="smoke", objective=obj, margin=0.05,
                                   veto={"k_min": 2, "k_max": 30})
    return {"accepted_id": d.accepted_id, "reverted": d.reverted, "basis": d.basis,
            "scores": d.scores, "vetoed": d.vetoed}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=list(DATASETS), default="hypo")
    args = ap.parse_args()
    ds = DATASETS[args.dataset]
    outbase = REPO / f"outputs/opt_agent_fidelity_{args.dataset}"
    report = REPO / f"docs/tier2/optimization_agent_fidelity_demo_{args.dataset}.md"
    outbase.mkdir(parents=True, exist_ok=True)
    for name, env in CONFIGS.items():
        run_config(name, env, ds, outbase)
    res = analyze(ds, outbase)
    dec = decide(res)
    (outbase / "fidelity_demo_result.json").write_text(json.dumps({"analysis": res, "decision": dec}, indent=2))
    c = res["configs"]
    a_s, a_p = c["smoke"]["true_acc"], c["paper"]["true_acc"]
    ok = (dec["accepted_id"] == "paper") and (a_p > a_s)
    lines = [
        f"# Optimization Agent — fidelity self-acceptance demo (cell_type / {args.dataset})",
        "",
        "> STAMapper smoke vs paper; GT-free blind signal (pred-vs-reference label-dist alignment, JS)",
        "> drives the Agent. GT (celltype) only SCORES. Reference types: "
        f"{res['n_ref_types']} · query scored: {c['smoke']['n_eval']}.",
        "",
        "| config | true Accuracy | blind js_align | coverage | #pred types |",
        "|---|--:|--:|--:|--:|",
    ]
    for n in ("smoke", "paper"):
        r = c[n]
        lines.append(f"| {n} | {r['true_acc']:.4f} | {r['js_align']:.4f} | {r['coverage']:.3f} | {r['n_pred_types']} |")
    lines += [
        "",
        f"**Agent:** accepted **{dec['accepted_id']}** (`{dec['basis']}`); scores={dec['scores']}.",
        f"- blind prefers paper: {dec['accepted_id']=='paper'} · true Acc higher for paper: {a_p>a_s} "
        f"(paper {a_p:.4f} vs smoke {a_s:.4f}, Δ={a_p-a_s:+.4f}).",
        f"- **Self-acceptance {'VALIDATED' if ok else 'NOT validated'}**.",
    ]
    report.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\n[written] {report}")


if __name__ == "__main__":
    main()
