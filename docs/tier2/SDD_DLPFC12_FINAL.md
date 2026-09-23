# 空间域识别（SDD）· DLPFC-12 最终结论

**2026-09-22 定稿（工具池裁定后重写）。** 本文是该基准的唯一对外口径。

> 前一版（2026-09-16）的 0.5786 / 0.5027 依赖一个只存在于分析脚本里的 2 工具池，
> 已于 2026-09-21 裁定作废。裁定全过程见 `prereg/tool_pool_adjudication.md`。

---

## 零、前提：K 是给定的

**本基准所有对比均在"给定域个数 K"的口径下进行**，与文献基线一致。

| | 我们 | 基线 |
|---|---|---|
| K 的来源 | 标注的类别数，`n_clusters_source="ground_truth"`（`matrix_cell.py:190`） | 同样给定 |

基线给 K 的五处独立证据（`data/benchmarks/benchmarkst/`）：

| 方法 | 位置 | 取值 |
|---|---|---:|
| ADEPT | `ADEPT_main.py:28` `--cluster_num` | default=7 |
| ADEPT | `Train_ADEPT_modified.py:140` `mclust_R(num_cluster=…)` | 7 |
| SEDR | `run_DLPFCs_SEDR.py:122` | 7 |
| SpaGCN | `run_DLPFCs_SpaGCN.py:30` | 7 |
| DeepST | `DeepST.py:248` `n_domains` | 7 |

CCST 的注释说得最直白：`default=5, "when ground truth label is not available"`
——**有标注就用标注的 K**，与我们做法相同。

> **盲态 K（gap statistic，`domain_count.py`）不参与本对比。** 它是另一条独立能力线。
> 相关数据不完整（`outputs/blind_k/` 中 banksy 仅 2 格、novae 仅 1 格，各需 12），
> 作为后续单独实验，**不得与本文数字混报**。

---

## 一、结论

**DLPFC-12 平均 ARI = 0.4502，在 21 个方法中排第 7。**

| 排名 | 方法 | 均值 ARI |
|---:|---|---:|
| 1 | GraphST | 0.5511 |
| 2 | ADEPT | 0.5300 |
| 3 | STAGATE | 0.5075 |
| 4 | STAGATE(BenchmarkST) | 0.5026 |
| 5 | CCST | 0.4672 |
| 6 | CCST(BenchmarkST) | 0.4511 |
| **7** | **★ 本系统** | **0.4502** |
| 8 | BayesSpace | 0.4475 |
| 9 | ConGI | 0.4218 |
| 10 | SEDR | 0.4204 |
| … | （另 11 个方法 0.1567–0.4042） | |

差最强基线 **−0.1009**。基线数据：20 个方法 × 12 片 × 300 条记录，
来自 BenchmarkST 与 NAR2025（`outputs/baseline_registry.csv`）。

> **口径说明：上表把两个来源合并。** 同一方法在同一切片上若两个基准都报了数，取二者均值。
> 分开看 GraphST：**NAR2025 0.5450 / BenchmarkST 0.5572 / 合并 0.5511**。
> 三个口径下本系统（0.4502）均落后，结论不因合并与否而变。
> 靶值文件 `data/targets/sdd/sdd_target_to_beat.csv` 按来源分列，已逐条核对：
> NAR2025 0.545000 与注册表完全一致；BenchmarkST 0.557217 与注册表 0.557226 差 0.000009（舍入）。

---

## 二、逐片

| 切片 | 我们 | PAS 选中 | 片最优 | 最优方法 | 差 | 片内排名 |
|---|---:|---|---:|---|---:|---|
| 151507 | 0.4064 | banksy | 0.5538 | STAGATE | −0.1474 | 13/21 |
| 151508 | 0.3525 | banksy | 0.5707 | STAGATE | −0.2182 | 15/21 |
| 151509 | 0.5100 | graphst | 0.5137 | ADEPT | −0.0037 | **2/21** |
| 151510 | 0.4819 | graphst | 0.5065 | STAGATE | −0.0246 | **3/21** |
| 151669 | 0.2489 | banksy | 0.5606 | GraphST | −0.3117 | 17/21 |
| 151670 | 0.2830 | banksy | 0.5095 | GraphST | −0.2265 | 14/21 |
| 151671 | 0.6429 | graphst | 0.6296 | CCST | **+0.0133** | **1/21** |
| 151672 | 0.6706 | graphst | 0.6338 | GraphST | **+0.0368** | **1/21** |
| 151673 | 0.2998 | banksy | 0.6342 | GraphST | −0.3344 | 18/21 |
| 151674 | 0.5577 | graphst | 0.5749 | GraphST | −0.0172 | **3/21** |
| 151675 | 0.3760 | banksy | 0.6202 | GraphST | −0.2442 | 14/21 |
| 151676 | 0.5733 | graphst | 0.5860 | ADEPT | −0.0127 | **3/21** |

