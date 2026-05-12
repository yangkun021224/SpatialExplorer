# MERFISH 标准输入格式规范

## 1. 平台概述
- 平台: MERFISH (Multiplexed Error-Robust FISH)
- 分辨率: 单细胞 (~1μm 精度)
- 类型: single-cell (targeted panel)
- 基因组覆盖: 靶向 panel (100-500 genes, 本数据集 162 genes)
- 数据来源: Moffitt et al. 2018 Science (hypothalamic preoptic region)

## 2. 必需文件

| 文件 | 格式 | 必需? | 说明 |
|------|------|:-----:|------|
| `*_merfish_all_cells.csv` | CSV | ✅ | 单个大 CSV 含元数据 + 表达 |

## 3. 文件格式详解

### 3.1 CSV 结构 (Moffitt 格式)
- 格式: 标准 CSV, 逗号分隔, UTF-8
- 行数: 1,027,849 (1 header + 1,027,848 cells)
- 列数: 170
- 文件大小: 984 MB

### 3.2 列布局

**前 9 列 = 元数据:**
| 列号 | 列名 | 类型 | 说明 |
|:----:|------|------|------|
| 1 | Cell_ID | string (UUID) | 唯一细胞标识 |
| 2 | Animal_ID | int | 动物编号 (1-12) |
| 3 | Animal_sex | string | "Female" / "Male" |
| 4 | Behavior | string | "Naive" / "Parenting" / ... |
| 5 | Bregma | float | 脑切片位置 (mm) |
| 6 | Centroid_X | float | X 坐标 (**微米**) |
| 7 | Centroid_Y | float | Y 坐标 (**微米**) |
| 8 | Cell_class | string | 细胞类型 (Ground Truth!) |
| 9 | Neuron_cluster_ID | string | 神经元亚型 (精细分类) |

**第 10-170 列 = 基因表达:**
- 162 个基因列 (Ace2, Adora2a, ..., Vgf)
- 5 个 Blank 对照列 (Blank_1 ~ Blank_5)
- 值: float (normalized expression, 非 raw counts)
- 范围: 0 ~ ~60

### 3.3 Cell_class 唯一值 (Ground Truth)
```
Ambiguous, Astrocyte, Endothelial 1/2/3, Ependymal,
Excitatory, Inhibitory, Microglia, OD Immature 1/2,
OD Mature 1/2/3/4, Pericytes
```
共 16 类

### 3.4 示例行
```csv
Cell_ID,Animal_ID,Animal_sex,Behavior,Bregma,Centroid_X,Centroid_Y,Cell_class,Neuron_cluster_ID,Ace2,...
6749ccb4-...,1,Female,Naive,0.26,-3211.56,2608.54,Astrocyte,,0,1.638,...
```

## 4. 已知变体

| 变体 | 差异 | 处理方法 |
|------|------|---------|
| Moffitt 格式 (本数据集) | 单 CSV, 元数据+表达混合 | 按列号分割 |
| Vizgen MERSCOPE 格式 | 多文件: cell_by_gene.csv + cell_metadata.csv | 分别读取后合并 |
| Allen Institute MERFISH | h5ad 预构建 | 直接 read_h5ad |

## 5. 坐标系统

- Centroid_X, Centroid_Y **已经是微米单位** (无需转换)
- 坐标范围: x=[-4500, 4000], y=[-1500, 8500] (含负值!)
- bbox: ~8,486 × 9,972 μm
- 注意: 坐标可能含负值 (相对于参考点的偏移)

## 6. 加载后 adata 契约

- `adata.X`: shape=(n_cells, 161), sparse CSR, float32 (去掉 Blank 列后)
- `adata.obsm['spatial']`: shape=(n_cells, 2), float64, 单位=μm
- `adata.obs`: Cell_ID, Animal_ID, Animal_sex, Behavior, Bregma, Cell_class, Neuron_cluster_ID
- `adata.uns['spatial_metadata']`: {platform: "merfish", resolution_um: 1.0, has_he: false}
- Ground truth: `adata.obs['Cell_class']` (16 类)

## 7. 预期数据规模

| 指标 | 本数据集实际值 | 典型 MERFISH 范围 |
|------|-------------|-----------------|
| n_obs | 1,027,848 | 50,000-2,000,000 |
| n_vars | 161 (去 Blank 后) | 100-500 |
| sparsity | 63.2% | 40-70% (比 Visium 低很多!) |
| bbox (μm) | 8,486 × 9,972 | 5,000-15,000 |
| median_umi | NaN (normalized data) | N/A |
| 文件大小 | 984 MB | 200MB-2GB |

## 8. 平台特异注意事项

- **162 基因 targeted panel → 不要做 HVG 选择!** 直接用全部基因
- **表达值是 normalized (非 raw counts)** → 不要再做 normalize_total / log1p
- **1M cells → 必须 subsample** (默认 200k) 否则 Moran's I 计算 OOM
- **Blank_1~5 是对照探针** → 从表达矩阵中去除，不参与分析
- **Cell_class 是 ground truth** → 可用于 ARI 评估
- **多动物/多条件** → Animal_ID + Behavior 可做 batch/condition 分析
- **Bregma 是切片位置** → 不同 Bregma 值代表不同脑区切面
- **坐标含负值** → 正常（相对坐标），不要过滤
- **median_umi = NaN** → 因为数据已 normalized，不是 raw counts
- 无 H&E 图像 → VLM 不可用
