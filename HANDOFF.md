# SpatialExplorer — Session Handoff

**This file is the primary reference for any new Claude conversation.**

## 快速上手（新会话 Claude 优先读这部分）

### 项目是什么
10x Visium 空间转录组自主分析 Agent，目标 Nature Methods。Phase 1/2 已完成，
Phase 3 进行中（DataScoutAgent data-feature-driven 工具选择）。

### 合作模式
- **对话 Claude**（你）: 策略 / 指令块 / 结果解读
- **Claude Code**（VSCode agent）: 改代码 / git commit / 报告
- **用户**: 在 PowerShell 跑脚本，把结果贴给对话 Claude
- 对话 Claude 写 **指令块**（markdown 代码块格式），用户 copy 给 Claude Code

### 指令块约定
所有给 Claude Code 的指令用 markdown 代码块包起来，包含：任务背景 / 改动细节 /
运行步骤 / 不要做的事 / commit message / 汇报要求。

## 当前状态（见 PROJECT_STATUS.md）

最后活跃 commit: `10fd10e` (Phase 3 Task 3.4-c)
Phase 3 Task 3.4-c 刚完成（tie-breaker 修复 D16）。用户待跑
`validate_scout_agent.py` 验证 3/3 MATCH，然后打 tag 进 Task 3.5。

## 架构锁定（不可回退）

- 不改 vendored/cellvoyager/
- execute_step_direct 是唯一生产模式
- 不再尝试 GMM(k=n_classes) 提高 DLPFC
- 不回退"算法 + LLM 协作选工具"

## 三数据集 baseline

| 数据集 | Phase 2 ARI | Phase 2 Tool | Phase 3 期望 top-1 |
|---|---|---|---|
| mouse_brain | 0.7197 | banksy_domains | banksy |
| dlpfc | 0.2792 | stagate_domains | graphst (benchmark 0.66) |
| breast_cancer | N/A | spatial_leiden | novae |

## 生产运行命令

```powershell
cd F:\Resource\SpatialExplorer_Standalone
$env:PYTHONUTF8 = "1"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONPATH = "src;vendored"
python -u run_agent.py --dataset <NAME> --max-steps 4 --fast-mode --direct-mode
```

## Phase 3 验证脚本

```powershell
python scripts/validate_profiler.py           # Task 3.1
python scripts/validate_topology.py           # Task 3.2
python scripts/validate_tool_matcher.py       # Task 3.3
python scripts/validate_scout_agent.py        # Task 3.4 (end-to-end)
python scripts/view_profile_summary.py        # JSON 查看
```

## 路径速查

- 仓库: `F:\Resource\SpatialExplorer_Standalone`
- Phase 3 代码: `src/spatial_explorer/data_scout/`
- Matcher 扩展: `src/spatial_explorer/tool_registry/tool_selector.py`
- tools.json: `src/spatial_explorer/tool_registry/tools.json` (108 工具)
- 测试: `tests/test_{data_profiler,topology_classifier,tool_matcher,data_scout_agent}.py`
- 运行入口: `run_agent.py` (DATASETS 字典, _load_data 函数)

## 详细状态

见 `PROJECT_STATUS.md`。Phase 3 的每个 Task 都有对应的 validation script +
unit test 覆盖，所有设计决策记录在 commit message 里。最新 git log 看
`git log --oneline -15`。

## 新会话 Claude: 第一步应该做

问用户当前精确位置（已跑 validate_scout_agent.py 吗？结果 3/3 MATCH 吗？要进
Task 3.5 吗？）。然后基于 PROJECT_STATUS.md "接下来"章节对接。
