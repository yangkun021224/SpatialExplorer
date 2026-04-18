# SpatialExplorer — Project Status

**Last updated**: 2026-04-18 evening (Phase 3 complete)
**Current HEAD**: TBD (after Task 3.5-d commit)
**Latest tag**: `phase3-complete` (will be set on this commit)
**Target venue**: Nature Methods

## 一句话目标

面向 10x Visium 空间转录组的自主分析 Agent，零人工介入跨数据集运行，基于
108 工具注册表做 data-feature-driven 工具选择，产出可复现的 Jupyter notebook 分析报告。

## 架构（Phase 3 完成版）

```
run_agent.py → _load_data → DataScoutAgent.scout → Orchestrator.run()
                                                         ↓
                PlannerAgent.generate_plan_llm consumes scout_report
                  via _build_scout_context_section markdown injection
                                                         ↓
                Debate loop (up to 3 rounds):
                  Planner ↔ Analyst (review_plan with tool_knowledge from Task 2.2)
                                                         ↓
                for step in plan:
                  AnalystAgent.execute_step_direct → IdeaExecutor (Jupyter)
                  InterpreterAgent → KnowledgeValidator
                                                         ↓
                _scan_agent_columns → if GT col: compute ARI/NMI
                                                         ↓
                outputs/{dataset}_{ts}/
                  ├── scout_report.json (full scout output)
                  ├── main_notebook.ipynb
                  └── result.json (with scout_report_summary)
```

`--no-scout` CLI flag disables DataScoutAgent and reverts to Phase 2 LLM-only tool selection.

## Phase 3 三数据集 Baseline (2026-04-18)

| 数据集 | ARI | NMI | Plan Round 1 Tool | Scout Top-1 | Aligned? |
|---|---|---|---|---|---|
| mouse_brain | **0.7197** | 0.8223 | BANKSY | BANKSY | ✅ |
| dlpfc 151673 | **0.2945** | 0.4181 | GraphST | GraphST | ✅ |
| breast_cancer | N/A (no GT) | N/A | Novae | Novae | ✅ |

**Phase 2 → Phase 3 改善 (DLPFC)**: ARI 0.2792 → 0.2945 (+5.5%)
**3/3 alignment**: Planner Round 1 tool selection 100% matches scout algorithmic top-1.

## Phase 阶段状态

- ✅ **Phase 1** complete (tag `phase1-complete` @ 5695c89): Direct mode 工具 card 注入
- ✅ **Phase 2** complete (tag `phase2-complete` @ 8280d3b): 108 工具注册表接入所有决策节点
- ✅ **Phase 3** complete (tag `phase3-complete` @ TBD):
  - Task 3.1 DataProfiler (23 字段数据特征提取)
  - Task 3.2 TopologyClassifier (LLM 拓扑分类)
  - Task 3.3 ToolMatcher (data-feature scoring + tie-breaker)
  - Task 3.4 DataScoutAgent (Profiler + Classifier + Matcher 整合)
  - Task 3.5-a observer mode integration (`e751864`)
  - Task 3.5-b-1 pipeline plumbing (`8dda973`)
  - Task 3.5-b-2 Planner consumption + package whitelist (`d882f54`)
  - Task 3.5-c **SKIPPED** (ADR below)
  - Task 3.5-d CLI flag + audit trail + docs + tag (this commit)

## ADR: Task 3.5-c Skipped

**Decision**: Do NOT inject scout_report into `AnalystAgent.review_plan`.

**Rationale**:
1. Task 2.2 already provides AnalystAgent with per-step `tool_knowledge`
   from the registry (triggers/anti_conditions). This overlaps with
   scout recommendations on tool_id + rationale.
2. Round 1 plan is already generated WITH scout injection. Analyst
   reviewing that plan transitively observes scout influence.
3. Empirical evidence from Task 3.5-b-2 regression:
   - mouse_brain: Round 1 APPROVED 9/10 (up from 8/10 in 3.5-a)
   - breast_cancer: 3 rounds converge naturally
   - No evidence of Analyst missing scout context
4. Token cost: scout context ~1400 chars × debate rounds would
   significantly increase API usage with unclear quality benefit.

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

65 pytest tests all passing (Phase 3 unit coverage):
- tests/test_data_profiler.py (17)
- tests/test_topology_classifier.py (16)
- tests/test_tool_matcher.py (21)
- tests/test_data_scout_agent.py (11)

## 架构锁定（不可回退）

- ❌ 不改 `vendored/cellvoyager/`
- ❌ 不回退 `execute_step_direct` production path
- ❌ 不改 `max_fix_attempts`
- ❌ 不再尝试 GMM(k=n_classes) on DLPFC
- ❌ 不回退"scout + LLM collaborative planning"（Phase 3 core novelty）
- ❌ 不删 AVAILABLE PYTHON PACKAGES 白名单里的 GraphST/banksy/novae/SpaGCN

## Tech Debt

活跃:
- D3 `_format_tool_card_full` len≥50 magic number (低)
- D4 列审计不区分失败 teardown (低)
- D5 stagate_clusters 别名列 (低, 观察)
- D7 HYBRID_MIN_RULE_HITS=4 (低)
- **D17 (new)** DLPFC ARI 0.2945 well below GraphST paper benchmark 0.66.
  Root cause: LLM-generated GraphST code skips paper's normalize-before-train
  pipeline (sees pre-normalized values max=3.835 and skips). Fix requires
  skill template upgrade, not Phase 3 scope.
- **D18 (new)** Planner occasionally mislabels skill_category for step 1
  (batch_integration vs preprocessing). Cosmetic, not blocking.

已消化: D1, D2, D6, D8, D11, D12, D13, D14, D15, D16
其他低优先级观察中: D9, D10

## 用户工作方式

- Claude Code 在 VSCode 改代码 + git commit + 报告 diff/hash
- 用户在 PowerShell 跑 Python 脚本，贴结果给对话 Claude
- 对话 Claude 负责策略、指令块、结果解读
- 用户的 PowerShell 环境: `$env:PYTHONPATH = "src;vendored"`

## 接下来 (Phase 4 candidates)

1. Skill template upgrade for GraphST / Novae paper-accurate pipelines (D17)
2. Per-tool code_template injection into execute_step_direct prompt
3. DLPFC benchmark closer to paper 0.66 via D17 fix
4. Planner skill_category classification refinement (D18)
5. 扩展到 Stereo-seq / Slide-seq 数据集 (scale=large, non-visium)
