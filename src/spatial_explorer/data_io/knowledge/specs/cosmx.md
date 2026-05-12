# CosMx 标准输入格式规范

## 1. 平台概述
- 平台: NanoString CosMx SMI (Spatial Molecular Imaging)
- 分辨率: 单细胞 (~1μm 精度)
- 类型: single-cell (targeted panel)
- 基因组覆盖: 靶向 panel (~980 genes)
- 像素大小: 0.18 μm/pixel (NanoString 规格)

## 2. 必需文件

| 文件 | 格式 | 必需? | 说明 |
|------|------|:-----:|------|
| `*_exprMat_file.csv` | CSV | ✅ | 表达矩阵 (fov + cell_ID + genes) |
| `*_metadata_file.csv` | CSV | ✅ | 细胞元数据 + 坐标 |
| `*_fov_positions_file.csv` | CSV | 可选 | FOV 全局位置 |
| `*_tx_file.csv` | CSV | 可选 | 单分子转录本 (非常大, 通常不加载) |
| `CellComposite/CellComposite_F*.jpg` | JPEG | 可选 | per-FOV 合成图像 |

注: NanoString 将文件放在 `*-Flat_files_and_images/` 子目录中。

## 3. 文件格式详解

### 3.1 目录结构
```
<dataset>/
    <Name>-Flat_files_and_images/
        <Name>_exprMat_file.csv
        <Name>_metadata_file.csv
        <Name>_fov_positions_file.csv
        <Name>_tx_file.csv
        CellComposite/
            CellComposite_F001.jpg
            CellComposite_F002.jpg
            ... (32 FOVs)
```

### 3.2 exprMat_file.csv
- 格式: 标准 CSV, 逗号分隔, 带引号
- 第一行: `"fov","cell_ID","AATK","ABL1","ABL2",...` (980 基因)
- 数据行: `1,0,15,38,16,...` (fov=1, cell_ID=0, gene counts)
- 值: integer raw counts
- 行数: 100,323 (1 header + 100,292 cells + 30 行差异可能是 header/footer)

**注意:** `fov` + `cell_ID` 组合是唯一键 (cell_ID 在不同 FOV 间可能重复!)

### 3.3 metadata_file.csv
- 格式: 标准 CSV, 逗号分隔, 带引号
- 列:
  - `"fov"`: int, FOV 编号 (1-32)
  - `"cell_ID"`: int, 细胞编号 (FOV 内唯一)
  - `"Area"`: int, 细胞面积 (像素²)
  - `"AspectRatio"`: float
  - `"CenterX_local_px"`: float, FOV 内局部 X 坐标 (像素)
  - `"CenterY_local_px"`: float, FOV 内局部 Y 坐标 (像素)
  - `"CenterX_global_px"`: float, **全局 X 坐标 (像素)**
  - `"CenterY_global_px"`: float, **全局 Y 坐标 (像素)**
  - `"Width"`, `"Height"`: int
  - `"Mean.MembraneStain"`, `"Max.MembraneStain"`: float, 膜染色强度
  - `"Mean.PanCK"`, `"Max.PanCK"`: float, Pan-CK 蛋白
  - `"Mean.CD45"`, `"Max.CD45"`: float, CD45 蛋白
  - `"Mean.CD3"`, `"Max.CD3"`: float, CD3 蛋白
  - `"Mean.DAPI"`, `"Max.DAPI"`: float, DAPI 核染色
- 行数: 100,293 (1 header + 100,292 cells)

### 3.4 fov_positions_file.csv
- 格式: 标准 CSV, 逗号分隔, 带引号
- 列: `"fov","x_global_px","y_global_px"`
- 行数: 33 (1 header + 32 FOVs)
- 用途: 将 local 坐标转为 global (但 metadata 已有 global 坐标)

示例:
```csv
"fov","x_global_px","y_global_px"
1,3188.89,155216.67
2,8661.11,155216.67
```

### 3.5 CellComposite 图像
- 格式: JPEG, per-FOV
- 命名: `CellComposite_F001.jpg` ~ `CellComposite_F032.jpg`
- 内容: DAPI + 抗体通道合成 (非真 H&E，但可用于形态学分析)
- 数量: 32 个 FOV

## 4. 已知变体

| 变体 | 差异 | 处理方法 |
|------|------|---------|
| Lung5 Rep1 (本数据集) | 标准格式 | 标准流程 |
| Lung5 Rep2 | 同格式，技术重复 | 同上 |
| 其他组织 | 基因 panel 可能不同 | 检查 exprMat 列数 |
| 无 CellComposite | 某些数据集无图像 | has_he=False |

## 5. 坐标系统

- **使用 `CenterX_global_px` / `CenterY_global_px`** (全局像素坐标)
- 像素到微米转换: `coords_um = coords_px * 0.18`
- 坐标范围 (Rep1): x=[3000, 25000] px → [540, 4500] μm
                    y=[150000, 165000] px → [27000, 29700] μm
- 注意: Y 坐标值很大 (>150,000 px) — 这是正常的 (FOV 在 slide 上的绝对位置)

## 6. 加载后 adata 契约

- `adata.X`: shape=(100,292, 980), sparse CSR, float32
- `adata.obsm['spatial']`: shape=(100,292, 2), float64, 单位=μm
- `adata.obs`: fov, cell_ID, Area, AspectRatio, Mean.*/Max.* 蛋白指标
- `adata.uns['spatial_metadata']`: {platform: "cosmx", resolution_um: 1.0, has_he: true}

## 7. 预期数据规模

| 指标 | Rep1 实际 | Rep2 实际 | 典型 CosMx |
|------|----------|----------|-----------|
| n_obs | 100,292 | ~100,000 | 50,000-500,000 |
| n_vars | 980 | 980 | 500-1,000 |
| sparsity | ~60-70% | ~60-70% | 50-75% |
| n_fovs | 32 | 32 | 20-100 |
| 文件大小 (exprMat) | 189 MB | ~190 MB | 100-500 MB |

## 8. 平台特异注意事项

- **980 基因 targeted panel → 不要做 HVG 选择!** 直接用全部基因
- **fov + cell_ID 是复合键** → 构建唯一 cell UID: `f"{fov}_{cell_ID}"`
- **坐标是像素** → 必须乘以 0.18 转微米
- **Y 坐标值很大** (>150,000 px) → 正常，不要过滤
- **蛋白染色指标** (PanCK, CD45, CD3) 可用于粗略细胞类型分类
- **CellComposite 不是真 H&E** → 是多通道荧光合成图，但 VLM 仍可分析
- **exprMat 和 metadata 行数可能有微小差异** (30 行) → 用 fov+cell_ID 做 inner join
- 数据量适中 (100k cells) → 13GB RAM 够用，无需 subsample
- 两个 replicate 可做 cohort 分析 (batch effect / reproducibility)