**逐片第一：2/12。**

---

## 三、差距的来源：全部集中在工具选择

按 PAS 选中的工具把 12 片一分为二，两组表现判若两个系统：

| PAS 选中 | 片数 | 我们均值 | 片内排名 | 该组 GraphST | 该组各方法最优 |
|---|---:|---:|---|---:|---:|
| **graphst** | 6 | **0.5727** | **1–3 名** | 0.5611 | 0.5741 |
| **banksy** | 6 | **0.3278** | **13–18 名** | 0.5412 | 0.5748 |

**选中 graphst 的 6 片，我们均值 0.5727，甚至略高于 GraphST 自己的 0.5611，逼近该组理论最优 0.5741。**
**选中 banksy 的 6 片，我们 0.3278，而同样这 6 片 GraphST 能到 0.5412。**

两组的"各方法最优"几乎相同（0.5741 vs 0.5748）——**说明后 6 片并不是更难的切片，
是选错了工具。**

### 反事实对照

| 策略 | 均值 ARI | 排名 |
|---|---:|---|
| 实际（PAS 盲选） | 0.4502 | 7/21 |
| **不选，永远用 GraphST** | **0.5511** | **1/21** |
| 差 | **−0.1009** | |

差距的分解：

| 来源 | 贡献 |
|---|---:|
| banksy 那 6 片 | **−0.1067** |
| graphst 那 6 片 | **+0.0058**（这 6 片我们反而略胜 GraphST） |

**−0.1009 的差距 100% 来自 PAS 选中 banksy 的那 6 片。**

---

## 四、这与仓库既有实测一致

`analyst_agent.py:2710` 的 `_derived_tool_pool` docstring 自述：

> `|rho| < 0.12 for every truth-free criterion tried against tool quality`

`scripts/trace_st_repro.py:24`：

> pure PAS-argmin over all tools **LOSES to a fixed default**（iSTBench 0.4288 < Banksy 0.5718, p=0.0036）

**"存在不读标注的信号能预测工具好坏"这一立项前提，项目自身的实测已两次否定。**
本次 DLPFC-12 是第三次，且给出了最干净的分解。

---

## 五、协议（自足可复现）

| 项 | 取值 | 代码位置 |
|---|---|---|
| 数据 | DLPFC 12 片 Visium | `data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample{1,2,3}/original_data/` |
| 真值 | `obs['original_domain']`，151507–510 与 151673–676 为 7 层、151669–672 为 5 层 | 已逐片核对与文献一致 |
| **K** | **给定（标注类别数）** | `matrix_cell.py:190`，`n_clusters_source="ground_truth"` |
| 工具池 | `[graphst, stagate, banksy, novae]`，由 `_derived_tool_pool` 推导 | `analyst_agent.py:2701` |
| 选工具 | 池内取 **PAS 最小**者（不读标注） | `orchestrator.py:2622` |
| 重启 | 每工具 5 次（种子 0–4），同样按 PAS 选交付的那次 | `scripts/matrix_cell.py` |
| 打分 | ARI，**所有决策做完之后**才算 | `scripts/matrix_cell.py` |
| 数据来源 | 180 格工具 × 数据集矩阵，rep0–2 | `outputs/tool_dataset_matrix/` |

---

## 六、诚实声明

1. **0.4502 低于文献基线**，排第 7/21，差最强 −0.1009。
2. **盲选比固定默认更差**：永远用 GraphST 能拿 0.5511（第 1），盲选拿 0.4502（第 7）。
3. 本文**只覆盖 DLPFC-12**，不外推到其他平台。跨平台结论见 `blind_k_cross_platform_results.md`。
4. 前一版的 **0.5786 作废**；**0.5027（盲态 K）不在本对比链路内**，且数据不完整。
