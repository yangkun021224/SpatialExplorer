# SpatialExplorer — Project Status

**Last updated**: 2026-04-17 evening (Phase 3 Task 3.4-c complete)
**Current HEAD**: `10fd10e`
**Latest tag**: `phase3-task3.3-complete` (@ 36d5c44)
**Target venue**: Nature Methods

## 一句话目标

面向 10x Visium 空间转录组的自主分析 Agent，零人工介入跨数据集运行，基于
108 工具注册表做 data-aware 工具选择，产出可复现的 Jupyter notebook 分析报告。

## 架构

PlannerAgent 生成 4-6 步 plan，AnalystAgent 在 Debate 循环里评审 plan
(最多 3 轮，score >= 8 APPROVED)，然后 Direct mode 下
AnalystAgent.execute_step_direct 直接按 plan goal 生成代码，IdeaExecutor
在 Jupyter persistent kernel 里执行。每步执行后 InterpreterAgent 解读
findings，KnowledgeValidator 检查一致性。Orchestrator 汇总所有步骤，
最后 Accuracy verification 阶段用 _scan_agent_columns 发现 agent 产出的
domain 列，如果 DATASETS 配置了 ground_truth_col 就算 ARI/NMI。

Phase 3 在 Orchestrator.run() 开头增加 DataScoutAgent 跑完整数据特征
profiling + topology 分类 + data-feature-driven 工具推荐，输出
DataScoutReport 作为 Planner / Debate 的共同 context。

## 生产模式

```
python -u run_agent.py --dataset <NAME> --max-steps 4 --fast-mode --direct-mode
```

三个 flag 组合是经过验证的唯一可靠生产路径。

## 数据集 baseline

| 数据集 | ARI | NMI | Primary method | 备注 |
|---|---|---|---|---|
| mouse_brain | **0.7197** | 0.8223 | banksy_domains (auto) | Agent 在 Debate Round 1 拒绝 STAGATE, Round 2 切换 BANKSY |
| dlpfc_151673 | **0.2792** | 0.4056 | stagate_domains (auto) | 7 层 GT；旧 baseline 0.332，Task 2.1 后稳定 |
| breast_cancer | N/A | N/A | spatial_leiden + cell2location | 无 GT，只做定性分析 |

## Phase 状态

- ✅ **Phase 1** (完成, tag `phase1-complete` @ 5695c89): Direct mode 工具 card 注入
- ✅ **Phase 2** (完成, tag `phase2-complete` @ 8280d3b): 108 工具注册表接入所有决策节点
- 🔶 **Phase 3** (进行中): DataScoutAgent — data-feature-driven tool selection
  - ✅ Task 3.1 DataProfiler (3 commits: df039a1, 7b80e5b, 4c17782)
  - ✅ Task 3.2 TopologyClassifier (tag `phase3-task3.2-complete` @ b6f94e6)
  - ✅ Task 3.3 ToolMatcher (tag `phase3-task3.3-complete` @ 36d5c44)
  - 🔶 Task 3.4 DataScoutAgent (code complete @ 10fd10e, pending 3/3 MATCH validation)
  - ⏳ Task 3.5 Orchestrator 接入 (未开始)

## Phase 3 commit 时间线

| Commit | Task | 关键效果 |
|---|---|---|
| `df039a1` | 3.1 | DataProfiler + 17 unit tests |
| `7b80e5b` | 3.1 follow-up | validate_profiler.py 对齐 run_agent._load_data |
| `4c17782` | 3.1 iteration | Moran's I 候选按 spatial signal 排序(非 dispersion) |
| `3671e34` | 3.2-a | TopologyClassifier 模块 + 16 unit tests |
| `b6f94e6` | 3.2-b | 三数据集真 LLM 分类验证 3/3 MATCH high confidence |
| `f36d3a3` | 3.3-a | ToolMatcher match_by_data_features + 15 unit tests |
| `4716f34` | 3.3-b | validate_tool_matcher.py 三数据集真 108-tool 验证 |
| `36d5c44` | 3.3-b fix | PHASE2_BASELINE 命名修正 |
| `497dd5e` | 3.4-a | DataScoutAgent + DataScoutReport + tie-breaker (D13) |
| `4d6f088` | 3.4-b | validate_scout_agent.py 端到端验证脚本 |
| `10fd10e` | 3.4-c | Tie-breaker 按 topology 过滤 benchmark (D16 修复) |

