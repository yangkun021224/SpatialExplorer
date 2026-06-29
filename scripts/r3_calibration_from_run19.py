"""R3 calibration breadth — seed the calibration table from existing run19 outputs (offline, no re-run).

For each run19 cell_type / deconv dataset, recompute the GT-free blind signal(s) at the DEPLOYED
config straight from the SAVED predictions (the tool is NOT re-run), and read the true GT metric from
the saved report. Emits a tidy (dataset, function, signal, true_metric) table that Phase 2 extends
with new datasets. Signal formulas are taken verbatim from optimization_agent_fidelity_demo.py
(cell_type) and optimization_agent_deconv_demo.py (deconv). Frozen src/ is untouched; GT only scores.

Usage: PYTHONPATH=src python3 scripts/r3_calibration_from_run19.py
"""
from __future__ import annotations

import json
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
from scipy.spatial.distance import jensenshannon

REPO = Path(__file__).resolve().parent.parent
RUN19 = REPO / "outputs/final_19_benchmark"
CTA = REPO / "data/datasets/Cell_Type_Annotation/data"
OUT = REPO / "outputs/r3_calibration"

# cell_type: run19 dataset dir -> reference scRNA (label vocabulary/prevalence anchor)
CELLTYPE = {
    "celltype_merfish_retina": CTA / "MERFISH_retina/scRNA/mouse_LD_P60.h5ad",
    "celltype_merfish_hypothalamic": CTA / "MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad",
}
DECONV = ["seqfish_plus_deconv"]


def _dist(labels, types):
    vc = pd.Series(labels).value_counts()
    p = np.array([vc.get(t, 0) for t in types], float)
    s = p.sum()
    return p / s if s > 0 else p


def _row_l1(M):
    s = M.sum(axis=1, keepdims=True)
    s[s == 0] = 1.0
    return M / s


def _true_metric(ds: str, function: str, metric: str):
    r = json.loads((RUN19 / ds / "analysis_report.json").read_text())
    for m in r.get("benchmark_metrics", []) or []:
        if m.get("function") == function and m.get("metric") == metric:
            return float(m["agent_value"])
    return None


def celltype_point(ds: str, ref_h5ad: Path) -> list[dict]:
    # predictions from run19 (deployed/--benchmark config)
    preds = pd.read_csv(RUN19 / ds / "csv/cell_type_adapter_bridge/stamapper/stamapper_predictions.csv")
    pred = preds["predicted_celltype"].astype(str).to_numpy()
    # STAMapper predicts the reference label vocabulary -> types = reference types (GT-free anchor)
    ref_labels = ad.read_h5ad(ref_h5ad, backed="r").obs["celltype"].astype(str).to_numpy()
    types = sorted(set(ref_labels) | set(pred))
    n_ref_types = int(pd.Series(ref_labels).nunique())
    ref_dist = _dist(ref_labels, types)
    pred_dist = _dist(pred, types)
    n_pred = int(pd.Series(pred).nunique())
    js = float(jensenshannon(pred_dist, ref_dist, base=2.0))
    js_align = round(1.0 - (js if np.isfinite(js) else 1.0), 4)
    ent = float(-(pred_dist[pred_dist > 0] * np.log2(pred_dist[pred_dist > 0])).sum())
    pred_entropy = round(ent / np.log2(len(types)) if len(types) > 1 else 0.0, 4)
    coverage = round(n_pred / n_ref_types, 4)
    acc = _true_metric(ds, "cell_type_annotation", "Accuracy")
    common = dict(dataset=ds, function="cell_type", config="deployed", source="run19",
                  true_metric="Accuracy", true_value=acc)
    return [
        {**common, "signal": "coverage", "signal_value": coverage},
        {**common, "signal": "pred_entropy", "signal_value": pred_entropy},
        {**common, "signal": "js_align", "signal_value": js_align},
    ]


def deconv_point(ds: str) -> list[dict]:
    base = RUN19 / ds / "csv/deconvolution_adapter_bridge/spatialdwls"
    sub = next(base.glob("spatialdwls_deconv_adapter_*"))
    pp = pd.read_csv(base / "deconvolution_result.v1.csv", index_col=0)            # spots x ref_types
    ref_expr = pd.read_csv(sub / "reference_expr.csv", index_col=0).T              # cells x genes
    ref_lab = pd.read_csv(sub / "reference_labels.csv", index_col=0)["label"].astype(str)
    sp_expr = pd.read_csv(sub / "spatial_expr.csv", index_col=0).T                 # spots x genes
    ref_expr.index = ref_expr.index.astype(str); ref_lab.index = ref_lab.index.astype(str)
    shared = [g for g in sp_expr.columns if g in set(ref_expr.columns)]
    Xsp = _row_l1(sp_expr[shared].to_numpy(float))                                  # observed, per spot
    ref_types = sorted(ref_lab.unique())
    # reference signatures = mean expr per celltype on shared genes (n_ref_types x genes)
    cells_by_type = {t: ref_lab.index[ref_lab == t] for t in ref_types}
    sig = np.vstack([ref_expr.loc[cells_by_type[t], shared].to_numpy(float).mean(0) for t in ref_types])
    # align proportions to spots (positional: pp and spatial_expr are co-generated in spot order)
    pr = _row_l1(pp.reindex(columns=ref_types).fillna(0.0).to_numpy(float))         # spots x ref_types
    recon = _row_l1(pr @ sig)                                                       # reconstructed, per spot
    cos = [1.0 - float(np.dot(Xsp[i], recon[i]) /
                       ((np.linalg.norm(Xsp[i]) * np.linalg.norm(recon[i])) or 1.0))
           for i in range(len(recon))]
    residual = round(float(np.mean(cos)), 4)
    jsd = _true_metric(ds, "deconvolution", "JSD")
    return [dict(dataset=ds, function="deconv", config="deployed", source="run19",
                 signal="recon_residual", signal_value=residual, true_metric="JSD", true_value=jsd)]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for ds, ref in CELLTYPE.items():
        rows += celltype_point(ds, ref)
    for ds in DECONV:
        rows += deconv_point(ds)
    df = pd.DataFrame(rows)[
        ["function", "dataset", "config", "signal", "signal_value", "true_metric", "true_value", "source"]]
    df.to_csv(OUT / "r3_calibration_points.csv", index=False)
    print(df.to_string(index=False))
    print(f"\n[written] {OUT / 'r3_calibration_points.csv'}  ({len(df)} rows)")


if __name__ == "__main__":
    main()
