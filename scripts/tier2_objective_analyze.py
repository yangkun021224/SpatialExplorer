"""Phase B — analyse the blind-objective signal study.

For each candidate GT-free criterion, ask: if we SELECT the seed it favours, what ARI
do we get? Compare against the current criterion (lowest PAS) and the oracle (max ARI).
Also report each signal's rank-correlation with ARI. The goal: find a criterion that
(a) avoids the 151507 proxy-gaming trap and (b) picks good seeds on winnable slices.
"""
import sys, json
from pathlib import Path
import numpy as np
from scipy.stats import spearmanr
from sklearn.metrics import adjusted_rand_score as ARI

REPO = Path(__file__).resolve().parent.parent
D = json.loads((REPO / "docs/tier2/objective_study.json").read_text())
# BenchmarkST per-slice best mean-ARI (gate_decision.md); 6 anchored, 6 unverified (None).
SOTA = {
    "151507": 0.508, "151508": 0.571, "151509": None, "151510": 0.496,
    "151669": 0.541, "151670": None,  "151671": None, "151672": None,
    "151673": 0.638, "151674": None,  "151675": None, "151676": 0.586,
}
ANCHORED = [s for s in SOTA if SOTA[s] is not None]

# attach inter-seed agreement (GT-free) per row
for sid, blk in D.items():
    labs = [r["labels"] for r in blk["rows"]]
    for i, r in enumerate(blk["rows"]):
        r["agree"] = float(np.mean([ARI(labs[i], labs[j]) for j in range(len(labs)) if j != i]))

SIGNALS = ["pas", "emb_sil", "expr_sil", "marker", "balance", "agree"]
# direction: +1 means higher is better, -1 means lower is better (for selection)
DIR = {"pas": -1, "emb_sil": +1, "expr_sil": +1, "marker": +1, "balance": +1, "agree": +1}


def zscore(vals):
    v = np.array(vals, float); s = v.std()
    return (v - v.mean()) / (s if s > 1e-9 else 1.0)


def select_by(blk, scorer):
    rows = blk["rows"]
    scores = [scorer(r, blk) for r in rows]
    return rows[int(np.argmax(scores))]["ari"]


# ---- per-signal correlation with ARI (pooled across all slices) ----
print("=== signal vs ARI rank-correlation (Spearman) ===")
allrows = [r for blk in D.values() for r in blk["rows"]]
for sig in SIGNALS:
    rho, p = spearmanr([r[sig] for r in allrows], [r["ari"] for r in allrows])
    print(f"  {sig:9s} pooled rho={rho:+.3f} (p={p:.3f})  | per-slice rho: " +
          " ".join(f"{sid}={spearmanr([r[sig] for r in blk['rows']],[r['ari'] for r in blk['rows']])[0]:+.2f}"
                   for sid, blk in D.items()))

# ---- candidate selection criteria ----
def comp_zsum(keys):
    def f(r, blk):
        return sum(DIR[k] * zscore([x[k] for x in blk["rows"]])[blk["rows"].index(r)] for k in keys)
    return f

CRITERIA = {
    "pas_min (current)": lambda r, b: -r["pas"],
    "emb_sil_max":       lambda r, b: r["emb_sil"],
    "expr_sil_max":      lambda r, b: r["expr_sil"],
    "marker_max":        lambda r, b: r["marker"],
    "agree_max":         lambda r, b: r["agree"],
    "z(emb+marker)":     comp_zsum(["emb_sil", "marker"]),
    "z(-pas+emb+marker)": comp_zsum(["pas", "emb_sil", "marker"]),
    "z(-pas+emb+expr+marker)": comp_zsum(["pas", "emb_sil", "expr_sil", "marker"]),
    "z(emb+expr+marker)": comp_zsum(["emb_sil", "expr_sil", "marker"]),
}

n_anchor = sum(1 for s in D if SOTA[s] is not None)
def nbeat(aris):
    return sum(aris[s] > SOTA[s] for s in D if SOTA[s] is not None)

print("\n=== selection ARI per criterion (vs SOTA-best) ===")
hdr = f"{'criterion':26s}" + "".join(f"{sid:>9s}" for sid in D) + f"{'mean':>9s}{'#beat':>9s}"
print(hdr)
for name, sc in CRITERIA.items():
    aris = {sid: select_by(blk, sc) for sid, blk in D.items()}
    mean = np.mean(list(aris.values()))
    print(f"{name:26s}" + "".join(f"{aris[sid]:>9.4f}" for sid in D) + f"{mean:>9.4f}{nbeat(aris):>6d}/{n_anchor}")
orc = {sid: max(r["ari"] for r in blk["rows"]) for sid, blk in D.items()}
print(f"{'ORACLE (max ARI)':26s}" + "".join(f"{orc[sid]:>9.4f}" for sid in D) +
      f"{np.mean(list(orc.values())):>9.4f}{nbeat(orc):>6d}/{n_anchor}")
print(f"{'SOTA-best (target)':26s}" + "".join((f"{SOTA[sid]:>9.4f}" if SOTA[sid] is not None else f"{'--':>9s}") for sid in D))
