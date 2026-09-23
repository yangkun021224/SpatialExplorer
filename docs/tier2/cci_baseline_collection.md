# 细胞通讯（CCI）基线收集结论（2026-09-22）

**结论先行：收集完成。**可对比基线 **14 条**，证据等级 `paper_text_quoted`；
数据集 **9 个**全部到位，其中 8 个与项目原有文件**逐字节相同**。

---

## 一、可对比的基线数字（逐字引自正文，未翻译、未换算）

来源：**Ku et al., Genome Biology 2026;27:163**，`10.1186/s13059-026-04063-5`

### 模拟数据 · 归一化 F1

> "SpaCCI consistently achieved the highest mean normalized F1 scores (**92.7%**; range 86–94%),
> followed by CellPhoneDB v3 (**77.4%**; range 76–79%)"  — p.8

### IPMN 胰腺 · 通路级 F1（按病理分级）

> "Across pathological grades, SpaCCI consistently achieved among the highest average F1 scores
> (**49.8% in low-grade, 79.9% in high-grade, and 87.5% in associated cancer**)"

另一处（同页上文）：某方法 67.5%，其次 **SpaTalk 60.8%**、**SpaCCI 49.8%**。

### Xenium 5K 人肺癌 · native-DB F1

> "Under native-DB settings, **SpaTalk and SCOTIA achieved the highest F1 scores (both 0.67)** …
> These high F1 scores were driven primarily by elevated **recall (0.88 and 0.84**, respectively),
> whereas methods such as **SpatialDM and COMMOT exhibited substantially lower recall
> (0.09 and 0.35**, respectively), resulting in reduced overall F1 performance (**0.16 and 0.49**,
> respectively). **SpaCCI and CellNEST achieved intermediate F1 scores (0.61–0.62)**, maintaining
> moderate precision (0.63–0.54) and recall (0.59–0.74)"

已全部写入 `outputs/baseline_registry.csv`（14 条，`benchmark=GB2026_CCI`）。

## 二、与本项目的对应关系

我们的 CCI 引擎是 **SpaCCI**，而这篇独立基准把它评为模拟数据上综合最好
（归一化 F1 92.7%，居首）。

| 我们的数据集 | 对应论文场景 | 可比基线 |
|---|---|---|
| `ipmn_hg1_cci` | IPMN **high-grade** | **SpaCCI 通路级 F1 = 79.9%** |
| （未跑）IPMN LG1 | IPMN low-grade | SpaCCI 49.8% / SpaTalk 60.8% |
| （未跑）IPMN PDAC3 | IPMN 相关癌 | SpaCCI 87.5% |
| （未跑）Xenium5K 肺癌 | native-DB | SpaCCI 0.61–0.62；最高 SpaTalk/SCOTIA 0.67 |

> ⚠ **更正记录**：本文档初稿曾把 `ipmn_hg1_cci` 与 49.8% 配对。
> **错了**——HG1 是 high-grade，对应 **79.9%**；49.8% 是 low-grade。已修正。

## 三、数据集（9 个，全部为作者处理后产物）

来源：`https://litingku.github.io/Benchmarking-CCI/Data_availability.html`（Google Drive）

作者声明的列结构：
`["x", "y", "celltypeA",..., "celltypeX", "cell_type(dominant cell type)", "GeneA",..., "GeneX"]`

| 数据集 | 规模（实测） | 与项目原有文件 |
|---|---|---|
| IPMN_LG1 / HG1 / PDAC3 | 1002 行 × 19745 列（spot 级，带细胞类型比例） | **逐字节相同** |
| DLPFC 151507/08/09/10 | spot 级 | **逐字节相同** |
| E10.5_E2S1.MOSTA | 单细胞级 | **逐字节相同** |
| Xenium5K_cropped | 44704 行 × 5006 列（单细胞级） | **🆕 新增**，430 MB |

**关键事实**：8/9 与项目原有文件逐字节相同 —— 说明我们此前的 CCI 运行
**用的就是论文作者处理好的那份数据**，预处理与细胞类型注释口径本来就一致，
对比在数据侧是合法的。

新增的 Xenium5K 已存入 `data/functions/cci/data/`。

## 四、SpatialCCCbench：拿不到，不采用

bioRxiv `10.64898/2026.05.19.724475`。其 Availability of data and materials 写着：

> "The code used in this study is publicly available in the SpatialCCCbench repository
> (https://github.com/sgrazros/spatial-ccc-resource)"

**实测（2026-09-22）**：

```
GET repos/sgrazros/spatial-ccc-resource  →  404 Not Found
GET users/sgrazros                       →  404 Not Found
```

**仓库与账号均不存在。** 论文声称的代码与模拟数据仓库无法访问。
搜到一个 `qqz-coding/Spatialcccbench`，**非论文作者**，来源不明，不予采用。
该论文本次**不纳入基线**。

## 五、必须一并披露的局限

1. **这篇没有发布逐方法逐数据集的性能表。** 正文 Table 1 是工具介绍表；
   补充材料 MOESM1（8 MB、961 行）是**纯图注**，数字在箱线图图像里；
   MOESM2 是 KEGG 通路的文献注释。GitHub/Zenodo 是 9 个工具的运行教程。
2. 因此这 14 条基线是**正文明确写出的散点**，证据等级 `paper_text_quoted`，
   **弱于** BenchmarkST 的 `raw_reproducibility_table`（20 次重复原始值）。
   引用时必须标明等级，不得与 SDD 的基线混为一谈。
3. **其余 218 条 CCI 目标仍为 `pending`**，本次未推进。
4. 若要完整的逐方法对比，只能按仓库教程自行跑 9 个工具 —— 本次**不做**。
