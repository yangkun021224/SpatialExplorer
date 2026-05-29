# SpatialExplorer — Dataset Catalogue (FINAL roster)

> **Last updated**: 2026-05-28 (hand-edited to reflect final 3-platform roster)
>
> 旧版本由 `scripts/inspect_datasets.py` 自动生成。本版本是手工更新版，反映 2026-05-28 最终确定的 3 平台 × 6 数据集 × 17 切片 roster。
>
> **配套文档**: `SpatialExplorer_FINAL_Datasets_and_Baselines.md` (项目根) — 含完整 baseline 指标 + paper 配对核对

Root: `data/datasets/`  (total ~92 GB)

---

## 0. 总览 — 3 平台 × 6 数据集 × 17 切片

| Platform | Dataset (file) | Slices | Spots/cells × Genes | GT | Paper 同源 |
|---|---|:---:|---|---|---|
| **Visium** | DLPFC 12 slices (LIBD HumanPilot) | **12** | 47,329 spots × 33,538 genes | `layer_guess_reordered` (L1-L6+WM, 7类; Sample-2 5类) | ✅ NAR2025 + Hu2024 + iMeta2025 |
| **Xenium** | V1 Mouse Brain MultiSection 1 | 1 | **162,033** cells × 248 genes | Allen Brain Atlas P56 manual | ✅ Salas2025 NM (= ms_brain_multisection1) |
| **Xenium** | V1 Mouse Brain MultiSection 2 | 1 | **154,654** cells × 248 genes | 同上 | ✅ Salas2025 |
| **Xenium** | V1 Mouse Brain MultiSection 3 | 1 | **158,047** cells × 248 genes | 同上 | ✅ Salas2025 |
| **Stereo-seq** | MOSTA Embryo E11.5_E1S1 | 1 | **30,124** bins × 26,854 genes | `annotation` (19 organs) | ✅ Hu2024 GB Dataset 6 |
| **Stereo-seq** | MOSTA Embryo E12.5_E1S1 | 1 | **51,365** bins × 27,810 genes | `annotation` (23 organs) | ✅ Hu2024 GB Dataset 6 |
| **TOTAL** | **3 platforms × 6 datasets** | **17** | **~556k 单位** | 3 独立 GT 源 | 4 篇 benchmark paper |

---

## 1. Visium 平台 — DLPFC 12 slices (主对比)

### 1.1 元数据 (已经过 3 paper SI 交叉验证)

- **数据集**: DLPFC LIBD HumanPilot Cohort
- **数据集 paper**: Maynard et al. Nat Neurosci 2021
- **总切片**: 12
- **总 spots**: 47,329 (3 paper SI 完全一致)
- **Gene panel**: 33,538
- **路径**: `data/datasets/visium/dlpfc_cohort/<sid>/<sid>_filtered_feature_bc_matrix.h5`
- **GT TSV**: `data/datasets/visium/dlpfc_cohort/barcode_level_layer_map.tsv`

### 1.2 Per-slice 详情

| key | slice | spots | K | sample group |
|---|---|---:|:---:|:---|
| `dlpfc_151507` | 151507 | 4,221 | 7 | Sample-1 (Br5292) |
| `dlpfc_151508` | 151508 | 4,381 | 7 | Sample-1 |
| `dlpfc_151509` | 151509 | 4,788 | 7 | Sample-1 |
| `dlpfc_151510` | 151510 | 4,595 | 7 | Sample-1 |
| `dlpfc_151669` | 151669 | 3,636 | **5** | Sample-2 (Br5595) |
| `dlpfc_151670` | 151670 | 3,484 | **5** | Sample-2 |
| `dlpfc_151671` | 151671 | 4,093 | **5** | Sample-2 |
| `dlpfc_151672` | 151672 | 3,888 | **5** | Sample-2 |
| `dlpfc_151673` | 151673 | 3,611 | 7 | Sample-3 (Br8100) |
| `dlpfc_151674` | 151674 | 3,635 | 7 | Sample-3 |
| `dlpfc_151675` | 151675 | 3,566 | 7 | Sample-3 |
| `dlpfc_151676` | 151676 | 3,431 | 7 | Sample-3 |

