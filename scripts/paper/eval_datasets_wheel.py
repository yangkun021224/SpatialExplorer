#!/usr/bin/env python3
"""
Evaluation-dataset wheels (Fig 1 breadth sub-panel), colored by spatial platform.
Real, attributable inventory — NO fabrication. Two scopes:
  (1) run19  : the 19 datasets the framework ran end-to-end (platforms CERTAIN).
  (2) landscape: run19 + public SDD benchmark suites spanned in the evolution study
                 (iSTBench 18, NAR2025 30 [platform split verified vs paper]).
Prints the full dataset->platform table for audit, then renders style variants.
"""
import os, math, collections
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..",
                                   "Fig1_candidates", "datasets"))
os.makedirs(OUT, exist_ok=True)

# ---------- platform palette (restrained, distinct) ----------
PLAT_ORDER = ["10x Visium", "MERFISH", "STARmap", "Stereo-seq", "seqFISH+",
              "ST (legacy)", "Slide-seqV2", "BaristaSeq", "other"]
PLAT_COLOR = {
    "10x Visium": "#4E79A7", "MERFISH": "#59A14F", "STARmap": "#E15759",
    "Stereo-seq": "#F28E2B", "seqFISH+": "#76B7B2", "ST (legacy)": "#B07AA1",
    "Slide-seqV2": "#EDC948", "BaristaSeq": "#FF9DA7", "other": "#BAB0AC",
}

# ---------- (1) run19: our end-to-end runs (platforms certain) ----------
RUN19 = (
    [(f"DLPFC {s}", "10x Visium", "SDD") for s in
        (151507,151508,151509,151510,151669,151670,151671,151672,151673,151674,151675,151676)]
    + [("STARmap mVC", "STARmap", "SDD"),
       ("HER2ST breast", "ST (legacy)", "SDD"),
       ("IPMN pancreas", "10x Visium", "SDD"),
       ("MOSTA E10.5", "Stereo-seq", "CCI"),
       ("seqFISH+ cortex", "seqFISH+", "Deconvolution"),
       ("MERFISH retina", "MERFISH", "Cell-type"),
       ("MERFISH hypothalamus", "MERFISH", "Cell-type")]
)

# ---------- (2) public benchmark suites (platform attributable) ----------
# iSTBench (18 real names -> platform by dataset identity)
ISTBENCH = (
    [("iST BaristaSeq", "BaristaSeq")]
    + [(f"iST DLPFC_s{i}", "10x Visium") for i in (1, 2, 3)]
    + [("iST MERFISH", "MERFISH")]
    + [(f"iST MERFISH_Brain_S{n}", "MERFISH") for n in (2,3,4,5,6,7,8,9,10,11,12)]
    + [("iST STARMap", "STARmap")]
    + [("iST Mouse", "other")]
)
# NAR2025 (30): per-dataset names not cleanly machine-readable, but the platform
# composition is VERIFIED against the paper (sheet 02 / Fig 3d + Supp Fig 11).
NAR2025 = (
    [("NAR Visium", "10x Visium")] * 14
    + [("NAR STARmap", "STARmap")] * 4
    + [("NAR Slide-seqV2", "Slide-seqV2")] * 3
    + [("NAR ST", "ST (legacy)")] * 3
    + [("NAR Stereo-seq", "Stereo-seq")] * 3
    + [("NAR seqFISH", "seqFISH+")] * 3
)

def audit(pool, name):
    c = collections.Counter(p for _, p in [(x[0], x[1]) for x in pool])
    print(f"\n=== {name}: {len(pool)} datasets ===")
    for p in PLAT_ORDER:
        if c.get(p):
            print(f"  {c[p]:3d}  {p}")

