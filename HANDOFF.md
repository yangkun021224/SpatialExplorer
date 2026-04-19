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

最新 tag: **`phase4-complete`** @ `97458d5`
当前 HEAD: **`97458d5`** — `feat(planner): consume morphology_summary in scout context (Task 4.4-e)`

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
| P1-2 GPT-5 planner/moderator | ✅ code done, awaiting live e2e | `gpt5_client.py` + `llm_utils.llm_call(agent=)` 路由；默认 `gpt-5-codex` @ `https://timicc.com` (Responses API, `wire_api=responses`); 开关: `PLANNER_MODEL=gpt-5*` / `MODERATOR_MODEL=gpt-5*`. test +17. 联调: `$env:MODERATOR_MODEL = "gpt-5-codex"; python -u run_agent.py --dataset mouse_brain ...` |
| P1-4 D23 文档关闭 | ✅ done | PROJECT_STATUS.md §6 / HANDOFF.md |

## 架构锁定（不可回退，详见 PROJECT_STATUS.md §7）

- 不改 vendored/cellvoyager/
- execute_step_direct 是唯一生产模式
- 不再尝试 GMM(k=n_classes) 提高 DLPFC
- 不回退"算法 + LLM 协作选工具"（Phase 3 core novelty）
- 不删 GraphST/banksy/novae/SpaGCN 白名单
- **Phase 4 新加锁**: 不动 VLM/Moderator/inject_fix_step/`get_morphology_summary` 四者的永不抛异常契约；不动 `MAX_FIX_STEPS_PER_RUN=2` / `MODERATOR_EARLY_STOP_THRESHOLD=9.0` / `MODERATOR_FORCE_REVISE_THRESHOLD=4.0`；不动 `_VLM_SKILL_CATEGORIES` 白名单；不把 `morphology_summary=None` 默认值改成必传

## 生产运行命令

```powershell
cd F:\Resource\SpatialExplorer_Standalone
$env:PYTHONUTF8 = "1"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONPATH = "src;vendored"
python -u run_agent.py --dataset <NAME> --max-steps 4 --fast-mode --direct-mode
# Add --no-scout to disable DataScoutAgent (Phase 2 behavior) for debugging
```

## Phase 3 / Phase 4 验证脚本

```powershell
python scripts/validate_profiler.py           # Task 3.1
python scripts/validate_topology.py           # Task 3.2
python scripts/validate_tool_matcher.py       # Task 3.3
python scripts/validate_scout_agent.py        # Task 3.4 (end-to-end)
python scripts/test_vlm_basic.py              # Task 4.2-a (VLM API 探针)
python scripts/view_profile_summary.py        # JSON 查看
```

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

## 新会话 Claude: 第一步应该做

1. 读 `PROJECT_STATUS.md` 了解 Phase 4 完整模块清单和 3 数据集 morphology 接通后的端到端结果
2. （可选）读 `PHASE4_DESIGN_DOC.md` 了解 Phase 4 完整设计意图（全部执行完毕）
3. 跑 `git log --oneline -10` 与 `git tag -l` 确认 HEAD = `97458d5`、tag = `phase4-complete`
4. 问用户下一步：D17 (DLPFC ARI) 跟进？Phase 5 RAG/Ablation 起步？还是手工注入 step 失败采集 replan e2e 案例？