**别名**: `dlpfc` = `dlpfc_151673` (历史默认 single slice)

---

## 2. Xenium 平台 — V1 Mouse Brain MultiSection 1/2/3 (主对比)

### 2.1 元数据 (Salas Supp Table 1 + cells.csv.gz 双重验证)

- **数据集**: 10x Genomics Xenium V1 Fresh-Frozen Mouse Brain MultiSection
- **官方 URL**: https://www.10xgenomics.com/datasets/fresh-frozen-mouse-brain-replicates-1-standard
- **数据集 paper**: 10x Genomics 官方释出，Salas et al. Nature Methods 2025 引用
- **总切片**: 3
- **GT**: Allen Brain Atlas P56 mouse coronal manual annotation
- **Gene panel**: 248 (across all 3 slices)

### 2.2 Per-slice 详情

| key (待注册) | file | cells | genes | size |
|---|---|---:|---:|---:|
| `xenium_v1_mouse_brain_section_1` | `Xenium_V1_FF_Mouse_Brain_MultiSection_1_outs.zip` | **162,033** | 248 | 15 GB |
| `xenium_v1_mouse_brain_section_2` | `Xenium_V1_FF_Mouse_Brain_MultiSection_2_outs.zip` | **154,654** | 248 | 15 GB |
| `xenium_v1_mouse_brain_section_3` | `Xenium_V1_FF_Mouse_Brain_MultiSection_3_outs.zip` | **158,047** | 248 | 14 GB |

### 2.3 zip 内部结构 (按 10x 标准)

```
Xenium_V1_FF_Mouse_Brain_MultiSection_<N>_outs.zip
├── cell_feature_matrix.h5                # 主表达矩阵
├── cell_feature_matrix.zarr.zip
├── analysis.zarr.zip
├── cells.csv.gz / .parquet               # 细胞 metadata (x_centroid, y_centroid, transcript_counts, ...)
├── cells.zarr.zip
├── cell_boundaries.csv.gz / .parquet
├── transcripts.csv.gz / .parquet / .zarr.zip   # 每个转录本的精确位置
├── morphology.ome.tif (~9 GB)            # H&E 高分辨率图像
├── morphology_mip.ome.tif
├── morphology_focus.ome.tif
├── nucleus_boundaries.csv.gz / .parquet
├── gene_panel.json
└── analysis/clustering/                  # 10x 自带的聚类
```

### 2.4 旧 Xenium (退为 supplementary)

| key | dataset | 状态 |
|---|---|---|
| `xenium_janesick_breast_rep1` | Janesick Breast Rep1 (167,780 cells) | 🔵 supplementary; 无 paper baseline ARI |
| `xenium_janesick_breast_rep2` | Janesick Breast Rep2 (118,752 cells) | 🔵 supplementary |
| `xenium_janesick_visium_paired` | Janesick CytAssist Visium paired (4,992 spots) | 🔵 supplementary |

---

## 3. Stereo-seq 平台 — MOSTA Embryo E11.5 + E12.5 (主对比)

### 3.1 元数据 (Hu MOESM1 S1 + scanpy 实测验证)

- **数据集**: MOSTA (Mouse Organogenesis Spatiotemporal Transcriptomic Atlas)
- **数据集 paper**: Chen et al. Cell 2022
- **官方 URL**: https://db.cngb.org/stomics/mosta/resource/
- **总切片**: 2 (E11.5 + E12.5)
- **唯一同源对齐 paper**: ✅ **Hu2024 GB Dataset 6**

### 3.2 Per-slice 详情

