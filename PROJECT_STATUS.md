# SpatialExplorer — Project Status

**Last updated**: 2026-04-17 (Phase 2 complete)
**Current HEAD**: `8280d3b` (tag: `phase2-complete`)
**Target venue**: Nature Methods

## 一句话目标

面向 10x Visium 空间转录组的自主分析 Agent，零人工介入跨数据集运行，基于
108 工具注册表做 data-aware 工具选择，产出可复现的 Jupyter notebook 分析报告。

## 架构

PlannerAgent 负责生成 4-6 步 plan，AnalystAgent 在 Debate 循环里
评审 plan（最多 3 轮，score >= 8 APPROVED），然后 Direct mode 下
AnalystAgent.execute_step_direct 直接按 plan goal 生成代码，用
IdeaExecutor 在 Jupyter persistent kernel 里执行。每步执行后
InterpreterAgent 解读 findings，KnowledgeValidator 检查一致性。
Orchestrator 汇总所有步骤，最后 Accuracy verification 阶段用
_scan_agent_columns 发现 agent 产出的 domain 列，如果 DATASETS 配置
了 ground_truth_col 就算 ARI/NMI。

## 生产模式

永远用：
```
python -u run_agent.py --dataset <name> --max-steps 4 --fast-mode --direct-mode
```

三个 flag 组合是经过验证的唯一可靠生产路径，不要改动。

## 支持的数据集

通过 `run_agent.py::DATASETS` 字典注册：

- **mouse_brain**: squidpy.datasets.visium_fluo_adata(), 2688 spots × 18078 genes,
  GT: adata.obs['cluster'] (15 类), 覆盖皮层/海马/丘脑/白质等脑区
- **dlpfc**: DLPFC 151673 sample, h5ad 格式伪装成 .h5, 2893 spots × 18792 genes,
  GT: adata.obs['ground_truth_layer'] (7 层 L1-L6+WM), 从 barcode_level_layer_map.tsv
  注入，2865/2893 (99%) 映射成功
- **breast_cancer**: Visium V1 Breast Cancer Block A Section 1, 3798 spots × 36601 genes,
  无 GT, 走 cell2location 做细胞类型分解

## 数据集 baseline

| 数据集 | ARI | NMI | Primary method | 备注 |
|---|---|---|---|---|
| mouse_brain | **0.7197** | 0.8223 | banksy_domains (auto-selected) | Agent 在 Debate Round 1 拒绝 STAGATE（anti: discrete tissue），Round 2 切换到 BANKSY |
| dlpfc_151673 | **0.2792** | 0.4056 | stagate_domains (auto-selected) | 7 层 GT；旧 baseline 0.332，Task 2.1 后稳定在 0.2792 |
| breast_cancer | N/A | N/A | spatial_leiden + cell2location | 无 GT，只做定性分析 |

## Phase 状态

- ✅ **Phase 1 (完成)**: Tool registry injection into Direct mode prompt — tag: `phase1-complete` (5695c89)
- ✅ **Phase 2 (完成)**: Tool registry wired into all decision nodes — tag: `phase2-complete` (8280d3b)
- ⏸️ **Phase 3 (规划中)**: DataScoutAgent + data-feature-driven tool selection

## Phase 2 commit 时间线

| Commit | Task | 关键效果 |
|---|---|---|
| `29d3139` | 补 4 个工具 card（celltypist/cellchat/rctd/scanorama）+ 修 2 个占位符 | 工具总数 104 → 108 |
| `5695c89` | Phase 1 封版：Direct mode 分层工具 card 注入 | mouse_brain ARI 0.677 → 0.7197 |
| `68f1782` | Task 2.1: Planner hybrid rule+LLM 模式 + CLI flag | 零回归，保留 `--tool-selection-mode rule` 逃生舱 |
| `feaa786` | Task 2.5-A: Orchestrator 列持久化审计层 | 证实 `+6/-0` 列持久化稳定，跳过 2.5-B 修复层 (YAGNI) |
| `4076323` | Task 2.2: Debate review_plan 注入工具 knowledge | Analyst reasoning 引用 "CARD not in verified registry"、"Novae/SpaGCN not fits, no H&E" 等 factual 证据 |
| `67f27ad` | Task 2.3-a: 4 个 Tier B 工具 triggers/antis 升级 | 消化 D1 tech debt 起步 |
| `9bc9f73` | Task 2.3-b: 6 个 Tier A/B 工具 data_feature_match + STAGATE full code_template | Schema 落地，准备 D2 迁移 |
| `50b72ab` | Task 2.3-b-migrate: 删除 _build_direct_prompt 里 STAGATE 硬编码 (-16 行) | 消化 D2 (single source of truth) |
| `8280d3b` | Task 2.3-c: 10 个 Tier C 工具 triggers/antis 升级 + data_feature_match | 完成 16 个 spatial_domain 工具全部元数据 |

## Tool Registry 全景（108 工具）

