# Xenium 标准输入格式规范

## 1. 平台概述
- 平台: 10x Genomics Xenium
- 分辨率: 单细胞 (~1μm 精度)
- 类型: single-cell (targeted panel)
- 基因组覆盖: 靶向 panel (280-300 genes)
- 像素大小: 0.2125 μm/pixel (来自 experiment.xenium)

## 2. 必需文件

| 文件 | 格式 | 必需? | 说明 |
|------|------|:-----:|------|
| `cell_feature_matrix.h5` | HDF5 (10x format) | ✅ | 表达矩阵 (cells × genes) |
| `cells.parquet` | Parquet | ✅ | 细胞坐标 + 形态学指标 |
| `experiment.xenium` | JSON | 可选 | 实验元数据 (含 pixel_size) |
| `gene_panel.json` | JSON | 可选 | 基因 panel 信息 |
| `transcripts.parquet` | Parquet | 可选 | 单分子转录本 (1.3GB, 通常不加载) |
| `cell_boundaries.parquet` | Parquet | 可选 | 细胞边界多边形 |
| `nucleus_boundaries.parquet` | Parquet | 可选 | 细胞核边界多边形 |
| `he_image.ome.tif` | OME-TIFF | 可选 | H&E 金字塔图像 (5.2GB) |
| `morphology_mip.ome.tif` | OME-TIFF | 可选 | DAPI MIP 图像 |

## 3. 文件格式详解

### 3.1 cell_feature_matrix.h5
- 格式: 标准 10x HDF5 (可用 `scanpy.read_10x_h5()` 读取)
- 矩阵方向: cells × genes
- 值: integer raw counts (transcript counts per cell per gene)
- 基因数: 280 (predesigned panel) + 可能的 custom add-on
- 细胞数: 574,852 (IDC dataset)

### 3.2 cells.parquet
- 格式: Apache Parquet (需要 pyarrow)
- 列名 (Xenium v1):
  - `cell_id`: string, 唯一细胞标识符
  - `x_centroid`: float64, X 坐标 (**单位: 微米**)
  - `y_centroid`: float64, Y 坐标 (**单位: 微米**)
  - `transcript_counts`: int, 总转录本数
  - `control_probe_counts`: int, 对照探针计数
  - `control_codeword_counts`: int, 对照码字计数
  - `total_counts`: int, 总计数
  - `cell_area`: float, 细胞面积 (μm²)
  - `nucleus_area`: float, 细胞核面积 (μm²)

### 3.3 experiment.xenium
```json
{
    "num_cells": 574852,
    "transcripts_per_cell": 105.0,
    "pixel_size": 0.2125,
    "panel_num_targets_predesigned": 280,
    "panel_num_targets_custom": 0,
    "panel_organism": "Human",
    "panel_tissue_type": "Breast"
}
```

### 3.4 gene_panel.json
- 结构: `{"metadata": {...}, "payload": {"targets": [...]}}`
- 每个 target: `{"type": {"data": {"id": "ENSG...", "name": "GENE_SYMBOL"}}, ...}`
- 总 targets: 300 (280 predesigned + 20 control/negative)

## 4. 已知变体

| 变体 | 差异 | 处理方法 |
|------|------|---------|
| Xenium v1 vs v2 | v2 可能有不同列名 | 检查 cell_id/Cell_ID 变体 |
| 有/无 H&E | 某些 run 无 he_image.ome.tif | has_he=False |
| Custom panel | panel_num_targets_custom > 0 | 基因数可能 > 300 |

## 5. 坐标系统

- **cells.parquet 的坐标已经是微米单位** (无需转换!)
- 坐标范围 (IDC): x=[0, 9647], y=[0, 10806] μm
- pixel_size=0.2125 μm/pixel 仅用于图像坐标转换，不影响 cells.parquet

## 6. 加载后 adata 契约

- `adata.X`: shape=(n_cells, 280), sparse CSR, float32
- `adata.obsm['spatial']`: shape=(n_cells, 2), float64, 单位=μm (直接从 cells.parquet)
- `adata.obs`: transcript_counts, control_probe_counts, total_counts, cell_area, nucleus_area
- `adata.uns['spatial_metadata']`: {platform: "xenium", resolution_um: 1.0, has_he: true/false}

## 7. 预期数据规模

| 指标 | 典型范围 | IDC 实际 | ILC 实际 |
|------|---------|---------|---------|
| n_obs | 50,000-500,000 | 574,852 | ~400,000 |
| n_vars | 280-500 | 280 | 280 |
| sparsity | 50-85% | 83.4% | ~80% |
| bbox (μm) | 5,000-15,000 | 9,647 × 10,806 | ~similar |
| median_umi | 50-200 | 105 | ~100 |

## 8. 平台特异注意事项

- **280 基因 targeted panel → 绝对不要做 HVG 选择！** 直接用全部基因
- 不要做 PCA 降维到 50 components（只有 280 个特征，PCA 最多 ~50-100 components）
- 单细胞分辨率 → 适合 niche analysis、cell type annotation，不适合传统 spot-level domain detection
- H&E 图像 5.2GB OME-TIFF → accessor 只读最低金字塔层
- `control_codeword_counts` 列可能含非数值 → 加载后需检查 dtype
- 数据量大 (574k cells) → 建议 subsample 到 200k 用于分析
- Moran's I 计算在 574k cells 上需要 ~2 分钟（spatial graph 构建是瓶颈）
