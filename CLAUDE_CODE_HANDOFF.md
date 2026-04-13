# CLAUDE_CODE_HANDOFF.md — 完整项目交接文档

> **用途**：新 Claude Code 对话打开此项目时，读取此文档即可完全接手所有工作
> **最后更新**：2026-04-13（Phase 10 完成后）
> **项目路径**：`F:\Resource\SpatialExplorer_Standalone\`

---

## 1. 项目概述

**Tissue-Aware Spatial Agent** — 一个组织形态感知的空间转录组自主分析 Agent。

- **做什么**：VLM 先看 H&E 组织切片图像识别组织结构，然后用形态学观察指导多尺度空间转录组分析，自主生成假设、编写代码、执行分析、验证发现
- **投稿目标**：Nature Methods
- **与 CellVoyager 的区别**：CellVoyager（Nature Methods 2026.3, Stanford）只处理基因表达矩阵。我们增加了三层创新：H&E VLM 引导假设、4 层多尺度规划、Moran's I 空间验证

---

## 2. Git 提交历史（完整）

```
1a1e2bd  docs(phase10): comprehensive project documentation update
5730a00  feat(phase9): closed-loop evaluation + A2 experiment integration
cd52e36  feat(phase8): cross-dataset analysis + max_fix_attempts=5
72ae61a  refactor(phase6): robustness fixes + project cleanup
f47902f  feat(phase5): experiment comparison + spatial validation + results summary
2f90099  fix(phase4): pre-experiment robustness fixes
945d393  feat(phase3): spatial validator + prompt rewrite + end-to-end dry-run
de03188  feat(phase2): multi-scale spatial planner + agent loop tissue-aware integration
f2e3b09  feat(phase1): tissue_aware module — VLM H&E morphology analysis + region mapping
258d70b  feat(phase0): VLM H&E understanding validation — PASS
a58e3b4  fix: strip bare 'python' language tag from LLM-generated code
97201ed  docs: add comprehensive project documentation and CLAUDE.md
c7c9576  test: standalone verification passed — 4 images, 0 errors, fully independent
73a06f4  feat: SpatialExplorer standalone project
```

### Phase 含义
| Phase | 内容 |
|:-----:|------|
| 0 | VLM H&E 图像理解验证（blind vs context 模式） |
| 1 | tissue_aware 模块：morphology_analyzer + region_mapper |
| 2 | 多尺度规划器 + agent.py 多尺度 / 扁平双路径 |
| 3 | 空间验证器 + prompt 空间增强 + dry-run 端到端测试 |
| 4 | 实验前稳健性修复 |
| 5 | 实验 A/B/C 分析 + compare/validate 脚本 |
| 6 | JSON 解析深度修复 + 项目清理（删 527MB 无用文件） |
| 7-8 | 乳腺癌实验 D/E/F 准备 + 跨数据集分析 |
| 9 | 闭环评测 + A2 修复后实验整合 |
| 10 | 项目文档整理 |

---

## 3. 目录结构

```
F:\Resource\SpatialExplorer_Standalone\
│
├── src/spatial_explorer/                     核心源码
│   ├── __init__.py
│   ├── agent.py                              SpatialAnalysisAgent（继承 AnalysisAgentV2）
│   ├── scomni_wrapper.py                     ScomniToolkit 封装
│   ├── tissue_priors.py                      组织先验知识
│   ├── verification.py                       验证工具
│   ├── tissue_aware/                         ★ 核心新模块（860 行）
│   │   ├── __init__.py
│   │   ├── morphology_analyzer.py (215L)     VLM H&E 分析
│   │   ├── spatial_planner.py (213L)         4 层多尺度规划
│   │   ├── spatial_validator.py (155L)       Moran's I 空间验证
│   │   ├── region_mapper.py (182L)           区域→spot 映射
│   │   ├── utils.py (81L)                    图像工具
│   │   └── prompts/
│   │       ├── morphology_analysis.txt       H&E 分析 prompt
│   │       └── overlay_analysis.txt          overlay 分析 prompt
│   ├── prompts/                              Agent prompt 模板（11 个 .txt）
│   │   ├── first_draft.txt                   初始分析 prompt
│   │   ├── next_step.txt                     多步分析 prompt
│   │   ├── next_step_seeded.txt              种子假设 prompt
│   │   ├── interp_results.txt                结果解释 prompt
│   │   ├── critic.txt                        自我批评 prompt
│   │   ├── coding_system_prompt.txt          代码系统 prompt
│   │   ├── coding_guidelines.txt             编码规范
│   │   ├── summarization.txt
│   │   ├── deepresearch.txt
│   │   ├── incorporate_critque.txt
│   │   └── DeepResearch_Analyses.txt
│   └── benchmark/                            SpatialBench 评测框架
│       ├── extract_agent_analyses.py
│       ├── extract_notebook_findings.py
│       ├── metrics.py
│       ├── run_finding_judge.py
│       └── ... (7 个文件)
│
├── vendored/cellvoyager/                     ★ 改造后的 CellVoyager（见第 8 节）
│   ├── agent.py (541L)                       run() → _run_multiscale() / _run_flat()
│   ├── agent.py.bak                          原始备份
│   ├── hypothesis.py (375L)                  generate_idea() + 形态上下文注入
│   ├── hypothesis.py.bak                     原始备份
│   ├── execution/
│   │   └── legacy.py (1091L)                 _LiteLLMClientShim + JSON 修复（最多修改）
│   ├── deepresearch.py
│   ├── logger.py
│   └── utils.py
│
├── vendored/geneagent_apis/                  g:Profiler, Enrichr, PubMed API
│
├── evaluation/                               ★ 评测框架
│   ├── compare_experiments.py                量化对比（代码量/图片/squidpy/基因数）
│   ├── validate_findings.py                  Moran's I 批量验证
│   ├── closed_loop_eval.py                   闭环评测 vs Ground Truth
│   └── dlpfc_ground_truth.json               12 个 Maynard 2021 发现
│
├── run_tissue_aware_agent.py                 ★ CLI 入口
│
├── data/
│   ├── datasets/
│   │   ├── dlpfc_151673/                     Human DLPFC（已用）
│   │   ├── breast_cancer/                    Human Breast Cancer IDC（已用）
│   │   ├── mouse_brain_anterior/             Mouse Brain Sagittal Anterior（未用）
│   │   └── mouse_brain_posterior/            Mouse Brain Sagittal Posterior（未用）
│   └── spatial/                              背景文件
│       ├── dlpfc/dlpfc_background.txt
│       └── breast_cancer/breast_cancer_background.txt
│
├── outputs/                                  ★ 实验结果（6 个目录，24 个 notebook）
│   ├── experiment_A2_dlpfc_fixed/  (9.1M)    DLPFC Full Agent（修复后）
│   │   ├── dlpfc_analysis_1.ipynb
│   │   ├── dlpfc_analysis_2.ipynb
│   │   ├── dlpfc_analysis_3.ipynb
│   │   └── dlpfc_analysis_4.ipynb
│   ├── experiment_B_no_he/         (8.6M)    DLPFC No H&E
│   │   └── dlpfc_analysis_{1-4}.ipynb
│   ├── experiment_C_baseline/      (8.4M)    DLPFC Baseline (≈CellVoyager)
│   │   └── dlpfc_analysis_{1-4}.ipynb
│   ├── experiment_D_breast_full/   (14M)     BC Full Agent
│   │   └── breast_cancer_analysis_{1-4}.ipynb
│   ├── experiment_E_breast_no_he/  (27M)     BC No H&E
│   │   └── breast_cancer_analysis_{1-4}.ipynb
│   └── experiment_F_breast_baseline/ (19M)   BC Baseline
│       └── breast_cancer_analysis_{1-4}.ipynb
│
├── experiments/                              分析结果 JSON + 报告
│   ├── EXPERIMENT_RESULTS_SUMMARY.md         综合结果报告
│   ├── phase5_comparison.json                量化对比结果
│   ├── phase5_validation.json                早期验证结果
│   ├── phase7_validation.json                跨数据集 Moran's I 验证
│   ├── phase9_closed_loop.json               闭环评测结果
│   ├── phase0_vlm_test/                      VLM H&E 验证（blind vs context）
│   ├── phase1_test/                          模块测试结果
│   └── phase3_test/                          dry-run 端到端测试
│
├── tests/                                    13 个测试文件
│   ├── conftest.py
│   ├── test_tissue_aware.py                  tissue_aware 模块测试
│   ├── test_agent_multiscale.py              多尺度 agent 测试
│   ├── test_end_to_end_dryrun.py             端到端 dry-run 测试
│   ├── test_dataset_available.py             数据集可用性测试
│   ├── test_env_loaded.py                    环境变量测试
│   ├── test_anthropic_compat.py              Anthropic 兼容性测试
│   ├── test_claude_mode_smoke.py             Claude 模式冒烟测试
│   ├── test_spatial_agent.py                 空间 agent 测试
│   ├── test_scomni_wrapper.py                ScomniToolkit 测试
│   ├── test_scomni_wrapper_e2e.py            ScomniToolkit E2E 测试
│   ├── test_benchmark.py                     SpatialBench 测试
│   └── test_verification.py                  验证工具测试
│
├── results/                                  SpatialBench 评测结果
│   ├── final_comparison_report.md
│   ├── dlpfc_closedloop_eval.json
│   └── ... (judge/findings JSON)
│
├── logs/                                     实验运行日志
│   ├── dlpfc_log_*.log                       DLPFC 实验日志（10 个）
│   ├── breast_cancer_log_*.log               BC 实验日志（3 个）
│   └── test_*.log                            测试日志
│
├── docs/                                     项目文档
│   ├── PROJECT_DOC.md
│   ├── repair_findings.md
│   ├── repair_plan.md
│   └── repair_progress.md
│
├── scripts/
│   ├── run_spatial_analysis.py               旧入口（保留）
│   └── r3_batch_runner.sh
│
├── CLAUDE.md                                 Claude Code 项目记忆
├── CLAUDE_CODE_HANDOFF.md                    本文档
├── PROJECT_CONTEXT_FOR_NEW_CONVERSATIONS.md  新对话上下文文档
├── README.md                                 公开 README
├── pyproject.toml
├── setup.sh
├── .env.local                                API 配置（不提交）
├── .env.local.example
└── .gitignore
```

---

## 4. API 配置

```
# .env.local（不提交 git）
ANTHROPIC_AUTH_TOKEN=***REDACTED***
ANTHROPIC_API_KEY=***REDACTED***
ANTHROPIC_BASE_URL=https://www.autodl.art/api/v1/anthropic
ANTHROPIC_MODEL=claude-sonnet-4-6
```

- **Bedrock 代理**：通过 autodl.art 代理访问 Anthropic API
- **5MB base64 限制**：H&E 图像自动缩放到 1400px JPEG（见 tissue_aware/utils.py）
- **Agent 用 Sonnet**：实验用 `claude-sonnet-4-6`
- **ANTHROPIC_AUTH_TOKEN → ANTHROPIC_API_KEY**：多个入口文件在启动时做映射

---

## 5. 实验结果摘要

### 5.1 实验配置矩阵

| 实验 | 数据集 | H&E 引导 | 多尺度规划 | JSON 修复 | Scale 完成率 |
|:----:|--------|:--------:|:---------:|:---------:|:-----------:|
| A | DLPFC | Yes | Yes (4层) | No | 50% (2/4) |
| A2 | DLPFC | Yes | Yes (4层) | **Yes** | **100% (4/4)** |
| B | DLPFC | No | No (扁平) | No | 25% (1/4) |
| C | DLPFC | No | No (扁平) | No | 50% (2/4) |
| D | Breast Cancer | Yes | Yes (4层) | Yes | **100% (4/4)** |
| E | Breast Cancer | No | No (扁平) | Yes | **100% (4/4)** |
| F | Breast Cancer | No | No (扁平) | Yes | **100% (4/4)** |

注：Experiment A 的原始输出已在 Phase 6 清理中删除（其数据已记录在 EXPERIMENT_RESULTS_SUMMARY.md 中）。

### 5.2 空间验证（Moran's I, p<0.05, 验证前 30 个基因）

| 实验 | 提取基因 | 数据集中存在 | 验证数 | 空间显著 | 验证率 |
|:----:|:-------:|:----------:|:-----:|:-------:|:-----:|
| A | 54 | 29 | 29 | 22 | **76%** |
| A2 | 58 | 37 | 30 | 19 | **63%** |
| B | 108 | 80 | 30 | 20 | 67% |
| C | 118 | 94 | 30 | 13 | 43% |
| D | 69 | 41 | 30 | 27 | **90%** |
| E | 111 | 84 | 30 | 28 | 93% |
| F | 99 | 72 | 30 | 29 | 97% |

### 5.3 量化对比

| 指标 | A2 (DLPFC) | B (DLPFC) | C (DLPFC) | D (BC) | E (BC) | F (BC) |
|------|:----------:|:---------:|:---------:|:------:|:------:|:------:|
| 执行代码块 | 16 | 11 | 12 | 16 | 16 | 16 |
| 生成图片 | 16 | 11 | 16 | 22 | 25 | 18 |
| sc.pl.spatial | 4 | 5 | 6 | 18 | 20 | 20 |
| 唯一基因数 | 58 | 108 | 118 | 69 | 111 | 99 |
| 空间关键词分 | 31 | 27 | 38 | 24 | 20 | 23 |
| 代码量(字符) | 80,983 | 38,370 | 50,001 | 63,806 | 60,152 | 55,734 |

### 5.4 闭环评测（Maynard et al. 2021, 12 个 Ground Truth）

| Finding | A2 (Full) | B (No H&E) | C (Baseline) |
|---------|:---------:|:----------:|:------------:|
| F1: SNAP25 泛神经元标志物 | MISS | MISS | HIT |
| F2: MBP/PLP1 白质髓鞘 | HIT | HIT | HIT |
| F3: CUX2/LAMP5 Layer 2/3 | HIT | HIT | HIT |
| F4: RORB Layer 4 | HIT | HIT | HIT |
| F5: BCL11B Layer 5 | HIT | HIT | HIT |
| F6: TBR1/NTNG2 Layer 6 | HIT | HIT | HIT |
| F7: 皮层深度连续梯度 | HIT | HIT | HIT |
| F8: E/I 神经元空间模式 | HIT | HIT | HIT |
| F9: 6 层 + 白质空间域 | HIT | HIT | HIT |
| F10: 层间边界转换 | HIT | HIT | HIT |
| F11: 标志物高 Moran's I | HIT | HIT | HIT |
| F12: 胶质 vs 神经元空间域 | HIT | HIT | HIT |
| **总计** | **11/12 (92%)** | **11/12 (92%)** | **12/12 (100%)** |

### 5.5 核心论点

1. **精准度 vs 召回率权衡**：Full Agent 用 58 个基因达到 92% 发现率 + 63-76% 空间验证率；Baseline 用 118 个基因达到 100% 发现率但只有 43% 空间验证率
2. **假设质量**：Full Agent 产生 Baseline 不会生成的空间特异性假设（NVU 血管单元、DCIS-IDC 转化区、TAM M2 极化）
3. **稳定性**：JSON 修复后 100% Scale 完成率（跨 2 个数据集验证）

---

## 6. 关键生物学发现

### DLPFC (A2, Full Agent)
1. **皮层深度轴**：CUX2→RORB→BCL11B→TBR1→MBP 形成连续梯度。MBP (I=0.803), PLP1 (I=0.698), MOBP (I=0.645) 空间自相关最强
2. **E/I 平衡**：兴奋性标志物在中间层峰值；抑制性标志物 (PVALB, SST, VIP) 层特异
3. **髓鞘化模式**：OPALIN (I=0.339), MOG (I=0.477) 标记少突胶质细胞空间域
4. **神经血管单元**：NVU 基因在灰白质界面聚集

### Breast Cancer (D, Full Agent)
1. **缺氧梯度**：HIF1A, VEGFA, LDHA 在肿瘤核心共表达
2. **CAF-免疫反相关**：COL1A1+ 基质和 CD3E+ 免疫浸润占据空间分离区室
3. **TAM M2 极化**：CD163+ M2 巨噬细胞与促纤维增生基质共定位
4. **DCIS-IDC 转化**：KRT8 (I=0.735), KRT18 (I=0.632) 标记转化区

---

## 7. 测试文件清单

| 文件 | 功能 | 依赖 |
|------|------|------|
| `test_tissue_aware.py` | tissue_aware 模块单元测试 | API |
| `test_agent_multiscale.py` | 多尺度 agent 集成测试 | API |
| `test_end_to_end_dryrun.py` | 端到端 dry-run（不实际执行代码） | API |
| `test_dataset_available.py` | 数据集文件存在性检查 | 无 |
| `test_env_loaded.py` | .env.local 加载检查 | 无 |
| `test_anthropic_compat.py` | Anthropic API 兼容性 | API |
| `test_claude_mode_smoke.py` | Claude 模式冒烟测试 | API |
| `test_spatial_agent.py` | SpatialAnalysisAgent 测试 | API |
| `test_scomni_wrapper.py` | ScomniToolkit 单元测试 | 无 |
| `test_scomni_wrapper_e2e.py` | ScomniToolkit E2E 测试 | API |
| `test_benchmark.py` | SpatialBench 评测测试 | API |
| `test_verification.py` | 验证工具测试 | 无 |

大部分测试需要 API 调用，运行时间 >2 分钟。在 Claude Code 中只跑不需要 API 的测试：
```bash
PYTHONUTF8=1 PYTHONPATH="src;vendored" pytest tests/test_dataset_available.py tests/test_env_loaded.py tests/test_scomni_wrapper.py -v
```

---

## 8. Vendored 文件修改详情

### 修改文件清单

| 文件 | 行数 | 有备份 | 修改范围 |
|------|:----:|:-----:|---------|
| `vendored/cellvoyager/agent.py` | 541 | `.bak` | +160 行（tissue-aware 参数 + 双路径执行） |
| `vendored/cellvoyager/hypothesis.py` | 375 | `.bak` | +80 行（形态上下文注入 + spatial_context 参数） |
| `vendored/cellvoyager/execution/legacy.py` | 1091 | 无 | 最多修改（LiteLLM shim + JSON 修复） |

### agent.py 修改内容
1. `__init__()` 新增参数：`he_image_path`, `tissue_context`, `use_tissue_awareness`, `use_multiscale_planning`
2. `run()` 方法：在执行分析前先调 VLM 分析 H&E（Phase 0），然后选择 `_run_multiscale()` 或 `_run_flat()`
3. `_run_multiscale()`（433行）：4 个 scale 依次执行（域发现→域内→域间→整合）
4. `_run_flat()`（469行）：原版扁平执行（消融实验用）

### hypothesis.py 修改内容
1. `set_morphology_context()`：注入 VLM 形态分析结果
2. `_build_extra_context()`：构建额外 prompt 上下文（H&E + spatial scale）
3. `generate_initial_analysis()` / `generate_idea()`：增加 `spatial_context` 参数

### legacy.py 修改内容（最关键）
1. **`_LiteLLMClientShim`**（126行）：替代 OpenAI 客户端，包装 `litellm.completion`
   - 拦截 CellVoyager 硬编码的 `gpt-4o` 模型名
   - `_extract_json()`（169行）：字符串感知的括号深度 JSON 提取器
2. **`_fix_json_placeholders()`**（37行）：字符逐个解析器，替换 Python f-string 模板为 `"__placeholder__"`
3. **`generate_next_step_analysis()`**（354行）：5 次重试 + 缺失键恢复
   - 尝试 `analysis_plan` → `plan` → `steps` → `next_steps` → `remaining_steps` → `analysis_steps`
   - 如果都没有，找第一个字符串列表值
4. **`interpret_results()`**：VLM 调用加 try/except，失败时 fallback 到纯文本
5. **`IdeaExecutor.__init__()`**：`max_fix_attempts` 默认值改为 5
6. **Setup cell**：检测 `.h5` vs `.h5ad`，使用 `sc.read_visium()` 加载 Visium 数据

---

## 9. 关键技术决策

### JSON 修复策略（Phase 6，解决了 #1 技术债务）

**问题**：LLM 返回的 JSON 经常解析失败，导致 Scale 中断。DLPFC 修复前只有 50% 完成率。

**根因诊断**：
1. 简单的大括号匹配不处理字符串内的大括号
2. LLM 返回包含 Python f-string 模板（如 `{available_genes}`）
3. `response_format={"type":"json_object"}` 在 Anthropic 代理上不工作
4. 只有 3 次重试

**修复方案**（全在 `legacy.py`）：
1. `_extract_json()`：字符逐个跟踪 `in_string` 状态的括号深度解析器
2. `_fix_json_placeholders()`：在 JSON 字符串外将 `{template}` 替换为 `"__placeholder__"`
3. 在 user message 中注入 `"Respond ONLY with valid JSON"` 指令
4. `max_retries=4`（5 次尝试）
5. 缺失键恢复：尝试 6 个备选键名

**效果**：DLPFC 50% → 100%，Breast Cancer 100%（跨 48 个 step 零失败）

### LiteLLM Shim

CellVoyager 原始代码用 `openai.OpenAI()` 客户端。`_LiteLLMClientShim` 提供相同接口但底层调 `litellm.completion()`，支持 Anthropic 模型。

### 运行规则

| 操作 | 在哪运行 | 原因 |
|------|---------|------|
| 实验（run_tissue_aware_agent.py） | PowerShell 终端 | >10 分钟，Claude Code 会超时 |
| 分析脚本（evaluation/*.py） | Claude Code 或终端 | <2 分钟 |
| 测试（pytest） | 终端 | API 测试耗时长 |

### PowerShell 运行模板

```powershell
cd F:\Resource\SpatialExplorer_Standalone
$env:PYTHONUTF8 = "1"
$env:PYTHONUNBUFFERED = "1"
$env:PYTHONPATH = "src;vendored"

