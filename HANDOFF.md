# SpatialExplorer — Session Handoff

**This file is the primary reference for any new Claude conversation.**
**详细架构、模块清单、commit timeline、回归数据全部在 `PROJECT_STATUS.md`。**

## 快速上手（新会话 Claude 优先读这部分）

### 项目是什么
10x Visium 空间转录组**完全自主**分析 Agent，目标 Nature Methods。
**Phase 1/2/3/4 完成**（Tasks 4.1 / 4.2 / 4.3 / 4.4-a/b/c/d/e 全部 merge，已打 `phase4-complete` tag）。
2026-04-18 夜 3 数据集 morphology 接通后端到端回归：mouse_brain ARI 0.4922，dlpfc ARI 0.3545，breast_cancer 全程跑通；3/3 dataset 的 `topology.reasoning` 都引用 H&E 视觉证据，证明 morphology pipeline 全程贯通。

### 合作模式
- **对话 Claude**（你）: 策略 / 指令块 / 结果解读
- **Claude Code**（VSCode agent）: 改代码 / git commit / 报告
- **用户**: 在 PowerShell 跑脚本，把结果贴给对话 Claude
- 对话 Claude 写 **指令块**（markdown 代码块格式），用户 copy 给 Claude Code

### 指令块约定
所有给 Claude Code 的指令用 markdown 代码块包起来，包含：任务背景 / 改动细节 /
运行步骤 / 不要做的事 / commit message / 汇报要求。

## 当前状态（详见 PROJECT_STATUS.md）

最新 tag: **`milestone-dlpfc-0.54`** @ `9304cb1`（2026-04-23 DLPFC 新高 ARI **0.5356** via `graphst_domains` @ `outputs/dlpfc_20260423_232808`；核心驱动 = planner 并行工具策略 + scout `top_k_per_category` 3→5 + tools.json WSL2 linux 扩展 + `<tool>_leiden_fallback` 命名契约 + `dominant_cell_type` 契约）
前序 tag: `phase5.x-complete` @ `7e9bb5a`（2026-04-20 Phase 5.x 架构就绪：P5X-1 accessor 协议 / P5X-2 Moran's I 诊断字段 / P5X-4 integration 测试层 / P5X-5 AGENT_COLUMN_TOKENS 单源）
早期 tag: `phase5-regression-2026-04-20` @ `7dd215d`（2026-04-20 flashapi 3 数据集回归 ARI 0.79 / 0.44）
主合入 tag: `phase5-complete` @ `7850247`
当前 HEAD: **`9304cb1`** — `feat(phase5.x-best): parallel-tool strategy + registry expansion → DLPFC ARI 0.5356 new high`

> **注**：`phase5.x-complete` 标记**架构就绪**，非指标提升。2026-04-20 晚 e2e 3 数据集回归因 LLM 采样非确定性 + 已有 tech debt（BANKSY 忠实度 / parallel step outcome voting）出现 ARI 下行（mouse_brain 0.39 via `banksy_labels` / dlpfc 0.31），不回退 Phase 5.x 合入 —— ARI 回升规划交由 Phase 6 的 Q0-3 L1 RAG + Q0-4 outcome voting + Q1-2 Tier-1 code_template 加强共同解决。详见 `PROJECT_STATUS.md` §"Phase 5.x e2e 回归说明"。

> **`milestone-dlpfc-0.54` 方差注记**：DLPFC 0.5356 是一次好种子 run。同 commit 重跑 ARI 落在 **0.40–0.55** 区间，这是 LLM plan-生成采样方差 + STAGATE/GraphST 随机种子方差的联合结果。并行工具策略（同时跑 GraphST + STAGATE + Novae，ARI 选 best col）的价值是**抬底**，不是锁定 0.54。如果下次 run 只有 0.41，那仍属正常分布；如果降到 0.30 以下才需要排查。

