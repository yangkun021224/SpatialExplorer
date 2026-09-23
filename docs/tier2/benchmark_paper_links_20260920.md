# 新基准论文链接清单（2026-09-20）

**可信度说明**：`实测 200` = 本次用 curl 真实访问过；`未验证` = 因 bioRxiv/Wiley 限流或拒绝，
本次**没有**打开过该页面，链接来自搜索结果原样转录，请你自行核对。

---

## ★ 第一优先：Descoeudres et al. 2026（唯一已拿到完整基线数据的）

**标题**：An explanatory benchmark of spatial domain detection reveals key drivers of method performance
**作者**：Alice Descoeudres, Tomislav Prusina, Noah Schmidt, Van Hoan, Simon Mages, Johanna Klughammer, et al.
**发表**：bioRxiv，2026-03-16
**规模**：26 方法 × 63 切片 × 6 技术 + 1000+ 半合成数据集

| 资源 | 链接 | 本次实测 |
|---|---|---|
| DOI | `10.64898/2026.03.12.710462` | — |
| bioRxiv 页面 | https://www.biorxiv.org/content/10.64898/2026.03.12.710462v1 | **未验证（429）** |
| 全文 HTML | https://www.biorxiv.org/content/10.64898/2026.03.12.710462v1.full | 未验证 |
| PDF | https://www.biorxiv.org/content/biorxiv/early/2026/03/16/2026.03.12.710462.full.pdf | 未验证 |
| **代码 + 基线数据** | **https://github.com/canzarlab/spatial-domain-analysis-framework** | **✅ 实测 200** |
| 配套模拟器 | https://github.com/canzarlab/spatial-domain-simulator | ✅ 实测 200 |

**你要重点找的**：论文的 **Supplementary Note 2** —— 里面是全部 63 个切片的下载出处。
这份我**没拿到**（bioRxiv 429），是当前最大的缺口。

**已下载到本地**（`data/datasets/SDD/_candidate_2026/canzar_explanatory_benchmark/`）：
- `results/scores.csv` 33 MB — 81,721 行，22 数据集 × 1,279 样本 × 31 方法 × 23 指标
- `results/benchmark_data.csv` — 运行时/内存（**不是精度**）
- `config/{datasets,samples,methods,technology_meta}.csv`

---

## 其余候选（按我们缺基线的功能排序）

### 细胞通讯 CCI（我们 218 条目标 0 条可直接比）

| 论文 | 链接 | 实测 |
|---|---|---|
| Benchmarking tools for deciphering cellular crosstalk in spatially-resolved transcriptomics（Genome Biology, 2026-04-08） | https://link.springer.com/article/10.1186/s13059-026-04063-5 | ✅ 200（仅 3 KB，疑跳转壳） |
| SpatialCCCbench: Standardized Metrics for the Systematic Evaluation of Spatial Cell-Cell Communication Methods（bioRxiv 2026-05-22） | https://www.biorxiv.org/content/10.64898/2026.05.19.724475v1 | **未验证（429）** |

### 解卷积（我们 72 条目标 0 条可直接比）

| 论文 | 链接 | 实测 |
|---|---|---|
| Benchmarking cell type deconvolution in spatial transcriptomics and application to cancer immunotherapy（bioRxiv 2026-01） | https://www.biorxiv.org/content/10.64898/2026.01.13.699379v1 | 未验证 |
| Systematic evaluation of robustness of deconvolution methods for spatial transcriptomics data in case of cell type mismatch（bioRxiv, v2 2026-06） | https://www.biorxiv.org/content/10.1101/2025.08.12.669903v2 | 未验证 |

### 细胞类型注释（我们 2 条目标 0 条可直接比）

| 论文 | 链接 | 实测 |
|---|---|---|
| Benchmarking cell type annotation in spatial transcriptomics: resolving cellular hierarchies, biological fidelity, and dynamic cell states（bioRxiv 2026-06-22） | DOI `10.64898/2026.06.16.732716` | 未验证 |
| Systematic evaluation of spatial transcriptomic annotation…（Frontiers in Bioinformatics 2026） | https://www.frontiersin.org/journals/bioinformatics/articles/10.3389/fbinf.2026.1880333/full | 未验证 |

### 空间聚类 / 域识别（补充第一优先那篇）

| 论文 | 链接 | 实测 |
|---|---|---|
| A comprehensive benchmarking for spatially resolved transcriptomics clustering methods across variable technologies, organs, and replicates（iMeta, 2025-10-09）**14 方法 × ~600 数据集 × 10 技术 × 8 器官** | https://onlinelibrary.wiley.com/doi/10.1002/imt2.70084 | ❌ **403 拒绝** |
| Benchmarking niche identification via domain segmentation（bioRxiv 2026-03-02）16 方法，CosMx 淋巴结 | https://www.biorxiv.org/content/10.64898/2026.02.27.708202v1.full | 未验证 |

---

## 附：我们已有的 4 个基准（本地 69 GB，供你一并整理）

| 基准 | 论文 | 代码/数据 |
|---|---|---|
| SDMBench | Yuan et al., Nature Methods | https://github.com/zhaofangyuan98/SDMBench（✅ 实测 200） |
| BenchmarkST | Hu et al. 2024 | 本地 `data/datasets/SDD/BenchmarkST/` |
| NAR2025 | Kang et al., NAR 2025 | 本地 `data/datasets/SDD/NAR2025_Benchmark/` |
| iSTBench | Genome Biology 2025 | 本地 `data/datasets/SDD/iSTBench/` |

搜索中另外出现、未深入的仓库：
- https://github.com/BMILAB/Benchmark_ST_analysis
- https://github.com/YOU-k/cadasSTre（跨平台测序型空间转录组基准数据）

---

## 收集时建议优先拿的三样

1. **Supplementary Note 2**（Descoeudres 2026）—— 63 切片的下载出处，当前最大缺口
2. **iMeta 2025 的补充材料** —— 600 个数据集的逐方法指标表（Wiley 403，需你的机构权限）
3. **各篇的 Data/Code Availability 段落** —— 判断基线数字是否随文发布（这是能否做正面对比的前提）
