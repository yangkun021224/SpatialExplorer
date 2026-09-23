# 细胞通讯（CCI）基线 — 结论（2026-09-22 修订）

**基准**：Ku et al., *Genome Biology* 2026;27:163 · `10.1186/s13059-026-04063-5`
**权威数字**：`data/functions/cci/baseline/gb2026_cci_values.csv`（189 条）→ `outputs/baseline_registry.csv`
**表格**：`data/functions/cci/baseline/细胞通讯基线表_20260922.xlsx`
**素材索引**：`data/functions/cci/README.md`

---

## 一、本次修订纠正的两个错误

初版（本日早些时候）只引了正文 14 个散点，并据此判断"只有一格能对比"。核对论文图后推翻：

**错误 1 — IPMN 靶值对错了口径。**
`ipmn_hg1_cci` 是单张 HG1，我却对到正文的 **79.9%**；而 79.9% 是 HG1+HG2+HG3 的均值（S33B）。
单张 HG1 的正确靶值是 **0.82**（Fig 3B）。

| 口径 | 面板 | SpaCCI | 我们本地 |
|---|---|---|---|
| **单样本 LG1 / HG1 / PDAC3** | **Fig 3B** | **0.57 / 0.82 / 0.88** | ✅ 就是这三张 |
| 同级全样本均值 | S33B | 49.8% / 79.9% / 87.5% | ❌ 缺 LG2/3、HG2/3、PDAC1/2 |

**错误 2 — 把 Jaccard 当成了通路 F1。**
原文：*"In associated cancer samples, SCOTIA demonstrated the highest overlap (67.5%), followed by
SpaTalk (60.8%) and SpaCCI (49.8%) (Fig. S33A)"* —— 这是**相关癌的 Jaccard overlap**，
我却记成了"SpaTalk 低级别通路 F1 60.8%"。
陷阱在于 **SpaCCI 的相关癌 Jaccard 也是 49.8%**，与其低级别通路 F1 同值。

---

## 二、现在有 189 条，不是 14 条

论文正文只给散点，但**逐方法逐数据集的数字全在图里**，截图都在 `paper_information/`。
已全部提取入表，并**逐格人工复核**了其中四张（Fig 3B / S33B / S36B / S37B），结果与提取稿完全一致。

| 等级 | 条数 | 来源 |
|---|---:|---|
| `figure_verified` | 175 | S36B / Fig3B / S33B / S37B / S38B / Fig2C-D |
| `paper_text_quoted` | 14 | 正文逐字 |

两者**都弱于** BenchmarkST 的 `raw_reproducibility_table`（20 次重复原始值），出图时不得混报。

---

## 三、可直接对打的靶值（本地有数据的数据集）

| 方法 | DLPFC 四片均值 | IPMN LG1 | IPMN HG1 | IPMN PDAC3 | MOSTA | Xenium |
|---|---:|---:|---:|---:|---:|---:|
| **SpaCCI** ★ | 0.492 | **0.57** | 0.82 | 0.88 | **0.523** | 0.611 |
| CellPhoneDB_v3 | **0.494** | 0.43 | **0.89** | 0.82 | 0.511 | 0.611 |
| CellNEST | 0.436 | **0.57** | 0.82 | 0.88 | 0.500 | 0.625 |
| SCOTIA | 0.409 | 0.46 | 0.75 | 0.78 | 0.449 | 0.671 |
| COMMOT | 0.364 | 0.46 | 0.82 | 0.88 | 0.515 | 0.495 |
| CellChat_v2 | 0.269 | 0.36 | 0.82 | 0.88 | 0.505 | 0.650 |
| SpatialDM | 0.234 | 0.50 | 0.20 | 0.25 | 0.474 | 0.160 |
| SpaTalk | 0.150 | 0.43 | 0.84 | 0.78 | 0.456 | **0.674** |
| NicheDE | 0.137 | 0.36 | 0.46 | 0.82 | 0.513 | 0.654 |

★ = 本项目 CCI 引擎所用工具。MOSTA/Xenium 为 F1，其余为通路 F1。
CellNEST 的 MOSTA/Xenium 取 top100% 档（另有 top20/40/60/80 四档，见全表）。

---

## 四、SpaCCI 的真实位置（两侧都报）

| 场景 | SpaCCI | 名次 |
|---|---|---|
| 模拟·单细胞 | 92.7% | **第 1**（第 2 名 CellPhoneDB 77.4%） |
| 模拟·Spot | 82.1% | **第 1**（第 2 名 SpaTalk 72.4%） |
| MOSTA | F1 0.523 | **第 1** |
| IPMN 同级均值 | 75.7% | **并列第 1**（与 CellNEST） |
| DLPFC 四片均值 | 49.2% | 第 2（CellPhoneDB 49.4%） |
| **Xenium 人肺癌** | **0.611** | **并列第 6**，低于 SpaTalk/SCOTIA 的 0.67 |

模拟数据上压倒性领先，真实数据上 Xenium 是明显短板。**不得只报有利的一侧。**

---

## 五、仍然缺的

1. 工具注册表 **6/9** —— SCOTIA、NicheDE、CellNEST 有源码未注册
2. 流水线只注册 **2/9** 数据集
3. 只有 **1/9** 转成 h5ad
4. 模拟数据论文未发布，无法复现
5. SpatialCCCbench 不纳入：仓库与账号实测均 404（2026-09-22），PDF 存 `reference/`