| key (待注册) | file | bins | genes | organs (GT) | size |
|---|---|---:|---:|:---:|---:|
| `mosta_e11.5` | `E11.5_E1S1.MOSTA.h5ad` | **30,124** | 26,854 | **19** | 1.7 GB |
| `mosta_e12.5` | `E12.5_E1S1.MOSTA.h5ad` | **51,365** | 27,810 | **23** | 2.6 GB |

### 3.3 Organ annotations (GT `obs['annotation']`)

**E11.5 organs (19)**:
Blood vessel, Brain, Branchial arch, Cavity, Connective tissue, Dermomyotome, Dorsal root ganglion, GI tract, Head mesenchyme, Heart, Inner ear, Jaw and tooth, Liver, Lung primordium, Meninges, Sclerotome, Spinal cord, Surface ectoderm, Urogenital ridge

**E12.5 organs (23)**:
Blood vessel, Brain, Cartilage primordium, Cavity, Choroid plexus, Connective tissue, Dorsal root ganglion, Epidermis, GI tract, Heart, Jaw and tooth, Kidney, Liver, Lung primordium, Meninges, Mesentery, Mesothelium, Mucosal epithelium, Muscle, Ovary, Pancreas, Sympathetic nerve, Urogenital ridge

### 3.4 旧 MOSTA (退为 supplementary)

| key | dataset | 状态 |
|---|---|---|
| `mosta_e9.5` | MOSTA E9.5 (5,913 bins) | 🔵 supplementary; Hu Dataset 6 用 E11.5/E12.5 不是 E9.5 |
| `mosta_e14.5` | MOSTA E14.5 (102,519 bins) | 🔵 supplementary; 旧自跑 baseline 用过 |
| `mosta_e16.5` | MOSTA E16.5 (121,767 bins) | 🔵 supplementary; iMeta 用 E16.5 cell-bin 但与我们 bin50 不同 |

---

## 4. 旧 exploratory 数据集 (无 GT, kept for legacy)

| key | dataset | 用途 |
|---|---|---|
| `breast_cancer` | Visium V1 Block A Section 1 (3,798 × 36,601) | 历史 demo, 无 paper GT |
| `mouse_brain_coronal` | Visium V1 Adult Mouse Brain (2,702 × 32,285) | 历史 demo |
| `mouse_brain_squidpy.h5ad` | Visium 便利文件 (2,688 × 18,078) | 含 `cluster` obs (非权威 GT) |
| `breast_cancer_idc` / `ilc` | Xenium FFPE | 无 GT, 工具 demo |
| `dlpfc_151673` (单切片) | DLPFC 151673 mirror | duplicate of cohort, legacy notebooks |

---

## 5. 物理目录结构

```
data/datasets/
├── DATASETS.md                                            # 本文件
│
├── visium/                                                # 全部 Visium 数据
│   ├── dlpfc_cohort/                                     # 主对比: 12 slices
│   │   ├── barcode_level_layer_map.tsv                   # GT 映射 (47329 行)
│   │   ├── 151507/151507_filtered_feature_bc_matrix.h5
│   │   ├── ...
│   │   └── 151676/151676_filtered_feature_bc_matrix.h5
│   ├── breast_cancer/                                    # legacy
│   ├── mouse_brain_coronal/                              # legacy
│   └── mouse_brain_squidpy.h5ad                          # legacy
│
├── xenium/                                                # 全部 Xenium 数据
│   ├── mouse_brain_section_1/                            # ⭐ 主对比 MS1 (15 GB)
│   │   └── Xenium_V1_FF_Mouse_Brain_MultiSection_1_outs.zip
│   ├── mouse_brain_section_2/                            # ⭐ 主对比 MS2 (15 GB)
│   │   └── Xenium_V1_FF_Mouse_Brain_MultiSection_2_outs.zip
│   ├── mouse_brain_section_3/                            # ⭐ 主对比 MS3 (14 GB)
│   │   └── Xenium_V1_FF_Mouse_Brain_MultiSection_3_outs.zip
│   ├── janesick_breast_rep1/                             # supplementary
│   ├── janesick_breast_rep2/                             # supplementary
│   ├── janesick_visium_paired/                           # supplementary
│   ├── breast_cancer_idc/                                # legacy
│   └── breast_cancer_ilc/                                # legacy
│
└── stereo_seq/                                            # 全部 Stereo-seq 数据
    ├── mosta_e11.5/E11.5_E1S1.MOSTA.h5ad                 # ⭐ 主对比 (1.7 GB)
    ├── mosta_e12.5/E12.5_E1S1.MOSTA.h5ad                 # ⭐ 主对比 (2.6 GB)
    ├── mosta_e9.5/E9.5_E1S1.MOSTA.h5ad                   # supplementary
    ├── mosta_e14.5/E14.5_E1S1.MOSTA.h5ad                 # supplementary
    └── mosta_e16.5/E16.5_E1S1.MOSTA.h5ad                 # supplementary
```

