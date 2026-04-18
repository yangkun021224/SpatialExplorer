# SpatialExplorer — Project Status

**Last updated**: 2026-04-18 evening (Phase 4 Task 4.1-a~d-3 complete)
**Current HEAD**: `aa4833e` (chore: legacy cleanup)
**Latest tag**: `phase3-complete` @ 309d0bb (Phase 4 untagged, on `master`)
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
- ✅ **Phase 3** complete (tag `phase3-complete` @ 309d0bb):
  - Task 3.1 DataProfiler (23 字段数据特征提取)
  - Task 3.2 TopologyClassifier (LLM 拓扑分类)
  - Task 3.3 ToolMatcher (data-feature scoring + tie-breaker)
  - Task 3.4 DataScoutAgent (Profiler + Classifier + Matcher 整合)
  - Task 3.5-a observer mode integration (`e751864`)
  - Task 3.5-b-1 pipeline plumbing (`8dda973`)
  - Task 3.5-b-2 Planner consumption + package whitelist (`d882f54`)
  - Task 3.5-c **SKIPPED** (ADR below)
  - Task 3.5-d CLI flag + audit trail + docs + tag (`309d0bb`)
- 🚧 **Phase 4** in progress (no tag yet, see `PHASE4_DESIGN_DOC.md`):
  - Task 4.1-a `91a20b0` — code_template schema + GraphST paper-accurate template
  - Task 4.1-b `a635cbe` + `9286322` — `_format_tool_card_full` injects
    code_template_notes + 4 regression tests
  - Task 4.1-c-α `f730b3d` — GraphST strengthened with
    `[MANDATORY — COPY VERBATIM]` + `[API WARNING]` + forbidden-kwargs list
  - Task 4.1-d-1 `adddbad` — STAGATE paper-accurate template
    (rad_cutoff/k_cutoff auto-select, mclust_R camelCase `modelNames`)
  - Task 4.1-d-2 `15c5518` — Novae paper-accurate template
    (4-step zero-shot workflow, assign_domains return-type pitfall)
  - Task 4.1-d-3 `391486d` — BANKSY paper-accurate template
    (submodule imports, 4-step pipeline, fixes D21 run_banksy_lazy bug)
  - chore `aa4833e` — legacy docs + .bak cleanup
  - **Pending**: Task 4.1-c/e end-to-end DLPFC regression,
    Task 4.1-d-4 3-dataset ARI regression, Tasks 4.2/4.3/4.4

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
- **D17** DLPFC ARI 0.2945 << GraphST paper 0.66. **Phase 4 Task 4.1
  进行中**: 4 个 verified 工具 (GraphST/STAGATE/Novae/BANKSY) 已全部
  注入 paper-accurate code_template + code_template_notes。端到端
  ARI 回归由用户 PowerShell 在 Task 4.1-d-4 执行。
- **D18** Planner occasionally mislabels skill_category for step 1
  (batch_integration vs preprocessing). Cosmetic, not blocking.
- **D19** code_template 双注入路径（_build_direct_prompt +
  _format_tool_card_full），Phase 4 末尾统一。
- **D20** `_build_direct_prompt` 里 hardcoded "BANKSY-inspired Spatial
  Leiden FIRST" 段应随 BANKSY paper-accurate template 移除，Phase 4
  收尾时处理。
- **D21** (已诊断) pre-Phase-4 mouse_brain ARI 0.7197 标签名
  `banksy_domains` 实际上是 spatial_leiden 回退——旧 template 调用
  不存在的 `banksy.run_banksy_lazy()`。Task 4.1-d-3 `391486d` 修复。
- **D22** 列名 vs method_used 错配：fallback 路径重命名 spatial_leiden
  为 `stagate_domains` 等会误导下游 `_find_accuracy`。Phase 4 末尾处理。

已消化: D1, D2, D6, D8, D11, D12, D13, D14, D15, D16, D21
其他低优先级观察中: D9, D10

## 用户工作方式

- Claude Code 在 VSCode 改代码 + git commit + 报告 diff/hash
- 用户在 PowerShell 跑 Python 脚本，贴结果给对话 Claude
- 对话 Claude 负责策略、指令块、结果解读
- 用户的 PowerShell 环境: `$env:PYTHONPATH = "src;vendored"`

## 接下来 (Phase 4 roadmap — 见 PHASE4_DESIGN_DOC.md)

**短期（本周）**:
1. Task 4.1-d-4: 用户 PowerShell 跑 3 数据集 ARI 回归，验证
   GraphST/STAGATE/Novae/BANKSY 全部 paper-accurate template 的
   端到端影响。目标 DLPFC ≥ 0.45（兜底）/ 0.50（理想），mouse_brain ≥ 0.70。
2. Task 4.1-e: 基于回归结果决定是否做 DLPFC 二次迭代（k_neighbors /
   epochs / refinement），3 轮卡 0.45 则进 Task 4.2。

**Phase 4 后续 Tasks**:
- Task 4.2 VLM 读 PNG 回嵌 InterpreterAgent（cross-modal defense）
- Task 4.3 Moderator Agent + 置信度早停（破共谋）
- Task 4.4 增量 replan + morphology 嵌入（稳健性 + tissue-aware 落地）

**Phase 5 预留**（Paper 投稿后）:
- 扩展到 Slide-seq / MERFISH（非 Visium）
- 轻量 RAG grounding
- Ablation 自动化