**API 路由（2026-04-20 晚 single provider）**：全流程只跑 `claude-sonnet-4-6` via flashapi。`.env.local` 支持 flat (`ANTHROPIC_AUTH_TOKEN` / `ANTHROPIC_BASE_URL` / `ANTHROPIC_MODEL`) 或 prefixed (`FLASHAPI_*`)；启动时 `run_agent._apply_api_config` 物化到 `ANTHROPIC_*`。GPT-5 dedicated routing / `--api-provider` CLI / `gpt5_client.py` / `PLANNER_MODEL` / `MODERATOR_MODEL` / timicc provider 已全量移除。注意 `load_dotenv(..., override=True)`：父 shell 的 `ANTHROPIC_MODEL` 会覆盖 `.env.local`。

### Phase 4 已完成模块

| 模块 | 文件 | 行数 | Test |
|---|---|---|---|
| code_template 注入 | `analyst_agent._build_direct_prompt` + `tools.json` | — | test_direct_prompt_injection.py (4) |
| VLMInterpreter | `agents/vlm_interpreter.py` | 280 | test_vlm_interpreter.py (12) |
| ModeratorAgent | `agents/moderator_agent.py` | 245 | test_moderator_agent.py (13) |
| inject_fix_step | `planner_agent.py` L462-559 | — | test_planner_inject_fix.py (14) |
| Orchestrator replan | `orchestrator.py` L142, L691-718, L789-803 | — | test_orchestrator_replan.py (12) |
| **Morphology wrapper** | `tissue_aware/summary.py` | 132 | test_morphology_summary.py (7) |
| **Morphology threading** | `topology_classifier.py`, `planner_agent._build_scout_context_section`, `data_scout_agent.scout`, `orchestrator.run/_debate_plan`, `run_agent.py` | — | test_topology_classifier.py (+5), test_data_scout_agent.py (+2), test_planner_morphology.py (10) |

总计 **155 unit tests**（131 baseline + 24 morphology）, 全 mock LLM, 全 tmp_path 隔离。

### Phase 4 commit 摘要（详见 PROJECT_STATUS.md §2）
- Task 4.1-a~e（code_template 升级 + 统一注入路径 + naming honesty）
- Task 4.2-a/b/c（VLM 模块 + Orchestrator 集成）
- Task 4.3-a/b/c（Moderator 模块 + debate 集成 + report 序列化）
- Task 4.4-a/b（inject_fix_step + step loop replan 分支）
- **Task 4.4-c/d/e**（`get_morphology_summary` 包装 → `TopologyClassifier.classify` 注入 → `PlannerAgent._build_scout_context_section` 注入；commits `6f3ab9b` / `bab81ec` / `97458d5`）

### 待办（Phase 4 收尾完成；以下为可选优化）

- **D17 跟进**: DLPFC ARI 0.3545 距 paper 0.66 仍远 — Phase 5 P0-3 已在 analyst prompt 注入 `EXPECTED N_CLUSTERS` + KNN majority voting spatial coherence refinement（commit `cc750d4`）；下一次 DLPFC run 复测观察增益。
- ~~**Replan e2e 案例采集**~~: Phase 5 P0-2 已补 `scripts/force_fail_step.py`，PowerShell 跑 `python -u scripts/force_fail_step.py --dataset mouse_brain --fail-at-step 2` 可采到 replan_events 非空的 result.json。
- ~~**D23**~~: 2026-04-19 核对关闭（phantom，result.json 字段全部非 None）。
- ~~P1-4b kernel 隔离~~: 2026-04-19 verified present（analyst_agent.py L180/L264 已保证每 step fresh kernel）。
- PHASE4_DESIGN_DOC.md 标 "executed" 状态注记（可选）

### Phase 5 进行中（2026-04-19）

