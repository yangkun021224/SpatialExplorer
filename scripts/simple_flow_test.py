#!/usr/bin/env python
"""4 个功能的简单流程测试：数据 → 适配器 → 预测 → 论文同口径打分 → 对照论文同一方法的数。

预注册：docs/tier2/prereg/simple_flow_test_20260923.md（写于运行之前）。
通过 = 整条链跑完并产出与论文同口径的数字；数字高低不是通过条件。

    python scripts/simple_flow_test.py --function svg
    # svg / deconvolution / cell_type_annotation / cell_communication
    # 预注册补充（默认工具）：deconvolution_spatialdwls / cell_type_annotation_stamapper
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
warnings.filterwarnings("ignore")
OUT = ROOT / "outputs/simple_flow_test_20260923"

import os

# run_agent.py --benchmark 分支里的 _bench_env（原样照抄，setdefault 语义）
BENCH_ENV = {
    "SPATIAL_EXPLORER_STAMAPPER_MAX_SPATIAL_CELLS": "100000",
    "SPATIAL_EXPLORER_STAMAPPER_MAX_REFERENCE_CELLS": "100000",
    "SPATIAL_EXPLORER_STAMAPPER_MAX_GENES": "5000",
    "SPATIAL_EXPLORER_STAMAPPER_EPOCHS": "60",
    "SPATIAL_EXPLORER_STAMAPPER_N_PASS": "8",
    "SPATIAL_EXPLORER_SVG_INPUT_MAX_GENES": "0",
    "SPATIAL_EXPLORER_SVG_MAX_GENES": "2000",
    "SPATIAL_EXPLORER_DECONV_MAX_SPOTS": "100000",
    "SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS": "100000",
    "SPATIAL_EXPLORER_DECONV_MAX_GENES": "5000",
    "SPATIAL_EXPLORER_CCI_MAX_CELLS": "10000",
    "SPATIAL_EXPLORER_CCI_MAX_LR_PAIRS": "0",
}


def real_path_env(n_spots: int, n_genes: int) -> list[dict]:
    """复刻 run_agent.py --benchmark 的真实环境：先 _bench_env，再保真解析（force_full=True）。"""
    from spatial_explorer.agent_runtime.fidelity_resolver import apply_fidelity_env

    for k, v in BENCH_ENV.items():
        os.environ.setdefault(k, v)
    os.environ.pop("SPATIAL_EXPLORER_DECONV_RETAINED_PREDICTION_CSV", None)
    return apply_fidelity_env(n_spots=n_spots, n_genes=n_genes, force_full=True)


def _env_int(name: str, default: str) -> int:
    return int(os.getenv(name, default))


# ── SVG：官方 eval_simulate_data/01_compute_correlation、02_compute_aupr ─────────
def svg_official_metrics(scores: pd.DataFrame, var: pd.DataFrame, score_col: str, negate: bool) -> dict:
    from sklearn.metrics import average_precision_score

    df = scores[["feature_name", score_col]].merge(
        var[["gene", "spatial_var"]].rename_axis("feature_name").reset_index(), on="feature_name", how="inner")
    s = -df[score_col] if negate else df[score_col]
    df = df.assign(_s=s.astype(float), spatial_var=df["spatial_var"].astype(float))
    kendall = float(df.groupby("gene", observed=True).apply(lambda x: x["_s"].corr(x["spatial_var"], method="kendall")).mean())
    auprc = average_precision_score(df["spatial_var"] > 0, df["_s"].fillna(df["_s"].min()))
    return {"Kendall": 0.0 if np.isnan(kendall) else kendall, "auPRC": float(auprc),
            "genes_scored": int(len(df)), "genes_total": int(len(var))}


def run_svg() -> dict:
    import anndata as ad
    from spatial_explorer.core5.svg_adapters import run_svg_adapter

    dataset_id = "06_10x_Visium_Mouse_Olfactory_Bulb"
    h5ad = ROOT / f"data/functions/svg/raw/{dataset_id}.h5ad"
    _a = ad.read_h5ad(h5ad, backed="r")
    var = _a.var.copy()
    decisions = real_path_env(_a.n_obs, _a.n_vars)
    targets = pd.read_csv(ROOT / "data/targets/svg/svg_target_to_beat.csv", low_memory=False)
    paper = targets[targets["dataset_id"] == dataset_id]
    out = {"dataset": dataset_id, "tools": {}, "fidelity_applied": [d for d in decisions if d.get("applied")]}
    # 官方打分列：SPARK-X 用 adjustedPval（取负），Moran's I 用 I
    for tool, paper_name, col, neg in (
        ("sparkx", "SPARK-X", "adjustedPval", True),
        ("moran_i", "Moran's I", "I", False),
    ):
        t0 = time.time()
        # 与 analyst_agent 的 SVG 直接模板相同的参数
        res_path = run_svg_adapter(
            tool_id=tool, h5ad_path=h5ad, out_dir=OUT / "svg" / tool,
            max_genes=_env_int("SPATIAL_EXPLORER_SVG_MAX_GENES", "500"),
            n_perms=_env_int("SPATIAL_EXPLORER_SVG_N_PERMS", "20"),
            seed=_env_int("SPATIAL_EXPLORER_SVG_SEED", "13"))
        res = json.loads(Path(res_path).read_text(encoding="utf-8")) if not isinstance(res_path, dict) else res_path
        table = pd.read_csv(res["output_csv"])
        if col not in table.columns:
            raise KeyError(f"{tool} output lacks official score column {col}: {list(table.columns)[:10]}")
        ours = svg_official_metrics(table, var, col, neg)
        ref = {m: float(paper[(paper["best_method"] == paper_name) & (paper["metric"] == m)]["target_value"].iloc[0])
               for m in ("Kendall", "auPRC")}
        best = {m: paper[paper["metric"] == m].sort_values("target_value", ascending=False).iloc[0]
                [["best_method", "target_value"]].to_dict() for m in ("Kendall", "auPRC")}
        out["tools"][tool] = {"ours": ours, "paper_same_method": ref, "paper_best": best,
                              "seconds": round(time.time() - t0, 1), "output_csv": res["output_csv"]}
    return out


# ── 反卷积：官方 BLAST_CelltypeDeconvolution.ipynb 的 compare_results ──────────
def str_remove_spe(s: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in str(s))


def _ssim(im1, im2, M=1):
    im1, im2 = im1 / im1.max(), im2 / im2.max()
    mu1, mu2 = im1.mean(), im2.mean()
    s1, s2 = np.sqrt(((im1 - mu1) ** 2).mean()), np.sqrt(((im2 - mu2) ** 2).mean())
    s12 = ((im1 - mu1) * (im2 - mu2)).mean()
    C1, C2 = (0.01 * M) ** 2, (0.03 * M) ** 2
    C3 = C2 / 2
    return ((2 * mu1 * mu2 + C1) / (mu1 ** 2 + mu2 ** 2 + C1)) * ((2 * s1 * s2 + C2) / (s1 ** 2 + s2 ** 2 + C2)) \
        * ((s12 + C3) / (s1 * s2 + C3))


def deconv_official_metrics(gd: pd.DataFrame, pred: pd.DataFrame) -> pd.DataFrame:
    from scipy.spatial.distance import jensenshannon
    from scipy.stats import pearsonr
    from sklearn.metrics import mean_squared_error

    rows = {}
    for c in gd.columns:
        g = gd[c].to_numpy(dtype=float)
        p = np.nan_to_num(np.clip(pred[c].to_numpy(dtype=float), 0, 1))
        rows[c] = {"PCC": pearsonr(g, p)[0], "SSIM": _ssim(g, p),
                   "RMSE": mean_squared_error(g, p) ** 0.5, "JSD": jensenshannon(g, p)}
    return pd.DataFrame(rows).T


PAPER_DECONV_COLUMN = {"tangram": "Tangram", "spatialdwls": "SpatialDWLS"}


def run_deconvolution(tool: str = "tangram") -> dict:
    import anndata as ad
    from spatial_explorer.core5 import deconvolution_adapters as da

    sid, folder = "14", 14   # 预注册规则：参考细胞最少者（943 个）
    d = ROOT / f"data/functions/deconv/raw/SpatialBenchmarking/SimualtedSpatalData/dataset{folder}"
    _st = ad.read_h5ad(d / "Spatial.h5ad", backed="r")
    decisions = real_path_env(_st.n_obs, _st.n_vars)
    os.environ.setdefault("SPATIAL_EXPLORER_DECONV_LABEL_COLUMN", "celltype_final")  # 登记表回退值
    t0 = time.time()
    out_dir = OUT / ("deconvolution" if tool == "tangram" else f"deconvolution_{tool}") / tool
    # 与 analyst_agent 的反卷积直接模板相同的参数（tangram 分支 / else 兜底分支）
    common = dict(spatial_h5ad=d / "Spatial.h5ad", reference_h5ad=d / "scRNA.h5ad", out_dir=out_dir,
                  label_column=os.getenv("SPATIAL_EXPLORER_DECONV_LABEL_COLUMN", "celltype_subset"),
                  seed=_env_int("SPATIAL_EXPLORER_DECONV_SEED", "13"),
                  max_spots=_env_int("SPATIAL_EXPLORER_DECONV_MAX_SPOTS", "120"),
                  max_genes=_env_int("SPATIAL_EXPLORER_DECONV_MAX_GENES", "300"))
    if tool == "tangram":
        res_json = da.run_tangram_deconvolution_adapter(
            **common, max_reference_cells=_env_int("SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS", "160"),
            epochs=_env_int("SPATIAL_EXPLORER_DECONV_TANGRAM_EPOCHS", "20"))
    elif tool == "spatialdwls":
        res_json = da.run_spatialdwls_deconvolution_adapter(
            **common, max_reference_cells=_env_int("SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS", "600"))
    else:
        raise ValueError(f"unsupported deconvolution tool for this test: {tool}")
    res = json.loads(Path(res_json).read_text(encoding="utf-8"))
    pred = pd.read_csv(res["output_csv"], index_col=0)
    st = ad.read_h5ad(d / "Spatial.h5ad", backed="r")
    gd = st.uns["density"].copy()
    gd.index = st.obs_names.astype(str)
    gd.columns = [str_remove_spe(c) for c in gd.columns]
    gd = (gd.T / gd.sum(axis=1)).T
    pred.index = pred.index.astype(str)
    pred.columns = [str_remove_spe(c) for c in pred.columns]
    for c in set(gd.columns) - set(pred.columns):          # 官方：缺的细胞类型补 0
        pred[c] = 0.0
    pred = pred.reindex(index=gd.index)
    ours = deconv_official_metrics(gd, pred[gd.columns])
    paper = {}
    base = ROOT / "data/functions/deconv/baseline/SpatialBenchmarking_Figure4"
    for fname, metric in (("PCC", "PCC"), ("SSIM", "SSIM"), ("RMSE", "RMSE"), ("JS", "JSD")):
        t = pd.read_csv(base / f"{fname}.csv", index_col=0)
        t = t[t["dataset"].astype(str) == sid]
        paper[metric] = {"same_method_mean": float(t[PAPER_DECONV_COLUMN[tool]].mean()),
                         "best_method": str(t.drop(columns="dataset").mean().idxmax() if metric in ("PCC", "SSIM")
                                            else t.drop(columns="dataset").mean().idxmin()),
                         "best_mean": float(t.drop(columns="dataset").mean().max() if metric in ("PCC", "SSIM")
                                            else t.drop(columns="dataset").mean().min())}
    return {"dataset": f"SB_dataset{sid}", "tool": tool,
            "fidelity_applied": [x for x in decisions if x.get("applied")],
            "tangram_epochs": _env_int("SPATIAL_EXPLORER_DECONV_TANGRAM_EPOCHS", "20"),
            "spots_scored": int(pred.notna().all(axis=1).sum()), "cell_types": list(gd.columns),
            "ours_mean": ours.mean().to_dict(), "ours_per_cell_type": ours.to_dict(orient="index"),
            "paper": paper, "seconds": round(time.time() - t0, 1), "output_csv": res["output_csv"]}


# ── 细胞类型注释：逐细胞准确率 ─────────────────────────────────────────────────
def run_cell_type_annotation(tool: str = "rctd") -> dict:
    import anndata as ad
    from spatial_explorer.core5.cell_type_adapters import run_cell_type_adapter

    root = ROOT / "data/functions/celltype/raw/MERFISH_hypothalamic"
    _q = ad.read_h5ad(root / "spatial/MERFISH_hypothalamic_1.h5ad", backed="r")
    decisions = real_path_env(_q.n_obs, _q.n_vars)
    t0 = time.time()
    # 与 analyst_agent 的细胞类型直接模板相同的参数
    res_path = run_cell_type_adapter(
        tool_id=tool, reference_h5ad=root / "scRNA/hypothalamic_sc.h5ad",
        spatial_h5ad=root / "spatial/MERFISH_hypothalamic_1.h5ad",
        out_dir=OUT / ("cell_type_annotation" if tool == "rctd" else f"cell_type_annotation_{tool}") / tool,
        label_column="celltype",
        max_genes=_env_int("SPATIAL_EXPLORER_CELLTYPE_MAX_GENES", "500"),
        max_reference_cells=_env_int("SPATIAL_EXPLORER_CELLTYPE_MAX_REFERENCE_CELLS", "5000"))
    res = json.loads(Path(res_path).read_text(encoding="utf-8")) if not isinstance(res_path, dict) else res_path
    pred = pd.read_csv(res["output_csv"])
    truth = ad.read_h5ad(root / "spatial/MERFISH_hypothalamic_1.h5ad", backed="r").obs["celltype"].astype(str)
    id_col = next(c for c in pred.columns if c.lower() in ("cell_id", "cell", "barcode", "spot", "obs_name", "unnamed: 0"))
    lab_col = next(c for c in pred.columns if c.lower() in ("predicted_celltype", "predicted_label", "prediction", "first_type", "label", "cell_type"))
    p = pred.set_index(pred[id_col].astype(str))[lab_col].astype(str)
    aligned = p.reindex(truth.index.astype(str))
    acc = float((aligned.to_numpy() == truth.to_numpy()).mean())
    hit = aligned.notna().to_numpy()
    acc_pred = float((aligned.to_numpy()[hit] == truth.to_numpy()[hit]).mean()) if hit.any() else float("nan")
    return {"dataset": "MERFISH_hypothalamic_1.h5ad", "tool": tool,
            "accuracy_all_cells": acc, "accuracy_on_predicted_cells": acc_pred,
            "rctd_max_spatial_cells": _env_int("SPATIAL_EXPLORER_RCTD_MAX_SPATIAL_CELLS", "500"),
            "fidelity_applied": [x for x in decisions if x.get("applied")],
            "cells_total": int(len(truth)), "cells_predicted": int(aligned.notna().sum()),
            "paper": {"RCTD": 0.673, "scANVI": 0.726, "STAMapper": 0.863},
            "seconds": round(time.time() - t0, 1), "output_csv": res["output_csv"]}


# ── 细胞通讯：项目现有的 KEGG 富集 → 通路 F1 打分器 ─────────────────────────────
def run_cell_communication() -> dict:
    from spatial_explorer.core5.cci_adapters import run_spacci_cci_adapter
    from spatial_explorer.core5.cci_metrics import score_cci_pathway_f1_via_kegg_enrichment
    from spatial_explorer.core5.pathway_adapters import KEGG_2016_GMT

    from spatial_explorer.core5.cci_adapters import resolve_cci_species_db

    decisions = real_path_env(782, 19377)   # IPMN_LG1：782 spots × 19,377 genes
    sp, db = resolve_cci_species_db(os.getenv("SPATIAL_EXPLORER_CCI_SPACCI_SPECIES") or "Human",
                                    requested_species="Human",
                                    requested_database=os.getenv("SPATIAL_EXPLORER_CCI_SPACCI_DATABASE", "CellPhoneDB"))
    t0 = time.time()
    # 与 analyst_agent 的细胞通讯直接模板相同的参数
    res = run_spacci_cci_adapter(
        expression_csv=ROOT / "data/functions/cci/raw/IPMN_LG1_exprsn_df.csv",
        out_dir=OUT / "cell_communication" / "spacci",
        max_cells=int(os.getenv("SPATIAL_EXPLORER_CCI_SPACCI_MAX_CELLS", os.getenv("SPATIAL_EXPLORER_CCI_NATIVE_MAX_CELLS", "160"))),
        max_interactions=int(os.getenv("SPATIAL_EXPLORER_CCI_SPACCI_MAX_INTERACTIONS", os.getenv("SPATIAL_EXPLORER_CCI_MAX_INTERACTIONS", "50"))),
        species=sp, database=db,
        percentage=float(os.getenv("SPATIAL_EXPLORER_CCI_SPACCI_PERCENTAGE", "10.0")),
        pvalue=float(os.getenv("SPATIAL_EXPLORER_CCI_SPACCI_PVALUE", "0.05")),
        timeout_seconds=int(os.getenv("SPATIAL_EXPLORER_CCI_SPACCI_TIMEOUT_SECONDS", "900")))
    res_path = Path(res)
    payload = json.loads(res_path.read_text(encoding="utf-8")) if res_path.suffix == ".json" else {}
    cci_csv = Path(payload.get("output_csv") or payload.get("interactions_csv") or res_path)
    score = score_cci_pathway_f1_via_kegg_enrichment(
        cci_csv=cci_csv,
        pathway_truth_json=ROOT / "data/derived/_audits/cell_communication_trials/table_s1_pathway_truth.v1.json",
        kegg_gmt=Path(KEGG_2016_GMT), out_json=OUT / "cell_communication" / "pathway_f1.json",
        dataset_id="IPMN_LG1")
    return {"dataset": "IPMN_LG1", "tool": "spacci",
            "fidelity_applied": [x for x in decisions if x.get("applied")],
            "spacci_max_cells": int(os.getenv("SPATIAL_EXPLORER_CCI_SPACCI_MAX_CELLS", "160")),
            "spacci_max_interactions": int(os.getenv("SPATIAL_EXPLORER_CCI_SPACCI_MAX_INTERACTIONS", os.getenv("SPATIAL_EXPLORER_CCI_MAX_INTERACTIONS", "50"))),
            "ours": {k: score.get(k) for k in ("f1", "precision", "recall", "tp", "fp", "fn", "n_lr_genes") if k in score},
            "benchmark_claim_ready": score.get("benchmark_claim_ready"),
            "score_keys": sorted(score.keys())[:30],
            "paper": {"SpaCCI_LG1": 0.57, "best_LG1": "SpaCCI 0.57"},
            "seconds": round(time.time() - t0, 1), "cci_csv": cci_csv.as_posix()}


RUNNERS = {"svg": run_svg, "deconvolution": run_deconvolution,
           "cell_type_annotation": run_cell_type_annotation, "cell_communication": run_cell_communication,
           # 预注册补充：智能体默认第一工具
           "deconvolution_spatialdwls": lambda: run_deconvolution("spatialdwls"),
           "cell_type_annotation_stamapper": lambda: run_cell_type_annotation("stamapper")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--function", required=True, choices=sorted(RUNNERS))
    a = ap.parse_args()
    (OUT / a.function).mkdir(parents=True, exist_ok=True)
    try:
        result = {"function": a.function, "status": "PASS", **RUNNERS[a.function]()}
    except Exception as exc:  # noqa: BLE001 — 流程测试要记录失败原因而不是中断
        result = {"function": a.function, "status": "FAIL", "error": f"{type(exc).__name__}: {exc}",
                  "traceback": traceback.format_exc()}
    path = OUT / a.function / "result.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "traceback"}, ensure_ascii=False, indent=1, default=str)[:4000])
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
