"""Combined campaign figure (2K) — the 4 evolution findings in one panel set, for the paper."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

REPO = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
EC = REPO / "outputs/evolution_campaign"


def main() -> None:
    cross = json.loads((EC / "E2_crosssuite/crosssuite_summary.json").read_text())
    isum = json.loads((EC / "E1_evolution/evolution_istbench_summary.json").read_text())["summary"]
    tb = pd.read_csv(EC / "E1_evolution/toolbox_growth.csv")

    fig, ax = plt.subplots(2, 2, figsize=(11, 8), dpi=190)

    # (1) cross-suite selection headroom
    a = ax[0, 0]
    a.bar([c["suite"] for c in cross], [c["selection_headroom"] for c in cross],
          color=["#4a90d9", "#7bb274", "#d98c5f"])
    a.set_title("(1) Selection MATTERS — oracle − best-fixed (ARI)")
    a.set_ylabel("ARI headroom"); a.axhline(0, color="k", lw=0.5)
    for i, c in enumerate(cross):
        a.text(i, c["selection_headroom"] + 0.002, f"{c['selection_headroom']:.3f}\n({c['n_datasets']}ds)", ha="center", fontsize=8)

    # (2) selection strategies — regret (naive evolution fails)
    a = ax[0, 1]
    order = ["static", "blind_PAS", "evolved", "evolved_reg", "evolved_gated"]
    lbl = ["static\n(default)", "blind\nPAS", "evolved\nkNN", "evolved\nregret", "evolved\ngated"]
    a.bar(lbl, [isum[k]["mean_regret"] for k in order],
          color=["#888", "#e07b39", "#c0d9a0", "#90c978", "#2ca02c"])
    a.axhline(isum["static"]["mean_regret"], ls="--", color="#888", lw=1)
    a.set_title("(2) No leakage-free selector beats the robust default")
    a.set_ylabel("mean ARI regret (lower=better)")

    # (3) toolbox growth — the real lever
    a = ax[1, 0]
    a.plot(tb["pool_size"], tb["achievable_ARI"], "-o", color="#2ca02c")
    a.set_title("(3) Evolution lever = GROW the toolbox (→ oracle)")
    a.set_xlabel("# methods in toolbox"); a.set_ylabel("achievable ARI")
    for _, r in tb.iterrows():
        a.annotate(r["added"], (r["pool_size"], r["achievable_ARI"]), fontsize=6.5,
                   textcoords="offset points", xytext=(2, -9), rotation=18)

    # (4) calibration — blind signal predicts reliability
    a = ax[1, 1]
    a.bar(["random", "blind PAS\n→ low-ARI", "blind PAS+CHAOS"], [0.5, 0.685, 0.686],
          color=["#ccc", "#4a90d9", "#2c7fb8"])
    a.set_ylim(0, 1); a.set_title("(4) Agent senses unreliability BLIND (AUROC)")
    a.set_ylabel("AUROC (predict bad result)")
    a.axhline(0.5, ls="--", color="#999", lw=1)
    for i, v in enumerate([0.5, 0.685, 0.686]):
        a.text(i, v + 0.02, f"{v:.2f}", ha="center", fontsize=9)

    fig.suptitle("From automation to EVOLUTION — blind SDD tool selection (82 datasets, 3 benchmark suites)", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    out = EC / "evolution_campaign_figure.png"
    fig.savefig(out, dpi=190, bbox_inches="tight")
    from PIL import Image
    print(f"wrote {out}  size={Image.open(out).size}")


if __name__ == "__main__":
    main()