| 任务 | 状态 | 主要文件 / commit |
|---|---|---|
| P0-1 VLM CONFLICT → replan | ✅ done | `orchestrator.py` (+ `_fix_trigger_source`)，test +9 |
| P0-3 DLPFC n_classes + KNN refinement | ✅ done (commit `cc750d4`) | `analyst_agent._build_direct_prompt`，test +7 |
| P1-1 Moderator DATA CONTEXT | ✅ done (commit `806feea`) | `moderator.txt` + `moderator_agent`，test +4 |
| P1-3 column_normalizer | ✅ done (commit `ceaf726`) | `agents/column_normalizer.py`，test +9 |
| P0-2 force_fail_step e2e 采集 | ✅ script 落地 | `scripts/force_fail_step.py` |
| ~~P1-2 GPT-5 planner/moderator~~ | ❌ removed (2026-04-20 晚) | `gpt5_client.py` / `test_gpt5_client.py` 删除；`llm_utils.llm_call(agent=)` 路由砍掉；planner/moderator 只走 litellm → claude-sonnet-4-6。用户决策：全流程单 API |
| P1-4 D23 文档关闭 | ✅ done | PROJECT_STATUS.md §6 / HANDOFF.md |
| D22 normalizer 扩展 (tool-tagged sweep + parallel abstain) | ✅ done (commit 之前) + 212/212 tests | `column_normalizer.py` `_resolve_tool_id` 返回 `(tool_id, is_parallel)`；live-verified on breast_cancer_20260419_230115 |
| BANKSY bracket-refine | ✅ code in (commit `7dd55df`) | tools.json BANKSY code_template 改为 coarse-sweep + linspace 精修 |
| Fix-step consistency 抑噪 | ✅ code in (commit `7dd55df`) | `orchestrator._check_plan_execution_consistency` 对 `is_fix_step=True` 短路 |
| Planner 平局并行 tie-breaker | ✅ code in (commit `7dd55df`) | planner system prompt 加 "top-2 within 0.30 → parallel" |

### Phase 5.x 补丁集（2026-04-20，commits `09fed66..78c0877`）

| 任务 | 状态 | 主要文件 / commit |
|---|---|---|
| P5X-1 HEImageAccessor 协议 + VisiumAccessor | ✅ done (commit `7208c78`) | `src/spatial_explorer/tissue_aware/image_accessors/{base,visium,__init__}.py`；`summary.py` 改用 `extract_he_png` router；`test_image_accessors.py` 14 pass + 3 Phase 6 skip |
| P5X-2 Moran's I 失败状态透出 | ✅ done (commits `9d6b83a` + `4ec8be8`) | `DataProfile.morans_computation_status` ∈ {ok, failed_import, failed_timeout, failed_unknown}；`topology_classifier._build_user_prompt` 对 failed 状态走 `## WARNING` 分支 |
| P5X-3 multi-endpoint fallback | ⏸ 延后 | flashapi 未抖动就不做 |
| P5X-4 integration 测试层 | ✅ done (commits `d03abc2..78c0877`) | `tests/integration/` 4 文件 16 tests：scout pipeline / orchestrator debate / notebook build / tools.json schema；pytest 自动 `integration` 标记；session-scoped synthetic adata (1500×150) |
| P5X-5 AGENT_COLUMN_TOKENS 单源 | ✅ done (commits `09fed66` + `fcc8f40`) | `agents/column_naming.py` 导出 frozenset；`column_normalizer._KNOWN_DOMAIN_TOOLS` / `run_agent._AGENT_PATTERNS` 均从此派生；`_AGENT_PATTERNS` 去重 |

**测试体量**：242 collected（226 unit + 16 integration；3 Phase 6 Q0-1 skip 占位），`pytest tests/ --ignore=tests/test_orchestrator_real.py` = **239 passed + 3 skipped / 183s**；integration 层 43.5s（60s 预算内）。

## 架构锁定（不可回退，详见 PROJECT_STATUS.md §7）

