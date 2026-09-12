#!/usr/bin/env python3
"""
Toolbox sunburst (Fig 1 sub-panel): 150 tools / 25 categories / 8 core functions
Real data pulled from src/spatial_explorer/tool_registry/tools.json.
Produces multiple restrained, Nature-style style variants as PNG (300 dpi) + vector PDF.
NO image2 / no fabrication — every wedge is a real count.
"""
import json, os, math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Wedge, FancyArrowPatch
from matplotlib.path import Path
import matplotlib.patches as mpatches

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS = os.path.join(ROOT, "src/spatial_explorer/tool_registry/tools.json")
OUT = os.path.join(ROOT, "..", "Fig1_candidates", "sunburst")
OUT = os.path.abspath(OUT)
os.makedirs(OUT, exist_ok=True)

# ---- category -> core function mapping (rest = Shared / infrastructure) ----
CAT2FUNC = {
    "spatial_domain_detection": "SDD",
    "cell_communication": "CCI",
    "spatial_interaction": "CCI",
    "svg_detection": "SVG",
    "deconvolution": "Deconvolution",
    "gene_network": "GRN",
    "regulatory_analysis": "GRN",
    "quality_control": "QC",
    "cell_type_annotation": "Cell-type",
    "enrichment_analysis": "Pathway",
}
FUNC_ORDER = ["SDD", "CCI", "SVG", "Deconvolution", "GRN", "QC",
              "Cell-type", "Pathway", "Shared"]

def load_counts():
    d = json.load(open(TOOLS))
    tools = d["tools"] if isinstance(d, dict) and "tools" in d else d
    from collections import Counter, defaultdict
    cat = Counter(t.get("category", "?") for t in tools)
    func_cat = defaultdict(list)  # func -> [(cat, n), ...]
    for c, n in cat.items():
        f = CAT2FUNC.get(c, "Shared")
        func_cat[f].append((c, n))
    for f in func_cat:
        func_cat[f].sort(key=lambda x: -x[1])
    return len(tools), len(cat), func_cat

_ACRONYMS = {"svg": "SVG", "cnv": "CNV", "wsi": "WSI", "qc": "QC",
             "cci": "CCI", "grn": "GRN", "api": "API", "rest": "REST"}
def pretty(cat):
    words = cat.split("_")
    out = []
    for i, w in enumerate(words):
        if w in _ACRONYMS:
            out.append(_ACRONYMS[w])
        elif i == 0:
            out.append(w.capitalize())
        else:
            out.append(w)
    return " ".join(out)

INNER_ABBR = {"Deconvolution": "Deconv"}

def tint(color, f):
    """mix color toward white by factor f (0=color,1=white)"""
    c = np.array(matplotlib.colors.to_rgb(color))
    return tuple(c + (1.0 - c) * f)

# ---------------- palettes ----------------
# Tableau-10 muted, restrained categorical
CATEGORICAL = {
    "SDD": "#4E79A7", "CCI": "#59A14F", "SVG": "#E15759",
    "Deconvolution": "#F28E2B", "GRN": "#76B7B2", "QC": "#B07AA1",
    "Cell-type": "#EDC948", "Pathway": "#FF9DA7", "Shared": "#B3ABA6",
}
# cool ramp for core, gray for shared
COOL = {
    "SDD": "#2C5F7C", "CCI": "#3E7C8C", "SVG": "#4F9A94",
    "Deconvolution": "#6BB0A0", "GRN": "#8AC6AE", "QC": "#A9D6BF",
    "Cell-type": "#C7E3D2", "Pathway": "#E1F0E6", "Shared": "#CFCAC5",
}
# single accent: SDD coral, everything else neutral
ACCENT = {f: "#C9C4BE" for f in FUNC_ORDER}
ACCENT["SDD"] = "#E1785B"
ACCENT["Shared"] = "#DED9D3"

def build_rings(func_cat, include_shared=True):
    funcs, fsizes, fcolorkey = [], [], []
    ocats, osizes, oparent = [], [], []
    for f in FUNC_ORDER:
        if f == "Shared" and not include_shared:
            continue
        if f not in func_cat:
            continue
        cats = func_cat[f]
        funcs.append(f)
        fsizes.append(sum(n for _, n in cats))
        fcolorkey.append(f)
        for c, n in cats:
            ocats.append(c); osizes.append(n); oparent.append(f)
    return funcs, fsizes, fcolorkey, ocats, osizes, oparent

