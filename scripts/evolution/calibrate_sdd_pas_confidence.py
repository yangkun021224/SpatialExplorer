"""S1 — offline calibration of the SDD PAS->confidence threshold (E3->E5 fix).

Recompute the agent's OWN chosen blind PAS on every run19 + E4 SDD result (from each run's adata_cache.h5ad via
compute_pas, on the exact chosen domain column), pair it with that run's ARI, and fit ONE threshold tau such that
chosen-PAS > tau flags a likely low-reliability (sub-target) SDD result -> cap confidence high->medium.

LEAKAGE: GT (ARI) is used ONLY here, offline, to pick tau; it never enters the live decision. PAS is 100% GT-free.

CALIBRATION SET = datasets whose GT is genuinely SPATIAL DOMAINS (DLPFC cortical layers, STARmap layers, her2st
tumor regions, MOSTA embryo regions, E4 MERFISH brain regions). EXCLUDED: retina/hypothalamic (their run19 GT is
CELL-TYPE, so spatial coherence (PAS) cannot predict that ARI — a documented confound), and ipmn (SDD GT
semantics unclear / per-condition). All rows are printed with their tag for transparency.

Usage: PYTHONPATH=src /home/indulge/envs/spatial-explorer/bin/python3 scripts/evolution/calibrate_sdd_pas_confidence.py
"""
from __future__ import annotations

import json
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
import anndata as ad
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

from spatial_explorer.ground_truth import compute_pas

REPO = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
OUT = REPO / "outputs/evolution_campaign/E5_confidence_calibration"
SUBTARGET_ARI = 0.40  # a domain result below this is "poor recovery" (well under the DLPFC ~0.5 paper band)

# dataset -> GT semantics tag. domain = calibrate on it; celltype/unclear = show but EXCLUDE.
GT_TAG = {
    "dlpfc": "domain", "starmap": "domain", "her2st": "domain", "mosta": "domain",
    "merfish_s7": "domain", "merfish_s8": "domain", "merfish_s9": "domain",
    "retina": "celltype", "hypothalamic": "celltype", "ipmn": "unclear",
}


def tag_for(key: str) -> str:
    for k, v in GT_TAG.items():
        if k in key:
            return v
    return "unclear"


def chosen_pas(adata_path: Path, col: str) -> float | None:
    if not adata_path.exists():
        return None
    a = ad.read_h5ad(str(adata_path))
    if col not in a.obs.columns or "spatial" not in a.obsm:
        return None
    pv = compute_pas(a.obs[col].astype(str).values, np.asarray(a.obsm["spatial"]))
    return float(pv["pas"]) if isinstance(pv, dict) and pv.get("pas") is not None else None


def collect() -> pd.DataFrame:
    rows = []
    runs = [(p, "run19") for p in sorted((REPO / "outputs/final_19_benchmark").glob("*/"))]
    runs += [(p, "E4") for p in sorted((REPO / "outputs/evolution_campaign/E4_generalization").glob("istbench_merfish_*/"))]
    for d, src in runs:
        f = d / "csv" / "sdd_metric_scores.csv"
        if not f.exists():
            continue
        s = pd.read_csv(f).iloc[0]
        col, ari = str(s["column"]), float(s["ARI"])
        pas = chosen_pas(d / "data" / "adata_cache.h5ad", col)
        if pas is None:
            continue
        key = d.name
        rows.append({"dataset": key, "src": src, "tool": str(s["tool"]), "col": col,
                     "ARI": round(ari, 4), "chosen_PAS": round(pas, 4), "gt_tag": tag_for(key)})
    return pd.DataFrame(rows)


def fit_threshold(df_dom: pd.DataFrame) -> dict:
    """Pick tau on chosen-PAS separating sub-target (ARI<0.40) from OK, maximizing balanced accuracy."""
    bad = (df_dom["ARI"] < SUBTARGET_ARI).to_numpy()
    pas = df_dom["chosen_PAS"].to_numpy()
    rho, p = spearmanr(pas, df_dom["ARI"].to_numpy())
    auroc = roc_auc_score(bad, pas) if 0 < bad.sum() < len(bad) else None
    # candidate taus = midpoints between sorted unique PAS values; pick the one with best balanced accuracy
    best = {"tau": None, "bal_acc": -1.0}
    cand = sorted(set(pas))
    mids = [(cand[i] + cand[i + 1]) / 2 for i in range(len(cand) - 1)] or [float(np.median(pas))]
    for tau in mids:
        pred_bad = pas > tau
        tp = int((pred_bad & bad).sum()); tn = int((~pred_bad & ~bad).sum())
        fp = int((pred_bad & ~bad).sum()); fn = int((~pred_bad & bad).sum())
        tpr = tp / (tp + fn) if (tp + fn) else 0.0
        tnr = tn / (tn + fp) if (tn + fp) else 0.0
        bal = (tpr + tnr) / 2
        if bal > best["bal_acc"]:
            best = {"tau": round(float(tau), 4), "bal_acc": round(bal, 3),
                    "tp": tp, "tn": tn, "fp": fp, "fn": fn, "tpr": round(tpr, 3), "tnr": round(tnr, 3)}
    return {"spearman_PAS_ARI": round(float(rho), 3), "spearman_p": float(p),
            "auroc_PAS_predicts_bad": round(float(auroc), 3) if auroc is not None else None,
            "subtarget_ARI": SUBTARGET_ARI, "n_domain_datasets": int(len(df_dom)),
            "n_bad": int(bad.sum()), **best}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df = collect().sort_values(["gt_tag", "chosen_PAS"])
    df.to_csv(OUT / "sdd_pas_ari_pairs.csv", index=False)
    print("=== chosen blind PAS vs ARI (agent's own scale; all runs, tagged) ===")
    print(df.to_string(index=False))
    dom = df[df["gt_tag"] == "domain"].copy()
    fit = fit_threshold(dom)
    print("\n=== CALIBRATION on spatial-domain-GT subset only ===")
    print(json.dumps(fit, indent=2))
    frozen = {"cap_medium_above": fit["tau"], "basis": "chosen blind PAS (MENDER) > tau => likely sub-target ARI",
              "subtarget_ARI": SUBTARGET_ARI, "calibration_n": fit["n_domain_datasets"],
              "balanced_acc": fit["bal_acc"], "spearman_PAS_ARI": fit["spearman_PAS_ARI"],
              "excluded": "retina/hypothalamic (cell-type GT confound), ipmn (unclear SDD GT)"}
    (OUT / "sdd_pas_confidence_calibration.json").write_text(json.dumps({"frozen": frozen, "fit": fit,
        "pairs": df.to_dict("records")}, indent=2))
    print("\n=== FROZEN CONSTANT (to embed in core8_report) ===")
    print(json.dumps(frozen, indent=2))
    print(f"\nwrote {OUT/'sdd_pas_confidence_calibration.json'}")


if __name__ == "__main__":
    main()
