#!/usr/bin/env python
"""SDD 基线数据集 → 本地原始文件 的权威对照表。

每条都显式写明映射依据，不用模糊匹配（模糊匹配曾把 27 个在盘数据集误报为缺失）。
依据等级：
  exact      文件名即数据集名
  loader     基准自己的加载代码写明读这个文件（st_loading_utils.py 等）
  content    与另一份已确认数据逐字节/逐矩阵相同
  name       命名约定可唯一推出（如 Slide-seqV2_MKD -> SlideV2_mouse_kidney_diabetes）
  eliminate  排除法推出（同组其余已确认），需留意
"""
from __future__ import annotations
import csv, glob
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
B = "data/benchmarks"
SD = f"{B}/sdmbench/data/old SDMBench dataset"
SN = f"{B}/sdmbench/data/new SDMBench dataset"
IS = f"{B}/istbench/data/iSTBench_dataset/Data"
NA = f"{B}/nar2025/data/NAR2025_Benchmark_dataset"
BS = f"{B}/benchmarkst/data/BenchmarkST_dataset"
SP = f"{BS}/Scripts and data for paper titled SPACEL characterizing spatial transcriptome architectures by deep-learning/data/data"

def g(pattern):
    hits = sorted(glob.glob(str(ROOT / pattern), recursive=True))
    return str(Path(hits[0]).relative_to(ROOT)) if hits else ""

M = []
def add(bench, ds, pattern, basis, note=""):
    path = g(pattern) if pattern else ""
    M.append({"benchmark": bench, "dataset_id": ds, "local_path": path,
              "present": "yes" if path else "NO", "basis": basis, "note": note})

DL = ["151507","151508","151509","151510","151669","151670","151671","151672","151673","151674","151675","151676"]

# ── SDMBench (40)
for s in DL: add("SDMBench", s, f"{SN}/10x visium datasets/{s}.h5ad", "exact")
for s in ("20180417_BZ5_control","20180419_BZ9_control","20180424_BZ14_control"):
    add("SDMBench", s, f"{SN}/**/{s}.h5ad", "exact")
for s in ("E10.5_E1S1","E10.5_E1S2","E10.5_E1S3","E10.5_E2S1","E9.5_E1S1","E9.5_E2S1","E9.5_E2S2","E9.5_E2S3","E9.5_E2S4"):
    add("SDMBench", f"{s}.MOSTA", f"{SD}/**/{s}.MOSTA.h5ad", "exact",
        "完整（BenchmarkST 另一份同名文件在源包里截断，勿用）")
for s in ("0.04","0.09","0.14","0.19","0.24"): add("SDMBench", f"MERFISH_{s}", f"{SN}/**/MERFISH_{s}.h5ad", "exact")
add("SDMBench", "STARmap_20180505_BY3_1k", f"{SN}/**/STARmap_BY3_1k.h5ad", "name")
for s in ("1","2","3"): add("SDMBench", f"Slice_{s}", f"{SN}/**/Slice_{s}_removed.h5ad", "name")
for s in range(5): add("SDMBench", f"global_z{s}", f"{SN}/SMI datasets/global_z{s}.h5ad", "exact")
add("SDMBench", "osmfish", f"{SN}/**/osmfish_remove_excluded.h5ad", "name")
add("SDMBench", "mouse_VISp", "", "—", "SDMBench 下载包内无此数据集；全盘仅有 celltype 的 scRNA 参考 VISP_ss2，非空间数据")

# ── iSTBench (18) 多切片数据集，按目录
for ds, sub in (("DLPFC_sample1","DLPFC_sample1"),("DLPFC_sample2","DLPFC_sample2"),("DLPFC_sample3","DLPFC_sample3"),
                ("BaristaSeq","BaristaSeq"),("MERFISH","MERFISH"),("Mouse","Mouse"),("STARMap","STARMap")):
    add("iSTBench", ds, f"{IS}/{sub}/**/*.h5ad", "exact", "多切片目录")
for s in range(2,13): add("iSTBench", f"MERFISH_Brain_S{s}", f"{IS}/MERFISH_Brain_S{s}/**/*.h5ad", "exact", "多切片目录")

# ── NAR2025 (30 个真实数据集；另 6 行是按平台汇总的均值，不对应文件)
for s in DL:
    note = ""
    if s in ("151670","151672"):
        note = "NAR2025 自己这份缺表达矩阵，仅 metadata+spatial；同片完整副本见 SDMBench/iSTBench/BenchmarkST"
    add("NAR2025", s, f"{NA}/10X Visium/10X Visium/DLPFC/{s}/*filtered_feature_bc_matrix.h5", "exact", note)
add("NAR2025", "10X_BC", f"{NA}/10X Visium/10X Visium/Breast_cancer/*.h5", "name")
add("NAR2025", "10X_MB", f"{NA}/10X Visium/10X Visium/Mouse_brain/*.h5ad", "name")
add("NAR2025", "STARmap_AD", f"{NA}/STARmap/**/STARmap_AD.h5ad", "exact")
add("NAR2025", "STARmap_BZ5", f"{NA}/STARmap/**/STARmap_BZ5.h5ad", "exact")
add("NAR2025", "STARmap_MVC", f"{NA}/STARmap/**/STARmap_1207_1020.h5ad", "content",
    "与 BenchmarkST mVC(STARmap_20180505_BY3_1k) 基因表与表达矩阵完全相同")
