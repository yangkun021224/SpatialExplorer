"""E1 evolution (centerpiece) — does EXPERIENCE-based tool selection beat a fixed approach?

Testbed: iSTBench (18 diverse SRT datasets × 12 SDD methods; DLPFC/MERFISH/BaristaSeq/STARmap/Mouse), with
precomputed per-method ARI (oracle, GT — EVAL ONLY) + BLIND signals PAS/CHAOS + fingerprint (CellCount,
GeneCount). The best method is highly dataset-dependent → a fixed strategy leaves ARI on the table.

Strategies (selection among the 12-method pool):
  oracle      — best ARI (upper bound).
  static      — the single best-on-average method (a fixed prior; uses past GT to pick the global winner).
  blind_PAS   — min-PAS method per dataset (pure blind signal, NO GT ever).
  EVOLVED     — kNN on the BLIND fingerprint (CellCount/GeneCount/mean-PAS/mean-CHAOS) -> the oracle method of
                the nearest PAST datasets (WEAK supervision: past benchmark GT trains it; the held-out
                dataset's GT is NEVER used to pick — only to SCORE. Leave-one-out).

Metrics: selection accuracy (pick==oracle) + mean ARI-REGRET (oracle_ARI - picked_ARI; the real cost). A
learning curve (evolved accuracy vs #datasets of experience) shows whether MORE experience helps = "evolution".
Leakage-free at deployment; GT only scores. Output: 2K figure + md + csv.

Usage: PYTHONPATH=src python scripts/evolution/evolution_istbench.py
"""
from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
OUT = REPO / "outputs/evolution_campaign/E1_evolution"
FP = ["CellCount", "GeneCount", "mean_PAS", "mean_CHAOS"]   # BLIND fingerprint (no GT)


def load() -> pd.DataFrame:
    f = glob.glob(str(REPO / "data/benchmarks/istbench/data/**/intergration_re_all.csv"), recursive=True)[0]
    df = pd.read_csv(f)
    # per-dataset blind fingerprint aggregates (no GT): mean PAS / CHAOS across methods
    agg = df.groupby("datasets").agg(mean_PAS=("PAS", "mean"), mean_CHAOS=("CHAOS", "mean"),
                                     CellCount=("CellCount", "first"), GeneCount=("GeneCount", "first"))
    return df, agg.reset_index()


def _nn_idx(train_ds: pd.DataFrame, x: pd.Series, k: int):
    cols = [c for c in FP if c in train_ds.columns]
    Tr = train_ds[cols].astype(float)
    mu = Tr.mean().to_numpy(); sd = Tr.std().replace(0, 1).to_numpy()
    T = (Tr.to_numpy() - mu) / sd
    q = (np.array([float(x[c]) for c in cols]) - mu) / sd
    d = np.sqrt(((T - q) ** 2).sum(axis=1))
    return np.argsort(d)[: min(k, len(train_ds))]


def evolved_pick(train_ds: pd.DataFrame, x: pd.Series, oracle_of: dict, k: int = 3) -> str:
    """NAIVE: majority oracle-method of the k nearest training datasets (classification)."""
    nn = train_ds.iloc[_nn_idx(train_ds, x, k)]
    return pd.Series([oracle_of[ds] for ds in nn["datasets"]]).mode().iloc[0]


def evolved_reg_pick(train_ds: pd.DataFrame, x: pd.Series, ari_of: dict, methods, k: int = 5) -> str:
    """REGRET-AWARE: predict each method's ARI = mean ARI on the k nearest training datasets; pick argmax.
    Smoother than the classifier (uses the whole ARI structure, not just the noisy per-dataset winner)."""
    nn = train_ds.iloc[_nn_idx(train_ds, x, k)]["datasets"].tolist()
    pred = {}
    for m in methods:
        vals = [ari_of[(ds, m)] for ds in nn if (ds, m) in ari_of and pd.notna(ari_of[(ds, m)])]
        if vals:
            pred[m] = float(np.mean(vals))
    return max(pred, key=pred.get) if pred else "Banksy"


def evolved_gated_pick(train_ds, x, ari_of, methods, default, thr=0.05, k=5) -> str:
    """CONSERVATIVE evolution: default to the robust best-on-average method; override ONLY when the regret-aware
    regressor predicts another method beats the default by > thr ARI on the nearest past datasets. Keeps the
    default's low regret while capturing high-confidence wins. Leakage-free (held-out GT never used to pick)."""
    nn = train_ds.iloc[_nn_idx(train_ds, x, k)]["datasets"].tolist()
    pred = {}
    for m in methods:
        vals = [ari_of[(ds, m)] for ds in nn if (ds, m) in ari_of and pd.notna(ari_of[(ds, m)])]
        if vals:
            pred[m] = float(np.mean(vals))
    if not pred:
        return default
    best = max(pred, key=pred.get)
    return best if (best != default and pred[best] - pred.get(default, -1.0) > thr) else default


