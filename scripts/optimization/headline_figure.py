"""Figure for the headline table: per-dataset difference, agent minus the paper's best single method.

Reads outputs/headline_statistics_20260924.json (scripts/optimization/headline_statistics.py, which keeps each
row's per-dataset differences, sign-adjusted so that larger = better) and the cell-type member scores
(scripts/optimization/celltype_member_scores.py). Draws one panel per headline row: every dataset as a point,
the mean with its 95% bootstrap interval, and the headline rule's lines (reaches >= -0.01, exceeds >= +0.005).
Descriptive only; every rule and verdict was fixed before any of these numbers existed.
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
REACH, EXCEED = -0.01, 0.005

ROWS = [   # (prefix of the statistics row, panel title)
    ("SVG Kendall", "SVG, Kendall tau: R3 platform-aware LODO vs SPARK-X"),
    ("SVG auPRC", "SVG, auPRC: R3 vs SPARK-X"),
    ("Deconvolution PCC: L2", "Deconvolution, PCC: L2 ensemble RCTD+SpatialDWLS (adopted post hoc) vs Cell2location"),
    ("Deconvolution JSD: L2", "Deconvolution, JSD (sign flipped): L2 ensemble (adopted post hoc) vs SpatialDWLS"),
    ("SDD ARI: deployed path", "Spatial domains, ARI: the deployed agent (GraphST plan, ladder K-1/K/K+1, consensus, smoothed; post hoc) vs GraphST"),
]


def verdict(mean):
    return "exceeds" if mean >= EXCEED else "reaches" if mean >= REACH else "below"


def panels():
    stats = json.loads((ROOT / "outputs/headline_statistics_20260924.json").read_text())
    out = []
    for prefix, title in ROWS:
        r = next((x for x in stats if x["row"].startswith(prefix)), None)
        if r is None:
            continue
        out.append({"title": title, "d": np.array(list(r["diffs"].values())), "mean": r["mean_diff"],
                    "ci": r["ci95"], "unit": "datasets" if not prefix.startswith("SDD") else "slices"})
    cell = ROOT / "outputs/celltype_member_scores_20260925.json"
    if cell.exists():
        runs = [v for v in json.loads(cell.read_text()).values() if v.get("valid")]
        d = np.array([v["delivered"]["accuracy"] - 0.863 for v in runs])
        if len(d):
            out.insert(2, {"title": "Cell type, accuracy: STAMapper 5-member consensus vs STAMapper (paper), repeated runs",
                           "d": d, "mean": float(d.mean()), "ci": None, "unit": "runs"})
    return out


def main(out_stem="docs/tier2/headline_paired_differences"):
    ps = panels()
    fig, axes = plt.subplots(len(ps), 1, figsize=(8.6, 1.55 * len(ps) + 0.6))
    rng = np.random.default_rng(0)
    for ax, p in zip(np.atleast_1d(axes), ps):
        d = p["d"]
        colors = np.where(d > 1e-4, "#1b7837", np.where(d < -1e-4, "#b2182b", "#7f7f7f"))
        ax.scatter(d, rng.uniform(-0.28, 0.28, len(d)), s=16, c=colors, alpha=0.75, linewidths=0)
        if p["ci"]:
            ax.hlines(0.45, p["ci"][0], p["ci"][1], color="black", lw=2)
        ax.plot([p["mean"]], [0.45], marker="D", color="black", ms=6)
        for x, style, col in ((0, "-", "#999999"), (EXCEED, "--", "#1b7837"), (REACH, "--", "#e08214")):
            ax.axvline(x, ls=style, lw=0.9, color=col)
        lo, hi = min(d.min(), REACH, (p["ci"] or [0, 0])[0]), max(d.max(), EXCEED, (p["ci"] or [0, 0])[1])
        pad = 0.08 * (hi - lo)
        ax.set_xlim(lo - pad, hi + pad)
        ax.set_ylim(-0.5, 0.75)
        ax.set_yticks([])
        ax.set_title(f"{p['title']}  (n = {len(d)} {p['unit']}; mean {p['mean']:+.4f}: {verdict(p['mean'])})",
                     fontsize=8.5, loc="left")
        ax.tick_params(axis="x", labelsize=7.5)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
    np.atleast_1d(axes)[-1].set_xlabel("agent minus the paper's best single method (per dataset; larger is better)",
                                       fontsize=8.5)
    fig.text(0.01, 0.004, "Points: datasets (green better, red worse, grey tie). Diamond and bar: mean and 95% bootstrap interval.\n"
                          "Dashed lines: the headline rule's exceeds (+0.005, green) and reaches (-0.01, orange) margins.",
             fontsize=6.8, color="#444444")
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    out = ROOT / out_stem
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out.with_suffix(".png"), dpi=200)
    fig.savefig(out.with_suffix(".pdf"))
    print("wrote", out.with_suffix(".png"), "and .pdf;", [(p["title"].split(",")[0], len(p["d"]), round(p["mean"], 4)) for p in ps])
    return 0


if __name__ == "__main__":
    sys.exit(main())