# ---------- circular bar (grouped by platform) ----------
def circular_wheel(pool, title, fname, note=""):
    # order by platform group (PLAT_ORDER), keep within-group order
    items = []
    for p in PLAT_ORDER:
        items += [(nm, pp) for (nm, pp) in pool if pp == p]
    plats = [p for _, p in items]
    N = len(items)
    counts = collections.Counter(plats)
    present = [p for p in PLAT_ORDER if counts.get(p)]

    gap = 0.010 * 2 * math.pi          # gap between platform groups
    ngroups = len(present)
    usable = 2 * math.pi - ngroups * gap
    fig = plt.figure(figsize=(9, 9), dpi=300)
    ax = fig.add_subplot(111, projection="polar")
    ax.set_theta_offset(math.pi / 2)   # start at top
    ax.set_theta_direction(-1)         # clockwise
    ax.axis("off")
    r0, h = 2.0, 1.0

    ang = 0.0
    for p in present:
        n = counts[p]
        span = usable * n / N
        w = span / n
        for k in range(n):
            th = ang + (k + 0.5) * w
            ax.bar(th, h, width=w * 0.92, bottom=r0,
                   color=PLAT_COLOR[p], edgecolor="white", linewidth=0.7)
        # group label + count outside
        mid = ang + span / 2
        deg = math.degrees(math.pi / 2 - mid)   # account for offset+direction
        rot = deg
        ha = "center"
        lab_ang = mid
        xr = r0 + h + 0.55
        # place label radially
        rot2 = math.degrees(mid)
        # simpler: put along radius
        ax.text(mid, xr, f"{p}\n({n})", rotation=0, ha="center", va="center",
                fontsize=8.5, color="#333333", fontweight="bold")
        ang += span + gap

    ax.set_rmin(0); ax.set_rmax(r0 + h + 1.15)
    ax.text(0, 0, f"{N}\ndatasets\n{ngroups} platforms", ha="center", va="center",
            fontsize=13, fontweight="bold", color="#222222")
    fig.text(0.5, 0.965, title, ha="center", fontsize=13, fontweight="bold", color="#222222")
    if note:
        fig.text(0.5, 0.035, note, ha="center", fontsize=7.6, color="#777777", style="italic")
    # legend
    handles = [mpatches.Patch(color=PLAT_COLOR[p], label=f"{p} ({counts[p]})") for p in present]
    ax.legend(handles=handles, loc="center", bbox_to_anchor=(0.5, -0.02),
              ncol=3, frameon=False, fontsize=8, handlelength=1.1, columnspacing=1.3)
    png = os.path.join(OUT, fname + ".png"); pdf = os.path.join(OUT, fname + ".pdf")
    fig.savefig(png, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", png)

# ---------- platform-coverage polar bar (bars = platforms) ----------
def platform_bars(pool, title, fname, note=""):
    counts = collections.Counter(p for _, p in [(x[0], x[1]) for x in pool])
    present = [p for p in PLAT_ORDER if counts.get(p)]
    vals = [counts[p] for p in present]
    N = sum(vals)
    fig = plt.figure(figsize=(9, 9), dpi=300)
    ax = fig.add_subplot(111, projection="polar")
    ax.set_theta_offset(math.pi / 2); ax.set_theta_direction(-1); ax.axis("off")
    ng = len(present)
    width = 2 * math.pi / ng * 0.82
    theta = np.linspace(0, 2 * math.pi, ng, endpoint=False)
    r0 = 1.2
    maxv = max(vals)
    for th, p, v in zip(theta, present, vals):
        ax.bar(th, v, width=width, bottom=r0, color=PLAT_COLOR[p],
               edgecolor="white", linewidth=1.0)
        ax.text(th, r0 + v + 0.9, f"{p}\n{v}", ha="center", va="center",
                fontsize=8.5, color="#333333", fontweight="bold")
    ax.set_rmin(0); ax.set_rmax(r0 + maxv + 2.2)
    ax.text(0, 0, f"{N}\ndatasets\n{ng} platforms", ha="center", va="center",
            fontsize=12, fontweight="bold", color="#222222")
    fig.text(0.5, 0.965, title, ha="center", fontsize=13, fontweight="bold", color="#222222")
    if note:
        fig.text(0.5, 0.035, note, ha="center", fontsize=7.6, color="#777777", style="italic")
    png = os.path.join(OUT, fname + ".png"); pdf = os.path.join(OUT, fname + ".pdf")
    fig.savefig(png, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", png)

if __name__ == "__main__":
    run19 = [(n, p) for (n, p, f) in RUN19]
    landscape = run19 + ISTBENCH + NAR2025
    audit(run19, "run19 (end-to-end)")
    audit(landscape, "landscape (run19 + iSTBench + NAR2025)")

    circular_wheel(run19, "Datasets evaluated end-to-end (run19)",
                   "wheel-A-run19",
                   note="19 datasets the framework analysed end-to-end; colored by spatial platform.")
    circular_wheel(landscape,
                   "Spatial-domain benchmark datasets spanned",
                   "wheel-B-landscape",
                   note="run19 + iSTBench (18) + NAR2025 (30, platform split verified vs paper). "
                        "DLPFC/Visium recurs across suites (evaluation instances, not deduplicated). "
                        "+ BenchmarkST (33) & SDMBench (34, incl. CosMx/SMI) not shown.")
    platform_bars(landscape,
                  "Platform coverage (extensible to new platforms)",
                  "bars-C-platform-coverage",
                  note="Datasets per spatial platform across run19 + iSTBench + NAR2025. "
                       "New platforms plug into the same blind pipeline.")
    print("\nALL DONE ->", OUT)
