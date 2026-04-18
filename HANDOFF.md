# SpatialExplorer — Session Handoff

**This file is the primary reference for any new Claude conversation.**
**详细架构、模块清单、commit timeline、回归数据全部在 `PROJECT_STATUS.md`。**

## 快速上手（新会话 Claude 优先读这部分）

### 项目是什么
10x Visium 空间转录组**完全自主**分析 Agent，目标 Nature Methods。
**Phase 1/2/3 完成；Phase 4 功能性完成（Tasks 4.1 / 4.2 / 4.3 / 4.4-a/b 全部 merge）**。
端到端 mouse_brain run 验证：ARI **0.6306**（+31% vs Phase 3 baseline 0.4798），Moderator R1=4.0 force_revise → R3=9.0 early_stop，VLM 触发 1 次 conf=0.88，replan 静默正确性。
**剩 Task 4.4-c/d/e morphology 注入流水线**，然后打 `phase4-complete` tag。

### 合作模式
- **对话 Claude**（你）: 策略 / 指令块 / 结果解读
- **Claude Code**（VSCode agent）: 改代码 / git commit / 报告
- **用户**: 在 PowerShell 跑脚本，把结果贴给对话 Claude
- 对话 Claude 写 **指令块**（markdown 代码块格式），用户 copy 给 Claude Code

### 指令块约定
所有给 Claude Code 的指令用 markdown 代码块包起来，包含：任务背景 / 改动细节 /
运行步骤 / 不要做的事 / commit message / 汇报要求。

## 当前状态（详见 PROJECT_STATUS.md）

最新 tag: `phase3-complete` @ 309d0bb（Phase 4 尚未打 tag）
当前 HEAD: **`8a28158`** — `feat(orchestrator): inject [FIX] steps mid-plan when step under-delivers (Task 4.4-b)`

### Phase 4 已完成模块

| 模块 | 文件 | 行数 | Test |
|---|---|---|---|
| code_template 注入 | `analyst_agent._build_direct_prompt` + `tools.json` | — | test_direct_prompt_injection.py (4) |
| **VLMInterpreter** | `agents/vlm_interpreter.py` | 280 | test_vlm_interpreter.py (12) |
| **ModeratorAgent** | `agents/moderator_agent.py` | 245 | test_moderator_agent.py (13) |
| **inject_fix_step** | `planner_agent.py` L462-559 | — | test_planner_inject_fix.py (14) |
| **Orchestrator replan** | `orchestrator.py` L142, L691-718, L789-803 | — | test_orchestrator_replan.py (12) |

总计 **131 unit tests**, 全 mock LLM, 全 tmp_path 隔离。

### Phase 4 commit 摘要（详见 PROJECT_STATUS.md §2）
- Task 4.1-a~e（code_template 升级 + 统一注入路径 + naming honesty）
- Task 4.2-a/b/c（VLM 模块 + Orchestrator 集成）
- Task 4.3-a/b/c（Moderator 模块 + debate 集成 + report 序列化）
- Task 4.4-a/b（inject_fix_step + step loop replan 分支）

### 待办

- **Task 4.4-c/d/e**: morphology 注入流水线
  - c: `tissue_aware/__init__.py::get_morphology_summary` 包装 + run_agent.py 调用 + 透传
  - d: `TopologyClassifier.classify(profile, morphology_summary=None)`
  - e: `PlannerAgent._build_scout_context_section(scout_report, morphology_summary=None)` + 透传到 generate/revise_plan_llm
- **Task 4.4-f**: 3 数据集 morphology 回归 + 人为 step 失败测 replan
- **Task 4.1-d-4 / 4.1-e**: 用户 PowerShell 跑 3 数据集 ARI 全量回归（DLPFC 冲 0.45 / 0.50）
- **Phase 4 tag** `phase4-complete`

## 架构锁定（不可回退，详见 PROJECT_STATUS.md §7）

- 不改 vendored/cellvoyager/
- execute_step_direct 是唯一生产模式
- 不再尝试 GMM(k=n_classes) 提高 DLPFC
- 不回退"算法 + LLM 协作选工具"（Phase 3 core novelty）
- 不删 GraphST/banksy/novae/SpaGCN 白名单
- **Phase 4 新加锁**: 不动 VLM/Moderator/inject_fix_step 永不抛异常契约；不动 `MAX_FIX_STEPS_PER_RUN=2` / `MODERATOR_EARLY_STOP_THRESHOLD=9.0` / `MODERATOR_FORCE_REVISE_THRESHOLD=4.0`；不动 `_VLM_SKILL_CATEGORIES` 白名单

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
- Phase 4 新模块: `src/spatial_explorer/agents/{vlm_interpreter,moderator_agent}.py`
- Phase 4 新 prompts: `src/spatial_explorer/prompts/{vlm_interpreter,moderator,inject_fix_step}.txt`
- Orchestrator 关键行号:
  - `MAX_FIX_STEPS_PER_RUN` = L142
  - `_VLM_SKILL_CATEGORIES` = L145
  - replan 分支 = L691-718
  - `_should_inject_fix_step` / `_fix_reason_from_result` = L789-803
- 测试: `tests/test_{vlm_interpreter,moderator_agent,planner_inject_fix,orchestrator_replan}.py` （Phase 4）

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

1. 读 `PROJECT_STATUS.md` 了解 Phase 4 完整模块清单和当前进度
2. （可选）读 `PHASE4_DESIGN_DOC.md` 了解 Phase 4 完整设计意图（已大部分执行）
3. 跑 `git log --oneline -10` 确认 HEAD（应为 `8a28158` 或更新）
4. 问用户下一步：开 Task 4.4-c/d/e morphology？还是先打 `phase4-complete` tag？还是用户要跑 4.1-d-4 的 3 数据集 ARI 全量回归？
