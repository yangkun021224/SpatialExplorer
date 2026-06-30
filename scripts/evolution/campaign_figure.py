"""Master campaign figure (2K, <=2048 px) — all six evolution findings in one panel set, for the paper.

Panels: (1) selection matters [E2 cross-suite] (2) no leakage-free selector beats the default [E1]
(3) the real lever is a growing toolbox [E1] (4) the agent senses unreliability blind [E3]
(5) selection is platform-adaptive & GT-optimal within pool [E4] (6) it generalizes to held-out MERFISH [E4].
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

REPO = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
EC = REPO / "outputs/evolution_campaign"


def _poolval(d: dict, name: str) -> float:
    for k, v in d.get("pool_mean", {}).items():
        if k.lower() == name:
            return float(v)
    return 0.0


def main() -> None:
    cross = json.loads((EC / "E2_crosssuite/crosssuite_summary.json").read_text())
    isum = json.loads((EC / "E1_evolution/evolution_istbench_summary.json").read_text())["summary"]
    tb = pd.read_csv(EC / "E1_evolution/toolbox_growth.csv")
    auc = json.loads((EC / "E3_calibration/calibration_auroc.json").read_text())
    e4 = json.loads((EC / "E4_generalization/E4_summary.json").read_text())
    merf = e4["platform_adaptive_selection_is_gt_optimal_within_pool"]["MERFISH_pick_banksy"]
    dlpfc = e4["platform_adaptive_selection_is_gt_optimal_within_pool"]["DLPFC_pick_graphst"]
    runs = e4.get("e4_heldout_merfish_runs", [])

    fig, ax = plt.subplots(2, 3, figsize=(10.6, 6.8), dpi=190)

    # (1) cross-suite selection headroom
    a = ax[0, 0]
    a.bar([c["suite"] for c in cross], [c["selection_headroom"] for c in cross],
          color=["#4a90d9", "#7bb274", "#d98c5f"])
    a.set_title("(1) Selection MATTERS\noracle − best-fixed (ARI)", fontsize=9.5)
    a.set_ylabel("ARI headroom"); a.axhline(0, color="k", lw=0.5)
    a.set_ylim(0, 0.098)  # headroom so the value labels clear the title
    for i, c in enumerate(cross):
        a.text(i, c["selection_headroom"] + 0.002, f"{c['selection_headroom']:.3f}\n({c['n_datasets']}ds)", ha="center", fontsize=7)

    # (2) selection strategies — regret (naive evolution fails)
    a = ax[0, 1]
    order = ["static", "blind_PAS", "evolved", "evolved_reg", "evolved_gated"]
    lbl = ["static", "blind\nPAS", "evolved\nkNN", "evolved\nregret", "evolved\ngated"]
    a.bar(lbl, [isum[k]["mean_regret"] for k in order],
          color=["#888", "#e07b39", "#c0d9a0", "#90c978", "#2ca02c"])
    a.axhline(isum["static"]["mean_regret"], ls="--", color="#888", lw=1)
    a.set_title("(2) No leakage-free selector\nbeats the robust default", fontsize=9.5)
    a.set_ylabel("mean ARI regret ↓")

    # (3) toolbox growth — the real lever
    a = ax[0, 2]
    a.plot(tb["pool_size"], tb["achievable_ARI"], "-o", color="#2ca02c")
    a.set_title("(3) Evolution lever =\nGROW the toolbox (→ oracle)", fontsize=9.5)
    a.set_xlabel("# methods in toolbox"); a.set_ylabel("achievable ARI")
    for _, r in tb.iterrows():
        a.annotate(r["added"], (r["pool_size"], r["achievable_ARI"]), fontsize=6,
                   textcoords="offset points", xytext=(2, -9), rotation=18)

    # (4) calibration — blind signal predicts reliability
    a = ax[1, 0]
    aucv = [0.5, auc["auroc_PAS"], auc["auroc_PAS+CHAOS"]]
    a.bar(["random", "blind PAS\n→low-ARI", "PAS+CHAOS"], aucv, color=["#ccc", "#4a90d9", "#2c7fb8"])
    a.set_ylim(0, 1); a.set_title("(4) Agent senses unreliability\nBLIND (AUROC)", fontsize=9.5)
    a.set_ylabel("AUROC (predict bad result)")
    a.axhline(0.5, ls="--", color="#999", lw=1)
    for i, v in enumerate(aucv):
        a.text(i, v + 0.02, f"{v:.2f}", ha="center", fontsize=8)

    # (5) E4 platform-adaptive — pick = pool-best per platform
    a = ax[1, 1]
    labels = ["MER\nBanksy", "MER\nGraphST", "DLPFC\nGraphST", "DLPFC\nSTAGATE", "DLPFC\nSpaGCN"]
    vals = [_poolval(merf, "banksy"), _poolval(merf, "graphst"),
            _poolval(dlpfc, "graphst"), _poolval(dlpfc, "stagate"), _poolval(dlpfc, "spagcn")]
    picked = [True, False, True, False, False]
    a.bar(labels, vals, color=["#2ca02c" if p else "#c4c4c4" for p in picked])
    for i, v in enumerate(vals):
        a.text(i, v + 0.008, f"{v:.2f}", ha="center", fontsize=7)
    a.set_title("(5) Agent's pick (green) =\nGT-best of pool, per platform", fontsize=9.5)
    a.set_ylabel("mean ARI (leaderboard)")
    a.tick_params(axis="x", labelsize=7)

    # (6) E4 held-out generalization
    a = ax[1, 2]
    if runs:
        ds = [r["dataset"].replace("istbench_merfish_", "MER ") for r in runs]
        a.bar(ds, [r["ARI"] for r in runs], color="#2ca02c")
        for i, r in enumerate(runs):
            a.text(i, r["ARI"] + 0.012, f"{r['ARI']:.3f}\n({r['blind_pick']})", ha="center", fontsize=7)
    a.set_ylim(0, 1.0)
    a.set_title("(6) Generalizes to held-out\nMERFISH (blind pipeline)", fontsize=9.5)
    a.set_ylabel("ARI vs true domain GT")

    fig.suptitle("From automation to EVOLUTION — blind SDD selection (78 datasets, 3 suites + held-out MERFISH)",
                 fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out = EC / "evolution_campaign_figure.png"
    fig.savefig(out, dpi=190, bbox_inches="tight")
    from PIL import Image
    print(f"wrote {out}  size={Image.open(out).size}")


if __name__ == "__main__":
    main()
