# Visium 标准输入格式规范

## 1. 平台概述
- 平台: 10x Genomics Visium
- 分辨率: ~55μm spot diameter, ~100μm center-to-center
- 类型: spot-level (每个 spot 含 5-10 个细胞)
- 基因组覆盖: 全转录组 (~18,000-33,000 genes)

## 2. 必需文件

| 文件 | 格式 | 必需? | 说明 |
|------|------|:-----:|------|
| `*_filtered_feature_bc_matrix.h5` | HDF5 (10x format) | ✅ | 表达矩阵 |
| `spatial/scalefactors_json.json` | JSON | ✅ | 坐标缩放因子 |
| `spatial/tissue_positions_list.csv` | CSV (无 header) | ✅ | spot 坐标 |
| `spatial/tissue_hires_image.png` | PNG | 可选 | H&E 高分辨率图 |
| `spatial/tissue_lowres_image.png` | PNG | 可选 | H&E 低分辨率图 |

## 3. 文件格式详解

### 3.1 表达矩阵 (filtered_feature_bc_matrix.h5)
- 格式: 10x HDF5 (可用 `scanpy.read_10x_h5()` 或 `scanpy.read_h5ad()` 读取)
- 注意: DLPFC 的 .h5 文件实际是 h5ad 格式（含 AnnData groups），需先尝试 `read_h5ad`
- 矩阵方向: cells × genes (标准 AnnData 方向)
- 值: integer raw counts

### 3.2 scalefactors_json.json
```json
{
    "spot_diameter_fullres": 96.4,      // spot 直径 (fullres 像素)
    "tissue_hires_scalef": 0.15,        // hires 图缩放因子
    "fiducial_diameter_fullres": 144.6, // 基准点直径
    "tissue_lowres_scalef": 0.045       // lowres 图缩放因子
}
```
- 坐标转换: `microns_per_pixel = 55.0 / spot_diameter_fullres`

### 3.3 tissue_positions_list.csv
- 格式: CSV, **无 header 行**
- 列: `barcode, in_tissue, array_row, array_col, pxl_row_in_fullres, pxl_col_in_fullres`
- 分隔符: 逗号
- 坐标单位: fullres 像素
- 行数: 4992 (标准 Visium slide 的全部 spot，含 tissue 外的)

示例:
```
ACGCCTGACACGCGCT-1,0,0,0,2427,2811
TACCGATCCAACACTT-1,0,1,1,2547,2879
```

## 4. 已知变体

| 变体 | 差异 | 处理方法 |
|------|------|---------|
| DLPFC .h5 实际是 h5ad | `read_10x_h5` 失败 | 先尝试 `read_h5ad`，失败再 `read_visium` |
| squidpy cache (mouse_brain) | 预构建 .h5ad，含 `uns['spatial']` | 直接 `read_h5ad`，坐标已在 obsm |
| 无 spatial/ 目录 | 某些 h5ad 已内嵌坐标 | 检查 `adata.obsm['spatial']` 是否已存在 |

## 5. 坐标转换

```python
# 从 fullres 像素转微米:
spot_diameter_fullres = scalefactors["spot_diameter_fullres"]
microns_per_pixel = 55.0 / spot_diameter_fullres  # 55μm 是 Visium spot 直径
coords_um = coords_pixel * microns_per_pixel
```

## 6. 加载后 adata 契约

- `adata.X`: shape=(n_spots, n_genes), sparse CSR, float32, raw counts
- `adata.obsm['spatial']`: shape=(n_spots, 2), float64, 单位=μm
- `adata.obs`: 含 in_tissue (bool), array_row, array_col
- `adata.uns['spatial_metadata']`: {platform: "visium", resolution_um: 55.0, has_he: true/false, coord_unit: "um"}

## 7. 预期数据规模

| 指标 | 典型范围 | DLPFC 实际 | breast_cancer 实际 | mouse_brain 实际 |
|------|---------|-----------|------------------|-----------------|
| n_obs | 500-5000 | 2,893 | 3,798 | 2,688 |
| n_vars | 15,000-33,000 | 18,792 | 32,738 | 19,465 |
| sparsity | 85-95% | ~90% | ~92% | ~88% |
| bbox (μm) | 3,000-7,000 | ~5,000 | ~6,000 | ~5,500 |

## 8. 平台特异注意事项

- Visium 是 spot-level 数据，每个 spot 含多个细胞 → 适合 domain detection，不适合单细胞分析
- `cluster` / `leiden` 列是预存注释，不是 agent 产出
- H&E 图像通过 `VisiumAccessor` 提取（从 `uns['spatial']` 或磁盘 PNG）
- 标准分析流程: preprocessing → spatial domain detection → DE → pathway enrichment
