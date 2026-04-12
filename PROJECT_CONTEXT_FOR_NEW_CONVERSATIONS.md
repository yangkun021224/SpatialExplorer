# Tissue-Aware Spatial Agent — 项目全景文档

> **用途**：在任何新对话中提供给 AI 助手，使其完全理解项目背景、当前状态和下一步计划
> **最后更新**：2026-04-12（Phase 6 完成后）
> **项目路径**：`F:\Resource\SpatialExplorer_Standalone\`

---

## 1. 项目定位

### 一句话描述
构建一个**组织形态感知的空间转录组自主分析 Agent**，它能同时理解 H&E 组织切片图像和空间基因表达数据，自主生成假设、编写代码、执行分析、解读结果。

### 投稿目标
Nature Methods（或同级别期刊）

### 论文标题（候选）
"Tissue-Aware Spatial Agent: Multi-Modal Autonomous Analysis of Spatial Transcriptomics Guided by Tissue Morphology"

---

## 2. 三层创新（vs CellVoyager）

1. **H&E 形态引导假设生成**：VLM 先看 H&E → 识别组织区域 → 空间感知假设
2. **多尺度空间分析规划器**：4 层层次化分析（空间域 → 域内 → 域间 → 全组织）
3. **空间一致性验证**：Moran's I + H&E 交叉验证

---

## 3. 当前代码状态（Phase 0-6 完成）

### 项目结构
```
F:\Resource\SpatialExplorer_Standalone\
├── vendored/cellvoyager/           ← 继承的 CellVoyager（已修改）
│   ├── agent.py                    ← AnalysisAgentV2 + tissue-aware 扩展
│   ├── hypothesis.py               ← HypothesisGenerator + morphology context
│   └── execution/legacy.py         ← IdeaExecutor + _LiteLLMClientShim
├── src/spatial_explorer/
│   ├── tissue_aware/               ← 核心新模块
│   │   ├── morphology_analyzer.py  ← VLM H&E 分析
│   │   ├── region_mapper.py        ← 空间聚类 + 区域映射
│   │   ├── spatial_planner.py      ← 多尺度规划器
│   │   └── spatial_validator.py    ← Moran's I 验证
│   └── prompts/                    ← 重写的 prompt 模板
├── evaluation/
│   ├── compare_experiments.py      ← 量化对比 3 组实验
│   └── validate_findings.py        ← Moran's I 空间验证
├── run_tissue_aware_agent.py       ← CLI 入口
├── data/datasets/                  ← 4 个 Visium 数据集（gitignored）
├── outputs/                        ← 实验结果（gitignored）
└── experiments/                    ← 分析结果 JSON + 总结
```

### Git 提交历史
```
f47902f feat(phase5): experiment comparison + spatial validation + results summary
2f90099 fix(phase4): pre-experiment robustness fixes
945d393 feat(phase3): spatial validator + prompt rewrite + end-to-end dry-run
de03188 feat(phase2): multi-scale spatial planner + agent loop tissue-aware integration
f2e3b09 feat(phase1): tissue_aware module — VLM H&E morphology analysis + region mapping
258d70b feat(phase0): VLM H&E understanding validation — PASS
```

---

## 4. 实验结果（DLPFC 数据集）

### 三组实验配置
| Config | Exp A (Full) | Exp B (No H&E) | Exp C (Baseline) |
|--------|:-----------:|:---------------:|:-----------------:|
| H&E 形态引导 | Yes | No | No |
| 多尺度规划 | Yes (4 scales) | No (flat) | No (flat) |

### 核心结果：Moran's I 空间验证率
| Metric | A (Full) | B (No H&E) | C (Baseline) |
|--------|:--------:|:----------:|:-------------:|
| 空间验证通过率 | **76%** | 67% | 43% |
| 提取基因数 | 54 | 108 | 118 |
| 生成图片数 | 16 | 11 | 16 |

**关键发现**：H&E 形态引导让 Agent 选择更少但更精准的基因（precision over recall）。

### 已知问题
- JSON 解析失败导致部分 Scale/Analysis 提前终止（Phase 6 已大幅改善）
- squidpy 高级函数（co_occurrence, ligrec）利用率低

---

## 5. 下一步计划

1. **多数据集验证**：在 breast_cancer 和 mouse_brain 上重复实验
2. **论文写作**：基于实验结果撰写 Nature Methods 论文
3. **SpatialBench 评测**：闭环发现率评测（8-10 篇论文）
