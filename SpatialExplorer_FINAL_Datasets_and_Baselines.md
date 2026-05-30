# SpatialExplorer — 三平台数据集 & Baseline 排行榜 (FINAL)

> **本文档是 SpatialExplorer 项目唯一权威数据集与 baseline 对比文档**
>
> - 整理时间: 2026-05-28
> - 数据源: 4 篇主 PDF + 11 个 SI 文件 + Salas GitHub repo + 实测数据集文件
> - 状态: ✅ Leakage-free (paper_self_report 已剔除) + ✅ 全部数字经 PDF/SI 视觉核对 + ✅ 数据集 spot/cell 数量实测验证
> - 配套 docx: `SpatialExplorer_Baseline_Leaderboards_FINAL.docx`
>
> **作废文件**: 之前的 `FINAL_DATASETS_AND_BASELINES.md` 和 v1-v4 docx 已全部删除

---

## 📋 目录

- [0. 数据集 Master 表](#0-数据集-master-表)
- [0.1 SI 文件 inventory](#01-si-文件-inventory--全部验证)
- [0.2 数据集 × Paper 配对](#02-数据集--paper-配对核对表)
- [1. Visium / DLPFC 12 slices](#1-平台-1--visium--dlpfc-12-slices)
- [2. Xenium / V1 Mouse Brain MultiSection 1/2/3](#2-平台-2--xenium--v1-mouse-brain-multisection-123)
- [3. Stereo-seq / MOSTA Embryo E11.5 + E12.5](#3-平台-3--stereo-seq--mosta-embryo-e115--e125)
- [4. Agent 目标线](#4-agent-目标线)
- [5. 仍存在的不确定项](#5-仍存在的不确定项无法再消除)
- [6. 你不需要再下载任何文件](#6-你不需要再下载任何文件)
- [7. Agent 历史结果](#7-agent-历史结果--项目状态)

---

## 0. 数据集 Master 表

**整个 SpatialExplorer benchmark 一共 3 平台 × 6 数据集系列 × 17 切片，总 ~556k 单位**。

| Platform | Dataset (file) | Slices | Spots/cells × Genes | GT + SI 核对 |
|---|---|:---:|---|---|
| **Visium** | DLPFC 12 slices (LIBD HumanPilot) | **12** | 47,329 spots × 33,538 genes | GT: `layer_guess_reordered` (L1-L6+WM); ✅ iMeta SI S1 + NAR SI S1 + Hu MOESM1 S1 三表 spot/gene 完全一致 |
| **Xenium** | V1 Mouse Brain MultiSection 1 | **1** | **162,033** cells × 248 genes | GT: Allen Brain Atlas P56; ✅ Salas Supp Table 1 (162033) + cells.csv.gz 162033 行 |
| **Xenium** | V1 Mouse Brain MultiSection 2 | **1** | **154,654** cells × 248 genes | GT: 同上; ✅ Salas Supp Table 1 (154654) + cells.csv.gz 154654 行 |
| **Xenium** | V1 Mouse Brain MultiSection 3 | **1** | **158,047** cells × 248 genes | GT: 同上; ✅ Salas Supp Table 1 (158047) + cells.csv.gz 158047 行 |
| **Stereo-seq** | MOSTA Embryo E11.5_E1S1 | **1** | **30,124** bins × 26,854 genes | GT: `adata.obs['annotation']` = **19 organs**; ✅ scanpy 读取 + Hu MOESM1 S1 'MOSTA Embryo' 一致 |
| **Stereo-seq** | MOSTA Embryo E12.5_E1S1 | **1** | **51,365** bins × 27,810 genes | GT: `adata.obs['annotation']` = **23 organs**; ✅ scanpy 读取 + Hu MOESM1 S1 23 organ 列表一致 |
| **总计** | **3 平台 × 6 数据集** | **17** | **~556k 单位** | **3 独立 GT 源** |

### 数据集物理位置 (WSL 路径)

```
data/datasets/
├── visium/dlpfc_cohort/                                # 12 slices, ~已有
│   ├── 151507/151507_filtered_feature_bc_matrix.h5
│   ├── ...
│   └── 151676/151676_filtered_feature_bc_matrix.h5
├── xenium/
│   ├── mouse_brain_section_1/Xenium_V1_FF_Mouse_Brain_MultiSection_1_outs.zip   # 15 GB
│   ├── mouse_brain_section_2/Xenium_V1_FF_Mouse_Brain_MultiSection_2_outs.zip   # 15 GB
│   └── mouse_brain_section_3/Xenium_V1_FF_Mouse_Brain_MultiSection_3_outs.zip   # 14 GB
└── stereo_seq/
    ├── mosta_e11.5/E11.5_E1S1.MOSTA.h5ad                                        # 1.7 GB
    └── mosta_e12.5/E12.5_E1S1.MOSTA.h5ad                                        # 2.6 GB
```

### DLPFC 12 切片精确 spot count (3 paper SI 完全一致)

| Slice | Spots | K | Sample group |
|---|---:|:---:|:---|
| 151507 | 4,221 | 7 | Sample-1 |
| 151508 | 4,381 | 7 | Sample-1 |
| 151509 | 4,788 | 7 | Sample-1 |
| 151510 | 4,595 | 7 | Sample-1 |
| 151669 | 3,636 | **5** | Sample-2 |
| 151670 | 3,484 | **5** | Sample-2 |
| 151671 | 4,093 | **5** | Sample-2 |
| 151672 | 3,888 | **5** | Sample-2 |
| 151673 | 3,611 | 7 | Sample-3 |
| 151674 | 3,635 | 7 | Sample-3 |
| 151675 | 3,566 | 7 | Sample-3 |
| 151676 | 3,431 | 7 | Sample-3 |
| **TOTAL** | **47,329** | — | 3 samples |

---

## 0.1 SI 文件 inventory — 全部验证

`docs/papers/benchmark/supplementary/` 下:

| SI 文件 | Paper | 状态 | 含什么 |
|---|---|:---:|---|
| `iMeta20250002-tables_v7.xlsx` | Chen2025 iMeta | ✅ | S1=386 数据集; S2=top-5 推荐 per scenario |
| `iMeta2025-figures_v7.docx` | Chen2025 iMeta | ✅ | 完整 figures (Table 1 主 PDF 已视觉验证) |
| `NAR2025_SI/Supplementary Tables.xlsx` | Kang2025 NAR | ✅ | Table S1=30 datasets, S2-S5=模拟+方法+参数 |
| `NAR2025_SI/Supplementary Figures.pdf` | Kang2025 NAR | ✅ | Fig S11 Stereo-seq 14 方法 × 3 dataset 完整 heatmap |
| `Salas2025_NM_SuppTable1_datasets.xlsx` | Salas2025 NM | ✅ | 25 Xenium 数据集; 确认 ms_brain_multisection1/2/3 = 162033/154654/158047 cells |
| `Xenium_benchmarking-main.zip` | Salas2025 GitHub | ✅ | 完整 code; figures/7.spatial_architecture/domains/ ALL_*_ROI2.pdf (rank-mean, **NOT raw ARI**) |
| `Salas_Fig5h_source/` | Salas2025 提取 | ✅ | ARI/NMI/VI/FMI rank heatmap PDFs |
| `Hu2024_GB_AdditionalFile1.xlsx` | Hu2024 GB | ✅ (正确) | Table S1=8 数据集描述; S2=16 方法参数 |
| `Hu2024_GB_AdditionalFile2.pdf` | Hu2024 GB | ✅ (正确) | Supp Figs S1-S20; **S2=11 DLPFC boxplot**, **S3=Embryo E12.5 boxplot**, S19=integration heatmap |
| `Hu2024_GB_AdditionalFile3.docx` | Hu2024 GB | ✅ (正确) | Review history (无数值) |
| `_WRONG_PAPER_READv2_*` | (READv2 古基因组学) | ❌ 错误 | 不是 Hu2024 GB，已标记弃用 |

`docs/papers/benchmark/` 下 4 个主 PDF (Kang/Hu/Chen/Salas) — 已有。

---

## 0.2 数据集 × Paper 配对核对表

| Source Paper | Paper 用的 dataset | 对齐度 | SI 验证细节 |
|---|---|:---:|---|
| **NAR2025 Table S1** | DLPFC 12 slices (10X_151507-151676) | ✅ **100% 对齐** | iMeta SI S1 + NAR SI S1 spot 数完全一致 (4221/4381/.../3431) |
| **Hu2024 GB Dataset 1 (MOESM1 S1)** | DLPFC 12 slices (Maynard 2021) | ✅ **100% 对齐** | Hu MOESM1 S1 行 1 = 'Human DLPFC' 12 slices |
| **iMeta Brain (= 10× Visium row)** | Brain visium 合并 (DLPFC×12 + Cerebellum + Mouse Brain etc) | ✅ **大部分对齐** | iMeta Table 1 page 13 Brain row 和 10× Visium row **数字完全相同** |
| **Salas2025 Fig 5h** | 1 mouse brain section (replicate 1 = ms_brain_multisection1) | 🟡 **大概率对齐** | Salas Supp Table 1 含 ms_brain_multisection1 (162033 cells), repo 暗示 rep1=MS1 |
| **iMeta Xenium row** | mouse brain 1 + human breast 2 共 3 slices | 🟡 **部分对齐** | iMeta SI S1 行 383-385: MS1 + Breast Rep1 + Breast Rep2 |
| **Hu2024 GB Dataset 6 (MOESM1 S1)** | MOSTA Embryo E11.5 + E12.5 | ✅ **100% 同源** | Hu MOESM1 S1 23 organs 列表 = 我们 h5ad 完全一致 |
| **NAR2025 Stereo-seq row** | Stereo_AB + Stereo_DPI (axolotl) + Stereo_MB (mouse brain SS200000135TL_D1) | ❌ **不对齐** | NAR SI S1 行 19-21: **不含 MOSTA Embryo** |
| **iMeta Stereo-seq row** | Olfactory Bulb S1+S2 + Hemi-Brain Data_Whole+Cell_Bin + MOSAT E16.5 cell_bin (5 slices) | ❌ **不对齐** | iMeta SI S1 行 291-295: 含 MOSAT E16.5 cell-bin (非 E11.5/E12.5 bin50) |

**图例**：
- ✅ 绿色 = 数据集 1:1 对齐，paper 数字可直接做对比基准
- 🟡 黄色 = 数据集部分对齐 (row 含其他数据 / 切片身份不明)，间接参考
- ❌ 红色 = 数据集不对齐，paper 数字不能直接对比

---

## 1. 平台 1 — Visium / DLPFC 12 slices

### 1.0 数据集事实

- **名称**: DLPFC LIBD HumanPilot Cohort (Maynard et al. Nat Neurosci 2021)
- **切片**: 12 (151507-510, 669-672, 673-676)
- **总 spots**: 47,329
- **Gene panel**: 33,538 (3 paper SI 完全一致)
- **GT**: `layer_guess_reordered` (L1-L6+WM; Sample-2 group 仅 L3-L6+WM = 5 类)
- **路径**: `data/datasets/visium/dlpfc_cohort/<sid>/<sid>_filtered_feature_bc_matrix.h5`
- **run_agent.py key**: `dlpfc_151507` ... `dlpfc_151676` (12 个); `dlpfc` = `dlpfc_151673` 别名
- **配对 paper**: ✅ NAR2025 + ✅ Hu2024 GB + ✅ iMeta2025 — 三篇都用同一 cohort

---

### 1.1 ⭐ NEW: Hu DLPFC per-slice top method (12 切片精确排名)

**源**: Hu MOESM2 Fig S2 (11 slice boxplot) + 主文 Fig 2g (151673) + Fig 2a heatmap 视觉读取

| Slice | K | **Top method** | ARI ≈ | Source |
|---|:---:|---|:---:|---|
| 151507 | 7 | **SpatialPCA** | ~0.50 | Hu SI Fig S2 |
| 151508 | 7 | **STAGATE** | ~0.51 | Hu SI Fig S2 |
| 151509 | 7 | **ADEPT** | ~0.55 | Hu SI Fig S2 |
| 151510 | 7 | **PRECAST** | ~0.55 | Hu SI Fig S2 |
| 151669 | 5 | **GraphST** | ~0.55 | Hu SI Fig S2 |
| 151670 | 5 | **GraphST** | ~0.50 | Hu SI Fig S2 |
| 151671 | 5 | **GraphST** | ~0.62 | Hu SI Fig S2 |
| 151672 | 5 | **GraphST** | ~0.63 | Hu SI Fig S2 |
| **151673** | 7 | **GraphST** | **~0.64** | **Hu 主文 Fig 2g + 2a heatmap (NAR2025 0.633 一致)** |
| 151674 | 7 | **GraphST** | ~0.55 | Hu SI Fig S2 |
| 151675 | 7 | **GraphST** | ~0.62 | Hu SI Fig S2 |
| 151676 | 7 | **SpatialPCA** | ~0.65 | Hu SI Fig S2 |

**结论**: GraphST 在 **8/12 切片**上 #1 → ✅ 验证 Hu 正文 "GraphST led DLPFC and MB2SA"

---

### 1.2 NAR2025 DLPFC 12-slice mean ARI ⭐ 精确数字

**源**: NAR2025 §Generalizability 正文 + Fig 3D heatmap

| Method | 12-slice mean ARI | Rank | 视觉核对 |
|---|:---:|:---:|---|
| **GraphST** | **0.552** | **1** | Fig 3D heatmap 12 列均值 ≈ 0.545; 正文 0.552 (page 10) |
| **STAGATE** | **0.515** | **2** | Fig 3D heatmap 12 列均值 ≈ 0.513; 正文 0.515 |
| **CCST** | **0.481** | **3** | Fig 3D heatmap 12 列均值 ≈ 0.483; 正文 0.481 |
| SpaGCN | 0.44 | (median) | Fig 2E boxplot 视觉 |
| SpaGCN+ | 0.39 | (median) | 加 H&E 反而拖累 |

> ✓ 我手算 Fig 3D heatmap 12 列均值与正文误差 < 0.01

---

### 1.3 NAR2025 DLPFC 151673 完整 19 方法

**源**: NAR2025 Fig 2A bar chart (主 PDF page 8) 视觉读取

| Rank | Method | ARI | Method group |
|:---:|---|:---:|---|
| **1** | **GraphST** | **0.63** | GE+XY |
| **2** | **STAGATE** | **0.59** | GE+XY |
| **3** | **DeepST** | **0.57** | GE+H&E+XY |
| 4 | BayesSpace | 0.55 | GE+XY |
| 5 | SEDR | 0.52 | GE+XY |
| 6 | STMGCN | 0.51 | GE+XY |
| 7 | ConST | 0.47 | GE+XY |
| 8 | SpaGCN+ | 0.46 | GE+H&E+XY |
| 9 | Seurat | 0.43 | GE |
| 10 | Spatial-MGCN | 0.42 | GE+XY |
| 11 | SpaGCN | 0.38 | GE+XY |
| 12 | CCST | 0.38 | GE+XY |
| 13 | SCGDL | 0.37 | GE+XY |
| 14 | stLearn | 0.37 | GE+H&E+XY |
| 15 | SpaceFlow | 0.34 | GE+XY |
| 16 | Louvain | 0.21 | GE |
| 17 | Leiden | 0.21 | GE |
| 18 | SpaCell | 0.15 | GE+H&E |
| 19 | Muse | 0.14 | GE+H&E |

---

### 1.4 Hu2024 GB DLPFC 12-slice mean (Fig 2a heatmap 手算)

> ⚠️ **Hu2024 GB SI 不含 raw ARI CSV** — 数字来自 Fig 2a heatmap 视觉手算 + 正文文本叙述 (精度 ±0.02)

| Rank | Method | 12-slice mean ARI | Notes |
|:---:|---|:---:|---|
| **1** | **GraphST** | **~0.55** | 正文 "GraphST led DLPFC"; 8/12 slice #1 |
| **2** | **ADEPT** | **~0.51** | 其余 datasets 2nd 常驻 |
| **3** | **STAGATE** | **~0.49** | 151508 上 #1 |
| 4 | BASS | ~0.47 | BASS 在 4/8 datasets best (但 DLPFC 不在) |
| 5 | BANKSY | ~0.46 | 其余 datasets 3rd 常驻 |
| 6 | SpatialPCA | ~0.46 | 151507/151676 上 #1 |
| 7 | PRECAST | ~0.43 | 151510 上 #1 |

---

### 1.5 iMeta2025 Brain Organ / 10× Visium row (14 方法)

> 💡 **iMeta Table 1 'Brain' row 和 '10× Visium' row 数字完全相同** — 因为 iMeta brain 数据集全是 10× Visium 平台 (SI 已确认)

**源**: Chen2025 iMeta Table 1 page 13 + SI Table S1

| Rank | Method | ARI | NMI |
|:---:|---|:---:|:---:|
| **1** | **STAGATE** | **0.498** | 0.671 |
| **2** | **Banksy** | **0.489** | 0.655 |
| **3** | **SEDR** | **0.485** | 0.679 |
| 4 | GraphST | 0.483 | 0.661 |
| 5 | DeepST | 0.476 | 0.637 |
| 6 | BASS | 0.474 | 0.655 |
| 7 | PRECAST | 0.452 | 0.606 |
| 8 | CCST | 0.443 | 0.611 |
| 9 | SpaceFlow | 0.440 | 0.622 |
| 10 | CellCharter | 0.425 | 0.593 |
| 11 | SpatialMGCN | 0.423 | 0.603 |
| 12 | BayesSpace | 0.386 | 0.608 |
| 13 | SpaGCN | 0.377 | 0.556 |
| 14 | stLearn | 0.306 | 0.500 |

---

### 1.6 iMeta2025 10× Visium Replicates (multi-section integration)

**源**: Chen2025 iMeta Table 1 page 14, 'Replicates' row

| Rank | Method | ARI | NMI |
|:---:|---|:---:|:---:|
| **1** | **DeepST** | **0.616** | 0.731 |
| **2** | **SEDR** | **0.599** | 0.697 |
| **3** | **STAGATE** | **0.595** | 0.674 |
| 4 | Banksy | 0.577 | 0.714 |
| 5 | GraphST | 0.576 | 0.686 |
| 6 | BASS | 0.532 | 0.668 |
| 7 | CCST | 0.516 | 0.645 |
| 8 | BayesSpace | 0.509 | 0.630 |
| 9 | CellCharter | 0.462 | 0.606 |
| 10 | SpaceFlow | 0.462 | 0.601 |
| 11 | SpatialMGCN | 0.419 | 0.551 |
| 12 | SpaGCN | 0.416 | 0.524 |
| 13 | PRECAST | 0.314 | 0.425 |
| 14 | stLearn | 0.222 | 0.355 |

---

## 2. 平台 2 — Xenium / V1 Mouse Brain MultiSection 1/2/3

### 2.0 数据集事实

- **名称**: 10x Genomics Xenium V1 Fresh-Frozen Mouse Brain MultiSection
- **切片**: 3 (MS1/2/3); 每 ~143-162k cells × 248 genes
- **GT**: Allen Brain Atlas P56 mouse coronal manual annotation
- **路径**: `data/datasets/xenium/mouse_brain_section_<N>/Xenium_V1_FF_Mouse_Brain_MultiSection_<N>_outs.zip`
- **run_agent.py key**: 待注册 `xenium_v1_mouse_brain_section_1/2/3`
- **配对 paper**: 🟡 Salas2025 (replicate 1 ≈ MS1) + 🟡 iMeta Xenium row (含 breast)

| File | Cells (实测 = SI) | Genes | Source verified |
|---|---:|---:|---|
| MS1 | **162,033** | 248 | Salas SuppTable1 (162033) + cells.csv.gz 162033 行 ✓ |
| MS2 | **154,654** | 248 | Salas SuppTable1 (154654) + cells.csv.gz 154654 行 ✓ |
| MS3 | **158,047** | 248 | Salas SuppTable1 (158047) + cells.csv.gz 158047 行 ✓ |

---

### 2.1 Salas2025 NM Fig 5h (7 方法 ranked)

> ⚠️ **Salas Fig 5h 显示的是 ranked performance (1-7 scale, 非原始 ARI)**。
> Source data Excel **公开版本不存在** — Salas GitHub repo 只发布 rank-mean PDF。

**源**: Salas2025 NM Fig 5h (主 PDF page 8) + GitHub repo `figures/7.spatial_architecture/domains/`

| Rank | Method | Notes (Fig 5h + GitHub repo 视觉) |
|:---:|---|---|
| **1** | **Binning-based** (= GGSIGNAL) | Fig 5h Top-3 medal; ranked heatmap 最暗 (rank-mean ~1.0); 简单像素 binning |
| **2** | **BANKSY** | Fig 5h Top-3 medal; rank-mean 1.2-1.5; k-NN 邻域 |
| **3** | **Neighbor-based** (= NEIGHBORS) | Fig 5h Top-3 medal; rank-mean 1.3-1.8 |
| 4 | SPACEL | Rank 4 |
| 5 | STAGATE | Rank 5 |
| 6 | SpaGCN | Rank 6 |
| 7 | deepST | Rank 7 (末位) |

**评估**: 4 metrics 综合 (ARI + VI + NMI + FMI), 4 domain 数 (6/9/17/49 主文 / 5/6/10/16 ROI2)

---

### 2.2 iMeta2025 Xenium row (3 slice 合并)

> 💡 iMeta Xenium row = mouse brain Xenium 1 slice (= MS1 同源, 162033 cells) + Human Breast Cancer Rep1 (159226) + Rep2 (115275) **合并平均**。**不是 MS1 单独的数字**。

**源**: Chen2025 iMeta Table 1 page 14 + SI S1 行 383-385

| Rank | Method | ARI | NMI |
|:---:|---|:---:|:---:|
| **1** | **BASS** | **0.477** | 0.632 |
| **2** | **Banksy** | **0.415** | 0.633 |
| **3** | **stLearn** | **0.388** | 0.591 |
| 4 | DeepST | 0.352 | 0.540 |
| 5 | SEDR | 0.334 | 0.578 |
| 6 | SpatialMGCN | 0.319 | 0.585 |
| 7 | SpaGCN | 0.311 | 0.548 |
| 8 | PRECAST | 0.269 | 0.532 |
| 9 | GraphST | 0.230 | 0.312 |
| 10 | STAGATE | 0.210 | 0.428 |
| 11 | CCST | 0.200 | 0.375 |
| 12 | CellCharter | 0.186 | 0.449 |
| 13 | SpaceFlow | 0.185 | 0.384 |
| — | BayesSpace | N/A | N/A |

**注意**: BayesSpace 在 Xenium 不适用 (单细胞分辨率超出 spot 假设)。

---

## 3. 平台 3 — Stereo-seq / MOSTA Embryo E11.5 + E12.5

### 3.0 数据集事实

- **名称**: MOSTA (Chen 2022 Cell) - Mouse Organogenesis Spatiotemporal Transcriptomic Atlas
- **路径**: `data/datasets/stereo_seq/mosta_e11.5/E11.5_E1S1.MOSTA.h5ad` + `mosta_e12.5/E12.5_E1S1.MOSTA.h5ad`
- **run_agent.py key**: 待注册 `mosta_e11.5` + `mosta_e12.5`

| File | Bins | Genes | Organs (GT) |
|---|---:|---:|:---:|
| E11.5 | **30,124** | 26,854 | 19 |
| E12.5 | **51,365** | 27,810 | 23 |

**E11.5 organs (19)**: Blood vessel, Brain, Branchial arch, Cavity, Connective tissue, Dermomyotome, Dorsal root ganglion, GI tract, Head mesenchyme, Heart, Inner ear, Jaw and tooth, Liver, Lung primordium, Meninges, Sclerotome, Spinal cord, Surface ectoderm, Urogenital ridge

**E12.5 organs (23)**: 含 Cartilage primordium, Choroid plexus, Epidermis, Kidney, Mesentery, Mesothelium, Mucosal epithelium, Muscle, Ovary, Pancreas, Sympathetic nerve 等

**唯一同源对齐 paper**: ✅ **Hu2024 GB Dataset 6** (URL = `db.cngb.org/stomics/mosta/resource/`, 100% 同源)
- ❌ NAR2025 Stereo-seq 用 axolotl×2 + mouse_brain SS200000135TL_D1
- ❌ iMeta Stereo-seq row 用 olfactory bulb + hemi-brain + MOSAT E16.5 cell-bin (非 E11.5/E12.5)

---

### 3.1 ⭐ Hu Embryo E11.5 (Fig 2k boxplot)

**源**: Hu 主文 Fig 2k boxplot (page 11) 视觉读取

| Rank | Method | ARI ≈ | Notes |
|:---:|---|:---:|---|
| **1** | **STAGATE** | **~0.42** | Top median + 高 whisker |
| **2** | **SpatialPCA** | **~0.40** | |
| **3** | **ADEPT** | **~0.40** | |
| 4 | BANKSY | ~0.38 | |
| 5 | PRECAST | ~0.35 | |
| 6 | SEDR | ~0.30 | |
| 7 | BASS | ~0.28 | |
| — | GraphST | N/A | 内存不足 (text confirmed) |
| — | CCST | N/A | 内存不足 |
| — | DeepST | N/A | 内存不足 |

---

### 3.2 ⭐ Hu Embryo E12.5 (Fig S3 boxplot) — v4 关键修正

**源**: Hu MOESM2 Fig S3 boxplot (page 6 of SI) 视觉读取

| Rank | Method | ARI ≈ | Notes |
|:---:|---|:---:|---|
| **1** | **STAGATE** | **~0.42** | Top median, 远超 #2 |
| **2** | **PRECAST** | **~0.27** | |
| **3** | **BASS** | **~0.24** | |
| 4 | SpaceFlow | ~0.21 | |
| 5 | BANKSY | ~0.21 | |
| 6 | SpatialPCA | ~0.18 | |
| 7 | DR.SC | ~0.13 | |
| 8 | BayesSpace | ~0.10 | |
| — | GraphST / CCST / DeepST | N/A | 内存不足 |
| — | **ADEPT / SpaGCN / SEDR / conST / ConGI** | **N/A** | **E12.5 slice 太大 (51365 bins), 这 5 个方法在 E12.5 上 N/A** (E11.5 上可跑) |

---

### 3.3 ⭐ E11.5 vs E12.5 方法稳定性对比 (重要洞察)

| Method | E11.5 ARI | E12.5 ARI | 趋势 |
|---|:---:|:---:|---|
| **STAGATE** | ~0.42 | ~0.42 | ✅ 双切片一致, 最稳 |
| **PRECAST** | ~0.35 (#5) | ~0.27 (#2) | 🟡 相对稳定 |
| **BANKSY** | ~0.38 (#4) | ~0.21 (#5) | ⚠️ 大切片掉一半 |
| **SpatialPCA** | ~0.40 (#2) | ~0.18 (#6) | ⚠️ 大切片掉一半多 |
| BASS | ~0.28 | ~0.24 | 🟡 略掉 |
| **ADEPT / SpaGCN / SEDR / conST** | 可跑 | **N/A** | ❌ 大切片完全失败 |
| GraphST / CCST / DeepST | N/A | N/A | ❌ 双切片均失败 |

---

### 3.4 NAR2025 Stereo-seq (axolotl + mouse brain, NOT MOSTA Embryo)

**源**: NAR2025 Supplementary Figures.pdf 页 11 (Supp Fig S11) 视觉读取完整

> ⚠️ NAR2025 Stereo-seq 数据集 = Stereo_AB (axolotl) + Stereo_DPI (axolotl) + Stereo_MB (mouse brain SS200000135TL_D1)。**不含 MOSTA Embryo**。仅作平台参考。

| Rank | Method | Stereo_MB | Stereo_AB | Stereo_DPI | **Average ARI** |
|:---:|---|:---:|:---:|:---:|:---:|
| **1** | **SpaGCN** | 0.51 | 0.49 | 0.38 | **0.46** |
| **2** | **Leiden** | 0.56 | 0.46 | 0.35 | **0.46** |
| **3** | **GraphST** | 0.52 | 0.47 | 0.37 | **0.46** |
| 4 | Louvain | 0.54 | 0.45 | 0.35 | 0.45 |
| 5 | BayesSpace | 0.49 | 0.45 | 0.39 | 0.44 |
| 6 | SpaceFlow | 0.51 | 0.39 | 0.36 | 0.42 |
| 7 | SEDR | 0.38 | 0.46 | 0.38 | 0.41 |
| 8 | Seurat | 0.49 | 0.49 | 0.22 | 0.40 |
| 9 | STAGATE | 0.32 | 0.47 | 0.38 | 0.39 |
| 10 | Spatial-MGCN | 0.46 | 0.42 | 0.16 | 0.35 |
| 11 | CCST | 0.32 | 0.31 | 0.32 | 0.32 |
| 12 | ConST | 0.30 | 0.25 | 0.36 | 0.30 |
| 13 | STMGCN | 0.50 | 0.16 | 0.10 | 0.26 |
| 14 | SCGDL | 0.07 | 0.30 | 0.19 | 0.19 |

---

### 3.5 iMeta Stereo-seq row (不含 MOSTA Embryo, 参考)

**源**: Chen2025 iMeta Table 1 page 13 + SI S1 行 291-295

> ⚠️ iMeta Stereo-seq row = Olfactory Bulb S1+S2 + Hemi-Brain Data_Whole+Cell_Bin + MOSAT E16.5 cell-bin (5 slices)。**不含 E11.5/E12.5**。仅作整体分布参考。

| Rank | Method | ARI | NMI |
|:---:|---|:---:|:---:|
| **1** | **BASS** | **0.376** | 0.523 |
| **2** | **SpaGCN** | **0.362** | 0.534 |
| **3** | **stLearn** | **0.341** | 0.518 |
| 4 | STAGATE | 0.326 | 0.475 |
| 5 | GraphST | 0.298 | 0.436 |
| 6 | SpatialMGCN | 0.288 | 0.439 |
| 7 | DeepST | 0.275 | 0.433 |
| 8 | SpaceFlow | 0.265 | 0.426 |
| 9 | SEDR | 0.258 | 0.436 |
| 10 | CCST | 0.242 | 0.403 |
| 11 | Banksy | 0.214 | 0.365 |
| 12 | CellCharter | 0.212 | 0.387 |
| 13 | PRECAST | 0.021 | 0.043 |
| — | BayesSpace | N/A | N/A |

---

## 4. Agent 目标线

> 项目 2026-05-27 重定位: 目标 "与平均工具相当" (competitive ≥ avg-tool)，不再追 SOTA。

| 数据集 | Agent target ARI | 参考基准 (SI 验证) | 说明 |
|---|:---:|---|---|
| **Visium DLPFC 12-slice mean** | **≥ 0.45** | NAR2025 CCST 0.481 / Hu BANKSY ~0.46 | 落在 NAR top-5 / Hu top-5 即合格 |
| **Visium DLPFC 151673** | **≥ 0.50** | NAR2025 GraphST 0.63 / Hu Fig 2g GraphST ~0.64 | Agent 历史最佳 0.5356 已满足 |
| **Xenium V1 Mouse Brain MS1** | **≥ 0.35** | iMeta Xenium row median ≈ 0.31 (含 breast 干扰) | Salas Fig 5h: BANKSY Top-2 (无 raw ARI) |
| **Stereo-seq MOSTA E11.5** | **≥ 0.30** | Hu Fig 2k STAGATE ~0.42 / SpatialPCA ~0.40 | 仅 8 方法可跑 |
| **Stereo-seq MOSTA E12.5** | **≥ 0.20** | Hu Fig S3 STAGATE ~0.42 / PRECAST ~0.27 | 仅 8 方法可跑, baseline 整体偏低 |

**解读规则**：
- Agent ARI ≥ benchmark paper top-5 区间 → 合格
- 不报告 "超过 SOTA / paper headline"
- 不报告 "超过 paper X 的自评" — 自评数据已 leakage-free 清理
- MOSTA E12.5 目标线 (≥0.20) 比 E11.5 (≥0.30) 低 — 因 E12.5 上多个方法 N/A
- Xenium 目标线最难量化 — Salas 无 raw ARI, iMeta 含 breast 干扰

**2026-05-30 P1.1 实测更新**：Xenium MS1 的最强已完成小 baseline 是 BANKSY (**ARI 0.6123 / NMI 0.7367**)，Novae 是低成本参考线 (**0.2218 / 0.3734**)；MOSTA E11.5 的代表 baseline 是 ADEPT (**0.4296 / 0.6239**) 与 SPACEL (**0.4090 / 0.6251**)，Novae 为 **0.2560 / 0.4141**。这说明当前 P1 agent 在 Xenium/MOSTA 上接近直接 Novae baseline，但还没有接近更强的 typical-tool reference。

---

## 5. 仍存在的不确定项 (无法再消除)

| # | 不确定项 | 原因 |
|---|---|---|
| 1 | **Salas Fig 5h 7 方法精确 ARI/NMI/VI/FMI 数值** | Source data 公开版本**不存在** — Salas GitHub repo 只发布 rank-mean PDF + per-variant bar plots |
| 2 | **Salas "replicate 1" 精确身份** | 论文+GitHub 仓库代码暗示 = ms_brain_multisection1，但无 100% 明文 |
| 3 | **Hu2024 GB ARI 精度 ±0.02** | Hu SI 无 CSV — 所有数字源自 heatmap/boxplot 视觉读取 |
| 4 | **iMeta MS1 与 breast 分离的单独 ARI** | iMeta Table 1 row 是 3 slice 合并平均，SI 未提供拆分数字 |
| 5 | **Hu Fig 3 (NMI/AMI/HOM heatmap) 详细数字** | 视觉读取耗时, 文本只提 BASS/GraphST/BANKSY/SpatialPCA/ADEPT top-5 |

---

## 6. 你不需要再下载任何文件

### 已完成 ✅

| 类别 | 状态 |
|---|---|
| 主文 PDF (4 篇) | ✅ NAR2025 + Hu2024 GB + Chen2025 iMeta + Salas2025 NM 全部到位 |
| SI 文件 (9 个正确文件) | ✅ 全部读完，2 个错误 (READv2) 已标记弃用 |
| Hu2024 GB SI 正确版 | ✅ DOI 10.1186/s13059-024-**03361**-0 已下 (上次的 3350 是错误论文) |
| 数据集 (5 个新) | ✅ Xenium MS1/2/3 (162033/154654/158047 cells) + MOSTA E11.5/E12.5 (30124/51365 bins) |
| spot/cell 数实测验证 | ✅ 全部与 SI 100% 匹配 |

### 缺少的或可选下载

| # | 项目 | 是否需要 | 原因 |
|---|---|:---:|---|
| 1 | Salas2025 Source Data Excel (Fig 5h raw ARI) | ❌ **不存在/未公开** | Nature 文章页面**未提供** source data — 已确认 |
| 2 | Hu2024 GB raw ARI CSV | ❌ **Hu 未公开** | 数据全部嵌入 PDF heatmap/boxplot |
| 3 | iMeta Mouse_Brain_MultiSection1 单独 ARI | ❌ **iMeta SI 未拆分** | 仅有 3-slice 合并值 |
| 4 | NAR2025 Stereo-seq subset 精确 | ✅ 已读到 | Supp Fig S11 完整 heatmap 已提取 |

**结论**: **你不需要再下载任何文件**。所有公开可得数据均已到位并核对完成。剩余不确定项是论文本身未公开数据导致，不是下载缺失。

---

## 7. Agent 历史结果 + 项目状态

### Agent 历史最佳 (DLPFC)
- DLPFC 151673 Agent best: **ARI 0.5356** (`graphst_domains`, `dlpfc_20260423_232808`)
- DLPFC bless golden: **ARI 0.5240 / NMI 0.6189** (replay strict-pass × 3)
- Apparatus fidelity (12-slice mean): GraphST 0.5399 / STAGATE 0.5128 vs NAR2025 (0.552 / 0.515) — Δ < 0.012 ✓ paper-faithful

### P1 三平台结果 (2026-05-30)

| Platform | Dataset | Agent best column | ARI | NMI | Output |
|---|---|---|---:|---:|---|
| Visium | `dlpfc_151673` | `graphst_domains` | **0.6465** | 0.7445 | `outputs/p1_three_platform_20260530/dlpfc_151673/` |
| Xenium | `xenium_v1_mouse_brain_section_1` | `novae_domains_17` / `novae_domains` | **0.1989** | 0.3717 | `outputs/p1_three_platform_20260530/xenium_v1_mouse_brain_section_1_novae_override/` |
| Stereo-seq | `mosta_e11.5` | `novae_domains_19` / `novae_domains` | **0.3251** | 0.4180 | `outputs/p1_three_platform_20260530/mosta_e11_5_novae_override/` |

### P1.1 小 baseline 对比 (2026-05-30)

输出目录: `outputs/p1_1_small_baselines_20260530/`。全部新跑 baseline 使用 `--no-h5ad`，只保留 `result.json` 指标，避免写大体量 label h5ad。

| Dataset | Tool / route | ARI | NMI | Runtime | Status |
|---|---|---:|---:|---:|---|
| Xenium MS1 | BANKSY (`BANKSY+leiden(res=0.5)`) | **0.6123** | 0.7367 | 1226.6s | success |
| Xenium MS1 | Novae (`MICS-Lab/novae-human-0`) | 0.2218 | 0.3734 | 166.8s | success |
| Xenium MS1 | GraphST | — | — | 0.0s | hard-gated: `n_obs=162033 > max_spots=25000` |
| Xenium MS1 | STAGATE | — | — | 0.0s | hard-gated: `n_obs=162033 > max_spots=20000` |
| Xenium MS1 | SPACEL | — | — | 0.0s | failed before algorithm: `No module named 'openai'` |
| MOSTA E11.5 | ADEPT (`ADEPT+mclust`) | **0.4296** | 0.6239 | 1927.3s | success |
| MOSTA E11.5 | SPACEL (`SPACEL-Splane+KMeans-composition`) | 0.4090 | **0.6251** | 82.6s | success |
| MOSTA E11.5 | Novae (`MICS-Lab/novae-human-0`) | 0.2560 | 0.4141 | 703.4s | success |
| MOSTA E11.5 | GraphST | — | — | 0.0s | hard-gated: `n_obs=30124 > max_spots=25000` |
| MOSTA E11.5 | STAGATE | — | — | 0.0s | hard-gated: `n_obs=30124 > max_spots=20000` |
| MOSTA E11.5 | BANKSY | — | — | ~136s before stop | aborted: full-gene run reached memory-risk territory before result |

Novae checkpoint note: both P1 agent and P1.1 baseline attempted `MICS-Lab/novae-mouse-0` first for mouse data, but this host only had cached `MICS-Lab/novae-human-0` and could not fetch the mouse checkpoint from HuggingFace. The Novae comparisons are therefore fair against each other, but should be described as human-checkpoint fallback.

**Interpretation**: P1 agent is close to direct Novae on Xenium (0.1989 vs 0.2218) and above direct Novae on MOSTA (0.3251 vs 0.2560). However, the stronger typical baselines are BANKSY for Xenium and SPACEL/ADEPT for MOSTA. The next engineering target is planner/runtime tool choice, not SOTA chasing.

### 项目下一步

1. **Xenium planner cleanup**: verified BANKSY should be exposed when runtime budget allows; Novae-only is acceptable only as a fast/cheap route.
2. **MOSTA planner cleanup**: verified SPACEL/ADEPT should be offered for Stereo-seq E11.5; avoid defaulting to Novae-only.
3. **BANKSY memory control**: do not re-run full-gene MOSTA BANKSY blindly; add HVG/downsample/matrix-efficient control first.
4. **SPACEL Xenium loader fix**: resolve the baseline env/import issue (`openai`) before counting SPACEL as an effective Xenium reference.
5. **Keep honest metrics**: canonical `<tool>_domains` columns must only be written when the real tool ran; fallback columns stay fallback-named.

### 旧 supplementary 数据集 (退为参考)

| 平台 | 旧数据集 | 状态 |
|---|---|---|
| Xenium | Janesick Breast Rep1/Rep2/paired | 🔵 退为 supplementary (Janesick 2023 不报 ARI, 无 paper 对比) |
| Stereo-seq | MOSTA E9.5/E14.5/E16.5 | 🔵 退为 supplementary (Hu Dataset 6 用 E11.5/E12.5) |

---

**文档版本**: FINAL v1 (基于 v5 docx 内容整理)
**编辑日期**: 2026-05-28
**对应 docx**: `SpatialExplorer_Baseline_Leaderboards_FINAL.docx`
