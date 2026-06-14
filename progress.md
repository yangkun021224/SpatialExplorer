# 进度日志 (progress)

## Session 1 — 2026-06-14 — 对齐目标 + 制定规划

### 本会话做了什么
- 读完 handoff Read Order(5 文档)+ 核查 git status,区分收尾变更 vs 遗留核心 dirty。
- 并行只读探索:轨道 A(orchestrator/agents)、轨道 B(agent_runtime 选择→执行→评分)、tool_registry+core5+bridges+baselines、data_scout+门控+防泄露。
- 读 `selection_policy.py`、`leaderboard_scope.py`、既有 `smoke_test_all_tools.py`/`functional_smoke.py`、`dataset_intake.py`、用户策略文档 `_mnt_user-data_outputs_9datasets_strategy.md`(v2)。
- 与用户多轮对齐,确认:**产品优先、指标最后;真实数据无 mock;走 Agent;深度优先;gpt-image2 最后。**
- 落盘 `task_plan.md` / `findings.md` / `progress.md`。

### 关键发现(详见 findings.md)
- 系统两轨道;Agent 真实调用工具有三形态;8 功能门控机制(dataset_intake)已存在。
- 真正缺的成品层:产品总驱动(G3)+ 可解释报告(G4)+ 可视化(G6);最大工程量是 L3 逐工具实跑(G2)。
- 既有 smoke:L1 只 import、L2 用合成数据(违反约束)→ L3 真实-过-Agent 不存在。
- 基线风险:14 文件 +2110 行未提交核心改动(R1),建产品前需固化。

### 当前阻塞 / 待用户拍板
- Q-DIRTY:如何处置未提交核心改动(建议先 commit 固化)。
- Q-FIRST-DATASET:Phase 1 用哪个富功能数据集(Phase 0 诊断后定)。
- 是否同意先执行 Phase 0(重跑 import 连通性 + mouse_brain 端到端诊断)。

### Phase 0 执行结果(已完成)
- **0.1 基线固化**:3 commit(docs handoff / 核心代码 +2110行 / 规划),树干净。
- **0.2 import 连通性**:140 PASS / 10 SKIP / 0 FAIL(`baselines/docs/SMOKE_TOOL_STATUS.*`)。SKIP=4 CN墙API + 6 无探针(sparkx/spacci/stamapper 等经adapter/R调用)。
- **0.3 端到端诊断**(istbench_starmap,opus 一次性探针):轨道A端到端可跑,产出 scout_report/DE csv/figure/notebooks。详见 findings §10。
  - 确认缺口:G3(无多功能总驱动)、G5(门控未接入live)、G4(报告聚合)、plan超预算丢SVG步、pathway证据缺失。

### API 配置(本会话)
- `.env.local`(gitignored):model=claude-sonnet-4-6,5-key 轮询池(SE_API_1..5,均 9527code.com)。密钥仅在 .env.local,不入提交/文档。
- **运营发现**:9527code.com 偶发 Cloudflare 524 origin timeout(>120s),`llm_utils` 的 5-key failover+backoff 兜住。长并行任务需依赖此 failover。

### 当前对话模型 vs 项目模型
- 对话(Claude Code)= Opus 4.8;项目 Agent = claude-sonnet-4-6(已切)。

### Phase 1 进展(本会话)
- **1.1 ✅** `core8_pipeline_runner.build_core8_steps`(纯函数 converter)+ 5 单测 pass。
- **1.2 ✅** `Orchestrator.run()` 加 `preset_steps`(低风险,替代原计划的高风险循环抽取)。回归 60 passed。
- **1.3 ✅** `Orchestrator.run_core8_pipeline()`:门控 blueprint → 步骤 → 执行循环 → `core8_evidence_summary`。编译+导入验证。
- 可执行 core8 多功能流水线的**核心已就位且回归安全**。

### 下一步(Phase 1 收尾)
- **1.4** CLI:`run_agent.py` 加 `pipeline` 子命令(低风险:新子命令/小函数,复用 _load_data/_build_agents,少动 _main_body),wire 到 run_core8_pipeline。
- **1.5** 真实数据(sonnet+5key)端到端跑一个富功能集 → 多功能报告;自查门控/各功能输出/报告连贯。
- 之后 Phase 2(工具 L3 广度)、Phase 3(串联+门控稳健)、Phase 4(报告成品化)。
