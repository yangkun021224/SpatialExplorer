# SpatialExplorer — Session Handoff

**This file is the primary reference for any new Claude conversation.**

## 快速上手（新会话 Claude 优先读这部分）

### 项目是什么
10x Visium 空间转录组自主分析 Agent，目标 Nature Methods。
**Phase 1/2/3 已全部完成。** 3/3 数据集 Planner Round 1 工具选择对齐 scout 算法推荐。

### 合作模式
- **对话 Claude**（你）: 策略 / 指令块 / 结果解读
- **Claude Code**（VSCode agent）: 改代码 / git commit / 报告
- **用户**: 在 PowerShell 跑脚本，把结果贴给对话 Claude
- 对话 Claude 写 **指令块**（markdown 代码块格式），用户 copy 给 Claude Code

### 指令块约定
所有给 Claude Code 的指令用 markdown 代码块包起来，包含：任务背景 / 改动细节 /
运行步骤 / 不要做的事 / commit message / 汇报要求。

## 当前状态（见 PROJECT_STATUS.md）

最新 tag: `phase3-complete` (Phase 3 科学 novelty 锁定 baseline)
三数据集 baseline 锁定：
- mouse_brain ARI 0.7197 (BANKSY, scout-aligned)
- dlpfc 0.2945 (GraphST, scout-aligned, +5.5% vs Phase 2)
- breast_cancer qualitative (Novae, scout-aligned)

## 架构锁定（不可回退）

- 不改 vendored/cellvoyager/
- execute_step_direct 是唯一生产模式
- 不再尝试 GMM(k=n_classes) 提高 DLPFC
- 不回退"算法 + LLM 协作选工具" (Phase 3 core novelty)
- 不删 GraphST/banksy/novae/SpaGCN 白名单

## 生产运行命令

```powershell
cd F:\Resource\SpatialExplorer_Standalone
$env:PYTHONUTF8 = "1"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONPATH = "src;vendored"
python -u run_agent.py --dataset <NAME> --max-steps 4 --fast-mode --direct-mode
# Add --no-scout to disable DataScoutAgent (Phase 2 behavior) for debugging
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
- Matcher: `src/spatial_explorer/tool_registry/tool_selector.py`
- Planner scout 注入: `src/spatial_explorer/agents/planner_agent.py::_build_scout_context_section`
- tools.json: `src/spatial_explorer/tool_registry/tools.json` (108 工具)
- 测试: `tests/test_{data_profiler,topology_classifier,tool_matcher,data_scout_agent}.py`
- 运行入口: `run_agent.py` (DATASETS 字典, _load_data 函数)

## 详细状态

见 `PROJECT_STATUS.md`。Phase 3 三数据集 baseline 和 ADR（Task 3.5-c 跳过理由）
都在里面。最新 git log 看 `git log --oneline -15`。

## 新会话 Claude: 第一步应该做

1. 读 `PROJECT_STATUS.md` 了解 Phase 3 完成状态 + 3 数据集 baseline
2. 跑 `git log --oneline -5` + `git tag -l | tail -5` 确认 `phase3-complete` tag
3. 问用户想进 Phase 4 哪个方向（D17 skill template fix / D18 planner refine /
   scale extension to Stereo-seq）还是分析 paper 数据