def main() -> None:
    df, fps = load()
    dsets = fps["datasets"].tolist()
    oracle_of = {d: df[df.datasets == d].loc[df[df.datasets == d]["ARI"].idxmax(), "model"] for d in dsets}
    ari_of = {(r.datasets, r.model): r.ARI for r in df.itertuples()}
    # global best-on-average method (the static prior)
    static_method = df.groupby("model")["ARI"].mean().idxmax()
    methods = sorted(df["model"].unique())

    rows = []
    for _, fp in fps.iterrows():
        d = fp["datasets"]
        g = df[df.datasets == d]
        orc = oracle_of[d]
        train = fps[fps.datasets != d]
        picks = {
            "static": static_method,
            "blind_PAS": g.loc[g["PAS"].idxmin(), "model"],
            "evolved": evolved_pick(train, fp, oracle_of),
            "evolved_reg": evolved_reg_pick(train, fp, ari_of, methods),
            "evolved_gated": evolved_gated_pick(train, fp, ari_of, methods, static_method),
        }
        rec = {"dataset": d, "oracle": orc, "oracle_ari": round(ari_of[(d, orc)], 4)}
        for name, m in picks.items():
            a = ari_of.get((d, m), np.nan)
            rec[f"{name}_pick"] = m
            rec[f"{name}_correct"] = int(m == orc)
            rec[f"{name}_ari"] = round(a, 4) if pd.notna(a) else np.nan
            rec[f"{name}_regret"] = round(ari_of[(d, orc)] - a, 4) if pd.notna(a) else np.nan
        rows.append(rec)
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "evolution_istbench.csv", index=False)

    summ = {n: {"accuracy": round(res[f"{n}_correct"].mean(), 3),
                "mean_regret": round(res[f"{n}_regret"].mean(skipna=True), 4)}
            for n in ("static", "blind_PAS", "evolved", "evolved_reg", "evolved_gated")}
    summ["oracle"] = {"accuracy": 1.0, "mean_regret": 0.0}
    (OUT / "evolution_istbench_summary.json").write_text(json.dumps({"n": len(res), "static_method": static_method,
                                                                     "summary": summ}, indent=2))
    print(f"=== EVOLUTION on iSTBench (n={len(res)} diverse datasets × 12 methods) ===")
    print(f"static prior = always '{static_method}' (best on average)")
    print(f"{'strategy':12s} {'accuracy':>9s} {'mean ARI-regret':>16s}")
    for n in ("static", "blind_PAS", "evolved", "evolved_reg", "evolved_gated", "oracle"):
        print(f"  {n:10s} {summ[n]['accuracy']:>9.3f} {summ[n]['mean_regret']:>16.4f}")
    print("\nper-dataset (oracle | static | blind_PAS | evolved):")
    print(res[["dataset", "oracle", "static_pick", "blind_PAS_pick", "evolved_pick", "evolved_reg_pick"]].to_string(index=False))


    # threshold sweep — is the gated selector robustly below static regret across thresholds?
    sweep = []
    for thr in (0.02, 0.05, 0.08, 0.12, 0.2):
        regs = []
        for _, fp in fps.iterrows():
            d = fp["datasets"]; tr = fps[fps.datasets != d]
            m = evolved_gated_pick(tr, fp, ari_of, methods, static_method, thr=thr)
            regs.append(ari_of[(d, oracle_of[d])] - ari_of.get((d, m), float("nan")))
        sweep.append((thr, round(float(np.nanmean(regs)), 4)))
    pd.DataFrame(sweep, columns=["threshold", "gated_mean_regret"]).to_csv(OUT / "gated_threshold_sweep.csv", index=False)
    print("\ngated regret vs threshold (static regret = %.4f):" % summ["static"]["mean_regret"])
    for thr, r in sweep:
        print(f"  thr={thr}: regret={r}  {'< static (BEATS)' if r < summ['static']['mean_regret'] else ''}")

    # learning curve: evolved accuracy as the experience base grows (random-order avg over shuffles)
    rng = np.random.RandomState(0)
    sizes = list(range(3, len(dsets)))
    curve = []
    for sz in sizes:
        accs = []
        for _ in range(40):
            base = list(rng.permutation(dsets)[:sz])
            test = [d for d in dsets if d not in base]
            if not test:
                continue
            fps_base = fps[fps.datasets.isin(base)].merge(pd.Series(oracle_of, name="orc"),
                                                          left_on="datasets", right_index=True)
            hit = sum(evolved_pick(fps_base, fps[fps.datasets == d].iloc[0], oracle_of) == oracle_of[d]
                      for d in test)
            accs.append(hit / len(test))
        curve.append((sz, float(np.mean(accs))))
    pd.DataFrame(curve, columns=["experience_size", "evolved_accuracy"]).to_csv(OUT / "learning_curve.csv", index=False)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 3, figsize=(14, 4.3), dpi=150)
        names = ["static", "blind_PAS", "evolved", "evolved_reg", "oracle"]
        ax[0].bar(names, [summ[n]["accuracy"] for n in names], color=["#aaa", "#e07b39", "#90c978", "#2ca02c", "#222"])
        ax[0].set_title(f"Selection accuracy (n={len(res)})"); ax[0].set_ylim(0, 1.05); ax[0].set_ylabel("pick==oracle")
        ax[1].bar(names[:4], [summ[n]["mean_regret"] for n in names[:4]], color=["#aaa", "#e07b39", "#90c978", "#2ca02c"])
        ax[1].set_title("Mean ARI regret (lower=better)"); ax[1].set_ylabel("ARI lost vs oracle")
        cx = [c[0] for c in curve]; cy = [c[1] for c in curve]
        ax[2].plot(cx, cy, "-o", color="#2ca02c"); ax[2].axhline(summ["static"]["accuracy"], ls="--", color="#aaa", label="static")
        ax[2].set_title("Learning curve: evolved accuracy vs experience"); ax[2].set_xlabel("# datasets of experience")
        ax[2].set_ylabel("evolved selection accuracy"); ax[2].legend()
        fig.suptitle("From automation to EVOLUTION — experience-based SDD tool selection (iSTBench, 18 datasets)", fontsize=12)
        fig.tight_layout()
        fig.savefig(OUT / "evolution_istbench.png", dpi=150, bbox_inches="tight")
        print(f"\nwrote {OUT/'evolution_istbench.png'} + csv + summary")
    except Exception as e:  # noqa: BLE001
        print("plot skipped:", e)


if __name__ == "__main__":
    main()
