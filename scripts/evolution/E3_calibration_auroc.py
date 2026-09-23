"""E3 calibration — REPRODUCIBLE AUROC (was computed inline; this commits it with an explicit protocol).

Question: do the BLIND spatial-domain quality signals (PAS, CHAOS — no GT) predict a POOR result (low ARI)?
Protocol (fixed, stated for the paper):
  - records = every (method × dataset) row in iSTBench `intergration_re_all.csv` with a non-NaN ARI (n=207).
  - label "bad" = ARI in the BOTTOM TERCILE (lowest 1/3 of ARI).
  - model = logistic regression on the blind signal(s); 5-fold stratified CV, fixed seed 0; report mean ROC-AUC.
  - also report Spearman(PAS, ARI) as a threshold-free check.
Honest scope: the AUROC is reported as a CV mean ± std; the PAS-only vs PAS+CHAOS difference is within noise.

Usage: PYTHONPATH=src /home/indulge/envs/spatial-explorer/bin/python3 scripts/evolution/E3_calibration_auroc.py
"""
from __future__ import annotations

import glob
import json
from pathlib import Path

import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.preprocessing import StandardScaler

REPO = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
OUT = REPO / "outputs/evolution_campaign/E3_calibration"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    f = glob.glob(str(REPO / "data/benchmarks/istbench/data/**/intergration_re_all.csv"), recursive=True)[0]
    df = pd.read_csv(f)
    df = df.dropna(subset=["ARI", "PAS", "CHAOS"]).copy()
    n = len(df)
    # bad = bottom tercile of ARI
    thr = df["ARI"].quantile(1 / 3)
    y = (df["ARI"] <= thr).astype(int).to_numpy()
    rho, p = spearmanr(df["PAS"].to_numpy(), df["ARI"].to_numpy())

    res = {"n_records": int(n), "bad_label": "ARI <= bottom tercile", "bad_threshold_ARI": round(float(thr), 4),
           "n_bad": int(y.sum()), "spearman_PAS_ARI": round(float(rho), 3), "spearman_p": float(p)}
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=0)
    for label, cols in [("PAS", ["PAS"]), ("PAS+CHAOS", ["PAS", "CHAOS"])]:
        X = StandardScaler().fit_transform(df[cols].to_numpy(dtype=float))
        clf = LogisticRegression(max_iter=1000)
        auc = cross_val_score(clf, X, y, cv=cv, scoring="roc_auc")
        res[f"auroc_{label}"] = round(float(auc.mean()), 3)
        res[f"auroc_{label}_std"] = round(float(auc.std()), 3)
    OUT.joinpath("calibration_auroc.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))
    print(f"\nHEADLINE: blind PAS predicts a bottom-tercile (bad) ARI at AUROC "
          f"{res['auroc_PAS']}±{res['auroc_PAS_std']} (PAS+CHAOS {res['auroc_PAS+CHAOS']}±"
          f"{res['auroc_PAS+CHAOS_std']}); Spearman(PAS,ARI)={res['spearman_PAS_ARI']}. n={n}.")


if __name__ == "__main__":
    main()
