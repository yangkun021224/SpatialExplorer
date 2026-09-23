# 八个功能的数据收集状态（2026-09-22 实测）

逐个功能核对：靶值从哪来、原始数据集在不在本地、还缺什么。
**结论：能收的基本收完了。缺的三个不是没收，是领域里没有可收的竞赛基准。**

---

## 一、总表

| 功能 | 基准论文 | 靶值 | 原始数据集 | 本地 | 状态 |
|---|---|---:|---|:--:|---|
| **细胞通讯** | Genome Biology 2026;27:163 | 189 | 9 个处理后 CSV | ✅ 9/9 | **已核已冻结** |
| **SVG** | Genome Biology 2025（Li & Pinello） | 1362 | 50 个模拟数据集 | ✅ 50/50 | 齐 |
| **空间域 SDD** | SDMBench / iSTBench / NAR2025 / BenchmarkST | 70 | 4 大基准 69 GB | ✅ | 齐 |
| **反卷积** | Nature Communications 2023;14:1548 | 72 | seqFISH+ / MERFISH 模拟 | ✅ 2/2 | 齐 |
| **细胞类型注释** | STAMapper, Genome Biology 2025 | 2 | MERFISH 下丘脑 + 视网膜 | ✅ 2/2 | 齐 |
| 基因调控网络 GRN | SCENIC+ / Pratapa 2020 | 1 | — | — | **领域无竞赛基准** |
| 通路富集 | PaaSc / SPathDB | 3 | — | — | **领域无直接基准** |
| 质量控制 QC | SpotSweeper, Nat Methods 2025 | 1 | — | — | **领域无竞赛基准** |

---

## 二、五个齐的，细节

### 细胞通讯 — 已冻结
9 个处理后 CSV（2.2 GB）+ 9 个工具源码 + 5 个配受体库。
189 条靶值，Fig3B / S33B / S36B / S37B 四张图逐格人工复核一致。
`data/targets/BASELINE_FREEZE.json` 已钉死。

### SVG — 50/50
- 46 个在 `data/functions/svg/SVG_Benchmarking_data/simulation_data.zip`（411 MB，未解包）
- 4 个果蝇 Stereo-seq（45–48）在 `data/derived/svg_expansion_assets_20260604_full50_sparkx_moran/simulation_data/`
- 靶值源 `13059_2025_3731_MOESM2_ESM.xlsx` 在本地，1362 条（50 数据集 × 14 方法 + 2 行均值）

### SDD — 四大基准全在
`data/benchmarks/` 下 sdmbench 8.4 GB / istbench 30 GB / nar2025 13 GB / benchmarkst 18 GB。

### 反卷积 — 2/2
靶值只覆盖两个数据集（`figure_3a_seqfish`、`figure_3b_merfish`），19 个方法 × JSD/RMSE。
seqFISH+ 源数据 467 MB 在本地；MERFISH 模拟在 `data/functions/deconv/data/MERFISH.zip`
（simMERFISH 20/50/100 三个稀释档的 count + location）。

### 细胞类型注释 — 2/2
STAMapper 论文 81 个数据集里**只有 2 个有单独精确指标排行榜**，两个都在：
MERFISH_hypothalamic（737 MB）、MERFISH_retina（141 MB）。
其余 11 个只出现在 81 数据集的整体箱线图里，没有可比数字，已按此判断不收。

---

## 三、三个缺的，为什么收不到

不是漏收。这三个功能的靶值文件自己就写着没有基准：

| 功能 | `comparison_status` | 原话 |
|---|---|---|
| GRN | `target_definition_pending` | "no validated GRN leaderboard target selected yet" |
| 通路富集 | `not_direct_dataset_leaderboard` | "GSEA AUC=0.92 / GSVA AUC=0.91 是方法论文的引用值，不是直接基准" |
| QC | `no_clean_leaderboard_yet` | "no clean multi-tool paper leaderboard target yet" |

这三个领域**没有多方法逐数据集的竞赛式基准**——不像 SDD 有 SDMBench、SVG 有 Li&Pinello、
CCI 有 Ku 2026。收集不到，因为不存在。

它们的验证只能换方式（QC 用前后下游稳定性、GRN 用 motif/prior network 支持度、
通路用方法论文的参考 AUC），**这属于设计判断，不是数据收集问题。**

---

## 四、真正剩下的活

数据齐了，但**目前跑不了**：

1. **27/38 注册数据集路径失效**（数据都在新位置，`run_agent.py` 还指旧路径）
2. **350 处旧路径**散在 112 个文件里
3. **94 个测试失败**（比 6 月基线 40 个多 54 个，全是资源路径类）
4. **SVG 的 46 个数据集还在 zip 里**，未解包

第 4 条属于数据准备，1–3 条属于接线。