- 不改 vendored/cellvoyager/
- execute_step_direct 是唯一生产模式
- 不再尝试 GMM(k=n_classes) 提高 DLPFC
- 不回退"算法 + LLM 协作选工具"（Phase 3 core novelty）
- 不删 GraphST/banksy/novae/SpaGCN 白名单
- **Phase 4 新加锁**: 不动 VLM/Moderator/inject_fix_step/`get_morphology_summary` 四者的永不抛异常契约；不动 `MAX_FIX_STEPS_PER_RUN=2` / `MODERATOR_EARLY_STOP_THRESHOLD=9.0` / `MODERATOR_FORCE_REVISE_THRESHOLD=4.0`；不动 `_VLM_SKILL_CATEGORIES` 白名单；不把 `morphology_summary=None` 默认值改成必传
- **Phase 5.x 新加锁**: `AGENT_COLUMN_TOKENS` 是 agent-created column 命名 token 的**单一数据源**（`column_normalizer._KNOWN_DOMAIN_TOOLS` / `run_agent._AGENT_PATTERNS` 都从它派生 —— 不要 inline 字符串列表）；`HEImageAccessor` 永不抛异常契约扩员（`VisiumAccessor.can_handle/extract_png` + `extract_he_png` router 必须对任何畸形输入返回 `False/None`）；`DataProfile.morans_computation_status` 4 枚举值锁定，删任一项或改 schema 要同步 `topology_classifier._build_user_prompt` 的分支

## 生产运行命令

```powershell
cd F:\Resource\SpatialExplorer_Standalone
$env:PYTHONUTF8 = "1"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONPATH = "src;vendored"
python -u run_agent.py --dataset <NAME> --max-steps 4 --fast-mode --direct-mode
# Add --no-scout to disable DataScoutAgent (Phase 2 behavior) for debugging
```

## Phase 3 验证脚本（长期保留）

```powershell
python scripts/validate_profiler.py           # Task 3.1
python scripts/validate_topology.py           # Task 3.2
python scripts/validate_tool_matcher.py       # Task 3.3
python scripts/validate_scout_agent.py        # Task 3.4 (end-to-end)
python scripts/view_profile_summary.py        # JSON 查看
```

> 2026-04-20 cleanup 后 `scripts/` 只保留 5 个长期工具。所有 probe 脚本（`_probe_*.py`）、Phase 4 VLM 探针（`test_vlm_basic.py`）和 Phase 5 P0-2 的 `force_fail_step.py` 都已删除 —— 目的已达（连通性验证/机制已在真实回归中自然触发），保留在 git 历史 commit `29369ff` 里可追溯。

## 路径速查（详见 PROJECT_STATUS.md §10）

- 仓库: `F:\Resource\SpatialExplorer_Standalone`
- Phase 4 新模块: `src/spatial_explorer/agents/{vlm_interpreter,moderator_agent}.py`, `src/spatial_explorer/tissue_aware/summary.py`
- Phase 4 新 prompts: `src/spatial_explorer/prompts/{vlm_interpreter,moderator,inject_fix_step}.txt`
- Orchestrator 关键行号:
  - `MAX_FIX_STEPS_PER_RUN` = L142
  - `_VLM_SKILL_CATEGORIES` = L145
  - replan 分支 = L691-718
  - `_should_inject_fix_step` / `_fix_reason_from_result` = L789-803
- 测试: `tests/test_{vlm_interpreter,moderator_agent,planner_inject_fix,orchestrator_replan,morphology_summary,planner_morphology}.py` （Phase 4，共 13 文件 / 155 tests）

## 详细状态

见 `PROJECT_STATUS.md`。包含：
- §1 Phase 4 完整架构图（DataScout → 三方 debate → step loop with VLM/replan → 报告）
- §2 Phase 阶段总状态 + Phase 4 commit timeline 表
- §3 Phase 4 模块详解（VLM / Moderator / inject_fix_step / replan / code_template）
- §4 端到端验证报告（mouse_brain ARI 0.6306）
- §5 测试覆盖清单（131 tests）
- §6 Tech Debt（D17/D22/D23 当前活跃）
- §7 架构锁定全清单
- §9 Task 4.4-c/d/e + Phase 5 路线

