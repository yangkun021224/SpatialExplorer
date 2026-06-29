"""ct_consensus Phase 4 — verify the cell_type N-seed majority-vote consensus lever on retina + hypo.

Runs STAMapper at the run19 DEPLOYED config with N_SEEDS members, then scores each member AND the
consensus vs GT. Reports the member accuracy spread (mean / median / SD / min-max) + the deployed
consensus + mean_agreement.

Honesty: the DEPLOYED number is the CONSENSUS; the target-protocol-matched comparison is the
member MEDIAN (the target is `median_Accuracy`). We NEVER report best-of-N (max is shown only to expose
the variance we are collapsing, never as a result). GT only scores; never decides.

Uniformity gate: accept the lever only if consensus >= member_mean on BOTH datasets (a stable consensus
should not do worse than an average single draw on either). Checkpointed: a dataset whose member +
consensus CSVs already exist is re-scored from disk without re-running STAMapper.

Usage: PYTHONPATH=src /home/indulge/envs/spatial-explorer/bin/python3 scripts/ct_consensus_verify.py [--n-seeds 5]
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
CTA = REPO / "data/datasets/Cell_Type_Annotation/data"
OUT = REPO / "outputs/ct_consensus"

# run19 deployed config (matches outputs/final_19_benchmark/celltype_*/.../stamapper_input.json)
RUN19_CONFIG = {
    "SPATIAL_EXPLORER_STAMAPPER_MAX_REFERENCE_CELLS": "100000",
    "SPATIAL_EXPLORER_STAMAPPER_MAX_GENES": "5000",
    "SPATIAL_EXPLORER_STAMAPPER_EPOCHS": "60",
    "SPATIAL_EXPLORER_STAMAPPER_N_PASS": "8",
    "SPATIAL_EXPLORER_STAMAPPER_MAX_SPATIAL_CELLS": "100000",
    "SPATIAL_EXPLORER_STAMAPPER_BATCH_SIZE": "8192",
}

DATASETS = {
    "retina_dv1": {
        "ref": CTA / "MERFISH_retina/scRNA/mouse_LD_P60.h5ad",
        "query": CTA / "MERFISH_retina/spatial/DV1.h5ad",
        "label": "celltype",
        "target_median_acc": 0.90,   # the lagging benchmark (#6) we want to lift
        "run19_single_acc": 0.874,
    },
    "hypothalamic": {
        "ref": CTA / "MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad",
        "query": CTA / "MERFISH_hypothalamic/spatial/MERFISH_hypothalamic_1_20k.h5ad",
        "label": "celltype",
        "target_median_acc": 0.863,  # the matched benchmark (#5) — the uniformity guard (must not regress)
        "run19_single_acc": 0.8578,
    },
}


def _accuracy(pred_csv: Path, gt: pd.Series) -> tuple[float, int]:
    if not Path(pred_csv).exists():
        return 0.0, 0
    preds = pd.read_csv(pred_csv)
    pmap = dict(zip(preds["cell_id"].astype(str), preds["predicted_celltype"].astype(str)))
    gmap = dict(zip(gt.index.astype(str), gt.astype(str).to_numpy()))  # str-index robust (no gt.loc)
    ids = [c for c in gmap if c in pmap]
    if not ids:
        return 0.0, 0
    pred = np.array([pmap[c] for c in ids])
    truth = np.array([gmap[c] for c in ids])
    return float(np.mean(pred == truth)), len(ids)


def run_and_score(name: str, spec: dict, n_seeds: int) -> dict:
    from spatial_explorer.core5.cell_type_adapters import run_stamapper_adapter

    out_dir = OUT / name
    consensus_csv = out_dir / "stamapper_predictions.csv"
    member_csvs = [out_dir / f"member_{i}" / "stamapper_predictions.csv" for i in range(n_seeds)]
    checkpoint = consensus_csv.exists() and all(m.exists() for m in member_csvs)

    for k, v in RUN19_CONFIG.items():
        os.environ[k] = v
    os.environ["SPATIAL_EXPLORER_STAMAPPER_N_SEEDS"] = str(n_seeds)

    if checkpoint:
        print(f"[{name}] checkpoint hit -> {consensus_csv}")
    else:
        print(f"[{name}] running STAMapper x{n_seeds} at run19 config ...")
        result = run_stamapper_adapter(
            reference_h5ad=spec["ref"], spatial_h5ad=spec["query"], out_dir=out_dir,
            label_column=spec["label"], max_genes=5000, max_reference_cells=100000,
        )
        (out_dir / "adapter_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")

    q = ad.read_h5ad(spec["query"])
    gt = q.obs[spec["label"]].astype(str)
    member_acc = [round(_accuracy(m, gt)[0], 4) for m in member_csvs]
    consensus_acc, n_eval = _accuracy(consensus_csv, gt)

    agree_csv = out_dir / "stamapper_agreement.csv"
    mean_agreement = (
        round(float(pd.read_csv(agree_csv)["agreement"].mean()), 4) if agree_csv.exists() else None
    )
    mean_acc = round(statistics.fmean(member_acc), 4)
    median_acc = round(statistics.median(member_acc), 4)
    sd = round(statistics.pstdev(member_acc), 4) if len(member_acc) > 1 else 0.0
    return {
        "dataset": name,
        "n_seeds": n_seeds,
        "n_eval": n_eval,
        "member_acc": member_acc,
        "member_mean": mean_acc,
        "member_median": median_acc,
        "member_sd": sd,
        "member_min": min(member_acc),
        "member_max": max(member_acc),  # shown to expose variance ONLY; never reported as the result
        "consensus_acc": round(consensus_acc, 4),
        "mean_agreement": mean_agreement,
        "target_median_acc": spec["target_median_acc"],
        "run19_single_acc": spec["run19_single_acc"],
        "delta_consensus_vs_member_mean": round(consensus_acc - mean_acc, 4),
        "delta_consensus_vs_run19_single": round(consensus_acc - spec["run19_single_acc"], 4),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-seeds", type=int, default=5)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    results = {}
    for name, spec in DATASETS.items():
        results[name] = run_and_score(name, spec, a.n_seeds)
        print(json.dumps(results[name], indent=2))

    gate = all(r["consensus_acc"] >= r["member_mean"] for r in results.values())
    verdict = "ACCEPT" if gate else "REJECT"
    scorecard = {
        "n_seeds": a.n_seeds,
        "config": "run19_deployed",
        "datasets": results,
        "uniformity_gate": {
            "rule": "consensus_acc >= member_mean on ALL datasets",
            "verdict": verdict,
        },
    }
    (OUT / "ct_consensus_scorecard.json").write_text(json.dumps(scorecard, indent=2), encoding="utf-8")

    lines = [
        "# ct_consensus — verification scorecard",
        "",
        f"Config = run19 deployed; N_SEEDS = {a.n_seeds}. **DEPLOYED = consensus**; the target-protocol-matched",
        "comparison is **member_median** (the target is `median_Accuracy`). `member_max` is shown only to",
        "expose the variance being collapsed — it is NEVER the reported result (best-of-N is forbidden).",
        "",
        "| dataset | member acc | mean | median | SD | **consensus** | Δcons−mean | target | mean_agree |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results.values():
        lines.append(
            f"| {r['dataset']} | {r['member_acc']} | {r['member_mean']} | {r['member_median']} | "
            f"{r['member_sd']} | **{r['consensus_acc']}** | {r['delta_consensus_vs_member_mean']:+} | "
            f"{r['target_median_acc']} | {r['mean_agreement']} |"
        )
    lines += [
        "",
        f"**Uniformity gate → {verdict}**: consensus ≥ member_mean on ALL datasets "
        f"({'accept the lever' if gate else 'REJECT — not uniform'}).",
        "",
    ]
    (OUT / "ct_consensus_scorecard.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n=== {verdict} === scorecard -> {OUT}/ct_consensus_scorecard.md")


if __name__ == "__main__":
    main()
