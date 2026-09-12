#!/usr/bin/env python3
"""Fig 1 — two blind mechanisms, DETAILED vector schematic (Nature Methods style).

Serious/technical look (thin lines, real mini-charts, no cartoon icons), fine-grained
mechanism detail, clear end-to-end flow. Deterministic matplotlib → 4K PNG + vector PDF/SVG.
Numbers shown are honest/illustrative placeholders (PAS lower=better; tau=0.0226; AUROC~0.68).
"""
from __future__ import annotations
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle
import matplotlib.patheffects as pe
import numpy as np

# ---- serious, restrained palette ----
INK = "#1f2937"; GREY = "#6b7280"; LGREY = "#9aa3af"
TEAL = "#0f766e"; TEAL_L = "#d5e8e6"
PUR = "#5b3f9d"; PUR_L = "#e5ddf3"
AMBER = "#d97706"; RED = "#b91c1c"; GREEN = "#15803d"
PANEL_EC = "#c9ced6"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 12.5,
    "axes.linewidth": 0.9, "svg.fonttype": "none",
})

W, H = 16.0, 9.0
fig = plt.figure(figsize=(W, H), dpi=240)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")

def box(cx, cy, w, h, fc="white", ec=INK, lw=1.2, r=0.10, z=2):
    ax.add_patch(FancyBboxPatch((cx-w/2, cy-h/2), w, h, mutation_aspect=1,
        boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw, zorder=z))

def txt(x, y, s, fs=12.5, w="normal", c=INK, ha="center", va="center", it=False, z=4):
    ax.text(x, y, s, fontsize=fs, fontweight=w, color=c, ha=ha, va=va,
            style="italic" if it else "normal", zorder=z)

def arrow(p1, p2, c=GREY, lw=1.4, ms=13, ls="-"):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=ms,
        lw=lw, color=c, ls=ls, shrinkA=3, shrinkB=3, zorder=1))

def inset(cx, cy, w, h):
    a = fig.add_axes([(cx-w/2)/W, (cy-h/2)/H, w/W, h/H]); a.set_zorder(3)
    return a

def blobmap(a, seed, k=4):
    rng = np.random.default_rng(seed)
    cols = ["#3b6ea5", "#e08214", "#2a9d8f", "#9d4edd", "#c1121f"]
    cx = rng.uniform(.2, .8, k); cy = rng.uniform(.2, .8, k)
    for i in range(k):
        n = 42
        xs = np.clip(rng.normal(cx[i], .10, n), 0, 1); ys = np.clip(rng.normal(cy[i], .10, n), 0, 1)
        a.scatter(xs, ys, s=6, c=cols[i % len(cols)], edgecolors="none", alpha=.9)
    a.set_xticks([]); a.set_yticks([]); a.set_xlim(0, 1); a.set_ylim(0, 1)
    for s in a.spines.values(): s.set_edgecolor(PANEL_EC); s.set_linewidth(.8)

# ===================== TITLE =====================
txt(W/2, 8.62, "Two blind mechanisms: select the right tool and know when to trust it — without ground truth",
    fs=17.5, w="bold")

# ===================== TOP FLOW =====================
flow = [("Input", "unfamiliar tissue\nno ground truth"),
        ("DataScout", "profile data\n+ candidates"),
        ("Planner", "plan + rank\ntools"),
        ("Analyst", "run tools +\ncompute signals"),
        ("Moderator", "select · calibrate\n· decide"),
        ("Output", "report · confidence\n· honest abstain")]
xs = np.linspace(1.55, 14.45, 6); yb = 7.55; bw, bh = 2.15, 0.92
for i, (t, s) in enumerate(flow):
    fc = "white"; ec = INK
    if t == "Analyst": ec = TEAL
    if t == "Moderator": ec = PUR
    box(xs[i], yb, bw, bh, fc=fc, ec=ec, lw=1.5 if t in ("Analyst", "Moderator") else 1.1)
    txt(xs[i], yb+0.17, t, fs=12.5, w="bold",
        c=TEAL if t == "Analyst" else PUR if t == "Moderator" else INK)
    txt(xs[i], yb-0.22, s, fs=9.3, c=GREY)
    if i < 5: arrow((xs[i]+bw/2, yb), (xs[i+1]-bw/2, yb), lw=1.5)
