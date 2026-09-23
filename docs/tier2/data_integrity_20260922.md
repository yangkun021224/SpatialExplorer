# 数据集完整性核验（2026-09-22）

不只看文件在不在，而是**逐个打开、记录形状、核对真值结构**。
工具：`scripts/verify_dataset_integrity.py`，结果在 `outputs/data_integrity/*.csv`。

---

## 一、核验结果

| 功能 | 核验数量 | 结果 | 真值形式 |
|---|---|---|---|
| **SVG** | 50 个 h5ad | **50/50 OK** | `var['spatial_var']` 基因级 0/1 |
| **SDD（DLPFC-12）** | 12 个 h5ad | **12/12 OK** | `obs['original_domain']` |
| **细胞通讯** | 12 个 CSV | **12/12 OK** | 无（通路富集事后打分） |
| **细胞类型注释** | 11 个 h5ad | **8 空间 + 3 参考 OK** | `obs['celltype']` / `obs['region']` |
| **反卷积（seqFISH+）** | 3 个文件 | **发现源数据缺陷，见第三节** | 独立比例矩阵 CSV |

### 关键核对：DLPFC-12 的 K 与文献一致
151507–151510 = **7 层**，151669–151672 = **5 层**，151673–151676 = **7 层**。
与 DLPFC 公认标注完全一致，说明这 12 片不是错版。

### SVG 真值在基因上，不在 spot 上
`var['spatial_var']` 每个基因 0/1。50 个数据集里阳性基因数 500 或 1000，
与 `n_vars` 525 / 1050 对应（一半是阳性）。结构正确。

### 细胞类型注释的 3 个"无空间坐标"文件是 scRNA 参考
`hypothalamic_sc.h5ad`、`mouse_LD_P60.h5ad`、`VISP_ss2.h5ad`——
靶值文件里写明 "reference hypothalamic_sc.h5ad"，对得上，**不是缺陷**。

---

## 二、反卷积 seqFISH+ 的源数据缺陷

**三条已核实的事实：**

1. **参考 scRNA 只有 6 种细胞类型，真值比例矩阵有 7 种。**
   参考：`Olig 699 / eNeuron 399 / endo_mural 202 / iNeuron 164 / astrocytes 143 / microglia 84`
   真值：`iNeuron, eNeuron, OPC, Olig, astrocyte, endo_mural, microglia`
   **参考完全没有 OPC**，而 OPC 在真值里均值 2.43%，在 11/71 个 spot 上非零（0.083–0.333）。

2. **命名不一致：真值写 `astrocyte`，参考写 `astrocytes`。** 直接按名字 join 会丢这一类。

3. **缺陷在基准发布的原始文件里，不是我们预处理引入的。**
   `_seqfish_blind_build/somatosensory_sc_labels.txt`（原始标签）只有 6 种；
   `_seqfish_blind_build/groudtruth_cell_percentage.txt`（原始真值）表头 7 列含 OPC。
   我们的 `seqfish_reference.h5ad` 如实复刻了源文件。

**影响（假设其余 6 类预测得完全正确，OPC 只能为 0）：**

| 口径 | 误差下限 |
|---|---|
| JS 距离（base=2） | 0.0437 |
| JS 散度（base=2） | 0.0131 |
| JS 距离（自然对数） | 0.0364 |
| JS 散度（自然对数） | 0.0091 |
| RMSE | 0.0324 |

论文 seqFISH+ 靶值：JSD 最好 RCTD **0.01**，最差 Stdeconvolve 0.36。

> **不下"靶值不可达"的结论。** 最宽松口径（JS 散度/自然对数）下限 0.0091 略低于 0.01，
> 到底可不可达**取决于论文用的是哪种 JSD 定义，这一点尚未查证**。
> 已确定的只是：**存在一个非零误差下限，且 OPC 非零的 11 个 spot 上 JS 距离下限高达 0.28。**

**待办（不在本次范围）：** 查 Nature Communications 2023;14:1548 的 Methods，确认 JSD 定义；
并确认论文跑 RCTD 时用的参考是否包含 OPC（若包含，则我们手里这份参考与论文不是同一份）。

---

## 三、核验器本身的两次误判（已修）

判据写错比不检查更危险，两次都记下来：

1. **把 scRNA 参考判成"✗无空间坐标"** —— 参考文件本来就没有空间坐标。
   已改为：无空间坐标 + 有细胞类型标注 + 基因数 > 5000 → 判为 `参考_scRNA`。
2. **把 SVG 判成"无真值列"** —— SVG 真值在 `var` 上不在 `obs` 上。
   已加 `VAR_TRUTH_HINTS` 识别基因级真值。

---

## 四、尚未核验

- 反卷积 `figure_3b_merfish`（还在 `data/functions/deconv/data/MERFISH.zip` 里）
- SDD 的 DLPFC-12 以外部分（SDMBench 40 数据集、NAR2025 36 个、BenchmarkST 35 个）
- 细胞通讯的 9 个 CSV 只验了行列数，未验基因名/spot 名是否与论文一致