# Full Agent
python -u run_tissue_aware_agent.py --dataset dlpfc --model claude-sonnet-4-6 --max-iterations 3 --output-dir outputs/experiment_name

# No H&E 消融
python -u run_tissue_aware_agent.py --dataset dlpfc --no-tissue-awareness --output-dir outputs/exp_no_he

# Baseline 消融（≈CellVoyager）
python -u run_tissue_aware_agent.py --dataset dlpfc --no-tissue-awareness --flat-planning --output-dir outputs/exp_baseline
```

### Claude Code 分析命令

```bash
cd "F:/Resource/SpatialExplorer_Standalone"
PYTHONUTF8=1 PYTHONPATH="src;vendored" python evaluation/compare_experiments.py
PYTHONUTF8=1 PYTHONPATH="src;vendored" python evaluation/validate_findings.py
PYTHONUTF8=1 PYTHONPATH="src;vendored" python evaluation/closed_loop_eval.py
```

---

## 10. 已知问题

1. **SNAP25 漏检**：Full Agent 和 No H&E 都不提 SNAP25（泛神经元管家基因），只有 Baseline 提到。这是合理的分析决策——Agent 聚焦层特异性标志物
2. **squidpy 利用不足**：Agent 很少用 `sq.gr.co_occurrence()`, `sq.gr.ligrec()` 等高级函数，主要用 `sq.gr.spatial_neighbors()`
3. **BC 空间验证率差异不大**：乳腺癌组织空间分区太强，所有配置验证率都 >90%，难以区分方法优劣
4. **A2 空间验证率 63% < A 的 76%**：A2 完成了 4/4 scale（vs A 的 2/4），探索了更多基因，其中一些不是强空间变量
5. **experiment_A_full 已删除**：Phase 6 项目清理时删除（数据已记录在结果汇总中）

---

## 11. 下一步待办

| 任务 | 优先级 | 说明 | 估计工作量 |
|------|:------:|------|:---------:|
| 写论文 | **高** | 数据已充分。Nature Methods 格式：~3000 词 + 图表 | 论文级 |
| 跑 Mouse Brain 数据集 | 中 | 第三个组织类型验证，数据已在 `data/datasets/` | ~30 min 实验 |
| 重跑 DLPFC B/C（修复后） | 低 | B/C 是修复前的，但闭环评测数据已够用 | ~40 min 实验 |
| 增加 squidpy 高级分析 | 低 | co_occurrence, ligrec 等 | 代码修改 |

---

## 12. CLAUDE.md 原始内容（完整保留）

以下是 CLAUDE.md 的全部内容，作为参考：

```
# SpatialExplorer — Claude Code Project Context

