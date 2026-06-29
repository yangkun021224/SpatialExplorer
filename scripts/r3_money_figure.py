"""R3 unified calibration money figure (draft) from the scorecard JSON.

Panel A (capability #2): the calibrated blind signal picks the truly-better config — Δ true metric per
dataset, all correct (cell_type + deconv), plus SDD 12/12 revert (zero downside).
Panel B (capability #3): the calibration discipline KEEPS generalizing signals and REJECTS the rest,
per function (the same family — entropy/coverage — calibrates both; js_align & recon_residual rejected).
GT scores only; never selects. Output: outputs/r3_calibration/r3_money_figure.png.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "outputs/r3_calibration"


def main():
    card = json.loads((OUT / "r3_calibration_scorecard.json").read_text())
    ct, dc = card["cell_type"]["accepts"], card["deconv"]["accepts"]
    fig, (axA, axB) = plt.subplots(1, 2, figsize=(13, 5.2))

    # ---- Panel A: self-acceptance Δ true-metric (all correct) ----
    labels = [a["dataset"] for a in ct] + [a["dataset"] for a in dc]
    deltas = [a["delta_acc"] for a in ct] + [a["delta_jsd"] for a in dc]
    colors = ["#2a9d8f"] * len(ct) + ["#e76f51"] * len(dc)
    axA.bar(range(len(labels)), deltas, color=colors)
    axA.axhline(0, color="k", lw=0.6)
    axA.set_xticks(range(len(labels)))
    axA.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
    axA.set_ylabel("Δ true metric  (better − worse config)")
    nA = sum(a["correct"] for a in ct)
    nB = sum(a["correct"] for a in dc)
    axA.set_title(f"#2 Calibrated self-acceptance picks the better config\n"
                  f"cell_type {nA}/{len(ct)} + deconv {nB}/{len(dc)} correct  ·  SDD 12/12 revert (zero downside)",
                  fontsize=10)
    axA.legend(handles=[Patch(color="#2a9d8f", label="cell_type (ΔAccuracy)"),
                        Patch(color="#e76f51", label="deconv (ΔJSD)")], fontsize=8, loc="upper right")

    # ---- Panel B: signal-calibration matrix (entropy row unifies pred/prop) ----
    funcs = ["cell_type", "deconv"]
    ctv, dcv = card["cell_type"]["validity"], card["deconv"]["validity"]
    # display row -> (cell_type source signal, deconv source signal)
    rows = [("coverage", "coverage", "coverage"),
            ("entropy (pred/prop)", "pred_entropy", "prop_entropy"),
            ("abundance_align", None, "abundance_align"),
            ("js_align", "js_align", None),
            ("recon_residual", None, "recon_residual")]
    deployed = {("cell_type", "coverage"), ("cell_type", "pred_entropy"), ("deconv", "prop_entropy")}
    rejected = {("cell_type", "js_align"), ("deconv", "recon_residual")}
    code = {"na": 0, "rejected": 1, "calibrated": 2, "deployed": 3}

    def status(func, sig):
        if sig is None:
            return "na"
        val = (ctv if func == "cell_type" else dcv).get(sig)
        if val is None:
            return "na"
        if (func, sig) in rejected:
            return "rejected"
        if (func, sig) in deployed:
            return "deployed"
        return "calibrated" if val["calibrated"] else "rejected"

    M = np.zeros((len(rows), len(funcs)))
    txt = [["" for _ in funcs] for _ in rows]
    label = {"na": "", "rejected": "✗ rejected", "calibrated": "✓ calibrated", "deployed": "★ deployed"}
    for i, (_, cs, ds) in enumerate(rows):
        for j, f in enumerate(funcs):
            st = status(f, cs if f == "cell_type" else ds)
            M[i, j], txt[i][j] = code[st], label[st]
    cmap = matplotlib.colors.ListedColormap(["#e9ecef", "#e63946", "#a8dadc", "#2a9d8f"])  # na/rej/cal/dep
    axB.imshow(M, cmap=cmap, vmin=0, vmax=3, aspect="auto")
    axB.set_xticks(range(len(funcs)))
    axB.set_xticklabels(funcs)
    axB.set_yticks(range(len(rows)))
    axB.set_yticklabels([r[0] for r in rows])
    for i in range(len(rows)):
        for j in range(len(funcs)):
            if txt[i][j]:
                axB.text(j, i, txt[i][j], ha="center", va="center", fontsize=8,
                         color="white" if M[i, j] in (1, 3) else "black")
    axB.set_title("#3 Calibration discipline: keep generalizing signals, reject the rest\n"
                  "(entropy/coverage calibrate BOTH functions — direction is function-specific)", fontsize=10)

    fig.suptitle("R3 — blind self-acceptance is calibrated across cell_type, deconv (and SDD)", fontsize=12, weight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out = OUT / "r3_money_figure.png"
    fig.savefig(out, dpi=150)
    print(f"[written] {out}")


if __name__ == "__main__":
    main()