| Category | 数量 | 代表 |
|---|---|---|
| REST API | 22 | Enrichr, g:Profiler, STRING, KEGG, PubChem, Allen Brain |
| spatial_domain_detection | **16** (全部有 data_feature_match) | Novae/SpaGCN/STAGATE/BANKSY/GraphST/stlearn + 10 Tier C |
| cell_communication | 9 | COMMOT, LIANA |
| deconvolution | 7 | cell2location, Tangram, RCTD, cytospace |
| wsi_analysis | 4 | LazySlide |
| 其他 | 50 | core_framework, visualization, cell_segmentation, batch_correction, etc. |

Confidence distribution over 16 spatial_domain_detection tools:
- **verified (5)**: novae, spagcn, stagate, banksy, graphst
- **paper_only (1)**: stlearn
- **estimated (10)**: 10 Tier C tools

## Tech Debt 清单（当前状态）

| # | 描述 | 状态 | 目标阶段 |
|---|---|---|---|
| D1 | `_rule_select` priority base score 过强 | ✅ 已消化 (Task 2.3-a/c) | — |
| D2 | STAGATE 双份约束 (prompt 硬编码 + tools.json) | ✅ 已消化 (Task 2.3-b-migrate) | — |
| D3 | `_format_tool_card_full` len≥50 magic number | 🟡 未动 | Phase 2 末尾 refactor（可选）|
| D4 | 列审计不区分"失败 teardown"和"正常 teardown" | 🟡 未动 | 低优先级 edge case |
| D5 | stagate_clusters 别名列在多步运行中偶发丢失 | 🟡 审计显示已稳定 | 观察中 |
| D6 | ARI 波动大（LLM 随机性） | 🟡 未动 | Phase 3 引入 temperature=0 + seed |
| D7 | `HYBRID_MIN_RULE_HITS=4` 对低 top_k 场景永远 fallback | 🟡 未动 | Phase 2 末尾 refactor（可选） |
| D8 | hybrid mode LLM 重排跨类别返回噪声候选 | ✅ 应已减轻 (Task 2.3-c 后验证) | — |

## Phase 3 范围预览（设计尚未定稿）

**目标**：把 `data_feature_match` 字段接入决策链，实现**真正的 data-aware tool selection**。

**候选模块**：
1. **DataProfiler** (`src/spatial_explorer/data_scout/data_profiler.py`)：Python 纯计算数据特征
   - Moran's I（空间自相关）
   - topology 标签推断（discrete / continuous / layered / mixed）
   - scale bin（small/medium/large/xlarge by n_obs）
   - sparsity bin
   - 平台识别、物种识别、模态检测（有无 H&E / scRNA reference）

2. **ToolMatcher**（扩展 `tool_selector.py`）：
   - `match_by_data_features(profile, category=None, top_k=3) -> list[tool]`
   - Hard filter → soft score (topology_fit + scale_fit + paradigm preference) → 排序
   - 可解释性：返回每个候选的 "why chosen" 理由

3. **ScoutAgent**（新 agent）：
   - Orchestrator.run() 开头先跑 Scout
   - 输出 `DataScoutReport` 作为 Planner 和 Analyst 的共同 context
   - Planner 偏离推荐时必须在 rationale 里解释

**Phase 3 设计会单独立项讨论**，不会直接开 commit。

## Bug Fix 历史

按时间顺序，所有 fix 都已验证生效：

- `3719973` Fix B: 接受 int/object dtype domain 列（不只 categorical）
- `9b0d7c0` Fix A: _EXCLUDED_COLS 删除 "spatial_leiden"
- `bc2ac8a` 选最高-ARI 列作为下游 context
- `8f47f23` Fix C1: prompt 加 PERSISTENCE REQUIREMENT 节
- `09e4b24` Fix C2: analyst_agent 注入 setup + write_h5ad 兜底 cell
- `dce23d9` DLPFC GT 注入: layer_map_tsv 字段 + _load_data 读 tsv
- `17fc56f` GMM 实验（已 revert）
- `8b88aa0` Revert GMM
- `e99626e` except 加 TypeError 修复 breast_cancer 加载

## 已知未修 Bug

- **Fix D (low priority)**: _find_accuracy 在 gt_col is None 分支没保存
  agent_cols 到 result.json.accuracy.results。只影响无 GT 数据集的
  result.json 元数据，不影响实际 h5ad 或图。

## 用户工作方式

- Claude Code 在 VSCode 里改代码 + git commit + 报告 diff/hash
- 用户在 PowerShell 跑所有 Python 脚本、回归测试、完整 agent run
- Claude（本对话）负责策略制定、指令生成、结果解读

## 架构决策锁定（不可逆）

- ❌ 不改 `vendored/cellvoyager/`（上游依赖）
- ❌ 不改 max_fix_attempts 调到 5
- ❌ 不回退 CellVoyager 自由探索为生产路径（`execute_step_direct` 是唯一生产模式）
- ❌ 不再尝试用 GMM(k=n_classes) 提高 DLPFC ARI（已证明 0.332→0.191 负效果）
- ❌ 不再为单一数据集 push DLPFC，0.2792 是定稿数字
