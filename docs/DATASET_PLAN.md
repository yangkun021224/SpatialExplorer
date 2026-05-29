# SpatialExplorer 数据集主线规划（v5.0，项目对齐版）

> **取代** `DATASET_DOWNLOAD_v4.3.md`。该文档已删除。
> **目标期刊** Nature Methods
> **生效日期** 2026-05-22
> **维护者** 项目负责人 + Claude Code

---

## 0. 一句话总览

三平台覆盖 SRT 三大形态（spot / single-cell / sub-cellular bin），全数据集 100% 有 GT，**主要工作量不是下载，而是把现有数据接进 `bless/replay/eval` 架构**。

| 平台类型 | 平台 | 数据集 | 切片 | 状态 |
|---|---|---|---|---|
| A: spot-level | Visium | LIBD DLPFC HumanPilot | 12 | ✅ 盘内已就位 |
| B: single-cell | Xenium | 10x Janesick Breast Rep1 + Rep2 + paired Visium FFPE | 3 | ⏳ 待下载（~13 GB） |
| C: sub-cellular bin | Stereo-seq | MOSTA E9.5 + E14.5 + E16.5 (E1S1) | 3 | 🟡 仅有 E16.5_E1S3，需补 E9.5/E14.5 并替换为 E1S1 |

合计目标 **18 切片**（主线），~22 GB，全部带 GT。

---

## 1. 设计哲学

### 1.1 三条筛选铁律

| | 标准 | 不满足的后果 |
|:-:|---|---|
| ① | 必须有 Ground Truth | 算不了 ARI/NMI，Table 1 没数据 |
| ② | 领域 benchmark 数据集 | 审稿人会问"为啥不用 XX 经典数据" |
| ③ | 有现成 baseline 数字 | 自己跑 5+ 基准 = 多 2 个月工程 |

### 1.2 三平台 A/B/C 覆盖逻辑

SRT 数据本质只分三类，paper 必须证明框架在三类都能跑：

| 类型 | 代表平台 | 分辨率 | 基因数 | 核心挑战 |
|---|---|---|---|---|
| **A: Spot-level** | Visium | 55 μm/spot | 全转录组 ~20k | spot 内多细胞 |
| **B: Single-cell** | Xenium | ~3 μm/cell | 靶向 panel ~300-5000 | panel 小、niche 分析 |
| **C: Sub-cellular bin** | Stereo-seq | 0.5 μm pixel → bin50 | 全转录组 | 巨型矩阵 100k+ bins |

**为什么不选 Visium HD / Slide-seq / MERFISH / CosMx**：均与上述三档之一同类，工具/baseline 生态弱于代表选项。loader 已实现，标 dormant 留 Phase 7 复用。

### 1.3 Paper 三幅主图叙事

| Figure | 卖点 | 数据来源 |
|---|---|---|
| Fig 2 — Generality | A+B+C 三类平台都能跑 | DLPFC + Janesick + MOSTA |
| Fig 3 — Translational | 同病人乳腺癌，Visium spot vs Xenium cell 一致 | Janesick Rep1 + 配套 Visium FFPE |
| Fig 4 — Mechanism | 5 维 ablation × 128 runs | DLPFC 三切片（待定个体） |

### 1.4 规模对照同期 Nature Methods 论文

| 论文 | 切片数 | 平台数 |
|---|:-:|:-:|
| Hu et al. 2024 (Nat Methods) | 34 | 7 |
| GHIST 2025 (Nat Methods) | 10-15 | 2 |
| GraphST 2023 (Nat Comm) | 15 | 3 |
| BANKSY 2024 (Nat Genet) | ~20 | 跨平台 |
| **本项目 v5.0** | **18 主线 + 后续扩展** | **3** |

平台广度低于 Hu，但 A/B/C 三档全覆盖在 rebuttal 能扛住"为啥不补 MERFISH"的质疑。

---

## 2. 现状盘点（与 v4.3 计划的核心差异）

### 2.1 已经在盘里的（**无需重新下载**）