add("NAR2025", "STARmap_MPC", f"{NA}/STARmap/**/STARmap_cortex.h5ad", "eliminate",
    "同组 AD/BZ5/MVC 已确认，余下一个；1549 细胞 K=12")
add("NAR2025", "ST_Hip_1", f"{NA}/Spatial Transcript/**/*ip*1*.h5ad", "name")
add("NAR2025", "ST_Hip_2", f"{NA}/Spatial Transcript/**/*ip*2*.h5ad", "name")
add("NAR2025", "ST_PDAC_A", f"{NA}/Spatial Transcript/**/ST_PDAC_A.h5ad", "exact", "真值列名为 'Ground Truth'（带空格）")
add("NAR2025", "SeqFish_embro_1", f"{NA}/SeqFish/**/SeqFish_big.h5ad", "eliminate",
    "两个胚胎 big(19416,K=22)/small(11026,K=24)，1↔2 对应未能从内容确定")
add("NAR2025", "SeqFish_embro_2", f"{NA}/SeqFish/**/SeqFish_small.h5ad", "eliminate", "同上")
add("NAR2025", "SeqFish_plus_cortex", f"{NA}/SeqFish/**/SeqFish_plus_cortex_louvain.h5ad", "name")
add("NAR2025", "Slide-seqV2_MKD", f"{NA}/Slide-seqV2/**/SlideV2_mouse_kidney_diabetes.h5ad", "name")
add("NAR2025", "Slide-seqV2_MKN", f"{NA}/Slide-seqV2/**/SlideV2_mouse_kidney_normal.h5ad", "name")
add("NAR2025", "Slide-seqV2_embryo", f"{NA}/Slide-seqV2/**/SlideV2_mouse_embryo_E8.5.h5ad", "name")
add("NAR2025", "Stereo_AB", f"{NA}/**/Stereo_AB.h5ad", "exact")
add("NAR2025", "Stereo_DPI", f"{NA}/**/Stereo_DPI.h5ad", "exact")
add("NAR2025", "Stereo_MB", f"{NA}/**/Stereo_mouse_brain.h5ad", "name")

# ── BenchmarkST (35)
for s in DL: add("BenchmarkST", f"DLPFC{s}", f"{BS}/DLPFC dataset*/DLPFC12/**/{s}/*filtered_feature_bc_matrix.h5", "loader",
                 "load_DLPFC：h5 + gt/tissue_positions_list_GTs.txt")
for s in ("A1","B1","C1","D1","E1","F1","G2","H1"):
    add("BenchmarkST", f"Her2tumor{s}", f"{BS}/HER2*/Her2_tumor/**/ST-cnts/{s}.tsv*", "loader", "load_her2_tumor：tsv + spotfiles + pat 标注")
add("BenchmarkST", "BCsection1", f"{BS}/Human Breast Cancer*/BC/**/section1/section1_filtered_feature_bc_matrix.h5", "loader", "load_BC")
add("BenchmarkST", "section1", f"{BS}/Human Breast Cancer*/BC/**/section1/section1_filtered_feature_bc_matrix.h5", "eliminate",
    "与 BCsection1 同一 load_BC(section1)；两套结果文件用了不同的数据集名")
add("BenchmarkST", "HBRC1", f"{SP}/visium_human_breast_cancer/human_bc_spatial_1142243F.h5ad", "loader",
    "load_spacelhBC；真值列 Classification(6 类)。注意：加载器取 obs['spatial_domain']，本文件无此列")
for s in ("0.04","0.09","0.14","0.19","0.24","0.29"):
    add("BenchmarkST", f"mHypothalamus-{s}", f"{BS}/Mouse Hypothalamus*/mHypothalamus/**/merfish_expression.csv", "loader",
        "load_mHypothalamus：同一 csv 按 Bregma 切片")
for s in ("20180417_BZ5_control","20180419_BZ9_control","20180424_BZ14_control"):
    add("BenchmarkST", f"mPFC{s}", f"{BS}/Mouse Prefrontal*/**/starmap_mpfc_starmap_cnts.xlsx", "loader",
        f"load_mPFC：xlsx 工作表 {s}")
add("BenchmarkST", "mVC", f"{BS}/Mouse Visual Cortex*/**/STARmap_20180505_BY3_1k.h5ad", "loader", "load_mVC")
add("BenchmarkST", "mABC", f"{BS}/Mouse Brain Section 2*/mMAMP/**/MA/MA_filtered_feature_bc_matrix.h5", "loader",
    "load_mMAMP(section_id='MA')：h5 + gt/tissue_positions_list_GTs.txt")
add("BenchmarkST", "mABMA", f"{BS}/Mouse Brain Section 2*/mMAMP/**/MA/MA_filtered_feature_bc_matrix.h5", "loader", "同 mABC")

out = ROOT / "data/targets/sdd_dataset_manifest.csv"
with out.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(M[0])); w.writeheader(); w.writerows(M)

from collections import Counter
print(f"  写入 {out.relative_to(ROOT)}  共 {len(M)} 条")
for b in ("SDMBench","iSTBench","NAR2025","BenchmarkST"):
    rows=[m for m in M if m["benchmark"]==b]
    ok=sum(1 for m in rows if m["present"]=="yes")
    print(f"  {b:<12} {ok:>2}/{len(rows):<2}  依据 {dict(Counter(m['basis'] for m in rows))}")
miss=[m for m in M if m["present"]=="NO"]
print(f"\n  缺失 {len(miss)} 条:")
for m in miss: print(f"    ✗ {m['benchmark']:<12} {m['dataset_id']:<24} {m['note'][:70]}")