## Phase 3 算法核心

### DataProfiler (Task 3.1)

读 AnnData → 输出 DataProfile dataclass (23 字段):
- shape / zero_ratio / median_umi
- spatial bbox / spot density / platform guess
- Moran's I (top 20 by spatial signal from 200 HVG pool, n_perms=20)
- species guess (gene-name casing)
- scale_bin / sparsity_bin
- GT col / n_classes

### TopologyClassifier (Task 3.2)

DataProfile → TopologyResult (4 类 topology + confidence + reasoning):
- discrete_patches / continuous_gradient / layered / mixed
- LLM 用 llm_call_json (temperature=0, 默认)
- 三数据集 MATCH: mouse_brain=discrete_patches, dlpfc=layered, breast_cancer=mixed

### ToolMatcher (Task 3.3 + 3.4-c)

DataProfile + topology → top-k ToolMatch:
1. Hard filter: n_obs range, HE/scRNA 要求
2. Soft score: topology_fit×3 + scale_fit×2 + sparsity×1 + platform×1
3. Confidence penalty: verified=0, paper_only=-1, estimated=-2
4. Tie-breaker: score → topology-aware benchmark → confidence_order → tool_id

**Topology-aware benchmark mapping (D16 修复):**
- discrete_patches → mouse_brain_ARI_observed, mouse_brain_ARI
- layered / continuous_gradient → DLPFC_ARI_observed, DLPFC_ARI
- mixed → fallback to max-of-all

### DataScoutAgent (Task 3.4)

组合三模块：Profiler → Classifier → Matcher → DataScoutReport
- 单一入口 `agent.scout(adata, dataset_name, ...)`
- DataScoutReport.save_json 支持持久化
- 默认 categories=('spatial_domain_detection',), top_k=3

## Tool Registry 全景 (108 工具)

| Category | 数量 |
|---|---|
| REST API | 22 |
| spatial_domain_detection | **16** (全部有 data_feature_match) |
| cell_communication | 9 |
| deconvolution | 7 |
| wsi_analysis | 4 |
| 其他 | 50 |

16 个 spatial_domain_detection 工具 confidence 分布:
- **verified (5)**: novae, spagcn, stagate, banksy, graphst
- **paper_only (1)**: stlearn
- **estimated (10)**: 10 Tier C 工具

## Test 覆盖

65 tests all passing (Phase 3):
- tests/test_data_profiler.py (17)
- tests/test_topology_classifier.py (16)
- tests/test_tool_matcher.py (21, 含 tie-breaker)
- tests/test_data_scout_agent.py (11)

## Tech Debt

活跃:
- D3 `_format_tool_card_full` len≥50 magic number (低)
- D4 列审计不区分失败 teardown (低)
- D5 stagate_clusters 别名列 (低, 观察)
- D7 HYBRID_MIN_RULE_HITS=4 (低)

已消化: D1, D2, D6, D8, D11, D12, D13, D14, D15, D16
其他低优先级观察中: D9, D10

## 架构决策锁定（不可回退）

- ❌ 不改 vendored/cellvoyager/
- ❌ 不回退 CellVoyager 自由探索（execute_step_direct 是唯一生产模式）
- ❌ 不改 max_fix_attempts
- ❌ 不再尝试 GMM(k=n_classes) 提高 DLPFC
- ❌ 不回退"算法 + LLM 协作选工具" (Phase 3 core novelty)

## 用户工作方式

- Claude Code 在 VSCode 改代码 + git commit + 报告 diff/hash
- 用户在 PowerShell 跑 Python 脚本，贴结果给对话 Claude
- 对话 Claude 负责策略、指令块、结果解读
- 用户的 PowerShell 环境: `$env:PYTHONPATH = "src;vendored"`

## 接下来

1. 用户在 PowerShell 跑 `python scripts/validate_scout_agent.py` 验证 3/3 MATCH
2. 3/3 MATCH 后打 `phase3-task3.4-complete` tag @ 10fd10e
3. 进 Task 3.5 Orchestrator 接入:
   - 在 Orchestrator.run() 开头跑 DataScoutAgent
   - 注入 DataScoutReport 到 Planner/Analyst context
   - 持久化 scout_report.json 到 outputs/
   - 回归测试三数据集 (mouse_brain 不能跌破 ARI 0.7)
