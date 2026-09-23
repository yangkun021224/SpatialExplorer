# 发现：定稿的 0.5786 依赖一个代码自述含选择泄漏的工具池（2026-09-20）

**这不是推测，逐条都有代码位置或实测数字。发现于为"19 数据集 vs 基线对比"做准备时。**

## 一、事实链

1. `scripts/blind_vs_truth_k.py:19` 硬编码 `POOL = ("graphst", "stagate")`，
   `SDD_DLPFC12_FINAL.md` §二 的 0.5786 由它算出。
2. 该文档 §二 注明工具池来自 `analyst_agent.py:2780`
   （`_fallback_verified_direct_tools`）。
3. **该函数的 docstring 自述**（原文）：
   > "The per-platform lists below … were chosen **partly by which tools happened to run
   > at the time and partly by ARI measured on this project's own slices**, and **the
   > second is the selection leak the protocol exists to prevent**."
4. 代码**优先**走 `_derived_tool_pool`（`analyst_agent.py:2701`），其 docstring 写明
   选择依据是**适用性**（平台支持、发表所述 spot 范围、是否需要 H&E / 参考数据），
   并声明 **"It is never by expected accuracy"**。硬编码表只是注册表读不到时的兜底。
5. **run20 实测**：12 片 DLPFC 的日志**全部**打印
   `tool pool derived from declared requirements: ['graphst', 'stagate', 'banksy', 'novae']`
   —— 合法推导给出的是 **4 个工具**。

## 二、泄漏的量级（同一份数据，同一套规则，只换池子）

数据：`outputs/tool_dataset_matrix/`（180 格，4 工具全跑过）。
规则：与 `blind_vs_truth_k.py` 的 `pick()` 完全一致（rep0-2，池内取 PAS 最小）。
**未跑任何新东西，未改任何参数。**

| 切片 | 2 工具池 | 选中 | 4 工具池 | 选中 | 差 |
|---|---:|---|---:|---|---:|
| 151507 | 0.4924 | graphst | 0.4064 | banksy | −0.0859 |
| 151508 | 0.4971 | graphst | 0.3525 | banksy | −0.1446 |
| 151509 | 0.5100 | graphst | 0.5100 | graphst | 0.0000 |
| 151510 | 0.4819 | graphst | 0.4819 | graphst | 0.0000 |
| 151669 | 0.6833 | graphst | 0.2489 | banksy | −0.4344 |
| 151670 | 0.5862 | graphst | 0.2830 | banksy | −0.3032 |
| 151671 | 0.6429 | graphst | 0.6429 | graphst | 0.0000 |
| 151672 | 0.6706 | graphst | 0.6706 | graphst | 0.0000 |
| 151673 | 0.6477 | graphst | 0.2998 | banksy | −0.3479 |
| 151674 | 0.5577 | graphst | 0.5577 | graphst | 0.0000 |
| 151675 | 0.6003 | graphst | 0.3760 | banksy | −0.2243 |
| 151676 | 0.5733 | graphst | 0.5733 | graphst | 0.0000 |
| **均值** | **0.5786** | | **0.4502** | | **−0.1284** |

2 工具池的 0.5786 与定稿文档**逐位一致**，确认复算口径正确。

**结论翻转**：文献基线 0.55 —— 2 工具池**高于**，4 工具池**低于**。

## 三、机制：PAS 本来就不可能挑出更好的工具

池子里一旦有 banksy，**12 片中 6 片被 PAS 选中 banksy**，而 banksy 在这些片上是
0.2489–0.4064，graphst 是 0.5577–0.6833。PAS 系统性地选中了更差的那个。

这与仓库**已有的实测**一致——`_derived_tool_pool` 的 docstring 写着：

> **"|rho| < 0.12 for every truth-free criterion tried against tool quality"**

即：**任何不读标注的判据与工具质量的相关性都近似为零。** 既然盲态判据无法预测工具好坏，
那么"盲选能拿高分"就只能靠**把池子事先限制到好工具上**——而限制的依据一旦来自
在本项目切片上测得的 ARI，就是用答案反推，即第 3 条所述的泄漏。

## 四、影响面

**受影响**：`SDD_DLPFC12_FINAL.md` 的 0.5786（真值K）与 0.5027（盲态K）——
两者用同一个 2 工具池，盲态口径同样受影响。以及一切"高于文献基线 0.55"的表述。

**不受影响**：
- 180 格矩阵本身（所有工具的原始 ARI 都在，可重新分析）。
- 跨平台盲态 K 检验（`blind_k_cross_platform_results.md`）——它只测 K̂ vs 真值 K，不涉及工具选择。
- run20 / run21 的生产结果——它们走的是合法推导的 4 工具池。
  （run20 的 DLPFC-12 均值 0.4967，与本文 4 工具池的 0.4502 的差异来自
  run20 还启用了 `blind_biology` 打平局与 consensus，口径不完全相同，未逐项拆解。）

## 五、尚未判定的部分（不下结论）

本文**不主张** 4 工具池就是"正确协议"。已确证的只是：
2 工具池的来源被代码自身标注为含 ARI 泄漏，而合法推导给出 4 个。
"哪个池子是对的"需要单独判定，且**该判定不得参考任何 ARI**——
一旦参考，就又落回同一个泄漏。

**建议的下一步**：在不看任何 ARI 的前提下，只依据各工具**发表声明的适用范围**
（平台、spot 数范围、所需输入）重新裁定 Visium 上的合法池，
然后用 180 格矩阵重算，结果是多少就是多少。
