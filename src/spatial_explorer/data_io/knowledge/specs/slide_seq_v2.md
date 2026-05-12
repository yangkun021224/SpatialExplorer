# Slide-seq v2 标准输入格式规范

## 1. 平台概述
- 平台: Slide-seq v2 (Stickels et al. 2021 Nature Biotechnology)
- 分辨率: ~10μm bead diameter
- 类型: bead-level (每个 bead 含 1-5 个细胞)
- 基因组覆盖: 全转录组 (~20,000-23,000 genes)
- 特点: 高稀疏度 (98%+), 无 H&E 图像

## 2. 必需文件

| 文件 | 格式 | 必需? | 说明 |
|------|------|:-----:|------|
| `*.digital_expression.txt.gz` | gzipped TSV | ✅ | 表达矩阵 (genes × beads, 转置!) |
| `*_bead_locations.csv` 或 `*_coords.csv` | CSV (格式不统一!) | ✅ | bead 坐标 |
| `*RCTD*.csv` | CSV | 可选 | RCTD 细胞类型注释 |

## 3. 文件格式详解

### 3.1 表达矩阵 (digital_expression.txt.gz)
- 格式: gzipped tab-separated values
- **方向: genes × beads (需要转置为 beads × genes!)**
- 第一行 (header): `GENE\tbarcode1\tbarcode2\t...`
- 后续行: `gene_name\tcount1\tcount2\t...`
- 值: integer raw counts (大量 0)
- 分隔符: TAB (\t)

| Puck | 基因数 | Bead数 | 文件大小 | 稀疏度 |
|------|--------|--------|---------|--------|
| hippocampus | 23,264 | 53,208 | 36MB gz | 1.81% |
| olfactory_bulb | 21,220 | 21,724 | 14MB gz | 未测 |
| somatosensory | 22,542 | 42,550 | 27MB gz | 未测 |

### 3.2 坐标文件 (⚠️ 三个 puck 格式不同!)

#### 变体 A: hippocampus (Puck_200115_08_bead_locations.csv)
```
格式: 混合分隔符!
  Header 行: TAB 分隔 → "barcodes\txcoord\tycoord"  (十六进制: 09 = TAB)
  Data 行:   COMMA 分隔 → "AACGTCATAATCGT,888.95,3219.5"
列顺序: barcode, xcoord, ycoord (barcode 在第1列, 无 index)
行数: 53,209 (1 header + 53,208 data)
```

**解析方法:**
```python
# 必须跳过 tab-separated header, 用 comma 读 data
df = pd.read_csv(file, skiprows=1, header=None, names=['barcode', 'xcoord', 'ycoord'])
```

#### 变体 B: olfactory_bulb / somatosensory (标准 CSV)
```
格式: 纯 COMMA 分隔 (标准 CSV)
  Header: ",xcoord,ycoord,barcode"
  Data:   "0,10.298,3031.2,TTTTTTTTTTTTTT"
列顺序: index, xcoord, ycoord, barcode (barcode 在第4列, 有 index)
行数: 21,725 / 42,551
```

**解析方法:**
```python
df = pd.read_csv(file, index_col=0)
# df.columns = ['xcoord', 'ycoord', 'barcode']
```

### 3.3 RCTD 注释 (ssHippo_RCTD.csv, 仅 hippocampus)
- 格式: 标准 CSV, 逗号分隔
- 列: `(unnamed_index), spot_class, celltype_1, celltype_2`
- 行数: 41,798 (不是全部 53,208 beads — 78.6% 覆盖率)
- spot_class: doublet_certain / singlet / reject
- celltype_1: 20 种 (Ec, A, CA1, CA3, DG, Interneuron, ...)
- celltype_2: 23 种

## 4. Barcode 对齐验证

三个 puck 的 barcode 在 expression header 和 coords 文件中**顺序完全一致**:
- hippocampus: expression header barcodes == bead_locations 第1列 (53,208 个)
- olfactory_bulb: expression header barcodes == bead_locations.barcode 列 (21,724 个)
- somatosensory: expression header barcodes == coords.barcode 列 (42,550 个)

## 5. 坐标系统

- 坐标范围 (hippocampus): x=[0, ~5500], y=[0, ~5500]
- 单位: puck 任意单位
- 文献中通常直接当微米使用 (近似: puck 直径 ~3mm, 坐标范围 ~5500 → 1 单位 ≈ 0.545μm)
- **实际处理: 直接当微米用** (Rodriques et al. 论文中的惯例)

## 6. 加载后 adata 契约

- `adata.X`: shape=(n_beads, n_genes), sparse CSR, float32
- `adata.obsm['spatial']`: shape=(n_beads, 2), float64, 单位=μm (直接用坐标值)
- `adata.obs`: spot_class, celltype_1, celltype_2 (如果有 RCTD)
- `adata.uns['spatial_metadata']`: {platform: "slide_seq", resolution_um: 10.0, has_he: false}

## 7. 预期数据规模

| 指标 | hippocampus | olfactory_bulb | somatosensory |
|------|------------|----------------|---------------|
| n_obs | 53,208 | 21,724 | 42,550 |
| n_vars | 23,264 | 21,220 | 22,542 |
| sparsity | 98.2% | ~98% | ~98% |
| bbox (μm) | ~5,500 × 5,500 | ~5,000 × 5,000 | ~5,000 × 5,000 |
| 文件大小 | 36MB gz | 14MB gz | 27MB gz |

## 8. 平台特异注意事项

- **表达矩阵是转置的** (genes × beads) → 必须转置后才能构建 AnnData
- **坐标文件格式不统一** → 必须检测分隔符和列顺序
- **hippocampus 的混合分隔符** 是最大陷阱 (header TAB, data COMMA)
- 高稀疏度 (98%+) → 必须用 sparse 读取，否则 OOM
- 全转录组 (23k genes) → 可以做 HVG 选择
- 无 H&E 图像 → VLM 不可用
- RCTD 注释只覆盖 78.6% beads → 用作 ground truth 时注意 NaN
- 数据量中等 (53k beads) → 13GB RAM 够用（用 sparse 读取）
- `TTTTTTTTTTTTTT` barcode 是 poly-T 对照 → 可能需要过滤