# mechanism star markers
for sx, lab, col in [(xs[3], "①", TEAL), (xs[4], "②", PUR)]:
    txt(sx, yb+0.75, "★", fs=15, c=col)
    txt(sx+0.24, yb+0.75, lab, fs=11, w="bold", c=col, ha="left")
txt(W/2, 6.83, "Ground truth is used only OFFLINE (scoring + one-time calibration) — never in a live decision",
    fs=10.8, it=True, c=GREY)
ax.plot([0.3, 15.7], [6.55, 6.55], color=PANEL_EC, lw=1.0)

# ===================== PANEL 1: BLIND SELECTION =====================
box(4.17, 3.35, 7.85, 5.9, fc="#fbfdfd", ec=TEAL, lw=1.6, r=0.14, z=0)
txt(0.5, 5.98, "①  Blind tool selection", fs=14.5, w="bold", c=TEAL, ha="left")
txt(0.5, 5.58, "one GT-free signal picks the pool-optimal tool per dataset", fs=9.4, it=True, c=GREY, ha="left")
txt(2.7, 5.28, "candidate tools", fs=8.6, c=GREY); txt(4.0, 5.28, "domain map", fs=8.6, c=GREY)

box(1.2, 3.35, 1.1, 1.15, fc="white", ec=INK, lw=1.1)
txt(1.2, 3.55, "input", fs=9.5); txt(1.2, 3.15, "data", fs=9.5)
tools = [("GraphST", 4.72, "#3b6ea5"), ("BANKSY", 3.35, "#9d4edd"), ("STAGATE", 1.98, "#2a9d8f")]
pas_vals = {"GraphST": 0.42, "BANKSY": 0.17, "STAGATE": 0.63}
for name, ty, col in tools:
    box(2.7, ty, 1.1, 0.7, fc="white", ec=col, lw=1.5)
    txt(2.7, ty, name, fs=10, w="bold", c=col)
    arrow((1.75, 3.35), (2.15, ty), lw=1.0)
    a = inset(4.0, ty, 1.0, 0.9); blobmap(a, seed=(hash(name) % 999))
    arrow((3.25, ty), (3.5, ty), lw=1.0)
    arrow((4.5, ty), (4.9, ty), lw=1.0)

# PAS bar chart inset (lower = better)
pb = inset(5.8, 3.35, 1.7, 2.5)
names = ["GraphST", "BANKSY", "STAGATE"]; vals = [pas_vals[n] for n in names]
ypos = [2, 1, 0]; colors = ["#3b6ea5", "#9d4edd", "#2a9d8f"]
best = int(np.argmin(vals))
pb.barh(ypos, vals, height=0.55, color=[c if i == best else "#d7dbe0" for i, c in enumerate(colors)],
        edgecolor=INK, linewidth=0.7)
for i, v in enumerate(vals):
    pb.text(v + 0.03, ypos[i], f"{v:.2f}", va="center", fontsize=9,
            fontweight="bold" if i == best else "normal", color=INK)
pb.text(vals[best] + 0.24, ypos[best], "★ min", va="center", fontsize=9.5, color=AMBER, fontweight="bold")
pb.set_yticks(ypos); pb.set_yticklabels(names, fontsize=8.2)
pb.set_xlim(0, 1.08); pb.set_xticks([0, 0.5, 1.0]); pb.tick_params(labelsize=7.4)
pb.set_title("compute PAS (GT-free)", fontsize=9)
pb.set_xlabel("PAS  ↓ lower = more coherent", fontsize=8.2)
for s in ["top", "right"]: pb.spines[s].set_visible(False)

arrow((6.72, 3.35), (6.92, 3.35), lw=1.3, c=AMBER)
ax.add_patch(FancyBboxPatch((7.5 - 0.58, 3.35 - 0.5), 1.16, 1.0, boxstyle="round,pad=0,rounding_size=0.1",
    fc=TEAL_L, ec=TEAL, lw=1.6, zorder=2))
txt(7.5, 3.58, "selected", fs=8.8, c=TEAL); txt(7.5, 3.16, "BANKSY", fs=10, w="bold", c=TEAL)

txt(4.17, 1.02, "PAS = % spatially-abnormal spots (MENDER)  ·  pick argmin  ·  no labels used",
    fs=8.6, c=GREY, ha="center")
