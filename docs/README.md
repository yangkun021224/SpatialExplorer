# SpatialExplorer — 文档索引

**更新：2026-09-22**（清洗：179 → 87 个文件；删除 v1/v2 campaign 与 trace_st/khat 探索期的全部过期结论）

> **当前阶段：重新确认数据基线。** 代码接口尚未跟着新数据路径改动——见 `tier2/data_reorg_20260921/PATH_MAPPING.md`。

---

## 1. 当前工作（唯一有效的结论来源）

### 1.1 基线数据集确认 ← **现在在做的**

| 文档 | 内容 |
|---|---|
| `tier2/baseline_landscape_19.md` | 19 个基线数据集的指标全景，三档证据等级 |
| `tier2/benchmark_survey_20260920.md` | 候选基准调研（按期刊投稿 SOP 方法） |
| `tier2/benchmark_paper_links_20260920.md` | 论文链接，逐条标注已验证 / 未验证 |
| `tier2/cci_baseline_table.md` | **细胞通讯基线表**（Genome Biology 2026;27:163，14 条正文引用 + 6 条区间） |
| `tier2/cci_baseline_collection.md` | 上表的收集过程与取舍记录 |

汇总数据：`outputs/baseline_registry.csv`（12,365 条，5 个来源，139 数据集 × 56 方法）。
Excel 版细胞通讯基线表：`F:\Resource\New_Download\细胞通讯\细胞通讯基线表_20260922.xlsx`

### 1.2 SDD 已定稿结论

| 文档 | 内容 |
|---|---|
| `tier2/SDD_DLPFC12_FINAL.md` | **DLPFC-12 定稿**：真值 K = **0.4502**（4 工具池） |
| `tier2/tool_pool_leak_20260920.md` | 工具池泄漏的完整证据链——**0.5786 因此作废** |
| `tier2/blind_k_cross_platform_results.md` | 跨平台 X3 裁决：spot 分辨率上 9/9 高估 |

> ⚠️ **K 现在是给定的。** 所有基线都给 K（`--cluster_num` 默认 7 / `mclust_R(num_cluster=7)`），
> 为保证公平对比，盲态 K 预测不再作为主张。旧的 **0.5786 / 0.5027** 数字一律作废。

### 1.3 数据重组

`tier2/data_reorg_20260921/` — `PATH_MAPPING.md`（新旧路径 + 7 处待改代码）、
`unpack_reports/`（解包校验）、`file_inventory.tar.gz`（重组前后逐文件清单）。

### 1.4 下一步

`tier2/NEXT_STEPS_20260921.md`

---

## 2. 预注册记录 `tier2/prereg/`

实验开跑前写死验收判准的记录，**含被否决的实验**（科研诚信要求保留，不因结论不利而删除）。
21 份，覆盖 blind-K、共识池、种子方差、工具池裁决等。

---

## 3. 活数据（不是文档，是代码在读的配置）

| 路径 | 谁在读 | 说明 |
|---|---|---|
| `leaderboard10_20260609/` | 15 个 `src/spatial_explorer/agent_runtime/` 模块 + 53 个测试 + 40 个脚本 | 执行清单、输入契约、仲裁门控等 36 个 JSON |
| `leaderboard10_20260609/truth/sdd/*.csv` | `agent_runtime/execution_inputs.py:293` | SDD 真值表 |
| `tier2/objective_study.json` | 7 个脚本 + `tests/test_optimization_agent.py` | GraphST × 12 DLPFC 切片 × 8 配置实测（3.8 MB） |
| `tool_strategy/` | `scripts/audit_tool_selection_contract.py` | 工具能力矩阵 + 选择报告 |
| `agent_runtime_core8_pipeline_blueprint.v1.json` 等 4 个顶层 JSON | `agent_runtime/` | 流水线蓝图、工具缺口矩阵、环境状态 |

**这些不要当成旧文档删。**

---

## 4. 架构与环境

| 主题 | 文档 |
|---|---|
| 代码 / 数据解耦（`data/` 可替换） | `ARCHITECTURE_DATA_SEPARATION.md` |
| 数据集与路径 | `DATASETS.md` ⚠️ **路径已随 2026-09-21 重组失效，待更新** |
| 环境 | `ENVIRONMENT_AND_REPRODUCING.md` |

---

## 5. 红线（不随清理改变）

- 真值只用于打分，**永不参与决策**；不得破坏盲选。
- 不得朝目标值调阈值 / marker / 参数。
- 修代码后重跑，**不得手填结果**；不得 cherry-pick 或 best-of-N。
- 每个实验的验收判准必须在看到分数**之前**写进 `tier2/prereg/`。

---

## 6. 本次清理说明（2026-09-22）

**删除 80 个文件**，分三类：

1. **v1/v2 campaign（2026-06 ~ 07）** — run19、phase24、R3、ct_consensus、deconv_consensus、
   cci_integrity、paper_outline、innovation_statement、r4_*、evolution/。
   其结论建立在已作废的工具池之上。
2. **trace_st / khat 探索期（2026-09-11 ~ 09-16）** — veto 门控、共识不稳定性溯源、
   khat 估计器状态、矩阵裁决、run20 等 30 余份。K 改为给定后整条线失效。
3. **空壳目录** — `archive/` `audit/` `history/` `nature_methods_scope/`
   `environment_freeze/` `superpowers/`，各自只剩一个 README，且其中代码引用的
   9 个文件在本次清理**之前就已不存在**。

**删除前全量备份**：`docs_before_cleanup_20260922.tar.gz`（2.1 MB / 179 文件），其中 118 个已被 git 跟踪，可从历史恢复。
原在 `.docs_backup/`，2026-10-02 移出仓库，现存于维护者本地 `F:\Resource\SpatialExplorer_过程归档\docs_backup\`。

**已知副作用**：约 14 处源码注释仍引用被删文档（纯出处标注，不影响运行）。
删除前逐个验证过无 `open()` / `read_text()` / `json.load()` 真实读取；
`objective_study.json` 正是因此检出为真数据而**保留**。