| 路径 | 内容 | 大小 | 备注 |
|---|---|---|---|
| `data/datasets/visium/dlpfc_cohort/` | 12 切片 `151507..151676`，SpaceRanger 目录 + `barcode_level_layer_map.tsv`（47k 行 GT） | 212 MB | **v4.3 错误地要求用 R/spatialLIBD 重下，跳过该步骤** |
| `data/datasets/xenium/breast_cancer_idc/` | Xenium IDC Bundle | 8.2 GB | **非 Janesick** → 留作 supplementary / Phase 7 dormant |
| `data/datasets/xenium/breast_cancer_ilc/` | Xenium ILC Bundle | - | 同上 dormant |
| `data/datasets/stereo_seq/mosta_e16_5_e1s3/` | MOSTA E16.5 **E1S3 切片** | 5.3 GB | **切片 ID 与 GraphST/Novae 文献 E1S1 不一致**，需替换 |

### 2.2 `run_agent.py::DATASETS` 当前注册

只有 `dlpfc`（指向单切片 151673）、`xenium_breast_idc`、`xenium_breast_ilc`、`stereo_seq_mosta`。

**Gap**：需新增 12 个 `dlpfc_15xxxx` key、3 个 Janesick key、3 个 MOSTA 时期 key。

### 2.3 Loaders 现状

`src/spatial_explorer/data_io/loaders/` 已有 `visium_loader.py` / `xenium_loader.py` / `stereo_seq_loader.py`。

**不要新建 dataset-specific loader**。3 个通用 loader 足以覆盖新增数据集，只需扩展入参与路径分发。

---

## 3. 决策与待办（按优先级）

### P0 — 本周必做（论文 Critical Path）

1. **下载 Janesick Rep1 + 配套 Visium FFPE**（~8 GB，10x CDN，国内可达）
   - `xenium/janesick_breast_rep1/` ← `Xenium_FFPE_Human_Breast_Cancer_Rep1_outs.zip` + `he_image.ome.tif`
   - `xenium/janesick_visium_paired/` ← `CytAssist_FFPE_Human_Breast_Cancer_*`（filtered h5 + spatial.tar.gz + tissue_image.tif）
   - **理由**：Fig 3 跨平台对照的唯一数据源
2. **重下 MOSTA E16.5_E1S1 替换 E1S3**（~1.5 GB，gdown / CNGB）
   - **理由**：与 GraphST/Novae 文献 baseline 数字可比
3. **新增 12 个 DLPFC 切片注册**到 `run_agent.py::DATASETS`
   - 复用现有 `dlpfc_cohort/` 目录，扩展 `visium_loader.py` 支持 cohort 多切片入口
   - `n_clusters` 按 LIBD 文献：Br5292(151507-510)=7、Br5595(151669-672)=5、Br8100(151673-676)=7
4. **bless/replay 参数化**：当前 hard-code `--dataset dlpfc`，改为接受任意 DATASETS key

### P1 — 下周做（数据扩充 + baseline）

5. **下载 Janesick Rep2 + MOSTA E9.5 + E14.5**（~6 GB，可与 P0 并行后台跑）
6. **跑全 18 切片 baseline e2e**：`--max-steps 4 --fast-mode --direct-mode` 验证 framework 在新平台跑通
7. **Xenium cell type F1 评测**：把 Baysor 2022 / BANKSY 2024 / Novae 2024 / sopa 2024 的 F1 数字落进 Table 1 第 2 列
8. **MOSTA ARI 评测**：与 Stereopy / SCAN-IT / STAligner / GraphST / Novae 对账

### P2 — 预注册前（6/30 OSF 上传前完成）

9. **K_eval=30 统计功效注明**：Methods 段写 "K_eval=30 estimated to detect ΔARI≥0.03 at α=0.05, power=0.8 based on pilot SD"
10. **种子策略披露**：GraphST bit-exact ✓，STAGATE/BANKSY 因 CUDA atomic ops 漂移 → 在 Methods 段透明说明
11. **bless K=4 over Janesick Rep1 + MOSTA E9.5/E14.5**，锁定 golden
12. **OSF + Zenodo 上传 Pre-registration**

### 不做 / 删除 / 推迟（来自 v4.3 计划的清理）

- ❌ `R/spatialLIBD` 12 切片下载路径（DLPFC 已在盘）
- ❌ 新建 `visium_dlpfc_libd_loader.py` 等三个 dataset-specific loader（复用现有 3 个通用 loader）
- ❌ Xenium Lung Cancer Preview（与 paper 故事无关，dormant）
- ❌ spatialDLPFC 30 切片（可选扩展，留 Phase 7）
- 🟡 Xenium IDC/ILC：保留盘内数据，DATASETS 注册保留为 dormant，supplementary 表使用

---

## 4. 目录约定

下载完成后应当长这样：