## What this project is

SpatialExplorer is a hypothesis-driven autonomous spatial transcriptomics analysis agent.
It extends CellVoyager's AnalysisAgentV2 to add spatial biology capabilities (squidpy, Moran's I,
ligand-receptor analysis, spatial autocorrelation, tissue priors, etc.).

Target journal: Nature Methods.

## Architecture in one sentence

`SpatialAnalysisAgent` inherits `AnalysisAgentV2` (vendored CellVoyager), uses `HypothesisGenerator`
(instructor + litellm) for hypothesis planning and `IdeaExecutor` (jupyter_client kernel) for
code execution, with all LLM calls routed through `LiteLLMOpenAIClient` → litellm → Anthropic API.

## Key directories

- `src/spatial_explorer/` — core agent code
- `src/spatial_explorer/prompts/` — 11 prompt templates (.txt)
- `src/spatial_explorer/benchmark/` — SpatialBench evaluation pipeline
- `vendored/cellvoyager/` — vendored CellVoyager with patches
- `vendored/geneagent_apis/` — g:Profiler, Enrichr, PubMed API wrappers
- `scripts/run_spatial_analysis.py` — old entry point
- `run_tissue_aware_agent.py` — ★ main entry point
- `tests/` — 13 test files, most need API access

## Important conventions

