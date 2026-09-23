#!/usr/bin/env python
"""把 data/functions/<fn> 统一成 4 槽位：raw / baseline / tools / paper。

默认干跑；--apply 才真动。同盘 rename，秒级。
"""
from __future__ import annotations
import argparse, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "data/functions"
D = ROOT / "data/derived"

# 每条： (源, 目标)  —— 源相对 data/，目标相对 data/
MOVES: list[tuple[str, str]] = [
    # ── 细胞通讯（已接近，微调）
    ("functions/cci/data",                 "functions/cci/raw"),
    ("functions/cci/prepared",             "functions/cci/raw/prepared"),
    ("functions/cci/paper_information",    "functions/cci/paper"),
    ("functions/cci/reference",            "functions/cci/paper/reference"),
    ("functions/cci/Benchmarking-CCI",     "functions/cci/tools/Benchmarking-CCI"),

    # ── SVG
    ("derived/svg_expansion_assets_20260604_full50_sparkx_moran/simulation_data",
                                           "functions/svg/raw"),
    ("functions/svg/SVG_Benchmarking_data", "functions/svg/raw/archives"),
    ("functions/svg/her2st_prepared",       "functions/svg/raw/prepared"),
    ("functions/svg/paper_information",     "functions/svg/paper"),
    ("functions/svg/13059_2025_3731_MOESM2_ESM.xlsx",
                                            "functions/svg/baseline/13059_2025_3731_MOESM2_ESM.xlsx"),
    ("functions/svg/SVG_Benchmarking-main", "functions/svg/tools/SVG_Benchmarking-main"),
    ("functions/svg/SVG_14_TOOLS_INSTALL_GUIDE.md",
                                            "functions/svg/tools/INSTALL_GUIDE.md"),

    # ── 空间域 SDD（6 个数据集目录归入 raw/）
    ("functions/sdd/breast_cancer",         "functions/sdd/raw/breast_cancer"),
    ("functions/sdd/human_heart",           "functions/sdd/raw/human_heart"),
    ("functions/sdd/human_lymph_node",      "functions/sdd/raw/human_lymph_node"),
    ("functions/sdd/mouse_brain_anterior",  "functions/sdd/raw/mouse_brain_anterior"),
    ("functions/sdd/mouse_brain_coronal",   "functions/sdd/raw/mouse_brain_coronal"),
    ("functions/sdd/mouse_brain_posterior", "functions/sdd/raw/mouse_brain_posterior"),

    # ── 反卷积
    ("functions/deconv/data",                 "functions/deconv/raw/archives"),
    ("functions/deconv/seqfish_blind",        "functions/deconv/raw/seqfish_blind"),
    ("functions/deconv/seqfish_plus_prepared","functions/deconv/raw/seqfish_prepared"),
    ("functions/deconv/_seqfish_blind_build", "functions/deconv/raw/seqfish_source_txt"),
    ("functions/deconv/seqFISH_plus_source",  "functions/deconv/raw/seqfish_source"),
    ("functions/deconv/补充数据集",            "functions/deconv/raw/supplementary"),
    ("functions/deconv/SpatialBenchmarking",  "functions/deconv/raw/SpatialBenchmarking"),
    ("functions/deconv/STdeconv_benchmark-main",
                                              "functions/deconv/tools/STdeconv_benchmark-main"),
    ("functions/deconv/paper_information",    "functions/deconv/paper"),
    ("functions/deconv/41467_2023_37168_MOESM6_ESM.xlsx",
                                              "functions/deconv/baseline/41467_2023_37168_MOESM6_ESM.xlsx"),
    ("functions/deconv/DECONV_CLEAN_FINAL.md","functions/deconv/paper/DECONV_CLEAN_FINAL.md"),

    # ── 细胞类型注释
    ("functions/celltype/data",               "functions/celltype/raw"),
    ("functions/celltype/paper_information",  "functions/celltype/paper"),
    ("functions/celltype/STAMapper-main",     "functions/celltype/tools/STAMapper-main"),
    ("functions/celltype/CellType_Annotation_Metrics.xlsx",
                                              "functions/celltype/baseline/CellType_Annotation_Metrics.xlsx"),
    ("functions/celltype/CELLTYPE_ANNOTATION_FINAL.md",
                                              "functions/celltype/paper/CELLTYPE_ANNOTATION_FINAL.md"),

    # ── GRN
    ("functions/grn/runtime_resources",       "functions/grn/tools/runtime_resources"),
    ("functions/grn/test_inputs",             "functions/grn/raw/test_inputs"),
    ("functions/grn/source_archives",         "functions/grn/tools/source_archives"),
    ("functions/grn/docs",                    "functions/grn/paper"),
    ("functions/grn/GRN_FINAL_CLEAN.md",      "functions/grn/paper/GRN_FINAL_CLEAN.md"),

    # ── 通路富集 / QC（只有工具）
    ("functions/pathway/PATHWAY_FINAL_CLEAN.md", "functions/pathway/paper/PATHWAY_FINAL_CLEAN.md"),
    ("functions/qc/QC_FINAL_CLEAN.md",           "functions/qc/paper/QC_FINAL_CLEAN.md"),
]

# 需要删除的（空目录 / 病态嵌套）
DELETES = [
    "unpacked",
    ("benchmarks/benchmarkst/code/BenchmarkST/BenchmarkST-main/CCST/generated_data/151507/151508",
     "CCST 输出的病态嵌套链，真实内容在上一层 151507/"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    base = ROOT / "data"
    n_ok = n_skip = 0
    for src, dst in MOVES:
        s, d = base / src, base / dst
        if not s.exists():
            print(f"  跳过（源不存在） {src}")
            n_skip += 1
            continue
        if d.exists():
            print(f"  ✗ 目标已存在，跳过 {dst}")
            n_skip += 1
            continue
        size = "?"
        print(f"  {src}\n      -> {dst}")
        if a.apply:
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(s), str(d))
        n_ok += 1
    # 各功能补齐 4 个槽位（空的也建，结构一眼看全）
    for fn in ("cci", "svg", "sdd", "deconv", "celltype", "grn", "pathway", "qc"):
        for slot in ("raw", "baseline", "tools", "paper"):
            p = base / "functions" / fn / slot
            if not p.exists():
                print(f"  + 建槽位 functions/{fn}/{slot}")
                if a.apply:
                    p.mkdir(parents=True, exist_ok=True)
    print(f"\n  {'已执行' if a.apply else '干跑'}：移动 {n_ok} 项，跳过 {n_skip} 项")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
