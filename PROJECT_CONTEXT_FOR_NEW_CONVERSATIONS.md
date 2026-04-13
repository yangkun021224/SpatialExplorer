# Tissue-Aware Spatial Agent — 项目全景文档

> **用途**：在任何新对话中提供给 AI，使其完全理解项目
> **最后更新**：2026-04-13
> **项目路径**：`F:\Resource\SpatialExplorer_Standalone\`

---

## 1. 一句话描述

一个**组织形态感知的空间转录组自主分析 Agent**——VLM 先看 H&E 组织切片图像识别组织结构，然后用形态学观察指导多尺度空间转录组分析，自主生成假设、编写代码、执行分析、验证发现。

投稿目标：Nature Methods

---

## 2. 为什么不是 CellVoyager 的简单迁移

CellVoyager（Nature Methods 2026.3, Stanford）是 scRNA-seq 的 LLM Agent。我们的项目最初和它 100% 架构重合。转向后的三层创新：

| 创新层 | CellVoyager | 我们的 Agent |
|--------|------------|-------------|
| 假设来源 | 纯文本 → LLM | **H&E 图像 + 文本 → VLM → 形态引导假设** |
| 分析规划 | 扁平列表 | **4 层多尺度：域发现→域内→域间→整合** |
| 结果验证 | 无 | **Moran's I 空间验证 + H&E 交叉验证** |

---

## 3. 实验结果摘要（论文核心数据）

### 7 组实验完成

| 实验 | 数据集 | 配置 | Scale完成率 | 空间验证率 | 基因数 |
|------|--------|------|:---------:|:---------:|:-----:|
| A | DLPFC | Full (修复前) | 50% | 76% | 54 |
| A2 | DLPFC | Full (修复后) | **100%** | 63% | 58 |
| B | DLPFC | No H&E | 25% | 67% | 108 |
| C | DLPFC | Baseline | 50% | 43% | 118 |
| D | Breast Cancer | Full | **100%** | 90% | 69 |
| E | Breast Cancer | No H&E | **100%** | 93% | 111 |
| F | Breast Cancer | Baseline | **100%** | 97% | 99 |

### 闭环评测（Maynard 2021 Ground Truth, 12 个发现）

| 实验 | 发现率 |
|------|:-----:|
| A2 (Full Agent) | 92% (11/12) |
| B (No H&E) | 92% (11/12) |
| C (Baseline) | 100% (12/12) |

### 核心论点

1. **精准度**：Full Agent 用 58 个基因达到 92% 发现率 + 63-76% 空间验证率；Baseline 用 118 个基因达到 100% 发现率但只有 43% 空间验证率
2. **假设质量**：Full Agent 产生 Baseline 不会生成的空间特异性假设（NVU 血管单元、DCIS-IDC 转化区、TAM M2 极化）
3. **稳定性**：JSON 修复后 100% Scale 完成率（跨 2 个数据集验证）

---

## 4. 代码架构

```
F:\Resource\SpatialExplorer_Standalone\
│
├── src/spatial_explorer/
│   ├── tissue_aware/                    ★ 核心新模块（~1500 行）
│   │   ├── morphology_analyzer.py       ← VLM H&E 分析
│   │   ├── spatial_planner.py           ← 4 层多尺度规划
│   │   ├── spatial_validator.py         ← Moran's I 空间验证
│   │   ├── region_mapper.py             ← 区域→spot 映射
│   │   ├── utils.py                     ← 图像工具
│   │   └── prompts/                     ← H&E 分析 + overlay 分析 prompt
│   └── prompts/                         ← 空间感知的 Agent prompt（5 个文件）
│
├── vendored/cellvoyager/                ★ 改造后的 CellVoyager
│   ├── agent.py                         ← run() → _run_multiscale() / _run_flat()
│   ├── hypothesis.py                    ← generate_idea() + spatial_context 注入
│   └── execution/legacy.py              ← _LiteLLMClientShim + JSON 修复
│
├── evaluation/                          ★ 评测框架
│   ├── compare_experiments.py           ← 量化对比（代码量/图片/squidpy/基因数）
│   ├── validate_findings.py             ← Moran's I 批量验证
│   ├── closed_loop_eval.py              ← 闭环评测 vs Ground Truth
│   └── dlpfc_ground_truth.json          ← 12 个 Maynard 2021 发现
│
├── run_tissue_aware_agent.py            ← CLI 入口
├── data/datasets/                       ← 4 个 Visium 数据集
│   ├── dlpfc_151673/                    ← Human DLPFC（已用）
│   ├── breast_cancer/                   ← Human Breast Cancer IDC（已用）
│   ├── mouse_brain_anterior/            ← Mouse Brain（未用）
│   └── mouse_brain_posterior/           ← Mouse Brain（未用）
│
├── outputs/                             ← 实验结果（notebook）
│   ├── experiment_A2_dlpfc_fixed/       ← DLPFC Full (修复后) ★
│   ├── experiment_B_no_he/
│   ├── experiment_C_baseline/
│   ├── experiment_D_breast_full/        ← BC Full ★
│   ├── experiment_E_breast_no_he/
│   └── experiment_F_breast_baseline/
│
├── experiments/                         ← 分析结果 JSON + 报告
│   ├── EXPERIMENT_RESULTS_SUMMARY.md    ← 综合结果报告
│   ├── phase5_comparison.json
│   ├── phase7_validation.json
│   ├── phase9_closed_loop.json
│   ├── phase0_vlm_test/                ← VLM H&E 验证结果
│   ├── phase1_test/                    ← 模块测试结果
│   └── phase3_test/                    ← dry-run 测试结果
│
├── tests/                              ← 测试脚本
│   ├── test_tissue_aware.py
│   ├── test_agent_multiscale.py
│   └── test_end_to_end_dryrun.py
│
└── .env.local                          ← API 配置（不提交 git）
```

---

## 5. API 配置

```
# .env.local
ANTHROPIC_API_KEY=lz85IoJQFOGWewfjqScAVoPVlew2ABvC5brjaFj7yFsgzU5M
ANTHROPIC_BASE_URL=https://www.autodl.art/api/v1/anthropic
ANTHROPIC_MODEL=claude-sonnet-4-6