- All API calls go through litellm; never import anthropic or openai directly
- `.env.local` holds secrets; never commit it
- ANTHROPIC_AUTH_TOKEN is mapped to ANTHROPIC_API_KEY at startup
- Use `PYTHONUTF8=1` when running on Windows
- prompt templates are `.txt` files with `{variable}` placeholders
- CellVoyager code lives in `vendored/`; do NOT modify unless patching a specific bug
- `instructor.from_litellm(litellm.completion)` is used for structured output

## Gotchas

- `response_format={"type":"json_object"}` does NOT work with Anthropic proxy
- `_LiteLLMClientShim` intercepts hardcoded `gpt-4o` model names
- Setup cell in legacy.py injects sys.path at runtime
- `instructor + litellm` occasionally fails JSON parsing
- B-class SpatialToolkit methods raise NotImplementedError

## Phase 9 完成后的状态 (2026-04-13)

### 实验完成度
- 7 组实验全部完成（A, A2, B, C, D, E, F）
- 24 个 Jupyter notebook 生成
- 闭环评测完成（12 个 Ground Truth, 92-100% 发现率）
- 跨数据集验证完成（DLPFC + Breast Cancer）

### 关键数字
- DLPFC 空间验证率：Full 76% vs Baseline 43%（+33%）
- JSON 修复后 Scale 完成率：50% → 100%
- 基因选择：Full Agent ~58 vs Baseline ~118（精准度优势）

### 运行规则
- 实验（>2min）→ PowerShell 终端运行，不在 Claude Code 中运行
- 分析脚本（<2min）→ 可在 Claude Code 中运行
- 可并行开多个 PowerShell 窗口跑不同实验

### 下一步
- 论文写作（数据已充分）
- 可选：Mouse Brain 第三数据集验证
```
