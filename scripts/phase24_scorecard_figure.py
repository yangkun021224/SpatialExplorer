"""Phase 24 — paper-grade figure of the three-capability scorecard (offline, no GPU/LLM).

3 panels making the innovation legible:
  A (#1 blind selection): per-slice blind PAS-min ARI vs oracle-over-candidates + SOTA markers.
  B (#3 calibration): per-signal Spearman vs true ARI (which blind signals predict truth) +
     cross-dataset validity annotation (coverage/entropy calibrated, js_align not).
  C (#2 self-acceptance): true-metric improvement the Agent captured BLIND on each config-pair task.
GT used only to score; never inside selection.
"""
from __future__ import annotations

import glob
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import spearmanr

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "docs/tier2/figures/phase24_three_capability_scorecard.png"
OUT.parent.mkdir(parents=True, exist_ok=True)
SOTA = {"151507": 0.508, "151508": 0.571, "151510": 0.496, "151669": 0.541,
        "151673": 0.638, "151676": 0.586}
SIGNALS = {"pas": -1, "emb_sil": +1, "expr_sil": +1, "marker": +1, "balance": +1}


def main():
    d = json.loads((REPO / "docs/tier2/objective_study.json").read_text())
    slices = list(d.keys())
    blind, oracle = [], []
    pooled = {s: ([], []) for s in SIGNALS}
    for sid in slices:
        rows = d[sid]["rows"]
        blind.append(min(rows, key=lambda r: r["pas"])["ari"])
        oracle.append(max(rows, key=lambda r: r["ari"])["ari"])
        for s in SIGNALS:
            for r in rows:
                if s in r:
                    pooled[s][0].append(r[s]); pooled[s][1].append(r["ari"])
    recovery = float(np.mean(blind)) / float(np.mean(oracle))
    nbeat = sum(blind[i] >= SOTA[s] for i, s in enumerate(slices) if s in SOTA)
    spear = {s: float(spearmanr(v[0], v[1]).correlation) for s, v in pooled.items()}

    def _ct(name):
        p = glob.glob(str(REPO / f"outputs/{name}/*result*.json"))
        return json.loads(Path(p[0]).read_text())["analysis"]["configs"] if p else None
    hypo, retina = _ct("opt_agent_fidelity_hypo"), _ct("opt_agent_fidelity_retina")
    deconv = _ct("opt_agent_deconv_seqfish")

    fig, ax = plt.subplots(1, 3, figsize=(17, 5))

    # Panel A — blind selection vs oracle vs SOTA
    x = np.arange(len(slices)); w = 0.4
    ax[0].bar(x - w/2, oracle, w, label="oracle (best of candidates)", color="#c8d8ef")
    ax[0].bar(x + w/2, blind, w, label="blind PAS-min (no GT)", color="#2b6cb0")
    for i, s in enumerate(slices):
        if s in SOTA:
            ax[0].plot([i - 0.45, i + 0.45], [SOTA[s], SOTA[s]], color="#e53e3e", lw=1.6)
    ax[0].plot([], [], color="#e53e3e", lw=1.6, label="SOTA target")
    ax[0].set_xticks(x); ax[0].set_xticklabels([s[-3:] for s in slices], rotation=45, fontsize=8)
    ax[0].set_ylabel("ARI"); ax[0].set_ylim(0, 0.8)
    ax[0].set_title(f"#1 Blind selection\noracle-recovery {recovery*100:.1f}% · beat SOTA {nbeat}/6", fontsize=11)
    ax[0].legend(fontsize=8, loc="upper right")

    # Panel B — calibration: per-signal Spearman
    names = list(spear.keys()); vals = [spear[n] for n in names]
    colors = ["#e53e3e" if n == "pas" else ("#2f855a" if spear[n] == max(vals) else "#718096") for n in names]
    ax[1].barh(names, vals, color=colors)
    ax[1].axvline(0, color="k", lw=0.8)
    ax[1].set_xlabel("Spearman(signal, true ARI)"); ax[1].set_xlim(-0.3, 1.0)
    for i, v in enumerate(vals):
        ax[1].text(v + (0.02 if v >= 0 else -0.02), i, f"{v:+.2f}", va="center",
                   ha="left" if v >= 0 else "right", fontsize=8)
    ax[1].set_title("#3 Calibration (SDD): which signal predicts truth?\n"
                    "cross-dataset valid: coverage✓ entropy✓ js_align✗", fontsize=11)
    ax[1].annotate("PAS (current) ≈ 0\n→ Goodharts per-slice", xy=(spear["pas"], 0),
                   xytext=(0.25, 0.4), fontsize=8, color="#e53e3e",
                   arrowprops=dict(arrowstyle="->", color="#e53e3e"))

    # Panel C — self-acceptance captured improvement (blind)
    tasks = ["cell_type\nhypo", "cell_type\nretina", "deconv\nseqfish"]
    smoke_v = [hypo["smoke"]["true_acc"], retina["smoke"]["true_acc"], 1 - deconv["smoke"]["true_jsd"]]
    paper_v = [hypo["paper"]["true_acc"], retina["paper"]["true_acc"], 1 - deconv["paper"]["true_jsd"]]
    xc = np.arange(len(tasks))
    ax[2].bar(xc - w/2, smoke_v, w, label="smoke (default)", color="#fbb6b6")
    ax[2].bar(xc + w/2, paper_v, w, label="paper (blind-accepted)", color="#2f855a")
    for i in range(len(tasks)):
        ax[2].text(xc[i] + w/2, paper_v[i] + 0.02, "✓", ha="center", color="#2f855a", fontsize=13, fontweight="bold")
    ax[2].set_xticks(xc); ax[2].set_xticklabels(tasks, fontsize=9)
    ax[2].set_ylabel("true quality  (Acc, or 1−JSD)"); ax[2].set_ylim(0, 1.0)
    ax[2].set_title("#2 Self-acceptance: blind-pick the better config (3/3)\nSDD: 12/12 revert (zero downside)", fontsize=11)
    ax[2].legend(fontsize=8, loc="lower right")

    fig.suptitle("SpatialExplorer — three BLIND capabilities (GT scores only, never selects)",
                 fontsize=13, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(OUT, dpi=140, bbox_inches="tight")
    print(f"[written] {OUT}")
    print(f"  #1 recovery={recovery*100:.1f}% beat={nbeat}/6 | #3 best={max(spear,key=spear.get)} {max(spear.values()):+.2f}"
          f" | #2 accepts: hypo {smoke_v[0]:.2f}->{paper_v[0]:.2f}, retina {smoke_v[1]:.2f}->{paper_v[1]:.2f},"
          f" deconv 1-JSD {smoke_v[2]:.2f}->{paper_v[2]:.2f}")


if __name__ == "__main__":
    main()
