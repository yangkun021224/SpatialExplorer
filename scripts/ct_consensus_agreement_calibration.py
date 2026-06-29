"""ct_consensus Phase 6 — validate the per-cell consensus AGREEMENT as a blind confidence signal.

The N-seed consensus emits, per cell, an ``agreement`` fraction (votes for the consensus label / n_votes).
It is computed WITHOUT ground truth. Here we GT-VALIDATE it: does higher agreement predict higher
correctness? Per dataset (retina DV1, hypothalamic) we report:
  - accuracy on UNANIMOUS (agreement==1) vs CONTESTED (<1) cells,
  - a calibration curve P(correct | agreement value),
  - AUROC of agreement -> correctness (does the GT-free signal rank correct cells above wrong ones?).
If agreement tracks correctness, it is a deployable blind per-cell confidence (capability #3 extension).
GT only scores; the signal itself never sees GT. Reuses Phase-4 outputs — NO STAMapper re-run.

Usage: PYTHONPATH=src /home/indulge/envs/spatial-explorer/bin/python3 scripts/ct_consensus_agreement_calibration.py
"""
from __future__ import annotations

import json
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
CTA = REPO / "data/datasets/Cell_Type_Annotation/data"
OUT = REPO / "outputs/ct_consensus"

DATASETS = {
    "retina_dv1": {"query": CTA / "MERFISH_retina/spatial/DV1.h5ad", "label": "celltype"},
    "hypothalamic": {"query": CTA / "MERFISH_hypothalamic/spatial/MERFISH_hypothalamic_1_20k.h5ad", "label": "celltype"},
}


def _auroc(score: np.ndarray, label: np.ndarray) -> float:
    """Rank-based AUROC = P(score[correct] > score[wrong]). NaN if a class is empty."""
    pos = score[label == 1]
    neg = score[label == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    ranks = pd.Series(np.concatenate([pos, neg])).rank().to_numpy()
    r_pos = ranks[: len(pos)].sum()
    return float((r_pos - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def analyze(name: str, spec: dict) -> dict | None:
    agree_csv = OUT / name / "stamapper_agreement.csv"
    if not agree_csv.exists():
        print(f"[{name}] no agreement csv yet ({agree_csv}) — run Phase 4 first")
        return None
    df = pd.read_csv(agree_csv)
    gt = ad.read_h5ad(spec["query"]).obs[spec["label"]].astype(str)
    gmap = dict(zip(gt.index.astype(str), gt.to_numpy()))
    df = df[df["cell_id"].astype(str).isin(gmap)].copy()
    df["truth"] = df["cell_id"].astype(str).map(gmap)
    df["correct"] = (df["predicted_celltype"].astype(str) == df["truth"].astype(str)).astype(int)
    agreement = df["agreement"].to_numpy(dtype=float)
    correct = df["correct"].to_numpy(dtype=int)

    unanimous = agreement >= 0.999
    acc_unan = float(correct[unanimous].mean()) if unanimous.any() else float("nan")
    acc_cont = float(correct[~unanimous].mean()) if (~unanimous).any() else float("nan")
    curve = {}
    agreement_rounded = np.round(agreement, 4)
    for val in sorted(df["agreement"].round(4).unique()):
        m = agreement_rounded == val  # bin on the rounded array (np.isclose mis-bins non-terminating fractions)
        curve[f"{val:.2f}"] = {
            "n": int(m.sum()),
            "p_correct": round(float(correct[m].mean()), 4) if m.any() else None,
        }
    return {
        "dataset": name,
        "n_cells": int(len(df)),
        "overall_acc": round(float(correct.mean()), 4),
        "frac_unanimous": round(float(unanimous.mean()), 4),
        "acc_unanimous": round(acc_unan, 4),
        "acc_contested": round(acc_cont, 4),
        "acc_gap_unan_minus_cont": round(acc_unan - acc_cont, 4),
        "auroc_agreement_predicts_correct": round(_auroc(agreement, correct), 4),
        "calibration_curve": curve,
    }


def main() -> None:
    results = {n: analyze(n, s) for n, s in DATASETS.items()}
    results = {n: r for n, r in results.items() if r is not None}
    if not results:
        print("No Phase-4 agreement outputs found. Run scripts/ct_consensus_verify.py first.")
        return
    (OUT / "ct_consensus_agreement_calibration.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    lines = [
        "# ct_consensus — agreement-signal calibration (blind per-cell confidence)",
        "",
        "Per-cell `agreement` (votes for consensus / n_votes) is computed WITHOUT GT. Validated below against",
        "GT correctness: if unanimous cells are more accurate than contested ones, and AUROC > 0.5, the",
        "agreement is a deployable blind confidence signal. GT only scores.",
        "",
        "| dataset | n | overall acc | %unanimous | acc(unanimous) | acc(contested) | gap | AUROC |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results.values():
        lines.append(
            f"| {r['dataset']} | {r['n_cells']} | {r['overall_acc']} | {r['frac_unanimous']} | "
            f"{r['acc_unanimous']} | {r['acc_contested']} | {r['acc_gap_unan_minus_cont']:+} | "
            f"{r['auroc_agreement_predicts_correct']} |"
        )
    lines += ["", "## Calibration curves P(correct | agreement)", ""]
    for r in results.values():
        lines.append(f"**{r['dataset']}**: " + " · ".join(
            f"{k}→{v['p_correct']}(n={v['n']})" for k, v in r["calibration_curve"].items()))
    lines.append("")
    (OUT / "ct_consensus_agreement_calibration.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(results, indent=2))
    print(f"\nwrote -> {OUT}/ct_consensus_agreement_calibration.md")


if __name__ == "__main__":
    main()
