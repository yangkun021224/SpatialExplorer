# TRACE-ST 融入完整度清点

回答一个直接的问题：TRACE-ST 的优势**有没有完全融入** SpatialExplorer_Standalone。

**没有。融入的是 36 个模块中的 8 个、约 2000 行中的 7600 行。** 下面逐项说明每一项是什么、
现状如何、以及不搬的那些各自是什么理由——理由分三类：**已被证伪**、**会顶掉现有已定架构**、
**是做法而非代码**。第三类不能靠复制文件融入。

## 一、已经融入（第一档，commit dfb5737，14 个文件全部新增，零修改）

| # | 资产 | 落点 | 凭什么值得搬 |
|---|---|---|---|
| 1 | SVG 秩否决 | `src/trace_st/falsification/spatial_variable_genes.py` | 假通过率 1/(n_null+1) 由可交换性给定，**不需要任何标签**。实验十八对着真值验过：12041 个无信号基因里 587 次假通过 = 0.0488，声称 0.0476，p=0.286 |
| 2 | SDD 秩否决 | `falsification/spatial_domains.py` | 同一条逻辑用在划分上；credence 与 resolution 分开报（D-008） |
| 3 | 通路秩否决 | `falsification/pathway_enrichment.py` | 同上；实验十七暴露并修掉了"拿全部 GMT 打分"的真 bug |
| 4 | 中位秩共识 | `spatial_variable_genes.consensus_ranking` | 没排某基因的工具不投它的票；实验十八里共识 ≥ 最好单工具 8/9，这是第一次非循环的验证 |
| 5 | 基因置换可采纳性零对照 | `granularity/domain_count.py` 内 | 判"估计器读的是结构还是自己的算术"。在设计之外的输入上第一次被验有效 |
| 6 | 按功能从数据派生工具池 | `routing/tool_pool.py` | 不读固定清单 |
| 7 | 域数估计器（gap 统计量） | `granularity/domain_count.py` | **已被实验十九证伪**（9 片里 8 片低估，中位误差 5.0，Spearman 0.453 p=0.221）。搬进来只作为 5 的载体，**零处调用**，已核实 |
| 8 | 留存产物的离线否决 | `scripts/trace_st_veto_sidecar.py` | 对 run19 已有产物做后处理，运行时零改动，不动任何已报数字 |

## 二、没有融入 —— 因为已被 TRACE-ST 自己推翻

| 资产 | 为什么不搬 |
|---|---|
| `calibration/signals.py`（三信号层） | SVG 的三个信号是 `rank_reproducibility` / `null_control` / `spatial_effect_consistency`。前两个**是同一个数**（同一次运行两个排名的 Top-50 重叠），第三个**只要工具返回非空就给 1.0**。falsification 模块的开篇就是为替换它而写的 |
| `adapters/signal_producer.py`（1144 行） | 读的正是 run19 的产物布局，覆盖全部 8 项功能——看起来很值。但它 568–581 行产出的就是上面那三个废弃信号，自己的注释写着"`null_control` 记录的是工具报了非空结果，不是新的置换检验"。它是过渡期适配器。有价值的那一半（对留存产物跑 falsification）已在第 8 项里重写 |
| 分辨率定律 | 撤回过两次。实验十四推翻"粒度跟分辨率"，实验十九把"面板组成足以解释"也收窄成待检验假设（我自己的预注册押注输了：中位 0.538，9 个里 1 个） |

## 三、没有融入 —— 因为会顶掉现有已定架构

| 资产 | 规模 | 冲突点 |
|---|---|---|
| 四层控制栈 `system.py` / `integration.py` / `runtime_contract.py` | 1154 行 | SpatialExplorer 的 core8 流水线是论文 Fig1 画的那套，且 run19 的全部数字由它产出。换掉 = 重跑一切、重画一切 |
| `route_selection.py` + `boundary.py` | 421 行 | 会替换掉"平台池 + 池内 min-PAS"的选择逻辑，**直接移动 Fig2 的全部数字** |
| `calibration/online.py` + `fitting.py` | 275 行 | 与 τ=0.0226 的 cap 直接竞争。TRACE-ST 的"拒绝为自己背书"（MERFISH 五片全 reject、DLPFC 全 accept）确实漂亮，但 SpatialExplorer 已有弃答机制（Fig3c），并进为二选一而非叠加 |
| `arbitration/*` | 381 行 | 语句级仲裁，SpatialExplorer 有 Moderator/Interpreter 智能体承担该职责 |
| `resource_ledger.py` | 247 行 | 成本账本。查过：现有项目已在 `orchestrator.py`、`core8_report.py`、`cell_type_trial.py`、两个 data_scout 文件里记耗时，**基本冗余** |
| `artifact_manifest.py` / `manifest.py` / `summary.py` / `mainline_preflight.py` | 522 行 | 产物指纹与确定性摘要，是 TRACE-ST 交付形态的配套，不是科学结论 |
| `src/spatial_explorer/` 下 14 个被改动的文件 | — | 分支 `trace-st-integration` 改了这些，会改变工具选择，**因而改变论文数字** |

## 四、没有融入 —— 因为是做法，不是代码

这三条是 TRACE-ST 最硬的东西，但**复制文件搬不过来**，只能在这边重新做一次：

1. **先写好证伪条件再看结果的预注册。** 价值在实验十九里被自己证明过：我押的方向输了，
   而因为条件是事先写死的，输了就得认，这才逼出"按方差选基因抬高比值、面板变小本身不会"
   这个更准的表述。
2. **盲语料 / 封存真值 / 禁用词泄漏审计。** SpatialExplorer 有"GT 只打分不决策"的红线，
   但没有机械化的泄漏审计。
3. **可采纳性零对照当作常规门。** 已随第 5 项搬进代码，但还没有当成流程要求。

## 五、结论

搬过来的是**自证误差率的那一层**——它不需要标定集，因而恰好补上论文结构上最弱的一处：
τ=0.0226 是离线用标签拟合的（DLPFC×12 + MERFISH s7/s8/s9），Fig1(b) 右下角那个
"OFFLINE (once, with labels): learn τ, then freeze" 的框就是它。秩否决没有要拟合的阈值。

没搬的里面，**第二类（已证伪）不该搬，第三类（顶掉架构）搬了就要重跑重画全部结果**，
这与"尽量保留现有结构、成果和接口，以必要且最小的改动融入"直接冲突。
**第四类（做法）是真正还欠着的**，且只能靠在这边重新执行来补。