def render(style, palette, include_shared=True, title="", fname="", extensible=True):
    n_tools, n_cat, func_cat = load_counts()
    funcs, fsizes, fkey, ocats, osizes, oparent = build_rings(func_cat, include_shared)
    total = sum(fsizes)

    fig, ax = plt.subplots(figsize=(9, 9), dpi=300)
    ax.set_aspect("equal")
    ax.axis("off")

    start = 90.0  # start at top
    R_in0, R_in1 = 0.42, 0.66     # inner ring radii
    R_out0, R_out1 = 0.66, 0.92   # outer ring radii

    # ---- inner ring (functions) ----
    ang = start
    func_ang = {}
    for f, s in zip(funcs, fsizes):
        sweep = 360.0 * s / total
        a0, a1 = ang - sweep, ang           # clockwise
        col = palette[f]
        ax.add_patch(Wedge((0, 0), R_in1, a0, a1, width=R_in1 - R_in0,
                           facecolor=col, edgecolor="white", linewidth=1.6))
        func_ang[f] = (a0, a1)
        # inner label if wedge wide enough
        mid = math.radians((a0 + a1) / 2)
        if sweep >= 11:
            r = (R_in0 + R_in1) / 2
            lab = INNER_ABBR.get(f, f)
            fs = 9.5 if sweep >= 20 else (8.5 if sweep >= 15 else 7.5)
            ax.text(r * math.cos(mid), r * math.sin(mid), lab,
                    ha="center", va="center", fontsize=fs, color="white",
                    fontweight="bold", rotation=0)
        ang = a0

    # ---- outer ring (categories) ----
    ang = start
    for f in funcs:
        cats = [(c, n) for c, n, p in zip(ocats, osizes, oparent) if p == f]
        for i, (c, n) in enumerate(cats):
            sweep = 360.0 * n / total
            a0, a1 = ang - sweep, ang
            f_tint = 0.30 + 0.12 * (i % 3)   # separate adjacent same-parent
            col = tint(palette[f], f_tint)
            ax.add_patch(Wedge((0, 0), R_out1, a0, a1, width=R_out1 - R_out0,
                               facecolor=col, edgecolor="white", linewidth=1.2))
            # radial outside label
            mid_deg = (a0 + a1) / 2
            mid = math.radians(mid_deg)
            rl = R_out1 + 0.03
            x, y = rl * math.cos(mid), rl * math.sin(mid)
            rot = mid_deg
            ha = "left"
            if 90 < (mid_deg % 360) < 270:
                rot += 180; ha = "right"
            lab = f"{pretty(c)} ({n})"
            ax.text(x, y, lab, ha=ha, va="center", rotation=rot,
                    rotation_mode="anchor", fontsize=7.2, color="#333333")
            ang = a0

    # ---- center ----
    ax.text(0, 0.10, f"{n_tools}", ha="center", va="center",
            fontsize=30, fontweight="bold", color="#222222")
    ax.text(0, -0.03, "tools", ha="center", va="center",
            fontsize=12, color="#222222")
    ax.text(0, -0.16, f"{n_cat} categories\n8 functions",
            ha="center", va="center", fontsize=9, color="#666666")
    ax.text(0, -0.27, "(+ extensible)", ha="center", va="center",
            fontsize=8.5, color="#E1785B", fontstyle="italic")

    # ---- extensible note under legend (honest: not a wedge) ----
    if extensible:
        ax.text(0.5, -0.15, "New tools & functions can be registered — the toolbox is extensible.",
                transform=ax.transAxes, ha="center", va="center",
                fontsize=8, color="#E1785B", fontstyle="italic")

    # ---- legend (functions with counts) ----
    handles = [mpatches.Patch(color=palette[f],
               label=f"{f}  ({s})") for f, s in zip(funcs, fsizes)]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, -0.10),
              ncol=3, frameon=False, fontsize=8.5, handlelength=1.1,
              columnspacing=1.4, handletextpad=0.5)

    if title:
        ax.text(0, 1.42, title, ha="center", va="center",
                fontsize=13, fontweight="bold", color="#222222")

    ax.set_xlim(-1.30, 1.30); ax.set_ylim(-1.32, 1.50)
    png = os.path.join(OUT, fname + ".png")
    pdf = os.path.join(OUT, fname + ".pdf")
    fig.savefig(png, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", png)

if __name__ == "__main__":
    render("A", CATEGORICAL, True,
           "SpatialExplorer toolbox", "sunburst-A-categorical")
    render("B", COOL, True,
           "SpatialExplorer toolbox", "sunburst-B-cool-core-vs-shared")
    render("C", ACCENT, True,
           "SpatialExplorer toolbox", "sunburst-C-sdd-accent")
    render("D", CATEGORICAL, False,
           "8 core functions × interchangeable methods", "sunburst-D-core-only")
    render("E", COOL, False,
           "8 core functions × interchangeable methods", "sunburst-E-cool-core-only")
    print("ALL DONE ->", OUT)
