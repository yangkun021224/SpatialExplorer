"""R4 phase D — summary figure of the leakage-free plausibility scores (paper Fig 4 source).

Reads outputs/r4_deployment/plausibility_scores.json and renders a native matplotlib heatmap of
canonical-biology overlap per tissue per signal. This is a TRUE data plot (matplotlib at exact DPI),
not a gpt-image render — the no-upscaling rule applies to the API illustrations, not data plots.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "outputs/r4_deployment/plausibility_scores.json"

SIGNALS = [("svg", "n_hits", "SVG ∩\nmarkers"),
           ("grn_tf", "n_hits", "GRN reg ∩\ncanonical TFs"),
           ("grn_target", "n_hits", "GRN target ∩\nmarkers"),
           ("cci", "n_hits", "CCI ∩\ncanonical pairs"),
           ("pathway", "n_matched", "pathway\nmatch")]
LABEL = {"mouse_brain_coronal": "mouse brain (coronal)", "mouse_brain_anterior": "mouse brain (anterior)",
         "mouse_brain_posterior": "mouse brain (posterior)", "human_lymph_node": "human lymph node",
         "breast_cancer": "breast cancer", "human_heart": "human heart"}
SDD = {"mouse_brain_coronal": "graphst", "mouse_brain_anterior": "graphst", "mouse_brain_posterior": "graphst",
       "human_lymph_node": "stagate", "breast_cancer": "stagate", "human_heart": "banksy"}


def main() -> None:
    rows = json.loads(DATA.read_text())
    order = ["mouse_brain_coronal", "mouse_brain_anterior", "mouse_brain_posterior",
             "human_lymph_node", "breast_cancer", "human_heart"]
    rows = sorted(rows, key=lambda r: order.index(r["tissue"]) if r["tissue"] in order else 99)
    M = np.zeros((len(rows), len(SIGNALS)), dtype=int)
    for i, r in enumerate(rows):
        for j, (fn, key, _) in enumerate(SIGNALS):
            v = r.get(fn) or {}
            M[i, j] = int(v.get(key) or 0)

    fig, ax = plt.subplots(figsize=(8.2, 4.6), dpi=200)
    im = ax.imshow(M, cmap="YlGnBu", vmin=0, vmax=max(6, M.max()), aspect="auto")
    ax.set_xticks(range(len(SIGNALS)))
    ax.set_xticklabels([s[2] for s in SIGNALS], fontsize=9)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([f"{LABEL.get(r['tissue'], r['tissue'])}\n(blind SDD: {SDD.get(r['tissue'],'?')})"
                        for r in rows], fontsize=9)
    for i in range(len(rows)):
        for j in range(len(SIGNALS)):
            v = M[i, j]
            ax.text(j, i, str(v), ha="center", va="center",
                    color="white" if v > M.max() * 0.55 else "#222", fontsize=11, fontweight="bold")
    ax.set_title("Blind agent ∩ canonical biology — leakage-free plausibility (6 no-GT tissues)",
                 fontsize=11, pad=10)
    cbar = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.02)
    cbar.set_label("# canonical hits", fontsize=8)
    ax.set_xticks(np.arange(-0.5, len(SIGNALS), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(rows), 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="minor", length=0)
    fig.text(0.5, 0.005, "Canonical markers/TFs/pairs/pathways curated from textbook biology (never the agent's "
             "output); overlap with blind top-50 SVG / top-25 GRN reg / top-100 GRN target / CCI pairs / enriched pathways.",
             ha="center", fontsize=6.5, color="#555")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    out = REPO / "outputs/r4_deployment/plausibility_summary.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    print(f"wrote {out}  ({M.shape[0]} tissues x {M.shape[1]} signals)")
    from PIL import Image
    print("size:", Image.open(out).size)


if __name__ == "__main__":
    main()