txt(4.17, 0.6, "recovers the oracle tool on 11/12 slices    ·    cross-platform: Visium→GraphST, imaging→BANKSY",
    fs=9.4, w="bold", c=TEAL, ha="center")

# ===================== PANEL 2: BLIND CALIBRATION =====================
box(11.95, 3.35, 7.5, 5.9, fc="#fdfcff", ec=PUR, lw=1.6, r=0.14, z=0)
txt(8.45, 5.95, "②  Blind calibration + abstain", fs=14.5, w="bold", c=PUR, ha="left")
txt(8.45, 5.55, "the same GT-free signal tells the agent when to trust / abstain", fs=9.8, it=True, c=GREY, ha="left")

# OFFLINE lane
txt(8.55, 4.95, "OFFLINE (once)", fs=10.5, w="bold", c=GREY, ha="left")
box(9.55, 4.45, 1.7, 0.8, fc="#eef0f3", ec=GREY, lw=1.1)
txt(9.55, 4.45, "ground truth\n+ blind signal", fs=9)
tf = inset(11.55, 4.45, 1.35, 0.95)
xg = np.linspace(0, 1, 100); tf.plot(xg, np.exp(-((xg-0.35)/0.18)**2), color=PUR, lw=1.3)
tf.axvline(0.55, color=INK, ls="--", lw=1.1); tf.text(0.57, 0.75, "τ", fontsize=11, color=INK)
tf.set_xticks([]); tf.set_yticks([]); tf.set_title("fit threshold τ", fontsize=8.8)
for s in tf.spines.values(): s.set_edgecolor(PANEL_EC)
box(13.7, 4.45, 1.5, 0.8, fc=PUR_L, ec=PUR, lw=1.4)
txt(13.7, 4.55, "FREEZE τ", fs=10, w="bold", c=PUR); txt(13.7, 4.18, "= 0.0226", fs=8.6, c=GREY)
arrow((10.4, 4.45), (10.88, 4.45)); arrow((12.23, 4.45), (12.95, 4.45))

ax.plot([8.4, 15.55], [3.75, 3.75], color=PANEL_EC, lw=0.8, ls=":")

# LIVE lane
txt(8.55, 3.35, "LIVE (every run)", fs=10.5, w="bold", c=PUR, ha="left")
box(9.55, 2.85, 1.7, 0.8, fc="white", ec=INK, lw=1.1); txt(9.55, 2.85, "blind signal\n(PAS)", fs=9)
box(11.4, 2.85, 1.55, 0.8, fc="white", ec=INK, lw=1.1); txt(11.4, 2.85, "compare to\nfrozen τ", fs=9)
# confidence gauge (three states)
gy = 2.85
for i, (lab, c) in enumerate([("high", GREEN), ("med", AMBER), ("low", RED)]):
    ax.add_patch(Circle((13.05+i*0.0, gy+0.28-i*0.28), 0.085, fc=c, ec="none", zorder=4))
    txt(13.2, gy+0.28-i*0.28, lab, fs=8.6, ha="left", c=INK)
txt(13.25, 3.5, "confidence", fs=9, w="bold")
box(14.75, 2.85, 1.2, 0.8, fc="white", ec=PUR, lw=1.4, r=0.4)
txt(14.75, 2.85, "ABSTAIN\nif unsure", fs=8.8, w="bold", c=PUR)
arrow((10.4, 2.85), (10.62, 2.85)); arrow((12.18, 2.85), (12.55, 2.85)); arrow((13.9, 2.85), (14.15, 2.85))
txt(11.95, 1.75, "cap-only (high→medium) · absent signal → unchanged · GT never in the live path",
    fs=8.8, c=GREY)
txt(11.95, 0.95, "ground truth only OFFLINE   ·   reliability AUROC ≈ 0.68   ·   frozen, leakage-free",
    fs=9.6, w="bold", c=PUR, ha="center")

fig.savefig("/mnt/f/Resource/Fig1_candidates/se-mech-vector-v1.png", dpi=240)
fig.savefig("/mnt/f/Resource/Fig1_candidates/se-mech-vector-v1.pdf")
print("saved se-mech-vector-v1 .png/.pdf")
