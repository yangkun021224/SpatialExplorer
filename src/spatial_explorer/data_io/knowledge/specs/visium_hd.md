# Visium HD 标准输入格式规范

## 1. 平台概述
- 平台: 10x Genomics Visium HD
- 分辨率: 多分辨率 (2μm / 8μm / 16μm bins)
- 类型: bin-level (每个 bin 含 0-N 个细胞，取决于 bin 大小)
- 基因组覆盖: 全转录组 (~19,000 genes)
- 特点: 比标准 Visium 分辨率高 3-27 倍

## 2. 必需文件

| 文件 | 格式 | 必需? | 说明 |
|------|------|:-----:|------|
| `binned_outputs/square_XXXum/filtered_feature_bc_matrix.h5` | HDF5 (10x) | ✅ | 表达矩阵 |
| `binned_outputs/square_XXXum/spatial/tissue_positions.parquet` | Parquet | ✅ | bin 坐标 |
| `binned_outputs/square_XXXum/spatial/scalefactors_json.json` | JSON | ✅ | 缩放因子 |
| `spatial/tissue_hires_image.png` | PNG | 可选 | H&E 图像 (共享) |
| `spatial/tissue_lowres_image.png` | PNG | 可选 | H&E 低分辨率 |
| `Visium_HD_*_feature_slice.h5` | HDF5 | 可选 | 全分辨率 slice (非常大) |

## 3. 文件格式详解

### 3.1 目录结构
```
<dataset>/
    binned_outputs/
        square_002um/           # 2μm bins (最高分辨率, ~4M bins, 696MB)
            filtered_feature_bc_matrix.h5
            spatial/
                tissue_positions.parquet
                scalefactors_json.json
        square_008um/           # 8μm bins (~250k bins, 463MB)
            ...
        square_016um/           # 16μm bins (~60k bins, 317MB) ← 推荐默认
            ...
    spatial/                    # 共享 H&E 图像
        tissue_hires_image.png
        tissue_lowres_image.png
        cytassist_image.tiff
        aligned_tissue_image.jpg
```

### 3.2 scalefactors_json.json (16μm bin 示例)
```json
{
    "spot_diameter_fullres": 58.455,    // bin 直径 (fullres 像素)
    "bin_size_um": 16.0,               // bin 大小 (微米)
    "microns_per_pixel": 0.2737,       // 像素到微米转换因子
    "tissue_lowres_scalef": 0.01824,
    "fiducial_diameter_fullres": 1205.6,
    "tissue_hires_scalef": 0.18244,
    "regist_target_img_scalef": 0.18244
}
```

### 3.3 tissue_positions.parquet
- 格式: Apache Parquet (需要 pyarrow)
- 列: `barcode, in_tissue, array_row, array_col, pxl_row_in_fullres, pxl_col_in_fullres`
- 坐标单位: fullres 像素
- 转换: `coords_um = coords_pixel * microns_per_pixel`

### 3.4 filtered_feature_bc_matrix.h5
- 格式: 标准 10x HDF5 (用 `scanpy.read_10x_h5()`)
- 矩阵方向: bins × genes
- 值: integer raw counts

## 4. 已知变体

| 变体 | 差异 | 处理方法 |
|------|------|---------|
| FF (Fresh Frozen) | 3.1GB 总大小 | 标准流程 |
| FFPE | 1.5GB 总大小 | 标准流程 (同格式) |
| 缺少 2μm bin | 某些数据集只有 8μm/16μm | 检查目录存在性 |

## 5. 坐标转换

```python
# 从 tissue_positions.parquet 的 fullres 像素转微米:
microns_per_pixel = scalefactors["microns_per_pixel"]  # 0.2737
coords_um = np.column_stack([
    positions["pxl_col_in_fullres"] * microns_per_pixel,
    positions["pxl_row_in_fullres"] * microns_per_pixel,
])
```

## 6. 加载后 adata 契约

- `adata.X`: shape=(n_bins, n_genes), sparse CSR, float32
- `adata.obsm['spatial']`: shape=(n_bins, 2), float64, 单位=μm
- `adata.obs`: in_tissue (bool)
- `adata.uns['spatial_metadata']`: {platform: "visium_hd", resolution_um: 16.0, has_he: true}

## 7. 预期数据规模

| Bin 大小 | n_bins (FF) | n_bins (FFPE) | 内存需求 | 推荐? |
|---------|------------|--------------|---------|:-----:|
| 2μm | ~4,000,000 | ~1,500,000 | >32GB | ❌ OOM |
| 8μm | ~250,000 | ~100,000 | ~10GB | ⚠️ 勉强 |
| **16μm** | **~60,000** | **~30,000** | **~2GB** | **✅ 推荐** |

## 8. 平台特异注意事项

- **默认使用 16μm bin** (13GB RAM 机器的安全选择)
- 全转录组 (~19k genes) → 可以做 HVG 选择
- `in_tissue` 列很重要 → 过滤 `in_tissue=True` 的 bins 再分析
- H&E 图像在 `spatial/` 共享目录（不在 binned_outputs 内）
- tissue_positions.parquet 需要 pyarrow 依赖
- 坐标用 `pxl_col_in_fullres` (X) 和 `pxl_row_in_fullres` (Y) — 注意 col=X, row=Y
- 比标准 Visium 数据量大 10-100 倍 → Moran's I 计算可能很慢
- 2μm bin 的 tissue_positions.parquet 有 161MB → 加载本身就需要大量内存