```
data/datasets/
├── visium/
│   ├── dlpfc_cohort/                  ← ✅ 已就位
│   │   ├── 151507/ ... 151676/        各含 SpaceRanger filtered h5 + spatial/
│   │   └── barcode_level_layer_map.tsv
│   ├── breast_cancer/                 ← dormant
│   ├── mouse_brain_coronal/
│   └── mouse_brain_squidpy.h5ad
├── xenium/
│   ├── janesick_breast_rep1/          ← ⏳ P0 下载
│   ├── janesick_breast_rep2/          ← P1 下载
│   ├── janesick_visium_paired/        ← ⏳ P0 下载（Fig 3 关键）
│   ├── breast_cancer_idc/             ← dormant 8.2 GB
│   └── breast_cancer_ilc/             ← dormant
└── stereo_seq/
    ├── mosta_e9.5/                    ← P1 下载
    ├── mosta_e14.5/                   ← P1 下载
    └── mosta_e16.5/                   ← P0 替换为 E1S1
```

---

## 5. 下载命令清单

### 5.1 Janesick Rep1 + Visium 配套（P0，WSL bash）

```bash
DATA=/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/xenium
mkdir -p "$DATA/janesick_breast_rep1" "$DATA/janesick_visium_paired"

# Rep1 outs bundle (~5 GB)
curl -L -C - --progress-bar \
  -o "$DATA/janesick_breast_rep1/Rep1_outs.zip" \
  "https://cf.10xgenomics.com/samples/xenium/1.0.1/Xenium_FFPE_Human_Breast_Cancer_Rep1/Xenium_FFPE_Human_Breast_Cancer_Rep1_outs.zip"
unzip -d "$DATA/janesick_breast_rep1" "$DATA/janesick_breast_rep1/Rep1_outs.zip" && rm "$DATA/janesick_breast_rep1/Rep1_outs.zip"

# Rep1 H&E (~500 MB)
curl -L -C - --progress-bar \
  -o "$DATA/janesick_breast_rep1/he_image.ome.tif" \
  "https://cf.10xgenomics.com/samples/xenium/1.0.1/Xenium_FFPE_Human_Breast_Cancer_Rep1/Xenium_FFPE_Human_Breast_Cancer_Rep1_he_image.ome.tif"

# Paired Visium FFPE (~3 GB)
cd "$DATA/janesick_visium_paired"
curl -L -C - --progress-bar -o spatial.tar.gz \
  "https://cf.10xgenomics.com/samples/spatial-exp/2.0.0/CytAssist_FFPE_Human_Breast_Cancer/CytAssist_FFPE_Human_Breast_Cancer_spatial.tar.gz"
curl -L -C - --progress-bar -o filtered_feature_bc_matrix.h5 \
  "https://cf.10xgenomics.com/samples/spatial-exp/2.0.0/CytAssist_FFPE_Human_Breast_Cancer/CytAssist_FFPE_Human_Breast_Cancer_filtered_feature_bc_matrix.h5"
curl -L -C - --progress-bar -o tissue_image.tif \
  "https://cf.10xgenomics.com/samples/spatial-exp/2.0.0/CytAssist_FFPE_Human_Breast_Cancer/CytAssist_FFPE_Human_Breast_Cancer_tissue_image.tif"
tar -xzf spatial.tar.gz && rm spatial.tar.gz
```

### 5.2 MOSTA E16.5_E1S1 替换（P0）

```bash
DATA=/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/stereo_seq
mkdir -p "$DATA/mosta_e16.5"

# 方式 A: gdown（GraphST 作者 Google Drive，国内可能需代理）
pip install gdown
gdown --folder https://drive.google.com/drive/folders/1QWHFMzhQ7WorVNLwx88xT-rbojf4nh9T -O "$DATA/mosta_e16.5/"

# 方式 B: CNGB（国内可达，~1.5 GB）
curl -L -C - --progress-bar --user-agent "Mozilla/5.0" \
  -o "$DATA/mosta_e16.5/E16.5_E1S1.MOSTA.h5ad" \
  "https://ftp.cngb.org/pub/SciRAID/stomics/STDS0000058/stomics/E16.5_E1S1.MOSTA.h5ad"
```

### 5.3 Rep2 + MOSTA E9.5 / E14.5（P1，可后台并行）

参考 5.1 模式，URL 把 `Rep1` 改为 `Rep2`；MOSTA E9.5 / E14.5 在 gdown 文件夹里。

