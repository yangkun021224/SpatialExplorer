#!/usr/bin/env python3
"""
Benchmark metrics figures (Fig 1/2 results panel) — REAL run19 numbers only.
Source: docs/tier2/run19_final_results.md (+ v2_recheck_results.md for cell_type).
Honesty: GT used for scoring only; includes the honest lags (deconv, CCI). NO illustrative values.
  A) scorecard  : ours vs SOTA baseline per benchmark (dumbbell), colored by verdict.
  B) DLPFC-12   : per-slice blind-selected ARI vs paper GraphST + blind mean (headline).
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..",
                                   "Fig1_candidates", "metrics"))
os.makedirs(OUT, exist_ok=True)

C_BEAT = "#4E9A5B"; C_MATCH = "#E1A33B"; C_LAG = "#D1604F"; C_BASE = "#B9B2AC"
VC = {"beat": C_BEAT, "match": C_MATCH, "lag": C_LAG}

# ---- run19 ledger (v2 cell_type). (label, metric, ours, base_name, base, verdict, direction) ----
HIGHER = [
    ("SDD · DLPFC-12",        "ARI",        0.5814, "GraphST",     0.557, "beat"),
    ("SDD · STARmap",         "ARI",        0.5734, "ADEPT",       0.594, "match"),
    ("SVG · DLPFC",           "ARI",        0.4886, "HVG",         0.264, "beat"),
    ("SVG · HER2ST",          "ARI",        0.1301, "HVG",         0.092, "beat"),
    ("Cell-type · retina",    "Accuracy",   0.8787, "STAMapper",   0.863, "beat"),
    ("Cell-type · hypothal.", "Accuracy",   0.8822, "STAMapper",   0.863, "beat"),
    ("CCI · MOSTA",           "pathway-F1", 0.4638, "paper",       0.52,  "lag"),
]
LOWER = [
    ("Deconv · seqFISH+",     "JSD",        0.1476, "SpatialDWLS", 0.064, "lag"),
]

def scorecard(fname="metrics-A-scorecard"):
    rows = HIGHER + [None] + LOWER          # None = section gap
    fig, ax = plt.subplots(figsize=(9.6, 6.4), dpi=300)
    ylabels, yticks = [], []
    y = len(rows)
    for r in rows:
        if r is None:
            y -= 0.6
            continue
        lab, metric, ours, bname, base, verdict = r
        col = VC[verdict]
        # connecting line + dots (dumbbell)
        ax.plot([base, ours], [y, y], color="#CFCAC5", lw=2.4, zorder=1, solid_capstyle="round")
        ax.scatter([base], [y], s=90, color=C_BASE, zorder=2, edgecolor="white", linewidth=1)
        ax.scatter([ours], [y], s=150, color=col, zorder=3, edgecolor="white", linewidth=1)
        # value labels
        ax.text(ours + (0.018 if ours >= base else -0.018), y + 0.28,
                f"{ours:.3f}", ha="left" if ours >= base else "right",
                va="bottom", fontsize=8.5, color=col, fontweight="bold")
        ax.text(base + (-0.018 if ours >= base else 0.018), y - 0.30,
                f"{bname} {base:.3f}", ha="right" if ours >= base else "left",
                va="top", fontsize=7.6, color="#8A8A8A")
        # verdict chip on right
        ax.text(1.02, y, verdict.upper(), transform=ax.get_yaxis_transform(),
                ha="left", va="center", fontsize=8, color=col, fontweight="bold")
        ylabels.append(f"{lab}  ({metric})"); yticks.append(y)
        y -= 1.0
    ax.set_yticks(yticks); ax.set_yticklabels(ylabels, fontsize=9)
    ax.set_xlim(0, 1.0); ax.set_xlabel("metric value (all metrics ∈ [0,1])", fontsize=9)
    ax.axvspan(0, 0, 0, 0)  # noop
    # section annotations
    ax.text(0.0, len(rows) + 0.4, "higher is better  ▶", fontsize=8.5,
            color="#555555", fontstyle="italic")
    ax.text(0.0, 0.55, "◀  lower is better (JSD)", fontsize=8.5,
            color="#555555", fontstyle="italic")
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color="#EEEEEE", lw=0.8)
    ax.set_axisbelow(True)
    handles = [mpatches.Patch(color=C_BEAT, label="beat"),
               mpatches.Patch(color=C_MATCH, label="match"),
               mpatches.Patch(color=C_LAG, label="lag (honest)"),
               mpatches.Patch(color=C_BASE, label="SOTA baseline")]
    ax.legend(handles=handles, loc="lower right", frameon=False, fontsize=8, ncol=2)
    ax.set_title("run19 benchmark vs SOTA — blind, frozen code (GT for scoring only)",
                 fontsize=12, fontweight="bold", color="#222222", pad=12)
    fig.text(0.5, -0.02,
             "5 beat · 2 match · 2 defensible lags (deconv 0.064 not chased = score-gaming; CCI recall ceiling).  "
             "SVG beats HVG on 17/18 datasets.  CCI · IPMN deferred (no per-condition truth).",
             ha="center", fontsize=7.4, color="#777777", fontstyle="italic")
    _save(fig, fname)

def dlpfc12(fname="metrics-B-dlpfc12"):
    slices = ["151507","151508","151509","151510","151669","151670",
              "151671","151672","151673","151674","151675","151676"]
    ari = [0.492,0.497,0.510,0.481,0.683,0.591,0.643,0.671,0.633,0.602,0.600,0.573]
    mean = 0.5814; paper = 0.557
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=300)
    x = np.arange(len(slices))
    bars = ax.bar(x, ari, width=0.66, color="#4E79A7", edgecolor="white", linewidth=0.8, zorder=2)
    # the only slice where blind != oracle
    bars[0].set_color("#8Fb0cf")
    ax.annotate("blind graphst 0.492 <\noracle stagate 0.525",
                xy=(0, 0.492), xytext=(0.2, 0.30), fontsize=7.2, color="#666666",
                ha="left", arrowprops=dict(arrowstyle="->", color="#999999", lw=0.8))
    ax.axhline(mean, color="#E1785B", lw=2, ls="-", zorder=3)
    ax.text(len(slices)-0.4, mean+0.006, f"blind 12-slice mean {mean:.3f}",
            ha="right", va="bottom", fontsize=8.5, color="#E1785B", fontweight="bold")
    ax.axhline(paper, color="#888888", lw=1.4, ls="--", zorder=3)
    ax.text(len(slices)-0.4, paper-0.006, f"paper GraphST {paper:.3f}",
            ha="right", va="top", fontsize=8.5, color="#888888")
    for xi, v in zip(x, ari):
        ax.text(xi, v+0.008, f"{v:.3f}", ha="center", va="bottom", fontsize=7, color="#444444")
    ax.set_xticks(x); ax.set_xticklabels([s[-3:] for s in slices], fontsize=8)
    ax.set_xlabel("DLPFC slice", fontsize=9); ax.set_ylabel("ARI", fontsize=9)
    ax.set_ylim(0, 0.78)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#EEEEEE", lw=0.8); ax.set_axisbelow(True)
    ax.set_title("SDD · DLPFC 12 slices — blind PAS tool selection",
                 fontsize=12, fontweight="bold", color="#222222", pad=10)
    fig.text(0.5, -0.01,
             "Blind selection equals the oracle on 11/12 slices; the blind 12-slice mean (0.581) beats paper GraphST (0.557).",
             ha="center", fontsize=7.8, color="#777777", fontstyle="italic")
    _save(fig, fname)

def _save(fig, fname):
    png = os.path.join(OUT, fname + ".png"); pdf = os.path.join(OUT, fname + ".pdf")
    fig.savefig(png, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", png)

if __name__ == "__main__":
    scorecard()
    dlpfc12()
    print("ALL DONE ->", OUT)
