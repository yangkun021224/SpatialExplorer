"""deconv_consensus Phase 4 — verify the DSTG averaging consensus on SpatialBenchmarking datasets.

Runs DSTG at paper config (epochs=200) with N_MEMBERS members, then scores each member AND the consensus
vs GT proportions (per-spot Jensen-Shannon distance, base 2 — identical to the R3 deconv metric).

Honesty: DEPLOYED = the element-wise MEAN consensus; we NEVER report best-of-N (member_min is shown only
to expose the variance being collapsed). GT only scores. Uniformity gate: accept only if
consensus_jsd <= member_mean_jsd on ALL datasets (lower JSD = better). Checkpointed (a dataset whose member
+ consensus CSVs already exist is re-scored from disk without re-running DSTG).

Usage: PYTHONPATH=src /home/indulge/envs/spatial-explorer/bin/python3 scripts/deconv_consensus_verify.py [--n-members 5]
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
from scipy.spatial.distance import jensenshannon

REPO = Path(__file__).resolve().parent.parent
SB = REPO / "data/datasets/Deconvolution/SpatialBenchmarking/SimualtedSpatalData"
OUT = REPO / "outputs/deconv_consensus"
PAPER_EPOCHS = 200

DATASETS = {
    f"sb_dataset{n}": {
        "spatial": SB / f"dataset{n}/Spatial.h5ad",
        "reference": SB / f"dataset{n}/scRNA.h5ad",
        "gt": SB / f"dataset{n}/gt_proportions.csv",
        "label": "celltype_final",
    }
    for n in range(10, 15)
}


def _row_l1(M: np.ndarray) -> np.ndarray:
    s = M.sum(axis=1, keepdims=True)
    s[s == 0] = 1.0
    return M / s


def _jsd(pred_csv: Path, gt: pd.DataFrame, sp_index: pd.Index) -> float:
    pp = pd.read_csv(pred_csv, index_col=0)
    pp.index = pp.index.astype(str)
    gt_types = list(gt.columns)
    pj = _row_l1(pp.reindex(index=sp_index, columns=gt_types).fillna(0.0).to_numpy(float))
    gj = _row_l1(gt.reindex(index=sp_index, columns=gt_types).fillna(0.0).to_numpy(float))
    jvals = [jensenshannon(pj[i], gj[i], base=2.0) for i in range(len(pj))]
    return float(np.mean([v for v in jvals if np.isfinite(v)]))


def run_and_score(name: str, spec: dict, n_members: int) -> dict:
    from spatial_explorer.core5.deconvolution_adapters import run_dstg_deconvolution_adapter

    out_dir = OUT / name
    consensus_csv = out_dir / "deconvolution_result.v1.csv"
    member_csvs = [out_dir / f"member_{i}" / "dstg_original_predict_output.v1.csv" for i in range(n_members)]
    checkpoint = consensus_csv.exists() and all(m.exists() for m in member_csvs)

    os.environ["SPATIAL_EXPLORER_DECONV_DSTG_EPOCHS"] = str(PAPER_EPOCHS)
    os.environ["SPATIAL_EXPLORER_DECONV_N_MEMBERS"] = str(n_members)
    if checkpoint:
        print(f"[{name}] checkpoint hit -> {consensus_csv}")
    else:
        print(f"[{name}] running DSTG x{n_members} at epochs={PAPER_EPOCHS} ...")
        run_dstg_deconvolution_adapter(
            spatial_h5ad=spec["spatial"], reference_h5ad=spec["reference"], out_dir=out_dir,
            max_spots=0, max_reference_cells=5000, max_genes=2000, label_column=spec["label"], epochs=PAPER_EPOCHS,
        )

    gt = pd.read_csv(spec["gt"], index_col=0)
    gt.index = gt.index.astype(str)
    sp_index = ad.read_h5ad(spec["spatial"]).obs_names.astype(str)
    member_jsd = [round(_jsd(m, gt, sp_index), 4) for m in member_csvs]
    consensus_jsd = _jsd(consensus_csv, gt, sp_index)
    conf_csv = out_dir / "dstg_consensus_confidence.v1.csv"
    mmv = (
        round(float(pd.read_csv(conf_csv, index_col=0)["mean_member_variance"].mean()), 5)
        if conf_csv.exists()
        else None
    )
    mean_j = round(statistics.fmean(member_jsd), 4)
    return {
        "dataset": name,
        "n_members": n_members,
        "member_jsd": member_jsd,
        "member_mean": mean_j,
        "member_median": round(statistics.median(member_jsd), 4),
        "member_sd": round(statistics.pstdev(member_jsd), 4) if len(member_jsd) > 1 else 0.0,
        "member_min": min(member_jsd),  # best single — shown to expose variance ONLY, never the result
        "member_max": max(member_jsd),
        "consensus_jsd": round(consensus_jsd, 4),
        "mean_member_variance": mmv,
        "delta_consensus_vs_member_mean": round(consensus_jsd - mean_j, 4),  # negative = consensus better
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-members", type=int, default=5)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    results = {}
    for name, spec in DATASETS.items():
        if not spec["spatial"].exists():
            print(f"SKIP {name} (spatial missing)")
            continue
        results[name] = run_and_score(name, spec, a.n_members)
        print(json.dumps(results[name]))

    gate = all(r["consensus_jsd"] <= r["member_mean"] for r in results.values())
    verdict = "ACCEPT" if gate else "REJECT"
    scorecard = {
        "n_members": a.n_members,
        "config": f"paper_epochs_{PAPER_EPOCHS}",
        "datasets": results,
        "uniformity_gate": {"rule": "consensus_jsd <= member_mean (lower=better) on ALL datasets", "verdict": verdict},
    }
    (OUT / "deconv_consensus_scorecard.json").write_text(json.dumps(scorecard, indent=2), encoding="utf-8")

    lines = [
        "# deconv_consensus — verification scorecard",
        "",
        f"Config = paper epochs={PAPER_EPOCHS}; N_MEMBERS = {a.n_members}. **DEPLOYED = consensus** (element-wise",
        "mean of N DSTG members). Lower JSD = better. `member_min` exposes the variance collapsed — NEVER the",
        "reported result (best-of-N forbidden). GT only scores.",
        "",
        "| dataset | member JSD | mean | median | SD | **consensus** | Δcons−mean | mean_member_var |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results.values():
        lines.append(
            f"| {r['dataset']} | {r['member_jsd']} | {r['member_mean']} | {r['member_median']} | "
            f"{r['member_sd']} | **{r['consensus_jsd']}** | {r['delta_consensus_vs_member_mean']:+} | "
            f"{r['mean_member_variance']} |"
        )
    lines += [
        "",
        f"**Uniformity gate → {verdict}**: consensus_jsd ≤ member_mean on ALL datasets "
        f"({'accept' if gate else 'REJECT — not uniform'}). Primary win = reproducibility (member SD collapsed to one number).",
        "",
    ]
    (OUT / "deconv_consensus_scorecard.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n=== {verdict} === scorecard -> {OUT}/deconv_consensus_scorecard.md")


if __name__ == "__main__":
    main()
