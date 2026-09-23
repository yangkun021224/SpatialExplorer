#!/usr/bin/env python
"""冻结基准数据集的冒烟测试：每个数据集都走 run_agent._load_data（真实加载路径）。

只检查"数据能按流水线的方式读进来、真值与参考能对上"，不跑任何分析工具。

    python scripts/smoke_benchmark_datasets.py              # 全部 104 个
    python scripts/smoke_benchmark_datasets.py --function svg

结果写入 outputs/benchmark_dataset_smoke.json；任一数据集 FAIL 则退出码为 1。
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
import traceback
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

SDD_DLPFC12 = [f"dlpfc{s}_visium" for s in (
    "151507", "151508", "151509", "151510", "151669", "151670",
    "151671", "151672", "151673", "151674", "151675", "151676")]
SDD_FIVE_LAYER = {"dlpfc151669_visium", "dlpfc151670_visium", "dlpfc151671_visium", "dlpfc151672_visium"}
CCI_EXISTING = ["ipmn_hg1_cci", "mosta_e105_cci"]


def str_remove_spe(s: str) -> str:
    """官方 SpatialBenchmarking 的列名清洗：非字母数字一律换成下划线。"""
    return "".join(c if c.isalnum() else "_" for c in str(s))


def _labels(obs: pd.DataFrame, col: str) -> list[str]:
    return sorted(pd.Series(obs[col]).dropna().astype(str).unique())


def check(name: str, ds: dict, adata, gt_col) -> tuple[str, dict, list[str]]:
    fn = ds.get("function") or ("sdd" if name in SDD_DLPFC12 else "cell_communication")
    info: dict = {"function": fn, "n_obs": int(adata.n_obs), "n_vars": int(adata.n_vars),
                  "has_spatial": "spatial" in adata.obsm}
    problems: list[str] = []
    if adata.n_obs == 0 or adata.n_vars == 0:
        problems.append("empty matrix")

    if fn == "sdd":
        labs = _labels(adata.obs, gt_col)
        info["n_domains"] = len(labs)
        want = 5 if name in SDD_FIVE_LAYER else 7
        if len(labs) != want:
            problems.append(f"expected {want} domains, got {len(labs)}: {labs}")
        if not info["has_spatial"]:
            problems.append("no obsm['spatial']")

    elif fn == "cell_communication":
        from spatial_explorer.agent_runtime.core8_figures import _CCI_TISSUE_TRUTH
        labs = _labels(adata.obs, "cell_type")
        info["n_cell_types"] = len(labs)
        if len(labs) < 2:
            problems.append(f"cell_type has {len(labs)} class(es)")
        routed = next((v for k, v in _CCI_TISSUE_TRUTH.items() if k in name.lower()), None)
        info["routed_truth"] = routed
        if routed is None:
            problems.append("scorer routes no truth table for this name")
        registered = ds.get("cci_truth")
        if registered and routed and Path(registered).name != routed:
            problems.append(f"registry truth {Path(registered).name} != scorer routing {routed}")
        truth = ROOT / "data/derived/_audits/cell_communication_trials" / (routed or "")
        if routed and truth.is_file():
            pw = json.loads(truth.read_text(encoding="utf-8"))["pathways"]
            info["truth_positive_pathways"] = sum(bool(p.get("is_positive")) for p in pw)
        elif routed:
            problems.append(f"truth file missing: {truth}")
        if not info["has_spatial"]:
            problems.append("no obsm['spatial']")

    elif fn == "deconvolution":
        dens = adata.uns.get("density")
        if not isinstance(dens, pd.DataFrame):
            problems.append("uns['density'] missing or not a DataFrame")
        else:
            v = dens.to_numpy(dtype=float)
            info["n_cell_types"] = dens.shape[1]
            if dens.shape[0] != adata.n_obs:
                problems.append(f"density rows {dens.shape[0]} != n_obs {adata.n_obs}")
            if (v < 0).any() or not np.allclose(v, np.round(v)):
                problems.append("density not non-negative integer counts")
            if (v.sum(axis=1) <= 0).any():
                problems.append("density has empty spots")
            import anndata as ad
            ref = ad.read_h5ad(ROOT / ds["reference_h5ad"], backed="r")
            try:
                col = ds["reference_label_column"]
                if col not in ref.obs.columns:
                    problems.append(f"reference lacks obs['{col}']")
                else:
                    truth_types = {str_remove_spe(c) for c in dens.columns}
                    ref_types = {str_remove_spe(c) for c in _labels(ref.obs, col)}
                    missing = sorted(truth_types - ref_types)
                    info["truth_types_missing_in_reference"] = missing
                    info["reference_cells"] = int(ref.n_obs)
                    if missing:
                        problems.append(f"{len(missing)} truth cell types absent from reference: {missing[:5]}")
            finally:
                ref.file.close()

    elif fn == "svg":
        # 官方定义（SVG_Benchmarking eval_simulate_data/01、02）：每个基础基因（var['gene']）
        # 模拟出 spatial_var = 0, 0.05, …, 1.0 共 21 个等级；auPRC 以 spatial_var > 0 为阳性，
        # Kendall 在每个基础基因内对 21 个等级求相关后取均值。
        if "spatial_var" not in adata.var.columns or "gene" not in adata.var.columns:
            problems.append("var['spatial_var'] or var['gene'] missing")
        else:
            sv = pd.Series(pd.to_numeric(adata.var["spatial_var"], errors="coerce")).round(4)
            levels = sv.value_counts()
            info["n_levels"] = int(levels.size)
            info["n_base_genes"] = int(adata.var["gene"].nunique())
            info["n_positive"] = int((sv > 0).sum())
            if sv.isna().any() or sv.min() < 0 or sv.max() > 1:
                problems.append("spatial_var outside [0, 1] or NaN")
            if levels.size != 21 or levels.nunique() != 1:
                problems.append(f"expected 21 balanced levels, got {levels.size} levels")
            per_gene = adata.var.groupby("gene", observed=True).size().unique()
            if len(per_gene) != 1 or per_gene[0] != 21:
                problems.append(f"base genes do not each have 21 variants: {per_gene[:5]}")
        if not info["has_spatial"]:
            problems.append("no obsm['spatial']")

    elif fn == "cell_type_annotation":
        labs = _labels(adata.obs, gt_col)
        info["n_truth_types"] = len(labs)
        import anndata as ad
        ref = ad.read_h5ad(ROOT / ds["reference_h5ad"], backed="r")
        try:
            rlabs = _labels(ref.obs, ds["reference_label_column"])
            info["n_reference_types"] = len(rlabs)
            info["truth_types_absent_from_reference"] = sorted(set(labs) - set(rlabs))
        finally:
            ref.file.close()
        if not info["has_spatial"]:
            problems.append("no obsm['spatial']")

    return ("FAIL" if problems else "PASS"), info, problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--function", default=None,
                    help="sdd / cell_communication / deconvolution / svg / cell_type_annotation")
    ap.add_argument("--out", default=str(ROOT / "outputs/benchmark_dataset_smoke.json"))
    a = ap.parse_args()

    with contextlib.redirect_stdout(io.StringIO()):
        import run_agent
    names = SDD_DLPFC12 + CCI_EXISTING + [k for k, v in run_agent.DATASETS.items() if v.get("function")]
    rows = []
    for i, name in enumerate(names, 1):
        ds = run_agent.DATASETS[name]
        fn = ds.get("function") or ("sdd" if name in SDD_DLPFC12 else "cell_communication")
        if a.function and fn != a.function:
            continue
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                _, _, adata, gt_col = run_agent._load_data(name)
            status, info, problems = check(name, ds, adata, gt_col)
            del adata
        except Exception as exc:  # noqa: BLE001 — 冒烟测试要把每个数据集的失败都记下来
            status, info, problems = "FAIL", {"function": fn}, [f"{type(exc).__name__}: {exc}"]
            info["traceback"] = traceback.format_exc(limit=3)
        rows.append({"dataset": name, "status": status, "problems": problems, **info})
        print(f"[{i:3d}/{len(names)}] {status}  {fn:22s} {name:42s} "
              f"{info.get('n_obs', '?')}x{info.get('n_vars', '?')}  {'; '.join(problems)[:120]}",
              flush=True)

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    summary = pd.DataFrame(rows).groupby(["function", "status"]).size().unstack(fill_value=0)
    print("\n" + summary.to_string())
    print(f"\n结果: {out}")
    return 1 if any(r["status"] == "FAIL" for r in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
