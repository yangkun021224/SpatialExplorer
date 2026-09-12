#!/usr/bin/env python3
"""
Merged 'extensible framework' ring (Fig 1 end panel): ONE circle, two honest halves.
  LEFT  half  = functions x tools   (8 core functions + Shared = 150 tools)   [tools.json]
  RIGHT half  = platforms x datasets (9 platforms = 67 datasets)              [run19+iSTBench+NAR2025]
Each half is internally proportional to its OWN counts; the two halves are NOT
cross-comparable (tools != datasets) — a vertical divider + half labels make that explicit.
Real data only. Renders 2 style variants.
"""
import os, json, math, collections
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Wedge
import matplotlib.patches as mpatches

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS = os.path.join(ROOT, "src/spatial_explorer/tool_registry/tools.json")
OUT = os.path.abspath(os.path.join(ROOT, "..", "Fig1_candidates", "merged"))
os.makedirs(OUT, exist_ok=True)

# ---- LEFT: functions x tools ----
CAT2FUNC = {"spatial_domain_detection":"SDD","cell_communication":"CCI","spatial_interaction":"CCI",
            "svg_detection":"SVG","deconvolution":"Deconvolution","gene_network":"GRN",
            "regulatory_analysis":"GRN","quality_control":"QC","cell_type_annotation":"Cell-type",
            "enrichment_analysis":"Pathway"}
FUNC_ORDER = ["SDD","CCI","SVG","Deconvolution","GRN","QC","Cell-type","Pathway","Shared"]
FUNC_COLOR = {"SDD":"#4E79A7","CCI":"#59A14F","SVG":"#E15759","Deconvolution":"#F28E2B",
              "GRN":"#76B7B2","QC":"#B07AA1","Cell-type":"#EDC948","Pathway":"#FF9DA7","Shared":"#B3ABA6"}
FUNC_ABBR = {"Deconvolution":"Deconv"}

def func_counts():
    tools = json.load(open(TOOLS))["tools"]
    c = collections.Counter(CAT2FUNC.get(t.get("category"), "Shared") for t in tools)
    return [(f, c[f]) for f in FUNC_ORDER if c.get(f)]

# ---- RIGHT: platforms x datasets (verified inventory) ----
PLAT = [("10x Visium",30),("MERFISH",14),("STARmap",6),("Stereo-seq",4),("seqFISH+",4),
        ("ST (legacy)",4),("Slide-seqV2",3),("BaristaSeq",1),("other",1)]
# distinct muted family for the RIGHT half so platform colors do NOT rhyme with
# the (Tableau) function colors on the left across the divider.
PLAT_COLOR = {"10x Visium":"#35618E","MERFISH":"#C46B3F","STARmap":"#7A5C9E","Stereo-seq":"#4C9E9E",
              "seqFISH+":"#A0A845","ST (legacy)":"#B5546F","Slide-seqV2":"#6E8CB8",
              "BaristaSeq":"#C99A3B","other":"#9AA0A6"}

def draw_half(ax, items, colors, side, r0, r1, abbr=None):
    """side='left' (90->270 CCW) or 'right' (90->-90 CW). angle ∝ count within the half."""
    total = sum(n for _, n in items)
    a = 90.0
    for name, n in items:
        span = 180.0 * n / total
        if side == "left":
            t1, t2 = a, a + span; a = t2
        else:
            t1, t2 = a - span, a; a = t1
        col = colors[name]
        ax.add_patch(Wedge((0,0), r1, t1, t2, width=r1-r0,
                           facecolor=col, edgecolor="white", linewidth=1.4))
        mid = math.radians((t1+t2)/2)
        # inner label for big wedges
        lab = (abbr or {}).get(name, name)
        if span >= 13:
            r = (r0+r1)/2
            tcol = "white" if name not in ("Cell-type","Pathway","Slide-seqV2","BaristaSeq","other") else "#444"
            ax.text(r*math.cos(mid), r*math.sin(mid), lab, ha="center", va="center",
                    fontsize=8.5, color=tcol, fontweight="bold")
        # outside label with count
        md = ((t1+t2)/2) % 360
        rl = r1 + 0.04
        rot = md; ha = "left"
        if 90 < md < 270:
            rot -= 180; ha = "right"
        ax.text(rl*math.cos(mid), rl*math.sin(mid), f"{name} ({n})", ha=ha, va="center",
                rotation=rot, rotation_mode="anchor", fontsize=7.4, color="#333")

def render(fname, left_title, right_title, center_lines):
    L = func_counts(); nL = sum(n for _,n in L)
    R = PLAT; nR = sum(n for _,n in R)
    fig, ax = plt.subplots(figsize=(11, 7.5), dpi=300)
    ax.set_aspect("equal"); ax.axis("off")
    r0, r1 = 0.52, 0.92
    draw_half(ax, L, FUNC_COLOR, "left", r0, r1, FUNC_ABBR)
    draw_half(ax, R, PLAT_COLOR, "right", r0, r1)
    # vertical divider
    ax.plot([0,0], [-1.02, 1.02], color="#CCCCCC", lw=1.2, ls=(0,(4,3)), zorder=5)
    # center (concise, non-redundant with the panel title)
    ax.text(0, 0.10, "extensible", ha="center", va="center", fontsize=13,
            fontweight="bold", color="#222")
    ax.text(0, -0.04, "framework", ha="center", va="center", fontsize=13,
            fontweight="bold", color="#222")
    ax.text(0, -0.21, "+ new plug-ins", ha="center", va="center", fontsize=9,
            color="#E1785B", fontstyle="italic")
    # half section headers
    ax.text(-0.62, 1.14, left_title, ha="center", va="center", fontsize=11,
            fontweight="bold", color="#333")
    ax.text(-0.62, 1.03, f"{nL} tools · 8 functions", ha="center", va="center",
            fontsize=8.5, color="#777")
    ax.text(0.62, 1.14, right_title, ha="center", va="center", fontsize=11,
            fontweight="bold", color="#333")
    ax.text(0.62, 1.03, f"{nR} datasets · 9 platforms", ha="center", va="center",
            fontsize=8.5, color="#777")
    ax.set_xlim(-1.75, 1.75); ax.set_ylim(-1.30, 1.30)
    png = os.path.join(OUT, fname+".png"); pdf = os.path.join(OUT, fname+".pdf")
    fig.savefig(png, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", png)

if __name__ == "__main__":
    render("merged-A-framework",
           "Functions & tools", "Datasets & platforms",
           ["A general,", "extensible framework"])
    print("ALL DONE ->", OUT)