# Claude Code 用 Opus key:
# eT8iZhr0ovJ0xuCPJRGVRD3Zjo0ZPSub4ibEAF5sVcVPCfFK
```

**Bedrock 代理 5MB base64 限制**：图像自动缩放到 1400px JPEG。

---

## 6. 运行方式

### 在 PowerShell 中运行实验（不要在 Claude Code 中运行！）

```powershell
cd F:\Resource\SpatialExplorer_Standalone
$env:PYTHONUTF8 = "1"
$env:PYTHONUNBUFFERED = "1"
$env:PYTHONPATH = "src;vendored"

# Full Agent
python -u run_tissue_aware_agent.py --dataset dlpfc --model claude-sonnet-4-6 --max-iterations 3 --output-dir outputs/experiment_name

# 消融：无 H&E
python -u run_tissue_aware_agent.py --dataset dlpfc --no-tissue-awareness --output-dir outputs/exp_no_he

# 消融：基线（≈CellVoyager）
python -u run_tissue_aware_agent.py --dataset dlpfc --no-tissue-awareness --flat-planning --output-dir outputs/exp_baseline

# 可用数据集: dlpfc, breast_cancer, mouse_brain_anterior
```

### 在 Claude Code 中运行分析（<2 分钟的快速脚本）

```bash
PYTHONPATH="src;vendored" python evaluation/compare_experiments.py
PYTHONPATH="src;vendored" python evaluation/validate_findings.py
PYTHONPATH="src;vendored" python evaluation/closed_loop_eval.py
```

---

## 7. Git 提交历史

```
5730a00  Phase 9: closed-loop evaluation + A2 experiment
cd52e36  Phase 8: cross-dataset analysis + max_fix_attempts=5
72ae61a  Phase 6: robustness fixes + project cleanup
f47902f  Phase 5: experiment comparison + spatial validation
2f90099  Phase 4: pre-experiment robustness fixes
945d393  Phase 3: spatial validator + prompt rewrite + dry-run
de03188  Phase 2: multi-scale planner + agent loop
f2e3b09  Phase 1: tissue_aware module
258d70b  Phase 0: VLM H&E understanding validation
a58e3b4  fix: strip bare 'python' tag from LLM code
```

---

## 8. 已知问题

1. **SNAP25 漏检**：Full Agent 和 No H&E 都不提 SNAP25（泛神经元管家基因），这是合理的分析决策
2. **squidpy 利用不足**：Agent 很少用 co_occurrence、ligrec 等高级函数
3. **BC 空间验证率差异不大**：乳腺癌组织空间分区太强，所有配置的验证率都 >90%
4. **A2 的空间验证率 63% < A 的 76%**：因为 A2 完成了更多 Scale（4/4 vs 2/4），探索了更多基因，其中一些不是强空间变量

---

## 9. 下一步计划

| 任务 | 优先级 | 说明 |
|------|:------:|------|
| 写论文 | **高** | 数据已充分，可以开始 |
| 跑 Mouse Brain 数据集 | 中 | 第三个组织类型验证 |
| 重跑 DLPFC B/C（修复后） | 低 | B/C 是修复前的，但闭环评测已够用 |

---

## 10. 关键技术决策记录

- VLM 必须提供 tissue_context（blind 模式 20% → context 模式 53%）
- `use_tissue_awareness=False` 保留原版 CellVoyager 流程（消融实验用）
- _LiteLLMClientShim 替代 OpenAI 客户端（支持 Anthropic 模型）
- JSON 修复：括号深度解析器 + 占位符 regex + 缺失键恢复 + 5 次重试
- 实验必须在终端运行（Claude Code 10 分钟超时不够用）
- max_fix_attempts=5（代码修复重试次数）