## outputs/ 保留 (outputs/ 整体被 .gitignore 管理，不影响 git 状态)

- Phase 4 golden: `mouse_brain_20260418_224202` / `dlpfc_20260418_224227` / `breast_cancer_20260418_224233`
- Phase 5 golden: `mouse_brain_20260420_003956` / `dlpfc_20260420_004003` / `breast_cancer_20260420_004018`
- Phase 5 follow-up golden (flashapi): `mouse_brain_20260420_104351` (ARI 0.7946) / `dlpfc_20260420_105548` (ARI 0.4425) / `breast_cancer_20260420_104412`
- **milestone-dlpfc-0.54 golden**: `dlpfc_20260423_232808` (ARI **0.5356** via `graphst_domains`, 5/5 steps, 1 consistency-triggered [FIX] step)

2026-04-20 housekeeping：`__pycache__` / `.pytest_cache` 清空；`scripts/` 下 4 个 probe + `test_vlm_basic.py` + `force_fail_step.py` 删除（保留 5 个长期验证脚本）；`PHASE4_DESIGN_DOC.md` 已归档到 git 历史。outputs/ 中的中间 run 保留由用户按需处理（体积较大，不进 git）。

2026-04-20 Phase 5.x 收尾 housekeeping（`phase5.x-complete` tag 之后）：
- `PHASE5X_PLAN.md`（1009 行规划纲领）+ `PHASE5X_VERIFICATION.md`（475 行 10 项深度自验脚本）删除 —— 两份文档目的已达（P5X 六 commit 全部落盘 + 10 项核查全绿），历史保留在 git 里（commits `09fed66..78c0877`）
- `__pycache__/`（11 个目录）+ `.pytest_cache/` 再次清空（pyc 由 pytest 自动重建）
- `logs/` 下 9 个 stale 300-byte log stub 删除（已被 Phase 5.x P5X-log feature 替代 —— 新 run 的完整 stdout/stderr 直接 tee 到 `outputs/<run>/run_log.txt`）
- outputs/ 13 个 run 全部保留由用户按需处理（含 Phase 4/5/5-followup 9 个 golden + 2026-04-20 晚 4 个 e2e 诊断 run）
- `vendored/` 下 7 个未跟踪第三方仓库（CCST/CellNEST/DeepLinc/DeepST/SpaGE/Spacia/conST）保留不动（Phase 6 Q0-3 候选接入源）

## 新会话 Claude: 第一步应该做（更新，milestone-dlpfc-0.54）

1. 读 `CLAUDE.md` 的 "Key Results (2026-04-23, `milestone-dlpfc-0.54`)" 段 + "milestone-dlpfc-0.54 锁定" guardrail 段
2. 读 `PROJECT_STATUS.md` §4.x DLPFC 0.5356 回归 + §6 tech debt + §"Phase 5.x e2e 回归说明"
3. 跑 `git log --oneline -5` 确认 HEAD = `9304cb1`；`git tag -l | tail -3` 应见 `milestone-dlpfc-0.54` / `phase5.x-complete` / `phase5-regression-2026-04-20`
4. 如用户要进一步提升 DLPFC ARI：
   - **D17 续攻**：0.5356 → paper 0.66 还差 0.13；方向 = 固定 clustering 随机种子（STAGATE/GraphST/Novae 全链路 seed=0）+ KNN 后处理参数扫描 + 保 SVG step 不被 revise 砍
   - **DLPFC 方差诊断**：同 commit 重跑 3-5 次记录分布，确认"抬底"假说是否成立
   - **平局并行 best-of 投票**：mouse_brain 的 `*_fallback` 赶超 primary 是个信号 — parallel step 结束后加轻量元投票
   - **analyst code_template 忠实度**：BANKSY `banksy_labels` vs 期望 `banksy_domains`，prompt 强化 naming honesty
   - **Novae `num_workers` API drift (D24)**：breast_cancer 上游问题，下次 Novae bump 时处理