---

## 6. 验证

下载后跑：

```bash
cd /mnt/f/Resource/SpatialExplorer_Standalone
/home/indulge/envs/spatial-explorer/bin/python -m pytest tests/test_data_io.py -v
```

`tests/test_data_io.py` 已覆盖 platform_context、quick_validate、loader 工厂分发。无需新写 `scripts/verify_datasets.py`（v4.3 提议的脚本与现有测试重复）。

新增数据集后冒烟：

```bash
# 单切片快验
python -u run_agent.py --dataset dlpfc_151507 --max-steps 4 --fast-mode --direct-mode
python -u run_agent.py --dataset xenium_janesick_breast_rep1 --max-steps 4 --fast-mode --direct-mode
python -u run_agent.py --dataset mosta_e9.5 --max-steps 4 --fast-mode --direct-mode
```

通过标准：`result.json` 存在、ARI 字段非空、`real_tool_ratio ≥ 0.6`。

---

## 7. Baseline 对账表（直接引用文献，不重跑）

### 7.1 Visium DLPFC ARI

| 方法 | ARI | 出处 |
|---|:-:|---|
| SpaGCN | 0.45 | Hu et al., Nat Methods 2021 |
| STAGATE | 0.51 | Dong & Zhang, Nat Comm 2022 |
| GraphST | 0.55-0.66 | Long et al., Nat Comm 2023 |
| BANKSY | 0.45-0.55 | Singhal et al., Nat Genet 2024 |
| SEDR | 0.42 | Xu et al., Nat Comm 2024 |
| Novae | 0.58 | Blampey et al., 2024 |
| **本项目 (151673, K_eval=30)** | **0.52 ± TBD** | bless 2026-05-22 |

### 7.2 Xenium Janesick Cell Type F1

| 方法 | F1 | 出处 |
|---|:-:|---|
| Baysor | 0.71 | Petukhov et al., Nat Biotech 2022 |
| BANKSY | 0.78 | Singhal et al., Nat Genet 2024 |
| Novae | 0.75-0.80 | Blampey et al., 2024 |
| sopa | 0.74 | Blampey et al., Nat Comm 2024 |
| **本项目** | **待测** | P1 任务 |

### 7.3 Stereo-seq MOSTA E16.5 ARI

| 方法 | ARI | 出处 |
|---|:-:|---|
| Stereopy | 0.55-0.60 | Chen et al., Cell 2022 |
| SCAN-IT | 0.58 | Cang et al., 2023 |
| STAligner | 0.62 | Zhou et al., Nat Comm 2023 |
| GraphST (down) | 0.50 | Long et al., Nat Comm 2023 |
| Novae | 0.65+ | Blampey et al., 2024 |
| **本项目** | **待测** | P1 任务 |

---

## 8. 风险与对策

| 风险 | 概率 | 影响 | 对策 |
|---|:-:|:-:|---|
| 10x CDN 国内带宽不稳 | 中 | Janesick 下载超时 | 走 aria2c -x16 多线程 / 改深夜下 |
| CNGB 限 UA 返 403 | 中 | MOSTA 下载失败 | 浏览器手下，或先走 gdown 备份 |
| Google Drive 国内被墙 | 高 | gdown E9.5/E14.5 失败 | 代理 / 浏览器手下放进目录 |
| Xenium loader 与 Janesick 输出版本不兼容 | 低 | bundle 解析失败 | Janesick 是 Xenium 1.0.1，与 IDC/ILC 同版本，loader 应零改 |
| DLPFC cohort 不同个体 K 不同 | 中 | ARI 计算误差 | DATASETS 注册分别配 `n_clusters` |
| STAGATE/BANKSY CUDA atomic 漂移 | 已知 | K_eval 方差扩大 | Methods 段披露，K_eval=30 平均吸收 |
| 6/30 预注册赶不上 | 中 | 投稿延后 | Critical path 是 Janesick baseline，不是数据下载 |

---

## 9. 与项目 milestone 对齐

- 当前 tag: `milestone-dlpfc-0.54`，单切片 151673 ARI=0.5356 已锁
- 本计划完成后预期 tag: `milestone-multi-platform-0.55`
- 下下个里程碑（投稿）: `milestone-natmethods-submit-1.0`

---

**文档结束**。所有 v4.3 残留信息（R 包路径、新建 loader、PowerShell 命令）均已剔除。
