"""Phase 24 — cell_type config sweep: make capability #1/#3 RICH on a 2nd function (offline, no LLM).

Currently only SDD has multi-candidate metrics (oracle-recovery + Spearman); cell_type was binary
(smoke/paper). This runs STAMapper on MERFISH hypothalamic across a realistic config ladder
(reference-cap = the dominant fidelity knob, fixed epochs) so we can compute, for cell_type:
  #1 oracle-recovery = (blind-picked config's Acc) / (best config's Acc), with a BLIND signal
  #3 Spearman(blind signal, true Acc) across the configs
GT (celltype) scores only; selection uses GT-free signals (coverage / pred_entropy). Checkpointed.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

REPO = Path(__file__).resolve().parent.parent
CTA = REPO / "data/datasets/Cell_Type_Annotation/data/MERFISH_hypothalamic"
REF, QUERY, LABEL = CTA / "scRNA/hypothalamic_sc.h5ad", CTA / "spatial/MERFISH_hypothalamic_1_20k.h5ad", "celltype"
OUTBASE = REPO / "outputs/opt_agent_celltype_sweep_hypo"
REPORT = REPO / "docs/tier2/optimization_agent_celltype_sweep.md"
REF_CAPS = [2000, 5000, 15000, 30000]   # the dominant fidelity knob; fixed epochs=40
EPOCHS = 40


def run_cfg(ref_cap: int) -> Path:
    from spatial_explorer.core5.cell_type_adapters import run_stamapper_adapter
    out_dir = OUTBASE / f"ref{ref_cap}"
    preds = out_dir / "stamapper_predictions.csv"
    if preds.exists() and preds.stat().st_size > 0:
        print(f"[ref{ref_cap}] checkpoint hit"); return preds
    os.environ.update({"SPATIAL_EXPLORER_STAMAPPER_MAX_REFERENCE_CELLS": str(ref_cap),
                       "SPATIAL_EXPLORER_STAMAPPER_MAX_GENES": "2000",
                       "SPATIAL_EXPLORER_STAMAPPER_EPOCHS": str(EPOCHS),
                       "SPATIAL_EXPLORER_STAMAPPER_N_PASS": "8",
                       "SPATIAL_EXPLORER_STAMAPPER_MAX_SPATIAL_CELLS": "20000"})
    print(f"[ref{ref_cap}] running STAMapper epochs={EPOCHS}")
    run_stamapper_adapter(reference_h5ad=REF, spatial_h5ad=QUERY, out_dir=out_dir,
                          label_column=LABEL, max_genes=2000, max_reference_cells=ref_cap)
    return preds


def main():
    OUTBASE.mkdir(parents=True, exist_ok=True)
    for rc in REF_CAPS:
        run_cfg(rc)
    q = ad.read_h5ad(QUERY); gt = q.obs[LABEL].astype(str)
    r = ad.read_h5ad(REF, backed="r"); n_ref = pd.Series(r.obs[LABEL].astype(str)).nunique()
    rows = []
    for rc in REF_CAPS:
        p = pd.read_csv(OUTBASE / f"ref{rc}" / "stamapper_predictions.csv")
        pm = dict(zip(p["cell_id"].astype(str), p["predicted_celltype"].astype(str)))
        ids = [c for c in gt.index.astype(str) if c in pm]
        pred = np.array([pm[c] for c in ids]); truth = gt.loc[ids].to_numpy()
        acc = float(np.mean(pred == truth))
        vc = pd.Series(pred).value_counts(normalize=True)
        ent = float(-(vc * np.log2(vc)).sum()) / np.log2(n_ref)
        rows.append({"ref_cap": rc, "true_acc": round(acc, 4),
                     "coverage": round(pd.Series(pred).nunique() / n_ref, 3), "pred_entropy": round(ent, 4)})
    accs = [x["true_acc"] for x in rows]
    best_i = int(np.argmax(accs))
    out = {"configs": rows}
    for sig in ("coverage", "pred_entropy"):
        vals = [x[sig] for x in rows]
        blind_i = int(np.argmax(vals))   # higher = better
        out[sig] = {"blind_pick_ref": rows[blind_i]["ref_cap"],
                    "oracle_recovery": round(accs[blind_i] / accs[best_i], 4),
                    "spearman_vs_acc": round(float(spearmanr(vals, accs).correlation), 3)}
    (OUTBASE / "sweep_result.json").write_text(json.dumps(out, indent=2))
    L = ["# Cell_type config sweep — capability #1/#3 rich on a 2nd function (hypothalamic)", "",
         f"> STAMapper across reference-cap ladder {REF_CAPS} (epochs={EPOCHS} fixed). Blind signal selects;",
         "> GT Accuracy scores only. Reference types: " + str(n_ref) + ".", "",
         "| ref_cap | true Acc | coverage | pred_entropy |", "|--:|--:|--:|--:|"]
    for x in rows:
        L.append(f"| {x['ref_cap']} | {x['true_acc']:.4f} | {x['coverage']:.3f} | {x['pred_entropy']:.4f} |")
    L += ["", f"**Best config (oracle): ref={rows[best_i]['ref_cap']}, Acc={accs[best_i]:.4f}**", ""]
    for sig in ("coverage", "pred_entropy"):
        o = out[sig]
        L.append(f"- **{sig}**: blind-picks ref={o['blind_pick_ref']} → oracle-recovery "
                 f"**{o['oracle_recovery']*100:.1f}%**, Spearman(signal,Acc)=**{o['spearman_vs_acc']:+.2f}**")
    L += ["", "→ cell_type now has capability-#1 (oracle-recovery) + #3 (Spearman) like SDD, not just binary."]
    REPORT.write_text("\n".join(L) + "\n")
    print("\n".join(L)); print(f"\n[written] {REPORT}")


if __name__ == "__main__":
    main()
