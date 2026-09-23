#!/usr/bin/env python
"""把全部基线来源合并成一张权威表：谁、在哪个数据集、哪个指标、多少、出处。

背景：此前基线散在 5 个来源里，口径不一，导致反复返工。本脚本一次性钉死。

来源（全部本地，逐个实读，不依赖任何二手汇总）：
  1. SDMBench   SDMBench_ALL_metrics_clean.xlsx / 03_RAW_means_long   14 方法 × 40 数据集
  2. iSTBench   iSTBench_ALL_metrics_clean.xlsx / 01_Master_all       多切片整合，另一套指标
  3. NAR2025    NAR2025_metrics.xlsx / 02_ARI_matrix_full             30 数据集 × 14 方法（图读）
  4. BenchmarkST ari_results/*.txt                                     11 方法 × 35 数据集 × 20 重复
  5. Descoeudres2026 canzar scores.csv                                 31 方法 × 1279 样本 × 23 指标
  6. GB2026_CCI  gb2026_cci_values.csv                                 9 方法 × 15 数据集（图读，逐格复核）
  7. SpatialBenchmarking Figure4/32SimulationData/*.csv                10 方法 × 32 数据集 × 4 指标（仓库原始结果）

输出 outputs/baseline_registry.csv，长表：
  benchmark, dataset_id, method, metric, value, n_reps, source, evidence_tier
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "data/benchmarks"   # 2026-09-21 数据重组后的新根
OUT = ROOT / "outputs/baseline_registry.csv"

rows: list[dict] = []


def add(bench, ds, method, metric, value, n_reps, source, tier):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return
    if not np.isfinite(v):
        return
    rows.append({"benchmark": bench, "dataset_id": str(ds), "method": str(method),
                 "metric": metric, "value": round(v, 6), "n_reps": n_reps,
                 "source": source, "evidence_tier": tier})


def load_sdmbench():
    f = BENCH / "sdmbench/metrics/SDMBench_ALL_metrics_clean.xlsx"
    d = pd.read_excel(f, sheet_name="03_RAW_means_long", header=2)
    d = d.dropna(subset=["Method", "DataName"])
    mets = [c for c in ("NMI", "HOM", "COM", "CHAOS", "PAS", "ASW", "MoranI", "GearyC")
            if c in d.columns]
    for _, r in d.iterrows():
        for m in mets:
            add("SDMBench", r["DataName"], r["Method"], m, r[m],
                r.get("n_rep"), f"{f.name}/03_RAW_means_long", "raw_per_replicate_mean")
    return len(d)


def load_istbench():
    f = BENCH / "istbench/metrics/iSTBench_ALL_metrics_clean.xlsx"
    d = pd.read_excel(f, sheet_name="01_Master_all")
    mets = [c for c in ("ARI", "NMI", "CHAOS", "PAS", "bASW", "iLISI", "GC", "dASW",
                        "dLISI", "ILL") if c in d.columns]
    for _, r in d.dropna(subset=["model", "datasets"]).iterrows():
        for m in mets:
            add("iSTBench", r["datasets"], r["model"], m, r[m], 1,
                f"{f.name}/01_Master_all", "raw_result_csv")
    return len(d)


def load_nar2025():
    f = BENCH / "nar2025/metrics/NAR2025_metrics.xlsx"
    d = pd.read_excel(f, sheet_name="02_ARI_matrix_full", header=2)
    d = d.dropna(subset=["dataset"])
    meths = [c for c in d.columns if c not in ("dataset", "platform")
             and not str(c).startswith("Unnamed")]
    for _, r in d.iterrows():
        for m in meths:
            add("NAR2025", r["dataset"], m, "ARI", r[m], None,
                f"{f.name}/02_ARI_matrix_full", "figure_verified")
    return len(d)


def load_benchmarkst():
    R = BENCH / "benchmarkst/code/BenchmarkST/BenchmarkST-main/ari_results"
    n = 0
    for p in sorted(R.glob("*.txt")):
        for line in p.read_text().splitlines():
            parts = line.split()
            if len(parts) < 2:
                continue
            try:
                vals = [float(x) for x in parts[1:]]
            except ValueError:
                continue
            if vals:
                add("BenchmarkST", parts[0], p.stem, "ARI", float(np.mean(vals)),
                    len(vals), f"ari_results/{p.name}", "raw_reproducibility_table")
                n += 1
    return n


def load_descoeudres():
    f = BENCH / "canzar2026/scores.csv"
    if not f.is_file():
        raise FileNotFoundError(f)
    d = pd.read_csv(f)
    d = d[d.method != "gt"]
    mets = [c for c in ("ARI", "NMI", "AMI", "HOM", "COM", "CHAOS", "PAS", "FM", "ACC")
            if c in d.columns]
    # 逐样本聚合到数据集层（均值），与其他来源的"逐数据集"口径对齐
    g = d.groupby(["dataset", "method"])[mets].mean().reset_index()
    for _, r in g.iterrows():
        for m in mets:
            add("Descoeudres2026", r["dataset"], r["method"], m, r[m], None,
                "canzar/scores.csv", "raw_per_sample_mean")
    return len(g)


def load_gb2026_cci():
    """细胞通讯：Ku et al., Genome Biology 2026;27:163 (10.1186/s13059-026-04063-5)。

    值来自 data/functions/cci/baseline/gb2026_cci_values.csv，该文件的每个数字都对着
    论文图逐格核过（Fig3B / S33B / S36B / S37B / S38B 已人工复核，逐格一致）。

    两个口径务必分清，混用会对错靶：
      * IPMN_{LG1,HG1,PDAC3}          每级一个代表样本（Fig 3B）——我们本地只有这三张
      * IPMN_{lowgrade,highgrade,cancer}_avg3  同级全部样本均值（S33B）——正文引用的是这一套
    另有 jaccard_overlap 指标（S33A），**不是**通路 F1，切勿混入 F1 对比。
    """
    src = ROOT / "data/functions/cci/baseline/gb2026_cci_values.csv"
    if not src.exists():
        raise FileNotFoundError(src)
    n = 0
    with src.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            before = len(rows)
            add("GB2026_CCI", r["dataset_id"], r["method"], r["metric"], r["value"],
                1, f'GenomeBiology2026 {r["source_panel"]}', r["evidence_tier"])
            n += len(rows) - before
    return n


def load_spatialbenchmarking_deconv():
    """反卷积：QuKunLab/SpatialBenchmarking（Nat Methods）Figure 4 的 32 个模拟数据集。

    数字来自仓库直接发布的画图原始 CSV（JS / RMSE / PCC / SSIM），
    不是从图里读的，等级 raw_result_csv。

    为什么换掉原来的 STdeconv_benchmark（Nat Commun 2023;14:1548）：
    那篇的两个有真值的数据集（seqFISH+ / MERFISH），真值都**从未发布**——
    打分脚本读的是作者本机私有路径 ~/ST/CellGridDivide3/Out_cell_ratio_1x.csv，
    论文 PDF、GitHub、Zenodo(10.5281/zenodo.7674290) 三处查证均无。
    本基准的真值随数据一起发布在 Spatial.h5ad 的 uns['density']（整数细胞计数）。

    行 = 逐数据集逐细胞类型，列 = 10 个方法，另有 dataset 列标明属于 32 个中的哪个。
    """
    base = ROOT / "data/functions/deconv/baseline/SpatialBenchmarking_Figure4"
    if not base.is_dir():
        raise FileNotFoundError(base)
    METRICS = {"JS": "JSD", "RMSE": "RMSE", "PCC": "PCC", "SSIM": "SSIM"}
    n = 0
    for fname, metric in METRICS.items():
        f = base / f"{fname}.csv"
        if not f.is_file():
            raise FileNotFoundError(f)
        d = pd.read_csv(f, index_col=0)
        methods = [c for c in d.columns if c != "dataset"]
        for celltype, r in d.iterrows():
            ds = f'SB_dataset{r["dataset"]}'
            for m in methods:
                before = len(rows)
                add("SpatialBenchmarking", f"{ds}::{celltype}", m, metric, r[m],
                    1, "SpatialBenchmarking Figure4/32SimulationData", "raw_result_csv")
                n += len(rows) - before
    return n


def load_svg_li2025():
    """SVG：Li & Pinello, Genome Biology 2025 补充材料 MOESM2（Table S1 Kendall / Table S2 auPRC）。

    直接读补充表原件，不经任何中间汇总。50 个模拟数据集 × 14 个方法。
    源表各有 33 格缺值（nnSVG/GPcounts/SOMDE/SpaGCN/Sepal/BOOST-GP 在部分数据集上无结果），
    原样跳过，不填补。2026-09-22 已与 targets/svg 的 1334 条逐格核对，全部一致。
    """
    f = ROOT / "data/functions/svg/baseline/13059_2025_3731_MOESM2_ESM.xlsx"
    if not f.is_file():
        raise FileNotFoundError(f)
    n = 0
    for sheet, metric in (("Table S1", "Kendall"), ("Table S2", "auPRC")):
        d = pd.read_excel(f, sheet, header=1, index_col=0)
        d.index = d.index.astype(str).str.strip()
        for method, row in d.iterrows():
            for ds, v in row.items():
                before = len(rows)
                add("SVG_Li2025", ds, method, metric, v, None,
                    f"MOESM2 {sheet}", "paper_supplement_table")
                n += len(rows) - before
    return n


def main() -> int:
    counts = {}
    for name, fn in (("SDMBench", load_sdmbench), ("iSTBench", load_istbench),
                     ("NAR2025", load_nar2025), ("BenchmarkST", load_benchmarkst),
                     ("Descoeudres2026", load_descoeudres), ("GB2026_CCI", load_gb2026_cci),
                     ("SpatialBenchmarking", load_spatialbenchmarking_deconv),
                     ("SVG_Li2025", load_svg_li2025)):
        try:
            counts[name] = fn()
        except Exception as e:
            counts[name] = f"失败: {type(e).__name__}: {e}"

    print("各来源读取情况:")
    for k, v in counts.items():
        print(f"  {k:<18}{v}")

    # 闸门：任一来源失败就不写。2026-09-22 曾因数据重组后路径失效，
    # 5 个来源静默失败，注册表被重建成只剩 189 条（原 12,365 条）。
    bad = [k for k, v in counts.items() if isinstance(v, str) or v == 0]
    if bad:
        print(f"\n拒绝写出：以下来源为 0 或失败 -> {bad}")
        print(f"（{OUT.relative_to(ROOT)} 保持原样未改动）")
        return 1

    df = pd.DataFrame(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False, encoding="utf-8")

    print(f"\n合计 {len(df):,} 条基线记录\n")
    print("按来源 × 指标:")
    p = df.pivot_table(index="benchmark", columns="metric", values="value", aggfunc="count")
    print(p.fillna(0).astype(int).to_string())
    print(f"\n数据集数: {df.dataset_id.nunique()} | 方法数: {df.method.nunique()}")
    print(f"\nwritten: {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
