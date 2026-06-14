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

### 测试 / 运行结果
- 静态:run_agent.py / orchestrator.py / executor.py 编译通过;tools.json 加载 150。
- 尚未做任何真实数据端到端运行(等用户确认 Phase 0)。

### 下一步
→ 等用户对 Q-DIRTY 与"启动 Phase 0"拍板,然后执行 Phase 0.1→0.3。
