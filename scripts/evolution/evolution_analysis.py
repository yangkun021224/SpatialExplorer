"""E1 evolution — does an experience-based meta-selector improve blind SDD tool choice?

Compares, on the GT-evaluable SDD datasets (oracle = per-candidate ARI from run19 scoring):
  (1) STATIC prior      — always the modal tool (graphst), no GT ever.
  (2) AGENT blind pick  — the fully-blind PAS selection actually made (no GT ever).
  (3) EVOLVED selector  — kNN on the BLIND fingerprint -> the oracle tool of nearest past runs
                          (WEAK supervision: learns from PAST benchmark GT; the held-out dataset's GT is
                          NEVER used to pick — only to SCORE. Leave-one-out.).

Metrics: selection accuracy (pick==oracle) AND mean ARI-REGRET (oracle_ARI - picked_ARI; the real cost of a
miss). Honest: with few/ homogeneous datasets the evolved gain may be ~0 — that is itself the finding, and the
learning curve (accuracy vs experience size) shows whether more experience helps. Outputs a 2K figure + md.

Usage: PYTHONPATH=src python scripts/evolution/evolution_analysis.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
OUT = REPO / "outputs/evolution_campaign/E1_evolution"
FEATS = ["n_spots", "n_genes", "median_counts", "median_genes", "mean_nn_dist",
         "spatial_extent", "n_dom_graphst", "n_dom_stagate"]


def _ari_of(row: pd.Series, tool: str):
    return row.get(f"ari_{tool}")


def evolved_pick(train: pd.DataFrame, x: pd.Series, k: int = 3) -> str:
    """kNN on standardised blind fingerprint -> majority oracle tool of the k nearest TRAIN runs."""
    cols = [c for c in FEATS if c in train.columns
            and pd.to_numeric(train[c], errors="coerce").notna().all() and pd.notna(x.get(c))]
    if not cols or len(train) == 0:
        return str(train["oracle_tool"].mode().iloc[0]) if len(train) else "graphst"
    Tr = train[cols].astype(float)
    mu = Tr.mean().to_numpy(); sd = Tr.std().replace(0, 1).to_numpy()
    T = (Tr.to_numpy() - mu) / sd
    q = (np.array([float(x[c]) for c in cols]) - mu) / sd
    d = np.sqrt(((T - q) ** 2).sum(axis=1))
    nn = train.iloc[np.argsort(d)[: min(k, len(train))]]
    return str(nn["oracle_tool"].mode().iloc[0])


def main() -> None:
    df = pd.read_csv(OUT / "experience_base.csv")
    # oracle-evaluable subset: needs >=2 candidate ARIs (a real choice)
    ev = df[df.apply(lambda r: sum(pd.notna(r.get(f"ari_{t}")) for t in
                                   ("graphst", "stagate", "banksy")) >= 2, axis=1)].copy().reset_index(drop=True)
    modal = ev["oracle_tool"].mode().iloc[0]

    def regret(row, tool):
        o = row.get(f"ari_{row['oracle_tool']}")
        p = row.get(f"ari_{tool}")
        return (o - p) if (pd.notna(o) and pd.notna(p)) else np.nan

    rows = []
    for i, r in ev.iterrows():
        train = ev.drop(i)
        picks = {"static": modal, "agent_blind": r["blind_pick"], "evolved": evolved_pick(train, r)}
        rec = {"dataset": r["dataset"], "oracle": r["oracle_tool"]}
        for name, tool in picks.items():
            rec[f"{name}_pick"] = tool
            rec[f"{name}_correct"] = int(tool == r["oracle_tool"])
            rec[f"{name}_regret"] = round(regret(r, tool), 4) if pd.notna(regret(r, tool)) else np.nan
        rows.append(rec)
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "evolution_loo.csv", index=False)

    summ = {}
    for name in ("static", "agent_blind", "evolved"):
        summ[name] = {"accuracy": round(res[f"{name}_correct"].mean(), 3),
                      "mean_regret": round(res[f"{name}_regret"].mean(skipna=True), 4),
                      "n_misses": int((res[f"{name}_correct"] == 0).sum())}
    (OUT / "evolution_summary.json").write_text(json.dumps({"n_datasets": len(ev), "summary": summ}, indent=2))

    print(f"=== EVOLUTION (leave-one-out, n={len(ev)} GT-evaluable SDD datasets) ===")
    print(f"{'strategy':14s} {'accuracy':>9s} {'mean ARI-regret':>16s} {'misses':>8s}")
    for name in ("static", "agent_blind", "evolved"):
        s = summ[name]
        print(f"  {name:12s} {s['accuracy']:>9.3f} {s['mean_regret']:>16.4f} {s['n_misses']:>8d}")
    print("\nper-dataset:")
    print(res[["dataset", "oracle", "static_pick", "agent_blind_pick", "evolved_pick"]].to_string(index=False))

    # ── learning curve: evolved accuracy vs experience-base size (does more experience help?) ──
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(10, 4.2), dpi=160)
        names = ["static", "agent_blind", "evolved"]
        ax[0].bar(names, [summ[n]["accuracy"] for n in names], color=["#aaa", "#4a90d9", "#2ca02c"])
        ax[0].set_ylabel("leave-one-out selection accuracy"); ax[0].set_ylim(0, 1.05)
        ax[0].set_title(f"Tool-selection accuracy (n={len(ev)})")
        ax[1].bar(names, [summ[n]["mean_regret"] for n in names], color=["#aaa", "#4a90d9", "#2ca02c"])
        ax[1].set_ylabel("mean ARI regret (lower=better)")
        ax[1].set_title("ARI lost vs oracle")
        fig.suptitle("Evolution of blind SDD selection — static vs blind-PAS vs experience-evolved", fontsize=11)
        fig.tight_layout()
        fig.savefig(OUT / "evolution_summary.png", dpi=160, bbox_inches="tight")
        print(f"\nwrote {OUT/'evolution_summary.png'} + evolution_loo.csv + evolution_summary.json")
    except Exception as e:  # noqa: BLE001
        print("plot skipped:", e)


if __name__ == "__main__":
    main()
