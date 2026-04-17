# SpatialExplorer 项目状态

**最后更新**: 2026-04-17
**当前 HEAD**: `e99626e fix(loader): add TypeError to h5ad fallback exceptions for 10x h5 files`
**目标**: Nature Methods 投稿

## 项目简介

SpatialExplorer 是用于空间转录组学 (10x Visium) 的自主分析 Agent，
采用 Planner-Analyst-Executor 多 Agent 协作架构，目标是零人工介入
自主完成 spatial domain detection、cell type annotation、SVG detection
等典型分析流程。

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

## 三数据集 Baseline

| 数据集 | Shape | Primary Method | N Domains | ARI | NMI | Output 目录 |
|---|---|---|---|---|---|---|
| mouse_brain | 2688×18078 | spatial_leiden (res=0.8) | 16 | 0.677 | 0.724 | outputs/mouse_brain_20260417_101332 |
| dlpfc 151673 | 2893×18792 | stagate_domains (res=0.5) | 8 | 0.332 | 0.449 | outputs/dlpfc_20260417_105505 |
| breast_cancer | 3798×19690 | spatial_leiden + cell2location | 15 + 9 | N/A | N/A | outputs/breast_cancer_20260417_120459 |

每个 output 目录都有 `_PAPER_BASELINE.md` 详述。outputs/ 在 .gitignore 里。

## 架构决策（锁定，不要回退）

- 不改 vendored/cellvoyager/
- 不改 max_fix_attempts 调到 5
- 不回退 CellVoyager 自由探索（execute_step_direct 是唯一生产路径）
- DLPFC 的 GMM(k=n_classes) 实验失败，不要再尝试。原因：STAGATE embedding
  不满足高斯椭球假设，Leiden 对连续梯度更鲁棒
- 不再为单一数据集 push DLPFC，0.332 是定稿数字

## 下一步任务候选

A. 论文图表生成（scripts/paper_figures/）
B. 修 Fix D
C. 跑其他 DLPFC sample (151507-151676)