总占用: ~92 GB
- Visium: ~815 MB
- Xenium: ~80 GB (主对比 MS1/2/3 = 44 GB + Janesick = ~36 GB)
- Stereo-seq: ~16 GB (主对比 E11.5+E12.5 = 4.3 GB + 旧 E9.5/14.5/16.5 = ~11.7 GB)

---

## 6. run_agent.py::DATASETS 注册状态

| key | 状态 | 备注 |
|---|---|---|
| `dlpfc` + `dlpfc_151507`-`151676` | ✅ 已注册 | 12 slices + 别名 |
| `xenium_janesick_breast_rep1/rep2` + `xenium_janesick_visium_paired` | ✅ 已注册 | supplementary 状态 |
| `mosta_e9.5` + `mosta_e14.5` + `mosta_e16.5` | ✅ 已注册 | supplementary 状态 |
| **`xenium_v1_mouse_brain_section_1/2/3`** | ⏳ **待注册** | 5 个新 key 之一 |
| **`mosta_e11.5` + `mosta_e12.5`** | ⏳ **待注册** | 5 个新 key 之一 |
| `_DATASET_PLATFORM` 映射 | ⏳ 待更新 | `xenium / xenium / xenium / stereo_seq / stereo_seq` |

---

## 7. 验证方法 (如何复核数据集)

### Xenium zip 验证

```bash
PY=/home/indulge/envs/spatial-explorer/bin/python
$PY -c "
import zipfile, gzip, csv
for n in [1, 2, 3]:
    zp = f'data/datasets/xenium/mouse_brain_section_{n}/Xenium_V1_FF_Mouse_Brain_MultiSection_{n}_outs.zip'
    with zipfile.ZipFile(zp) as z:
        bad = z.testzip()
        with z.open('cells.csv.gz') as f:
            with gzip.open(f, 'rt') as g:
                reader = csv.reader(g)
                next(reader)
                n_cells = sum(1 for _ in reader)
        print(f'MS{n}: zip OK={bad is None}, cells={n_cells}')
"
# 预期: MS1=162033, MS2=154654, MS3=158047
```

### MOSTA h5ad 验证

```bash
PY=/home/indulge/envs/spatial-explorer/bin/python
$PY -c "
import scanpy as sc
for stage in ['e11.5', 'e12.5']:
    a = sc.read_h5ad(f'data/datasets/stereo_seq/mosta_{stage}/E{stage[1:].upper()}_E1S1.MOSTA.h5ad')
    print(f'E{stage[1:]}: {a.shape}, organs={a.obs[\"annotation\"].nunique()}')
"
# 预期: E11.5: (30124, 26854), 19 organs; E12.5: (51365, 27810), 23 organs
```

---

## 8. 配套文档

- **完整 baseline 指标 + paper 配对核对**: `SpatialExplorer_FINAL_Datasets_and_Baselines.md` (项目根)
- **docx 版本**: `SpatialExplorer_Baseline_Leaderboards_FINAL.docx`
- **SI 文件存放**: `docs/papers/benchmark/supplementary/`
- **数据集自动 inspector**: `scripts/inspect_datasets.py`
