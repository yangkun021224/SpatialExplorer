"""S4 — fidelity-axis self-acceptance demo (offline, no LLM; rate-limit-immune).

Headline demonstration of the Phase-24 P2.5 optimization Agent on a function with PROVEN
fidelity headroom: cell_type (STAMapper) on the MERFISH hypothalamic benchmark. We run STAMapper
at TWO configs along the fidelity axis:
  - smoke  : max_reference_cells=5000,  epochs=20, n_pass=5   (the deployment default; ~0.48,
             reference too small -> minority classes starved -> mode-collapse)
  - paper  : max_reference_cells=30000, epochs=60, n_pass=8   (the proven config; ~0.88)
Both predict the full 20k query so true Accuracy is comparable.

Then a GT-FREE blind signal -- alignment of the predicted-label distribution with the REFERENCE
label prevalence (Jensen-Shannon), plus label coverage -- is fed to the optimization Agent. If the
blind signal prefers `paper` (which also has higher TRUE accuracy), the Agent ACCEPTS paper blind:
self-acceptance selects the better config without ever seeing GT.

GT (celltype) is used ONLY to score the blind decision, never as a signal.
Honesty: this is a single-dataset existence proof; a full multi-dataset calibration of cell_type
blind signals (like SDD's SDMBench-validated PAS) is future work.

Checkpointed per config (skips STAMapper if predictions exist) -> reboot/rate-limit safe.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
from scipy.spatial.distance import jensenshannon

REPO = Path(__file__).resolve().parent.parent
REF = REPO / "data/datasets/Cell_Type_Annotation/data/MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad"
QUERY = REPO / "data/datasets/Cell_Type_Annotation/data/MERFISH_hypothalamic/spatial/MERFISH_hypothalamic_1_20k.h5ad"
OUTBASE = REPO / "outputs/opt_agent_fidelity_hypo"
REPORT = REPO / "docs/tier2/optimization_agent_fidelity_demo.md"
LABEL = "celltype"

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


def run_config(name: str, env: dict) -> Path:
    from spatial_explorer.core5.cell_type_adapters import run_stamapper_adapter
    out_dir = OUTBASE / name
    preds = out_dir / "stamapper_predictions.csv"
    if preds.exists() and preds.stat().st_size > 0:
        print(f"[{name}] checkpoint hit -> {preds}")
        return preds
    for k, v in env.items():
        os.environ[k] = v
    print(f"[{name}] running STAMapper: {env}")
    run_stamapper_adapter(
        reference_h5ad=REF, spatial_h5ad=QUERY, out_dir=out_dir, label_column=LABEL,
        max_genes=int(env["SPATIAL_EXPLORER_STAMAPPER_MAX_GENES"]),
        max_reference_cells=int(env["SPATIAL_EXPLORER_STAMAPPER_MAX_REFERENCE_CELLS"]),
    )
    print(f"[{name}] done -> {preds}")
    return preds


def _dist(labels, types):
    vc = pd.Series(labels).value_counts()
    p = np.array([vc.get(t, 0) for t in types], float)
    s = p.sum()
    return p / s if s > 0 else p


def analyze() -> dict:
    q = ad.read_h5ad(QUERY)
    gt = q.obs[LABEL].astype(str)
    r = ad.read_h5ad(REF, backed="r")
    ref_labels = r.obs[LABEL].astype(str).to_numpy()
    types = sorted(set(ref_labels) | set(gt.to_numpy()))
    ref_dist = _dist(ref_labels, types)
    n_ref_types = pd.Series(ref_labels).nunique()

    results = {}
    for name in CONFIGS:
        preds = pd.read_csv(OUTBASE / name / "stamapper_predictions.csv")
        pmap = dict(zip(preds["cell_id"].astype(str), preds["predicted_celltype"].astype(str)))
        ids = [c for c in gt.index.astype(str) if c in pmap]
        pred = np.array([pmap[c] for c in ids])
        truth = gt.loc[ids].to_numpy()
        acc = float(np.mean(pred == truth)) if len(pred) else 0.0
        pred_dist = _dist(pred, types)
        js = float(jensenshannon(pred_dist, ref_dist, base=2.0))
        js_align = 1.0 - (js if np.isfinite(js) else 1.0)
        n_pred_types = int(pd.Series(pred).nunique())
        ent = float(-(pred_dist[pred_dist > 0] * np.log2(pred_dist[pred_dist > 0])).sum())
        ent_norm = ent / np.log2(len(types)) if len(types) > 1 else 0.0
        results[name] = {"true_acc": acc, "js_align": round(js_align, 4),
                         "coverage": round(n_pred_types / n_ref_types, 3),
                         "pred_entropy": round(ent_norm, 4), "n_pred_types": n_pred_types,
                         "n_eval": len(pred)}
    return {"n_ref_types": int(n_ref_types), "types": types, "configs": results}


def decide(results: dict) -> dict:
    from spatial_explorer.agent_runtime.optimization_agent import (
        Candidate, ObjectiveSpec, select_optimized_candidate,
    )
    cands = [
        Candidate(id=name, config=CONFIGS[name],
                  signals={"js_align": r["js_align"], "coverage": r["coverage"]},
                  meta={"k": r["n_pred_types"], "true_acc": r["true_acc"]})
        for name, r in results["configs"].items()
    ]
    obj = ObjectiveSpec(weights={"js_align": 1.0}, directions={"js_align": +1})
    d = select_optimized_candidate(cands, default_id="smoke", objective=obj,
                                   margin=0.05, veto={"k_min": 2, "k_max": 20})
    return {"accepted_id": d.accepted_id, "reverted": d.reverted, "basis": d.basis,
            "scores": d.scores, "vetoed": d.vetoed}


def main() -> None:
    OUTBASE.mkdir(parents=True, exist_ok=True)
    for name, env in CONFIGS.items():
        run_config(name, env)
    res = analyze()
    dec = decide(res)
    (OUTBASE / "fidelity_demo_result.json").write_text(json.dumps({"analysis": res, "decision": dec}, indent=2))

    c = res["configs"]
    acc_smoke, acc_paper = c["smoke"]["true_acc"], c["paper"]["true_acc"]
    blind_picks_paper = dec["accepted_id"] == "paper"
    truth_is_paper = acc_paper > acc_smoke
    lines = [
        "# Optimization Agent — fidelity-axis self-acceptance demo (S4, cell_type / MERFISH hypothalamic)",
        "",
        "> Two STAMapper configs along the fidelity axis; a GT-free blind signal (predicted-vs-reference",
        "> label-distribution alignment, Jensen-Shannon) drives the optimization Agent. GT (celltype) only",
        "> SCORES the blind decision. Single-dataset existence proof (cell_type signal calibration = future work).",
        "",
        f"Reference types: {res['n_ref_types']} · query cells scored: {c['smoke']['n_eval']}",
        "",
        "| config | true Accuracy (scored) | blind js_align | coverage | pred entropy | #pred types |",
        "|---|--:|--:|--:|--:|--:|",
    ]
    for name in ("smoke", "paper"):
        r = c[name]
        lines.append(f"| {name} | {r['true_acc']:.4f} | {r['js_align']:.4f} | {r['coverage']:.3f} | "
                     f"{r['pred_entropy']:.4f} | {r['n_pred_types']} |")
    lines += [
        "",
        f"**Agent decision:** accepted **{dec['accepted_id']}** (basis: `{dec['basis']}`, "
        f"reverted={dec['reverted']}); scores={dec['scores']}; vetoed={dec['vetoed']}.",
        "",
        "## Verdict",
        f"- Blind signal (js_align) prefers **paper**: {blind_picks_paper}.",
        f"- True accuracy higher for **paper**: {truth_is_paper} "
        f"(paper {acc_paper:.4f} vs smoke {acc_smoke:.4f}, Δ={acc_paper-acc_smoke:+.4f}).",
        f"- **Self-acceptance {'VALIDATED' if (blind_picks_paper and truth_is_paper) else 'NOT validated'}**: "
        f"the Agent blindly selected the {'higher' if truth_is_paper else 'lower'}-accuracy config.",
        "",
        "This is capability #2 (因材施教调参 + 自我验收) demonstrated where headroom exists, complementing",
        "the SDD control case (S3) where the Agent correctly reverts to default (no headroom).",
    ]
    REPORT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\n[written] {REPORT}")


if __name__ == "__main__":
    main()
