# Stereo-seq 标准输入格式规范

## 1. 平台概述
- 平台: Stereo-seq (BGI, DNA Nanoball)
- 分辨率: 0.5μm (subcellular, 但通常 bin 到 cell-level)
- 类型: bin-level / cell-level (取决于预处理)
- 基因组覆盖: 全转录组 (~25,000-30,000 genes)
- 数据来源: MOSTA (Mouse Organogenesis Spatiotemporal Atlas, Chen et al. 2022 Cell)

## 2. 必需文件

| 文件 | 格式 | 必需? | 说明 |
|------|------|:-----:|------|
| `*.MOSTA.h5ad` 或 `*.h5ad` | HDF5 (AnnData) | ✅ | 预构建 AnnData (可能非常大) |

注: Stereo-seq 原始数据是 `.gef` / `.gem` 格式 (需要 StereoPy)，但公开数据集通常提供预构建的 h5ad。

## 3. 文件格式详解

### 3.1 h5ad 内部结构 (已验证)
- 格式: 标准 AnnData HDF5
- `X`: sparse CSR matrix, shape (155,741 cells × 28,579 genes)
- `obs` 列 (共 ~500 列):
  - `annotation`: category, 23 类 (Ground Truth! 器官/组织类型)
  - `n_genes_by_counts`, `total_counts`, `log1p_*`: QC 指标
  - `Regulon - *`: ~450 个 SCENIC regulon activity scores (float64)
  - `Module_1` ~ `Module_32`: 基因模块 scores (float64)
  - `pct_counts_in_top_*`: QC 指标
- `obsm['spatial']`: shape (155,741, 2), float64
- `uns`: 仅 `annotation_colors`

### 3.2 坐标系统 (已验证)
- `obsm['spatial']` 存在 ✅
- X 范围: [-529, -183] (跨度 346 单位)
- Y 范围: [105, 673] (跨度 568 单位)
- **单位: 非原始 0.5μm DNB 坐标!** 已被 bin/缩放
- 推断: E16.5 胚胎 ~15mm, 568 单位 → ~26 μm/unit
- **处理策略: 直接使用原始坐标值，不做额外缩放**
  (坐标已经是某种归一化后的空间单位，下游 spatial_neighbors 会自动适配)

### 3.3 annotation (Ground Truth)
23 个器官/组织类别:
```
Adrenal gland, Blood vessel, Bone, Brain, Cartilage,
Cartilage primordium, Cavity, Choroid plexus, Connective tissue,
Epidermis, GI tract, Heart, Jaw and tooth, Kidney, Liver,
Lung, Meninges, Mucosal epithelium, Muscle, Olfactory epithelium, ...
```

## 4. 已知变体

| 变体 | 差异 | 处理方法 |
|------|------|---------|
| MOSTA h5ad (本数据集) | 预构建，含 annotation | 直接 read_h5ad |
| StereoPy .gef 格式 | BGI 原始格式 | 需要 StereoPy 库 (可选依赖) |
| Bin-level h5ad | 已按 bin 聚合 | 直接用 |
| Cell-level h5ad | 经过细胞分割 | 直接用 |

## 5. 坐标系统

- 坐标已在 `obsm['spatial']` 中 ✅
- 范围: X=[-529, -183], Y=[105, 673]
- 单位: 已缩放的空间单位 (~26 μm/unit，非原始 0.5μm DNB)
- **不需要额外缩放** — 直接使用即可
- 含负值 (X 轴) — 正常，不要过滤

## 6. 加载后 adata 契约

- `adata.X`: shape=(n_cells, n_genes), sparse CSR, float32
- `adata.obsm['spatial']`: shape=(n_cells, 2), float64, 单位=μm
- `adata.obs`: annotation (如果有), 其他元数据
- `adata.uns['spatial_metadata']`: {platform: "stereo_seq", resolution_um: 0.5, has_he: false}

## 7. 预期数据规模

| 指标 | 本数据集 (E16.5 E1S3) 实际值 |
|------|---------------------------|
| n_obs | 155,741 |
| n_vars | 28,579 |
| sparsity | >95% (sparse CSR) |
| 文件大小 | 5.3 GB (因 obs 有 ~500 列 float64) |
| 内存需求 (backed) | ~2 GB |
| 内存需求 (全量) | ~8 GB |
| annotation 类数 | 23 (器官/组织) |
| coord 范围 | 346 × 568 单位 |

## 8. 平台特异注意事项

- **155k cells 不需要 subsample!** (之前假设数百万是错误的)
- 文件 5.3GB 是因为 obs 有 ~500 列 Regulon/Module scores，不是因为 cells 多
- 使用 `backed='r'` 加载后直接 `.to_memory()` 即可（155k cells 内存够用）
- **坐标不需要缩放** — 已经是处理后的空间单位，直接用
- **坐标含负值** (X 轴 [-529, -183]) — 正常，不要过滤
- `annotation` 列是 ground truth (23 类器官/组织)
- 全转录组 (28,579 genes) → 可以做 HVG 选择
- 无 H&E 图像 → VLM 不可用
- obs 中的 Regulon/Module 列是预计算的 SCENIC 结果，分析时可忽略
- `uns` 只有 `annotation_colors`，无 spatial_metadata → loader 需要注入
- 物种: mouse (gene names 是 Title case: Ace2, Foxp2, etc.)
