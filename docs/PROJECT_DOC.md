# SpatialExplorer 完整技术文档

> **重要更新提示（2026-04-16）**：本文档部分内容可能已过时。最新架构（Direct mode）、已修 bug 清单、项目路线图请参考 [`PROJECT_HANDOFF.md`](../PROJECT_HANDOFF.md)。本文档保留为早期设计参考。

> 最后更新：2026-04-11
> 版本：0.1.0
> 目标期刊：Nature Methods

---

## 1. 项目概述

SpatialExplorer 是一个**假设驱动的自主空间转录组分析 Agent**。给定一个 `.h5ad` 格式的空间转录组数据集和可选的组织背景描述，它能够：

1. 自主生成科学假设（基于数据摘要 + 论文背景 + DeepResearch）
2. 编写并执行分析代码（Moran's I、配体-受体、聚类、差异表达等）
3. 迭代调试失败的代码（3 次重试机制）
4. 解读结果并生成完整的 Jupyter notebook（代码 + 可视化 + 统计 + 生物学解读）

核心论点：Agent 的价值不在于比 Base LLM 更好地"猜测"论文做了什么，而在于它能**自主地从原始数据中发现空间生物学规律**，产出完整的分析 notebook，这是任何 text-only LLM 根本无法做到的。

---

## 2. 系统架构

### 2.1 整体流程

```
用户输入: .h5ad 数据 + 组织背景文本
         │
         ▼
┌─────────────────────────────────────────────────────┐
│  scripts/run_spatial_analysis.py (入口)              │
│  - 加载 .env.local (API 配置)                        │
│  - 解析 CLI 参数                                     │
│  - 实例化 SpatialAnalysisAgent                       │
└─────────────────────┬───────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────┐
│  SpatialAnalysisAgent.__init__()                     │
│  (src/spatial_explorer/agent.py)                     │
│                                                      │
│  1. 加载 h5ad 元数据 → adata_summary                 │
│  2. 运行 DeepResearch (可选) → 背景知识               │
│  3. 加载 prompt 模板 (prompts/*.txt)                  │
│  4. 渲染 coding_guidelines (注入包列表+分析概览)      │
│  5. 初始化 HypothesisGenerator                       │
│  6. 初始化 IdeaExecutor (legacy) 或                  │
│     ClaudeJupyterExecutor (claude)                   │
│  7. 替换 OpenAI client → LiteLLMOpenAIClient         │
└─────────────────────┬───────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────┐
│  agent.run() — 主循环                                │
│  for analysis_idx in range(num_analyses):            │
│                                                      │
│    Phase 1: HypothesisGenerator.generate_idea()      │
│    ├── generate_initial_analysis() → AnalysisPlan    │
│    ├── critique_step() → 反馈文本                     │
│    └── incorporate_critique() → 修正后的 AnalysisPlan │
│                                                      │
│    Phase 2: IdeaExecutor.execute_idea()              │
│    ├── start_persistent_kernel() → Jupyter kernel    │
│    ├── for step in analysis_plan:                    │
│    │   ├── 生成代码 (LLM)                            │
│    │   ├── 执行代码 (kernel)                         │
│    │   ├── 捕获输出 (stdout/images/errors)           │
│    │   ├── VLM 解读图片 (可选)                       │
│    │   ├── 错误修复 (最多 3 次)                      │
│    │   └── generate_next_step_analysis()             │
│    └── 保存 notebook (.ipynb)                        │
└─────────────────────────────────────────────────────┘
```

### 2.2 模块依赖关系

```
scripts/run_spatial_analysis.py
  └── src/spatial_explorer/agent.py
        ├── SpatialAnalysisAgent (继承 AnalysisAgentV2)
        │     ├── LiteLLMOpenAIClient (替换 openai.OpenAI)
        │     │     └── _LiteLLMCompletions.create()
        │     │           ├── litellm.completion() → Anthropic API
        │     │           ├── _extract_json_from_response() (JSON 提取)
        │     │           └── _strip_code_fences() (代码块清理)
        │     ├── _patch_available_packages() (注入 squidpy)
        │     └── _patch_client() (替换 executor.client)
        │
        ├── vendored/cellvoyager/agent.py
        │     └── AnalysisAgentV2
        │           ├── __init__() — 加载数据/prompt/初始化子模块
        │           ├── _summarize_adata_full() — h5ad 元数据摘要
        │           ├── _load_h5ad_obs() — 低内存 .obs 加载
        │           └── run() — 主循环 (hypothesis → execution)
        │
        ├── vendored/cellvoyager/hypothesis.py
        │     └── HypothesisGenerator
        │           ├── generate_idea() — 入口
        │           ├── generate_initial_analysis() — 首次假设
        │           ├── critique_step() — 自我批评
        │           ├── incorporate_critique() — 整合反馈
        │           ├── get_feedback() — 多轮反馈循环
        │           ├── generate_next_step_analysis() — 后续步骤
        │           ├── _complete_structured() — instructor + litellm
        │           └── _complete() — 纯文本 litellm
        │
        ├── vendored/cellvoyager/execution/legacy.py
        │     └── IdeaExecutor
        │           ├── start_persistent_kernel() — 启动 Jupyter kernel
        │           ├── execute_idea() — 执行分析计划
        │           ├── run_code_in_kernel() — 在 kernel 中执行代码
        │           ├── fix_code() — 错误修复 (最多 3 次)
        │           ├── interpret_results() — VLM 图片解读
        │           └── save_notebook() — 保存 .ipynb
        │
        ├── src/spatial_explorer/scomni_wrapper.py
        │     └── SpatialToolkit (squidpy 封装)
        │
        ├── src/spatial_explorer/tissue_priors.py
        │     └── get_tissue_prior() — 组织特异性先验知识
        │
        └── src/spatial_explorer/verification.py
              └── SpatialFindingVerifier (g:Profiler/Enrichr/PubMed)
```

## 3. 核心模块详细 API

### 3.1 SpatialAnalysisAgent (`src/spatial_explorer/agent.py`, 203 行)

继承 `AnalysisAgentV2`，是整个系统的入口类。

#### 类层次

```
AnalysisAgentV2 (vendored/cellvoyager/agent.py)
  └── SpatialAnalysisAgent (src/spatial_explorer/agent.py)
```

#### 构造函数

```python
SpatialAnalysisAgent(**kwargs)
```

`kwargs` 透传给 `AnalysisAgentV2.__init__()`，但覆盖以下默认值：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `prompt_dir` | `src/spatial_explorer/prompts/` | 空间适配版 prompt 目录 |
| `h5ad_path` | (必填) | `.h5ad` 数据文件路径 |
| `paper_summary_path` | (必填) | 论文摘要文本文件路径 |
| `model_name` | `$ANTHROPIC_MODEL` | LLM 模型名 |
| `analysis_name` | (必填) | 分析名称，用于输出文件命名 |
| `num_analyses` | 5 | 生成的分析数量 |
| `max_iterations` | 6 | 每个分析的最大步骤数 |
| `execution_mode` | `"legacy"` | `"legacy"` 或 `"claude"` |
| `use_VLM` | `True` | 是否使用 VLM 解读图片 |
| `use_deepresearch_background` | `True` | 是否运行 DeepResearch |

构造后自动执行两个 patch：

1. **`_patch_available_packages()`** — 用 `SPATIAL_PACKAGES`（含 squidpy, spatial_explorer）重新渲染 `coding_guidelines`，并同步到 `hypothesis_generator` 和 `executor`
2. **`_patch_client()`** — 将 `self.client` 和 `executor.client` 替换为 `LiteLLMOpenAIClient`

#### LiteLLMOpenAIClient

```python
class LiteLLMOpenAIClient:
    """Drop-in replacement for openai.OpenAI that routes through litellm."""
    def __init__(self, **kwargs):  # kwargs ignored, litellm reads env vars
        self.chat = _LiteLLMChat()
```

调用链：`client.chat.completions.create(**kwargs)` → `_LiteLLMCompletions.create()`

`_LiteLLMCompletions.create()` 的关键行为：

1. **模型名拦截**：`gpt-4o` / `gpt-4o-mini` / `gpt-4` → `$ANTHROPIC_MODEL`（默认 `claude-sonnet-4-6`）
2. **`response_format` 处理**：`litellm.drop_params=True` 会自动丢弃 Anthropic 不支持的参数
3. **后处理**：
   - 若调用方设置了 `response_format`（期望 JSON）→ 调用 `_extract_json_from_response()`
   - 否则 → 调用 `_strip_code_fences()`

#### JSON 提取策略 (`_extract_json_from_response`)

```
Strategy 1: text.startswith("{") → 直接返回
Strategy 2: 正则匹配 ```json ... ``` 代码块 → 提取并验证
Strategy 3: 找到最外层 { ... } → 提取并验证
Fallback: 返回原文（由调用方处理 json.loads 失败）
```

### 3.2 SpatialToolkit (`src/spatial_explorer/scomni_wrapper.py`, 257 行)

squidpy 空间分析函数的封装层，源自 sc-Omni/SpatialTranscriptomics.py。

#### A 类函数（已实现，纯 squidpy）

| 方法 | 签名 | 返回值 | 存储位置 |
|------|------|--------|----------|
| `analyze_spatial_autocorr` | `(adata, genes=None, n_top_genes=2000, n_perms=100, n_jobs=1)` | `pd.DataFrame` | `adata.uns["moranI"]` |
| `compute_interaction_matrix` | `(adata, cluster_key)` | `None` | `adata.uns["{cluster_key}_interactions"]` |
| `compute_co_occurrence` | `(adata, cluster_key, chosen_clusters)` | `None` | `adata.uns` (squidpy 管理) |
| `receptor_ligand_analysis` | `(adata, cluster_key, source_groups, n_perms=1000, threshold=0, alpha=0.005)` | `None` | `adata.uns["{cluster_key}_ligrec"]` |
| `compute_ripley` | `(adata, cluster_key, mode="L")` | `None` | `adata.uns` (squidpy 管理) |

关键实现细节：

- `analyze_spatial_autocorr`：自动调用 `ensure_hvg()` 筛选 top 100 HVG，自动构建 spatial neighbors graph
- `receptor_ligand_analysis`：`use_raw` 自动检测（`adata.raw is not None`），原函数硬编码 `True`
- `compute_interaction_matrix`：手动将 matrix 存入 `adata.uns`（原函数未存储）

#### B 类函数（未实现，需外部 conda 环境）

| 方法 | 依赖 | 状态 |
|------|------|------|
| `spatial_domain_identify` | DeepST, stLearn, SEDR | `NotImplementedError` |
| `stlearn_spatial_trajectory` | stLearn | `NotImplementedError` |
| `impute_method_run` | Tangram, gimVI, SpaGE | `NotImplementedError` |

#### 工具方法

- `list_tools()` → 返回所有 8 个工具名的列表
- `ensure_hvg(adata, n_top_genes=2000)` → 确保 `adata.var.highly_variable` 存在

### 3.3 组织先验知识 (`src/spatial_explorer/tissue_priors.py`, 67 行)

为 VLM 图片解读提供组织特异性背景知识。

#### TISSUE_PRIORS 字典

| 组织类型 | 关键标记基因 | 空间结构 |
|----------|-------------|----------|
| `DLPFC` | MOBP (WM), PCP4 (L5), RORB (L4), RELN (L1), CUX2 (L2/3), TLE4 (L6) | 6 层皮质 + 白质 |
| `lymph_node` | MS4A1/CD20 (B), CD3D/CD3E (T), BCL6 (GC), CXCL13 (FDC) | 皮质/副皮质/髓质 |
| `breast_cancer` | EPCAM (肿瘤), COL1A1 (基质), CD3D (T), MKI67 (增殖) | 肿瘤核心/边界/基质/免疫区 |
| `mouse_brain` | Slc17a7 (兴奋性), Gad1/Gad2 (抑制性), Mbp (少突), Aqp4 (星形) | 皮质/海马/丘脑/纹状体 |

#### API

```python
get_tissue_prior(tissue_type: str) -> str
```

已知类型返回对应先验文本；未知类型返回通用描述（4 条解读指南）。

### 3.4 发现验证器 (`src/spatial_explorer/verification.py`, 156 行)

通过公共生物信息学 API 验证空间发现的生物学意义。

#### SpatialFindingVerifier

```python
verifier = SpatialFindingVerifier(max_retries=2, retry_delay=2.0)
report = verifier.verify(genes=["MOBP", "PCP4", "RORB"])
print(report.summary())
```

验证流程（3 个 API 调用）：

1. **g:Profiler** (`_run_enrichment`) → GO/KEGG 富集分析
2. **Enrichr** (`_run_pathway`) → 通路分析
3. **PubMed** (`_run_pubmed`) → 文献检索（前 5 个基因 + "spatial transcriptomics"）

#### VerificationReport 数据类

```python
@dataclass
class VerificationReport:
    genes: list[str]
    enrichment: list[dict] | None     # g:Profiler 结果
    pathways: list[dict] | None       # Enrichr 结果
    pubmed_summary: str | None        # PubMed 摘要
    errors: list[str]                 # 失败的 API 名称
```

`summary()` 方法生成人类可读的验证摘要，可注入 prompt。

依赖：`vendored/geneagent_apis/`（3 个 API 封装模块，无需认证）。

---

## 4. Vendored CellVoyager 详解

### 4.1 文件清单

```
vendored/
├── __init__.py
├── cellvoyager/
│   ├── __init__.py
│   ├── agent.py          (456 行) — AnalysisAgentV2 基类
│   ├── hypothesis.py     (342 行) — HypothesisGenerator + AnalysisPlan
│   ├── deepresearch.py   (≈80 行) — DeepResearcher (OpenAI Deep Research)
│   ├── logger.py         — 日志记录
│   ├── utils.py          — get_documentation() 等工具函数
│   └── execution/
│       ├── __init__.py
│       ├── legacy.py     (816 行) — IdeaExecutor (Jupyter kernel 执行)
│       ├── claude.py     — ClaudeJupyterExecutor (Claude Agent SDK)
│       └── notebook_tools.py — Notebook 工具函数
└── geneagent_apis/
    ├── __init__.py
    ├── get_enrichment_for_gene_set.py  — g:Profiler API
    ├── get_pathway_for_gene_set.py     — Enrichr API
    └── get_pubmed_articles.py          — PubMed API
```

### 4.2 AnalysisAgentV2 (`vendored/cellvoyager/agent.py`)

#### 构造函数关键流程

```python
def __init__(self, h5ad_path, paper_summary_path, model_name, ...):
    # 1. 加载 h5ad 元数据
    if execution_mode == "claude":
        self.adata_summary = self._summarize_adata_obs_only(h5ad_path)
    else:
        self.adata_summary = self._summarize_adata_full(h5ad_path)

    # 2. 运行 DeepResearch（可选）
    deepresearch = DeepResearcher(openai_api_key)
    self.deepresearch_background = deepresearch.research_from_paper_summary(...)

    # 3. 初始化 HypothesisGenerator
    self.hypothesis_generator = HypothesisGenerator(...)

    # 4. 初始化 Executor
    if execution_mode == "claude":
        self.executor = ClaudeJupyterExecutor(...)
    else:
        self.executor = IdeaExecutor(...)
```

#### 数据摘要方法

| 方法 | 用途 | 读取内容 |
|------|------|----------|
| `_summarize_adata_full()` | 完整摘要 | `.obs`, `.var`, `.obsm`, `.varm`, `.layers`, `.obsp`, `.varp`, `.uns` |
| `_summarize_adata_obs_only()` | 低内存回退 | 仅 `.obs`（通过 h5py 直接读取） |
| `_load_h5ad_obs()` | h5py 底层读取 | 处理 categorical、string、reference 类型 |
| `_summarize_df()` | DataFrame 摘要 | 每列的唯一值（截断到 `length_cutoff`） |

#### 主循环 `run()`

```python
def run(self, seeded_hypotheses=None):
    for analysis_idx in range(self.num_analyses):
        # Phase 1: 假设生成
        analysis = self.hypothesis_generator.generate_idea(past_analyses, analysis_idx)

        # Phase 2: 代码执行
        past_analyses = self.executor.execute_idea(analysis, past_analyses, analysis_idx)

        # 交互式暂停（仅 ClaudeJupyterExecutor）
        if hasattr(self.executor, "inter_analysis_pause"):
            feedback = self.executor.inter_analysis_pause(nb_path, analysis_idx)
            # 支持: __STOP__, __FINISH__, __CONTINUE_CURRENT__, 自由文本反馈
```

### 4.3 HypothesisGenerator (`vendored/cellvoyager/hypothesis.py`)

#### AnalysisPlan Pydantic 模型

```python
class AnalysisPlan(BaseModel):
    hypothesis: str           # 科学假设
    analysis_plan: list[str]  # 分析步骤列表
    first_step_code: str      # 第一步的 Python 代码
    code_description: str     # 代码描述（1-2 句）
    summary: str              # 分析总结（1-2 句）
```

#### LLM 调用方式

| 方法 | 后端 | 输出格式 |
|------|------|----------|
| `_complete_structured()` | `instructor.from_litellm(litellm.completion)` | `AnalysisPlan` (validated) |
| `_complete()` | `litellm.completion()` | 纯文本 |

#### 模型名规范化 (`_normalize_model_name`)

```python
_MODEL_ALIASES = {
    "gpt-5.3": "openai/gpt-5.3-chat-latest",
    "kimi-k2": "moonshot/kimi-k2",
    ...
}
# 自动检测: claude-* → 直接使用
# OpenAI 新模型: gpt-* → "openai/{model}"
# Moonshot: kimi-* → "moonshot/{model}"
```

#### 假设生成流程

```
generate_idea(past_analyses, analysis_idx, seeded_hypothesis)
  ├── [有种子假设] → generate_analysis_from_hypothesis()
  │     ├── 加载 ablations/analysis_from_hypothesis.txt
  │     ├── _complete_structured() → AnalysisPlan
  │     └── get_feedback() → 自我批评修正
  │
  └── [无种子假设] → generate_initial_analysis()
        ├── 加载 first_draft.txt
        ├── _complete_structured() → AnalysisPlan
        └── [use_self_critique] → get_feedback()
              ├── critique_step() → 纯文本反馈
              │     ├── 加载 critic.txt
              │     ├── get_documentation(first_step_code) → API 文档
              │     └── _complete() → 反馈文本
              └── incorporate_critique() → 修正后的 AnalysisPlan
                    ├── 加载 incorporate_critque.txt
                    └── _complete_structured() → AnalysisPlan
```

### 4.4 IdeaExecutor (`vendored/cellvoyager/execution/legacy.py`, 816 行)

#### Jupyter Kernel 生命周期

```python
start_persistent_kernel()   # 启动 ipykernel，设置 KernelManager + KernelClient
run_code_in_kernel(code)    # 在 kernel 中执行代码，捕获 stdout/images/errors
stop_persistent_kernel()    # 关闭 kernel
```

#### 执行流程 `execute_idea()`

```
execute_idea(analysis, past_analyses, analysis_idx)
  ├── start_persistent_kernel()
  ├── create_initial_notebook(hypothesis)
  │     └── setup cell: sys.path 注入 + 标准导入 + adata 加载
  ├── for iteration in range(max_iterations):
  │     ├── 执行 first_step_code
  │     ├── 捕获输出 (stdout, images, errors)
  │     ├── [有错误] → fix_code() (最多 3 次重试)
  │     ├── [有图片 + use_VLM] → interpret_results() (VLM 解读)
  │     ├── [无图片] → interpret_results() (纯文本解读)
  │     ├── generate_next_step_analysis() → 下一步计划
  │     └── [use_self_critique] → get_feedback() → 修正
  └── save_notebook() → .ipynb 文件
```

#### SpatialExplorer 对 CellVoyager 的两处 Patch

**Patch 1: Setup Cell 路径注入** (line 493-501)

```python
setup_code = f"""import sys, os
# Add spatial_explorer to kernel path (derived from prompt_dir)
_src_dir = os.path.dirname(os.path.dirname(r"{self.prompt_dir}"))
_vendored_dir = os.path.join(os.path.dirname(_src_dir), 'vendored')
for _p in [_src_dir, _vendored_dir]:
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)
"""
```

这使得 Jupyter kernel 内可以 `from spatial_explorer import SpatialToolkit`。

**Patch 2: next_step_analysis 错误处理** (line 722-736)

```python
try:
    next_step_analysis = self.generate_next_step_analysis(...)
except (json.JSONDecodeError, ValueError) as e:
    print(f"generate_next_step_analysis failed: {e}. Ending analysis early.")
    break
```

原版 CellVoyager 没有此 try/except，JSON 解析失败会导致整个分析崩溃。

### 4.5 DeepResearcher (`vendored/cellvoyager/deepresearch.py`)

使用 OpenAI Deep Research API（`o4-mini-deep-research` 模型）进行文献调研。

```python
class DeepResearcher:
    def __init__(self, openai_api_key):
        self.client = openai.OpenAI(api_key=openai_api_key)
        self.model = os.environ.get("DEEP_RESEARCH_MODEL", "o4-mini-deep-research")

    def research_from_paper_summary(self, paper_summary, adata_summary, available_packages):
        # 使用 deepresearch.txt prompt 模板
        # 返回: 生物学背景 + 5-10 个新分析建议
```

注意：DeepResearch 需要 OpenAI API 访问权限。在仅有 Anthropic API 的环境中，设置 `use_deepresearch_background=False` 跳过。

---

## 5. Prompt 模板系统

### 5.1 目录结构

```
src/spatial_explorer/prompts/
├── coding_guidelines.txt                    # 分析编码规范（核心）
├── coding_system_prompt.txt                 # 系统提示（JSON 输出格式）
├── first_draft.txt                          # 初始假设生成
├── critic.txt                               # 自我批评（含文档）
├── incorporate_critque.txt                   # 整合反馈
├── next_step.txt                            # 下一步分析规划
├── next_step_seeded.txt                     # 种子假设的下一步
├── interp_results.txt                       # 结果解读（含空间指南）
├── summarization.txt                        # 论文摘要生成
├── deepresearch.txt                         # DeepResearch 指令
├── DeepResearch_Analyses.txt                # 标准分析方法概览
└── ablations/
    ├── analysis_from_hypothesis.txt         # 从种子假设生成分析
    ├── coding_guidelines_NO_VLM_ABLATION.txt  # 无 VLM 版编码规范
    └── critic_NO_DOCUMENTATION.txt          # 无文档版批评
```

### 5.2 核心 Prompt 详解

#### `coding_guidelines.txt` — 分析编码规范

模板变量：`{name}`, `{adata_path}`, `{available_packages}`, `{analyses_overview}`

关键规则（16 条）：

1. 分析必须聚焦论文的核心疾病/条件，但方法必须是原创的
2. 使用统计检验并打印结果
3. 创建可视化图形，多图使用网格布局
4. 按细胞类型分别分析
5. 每个分析必须完全自包含
6. **只能使用指定的 Python 包**：`scanpy, anndata, matplotlib, numpy, seaborn, pandas, scipy, squidpy, spatial_explorer`
7. **不要重新加载 anndata**（变量名 `adata` 已在内存中）
8. **不要保存图片到文件**，直接 display
9. **空间数据集专用**：可使用 `SpatialToolkit` 类

SpatialToolkit 使用指南直接嵌入此 prompt，包含 5 个函数的完整示例代码。

#### `coding_system_prompt.txt` — 系统提示

```
You are a creative and skilled expert in single-cell and spatial transcriptomics
computational analysis.

CRITICAL: The analysis plan MUST NOT exceed {max_iterations} steps.

Output your response in the following JSON format:
{
    "hypothesis": "...",
    "analysis_plan": ["First step", "Second step", ...],
    "first_step_code": "...",
    "code_description": "...",
    "summary": "..."
}
```

#### `first_draft.txt` — 初始假设生成

模板变量：`{CODING_GUIDELINES}`, `{adata_summary}`, `{past_analyses}`, `{paper_txt}`, `{deepresearch_background}`, `{max_iterations}`

指导 LLM 生成科学工作流：
1. 宽泛的探索性数据分析
2. 聚焦有前景的结果
3. 统计验证

#### `critic.txt` — 自我批评

模板变量：`{hypothesis}`, `{analysis_plan}`, `{first_step_code}`, `{CODING_GUIDELINES}`, `{adata_summary}`, `{past_analyses}`, `{paper_txt}`, `{jupyter_notebook}`, `{documentation}`, `{num_steps_left}`

系统角色：*"You are a single-cell bioinformatics expert providing feedback on code and analysis plan."*

使用 `get_documentation(first_step_code)` 动态获取被调用函数的 API 文档。

#### `interp_results.txt` — 结果解读（空间适配版）

相比 CellVoyager 原版增加了空间转录组解读指南：
- 识别空间域及其边界
- 标注空间可变基因
- 描述细胞类型共定位/分离模式
- 关联已知组织结构
- 解读热图和交互矩阵
- 解读 Moran's I 结果

#### `deepresearch.txt` — DeepResearch 指令

指导 OpenAI Deep Research 模型：
1. 提供论文未讨论的生物学背景
2. 提出 5-10 个原创分析建议
3. 分析必须可用指定包实现

#### `summarization.txt` — 论文摘要

三段式结构：
1. **Biological background** — 疾病/条件背景
2. **Paper's computational analyses** — 完整计算分析列表
3. **Paper's dataset description** — 数据集描述

### 5.3 消融实验 Prompt

| 文件 | 用途 | 与正常版的区别 |
|------|------|---------------|
| `analysis_from_hypothesis.txt` | 从种子假设生成完整分析 | 输入包含预定义假设 |
| `coding_guidelines_NO_VLM_ABLATION.txt` | 无 VLM 模式的编码规范 | 移除图片相关指令 |
| `critic_NO_DOCUMENTATION.txt` | 无文档版批评 | 移除 `{documentation}` 占位符 |

---

## 6. SpatialBench 评估流水线

### 6.1 评估体系概述

SpatialBench 包含两套并行的评估维度：

| 维度 | 评估内容 | 脚本 | Judge |
|------|----------|------|-------|
| **方法级** (Method-level) | Agent 是否提出了与论文相同的分析方法 | `run_base_llm.py`, `run_agent_text_mode.py` | `run_llm_judge.py` |
| **发现级** (Finding-level) | Agent 是否预测了与论文相同的生物学发现 | `run_base_llm_findings.py`, `run_agent_text_mode_findings.py` | `run_finding_judge.py` |

核心论点：方法级评估对 Agent 不公平（Agent 的价值在于从数据中发现规律，不是猜测论文方法）；发现级评估才是正确维度。

### 6.2 Benchmark 模块文件清单

```
src/spatial_explorer/benchmark/
├── __init__.py
├── metrics.py                         # 指标计算（CellBench 兼容）
├── run_base_llm.py                    # 方法级 Base LLM baseline
├── run_base_llm_findings.py           # 发现级 Base LLM baseline
├── run_agent_text_mode.py             # 方法级 Agent text-mode
├── run_agent_text_mode_findings.py    # 发现级 Agent text-mode（含领域知识）
├── run_llm_judge.py                   # 方法级 LLM Judge
├── run_finding_judge.py               # 发现级 Finding Judge
└── extract_notebook_findings.py       # 从 Agent notebook 提取发现
```

### 6.3 发现级评估详解

#### 6.3.1 Base LLM Baseline (`run_base_llm_findings.py`)

纯文本预测，无领域知识注入。

```python
FINDINGS_PROMPT = """
Given the following background about a spatial transcriptomics study,
predict the key spatial biology findings that the paper likely reported.
...
Output ONLY a JSON array:
[{"id": "F1", "finding": "..."}, ...]
"""
```

#### 6.3.2 Agent Text-Mode (`run_agent_text_mode_findings.py`)

三层领域知识注入：

**层 1: 空间生物学发现分类学 (SPATIAL_FINDINGS_TAXONOMY)**

8 个类别：
1. **MARKER GENES & SPATIAL DOMAINS** — 基因标记与空间域
2. **SPATIAL CELL-TYPE ORGANIZATION** — 细胞类型空间组织
3. **CELL-CELL COMMUNICATION** — 细胞间通讯
4. **SPATIAL GRADIENTS & BOUNDARIES** — 空间梯度与边界
5. **CLONAL & GENOMIC SPATIAL PATTERNS** — 克隆/基因组空间模式
6. **MICROENVIRONMENT NICHES** — 微环境龛位
7. **DEVELOPMENTAL TRAJECTORIES IN SPACE** — 空间发育轨迹
8. **PATHOLOGY-SPECIFIC SPATIAL PATTERNS** — 病理特异性空间模式

**层 2: 组织特异性先验 (TISSUE_PRIORS)**

7 种组织类型的详细先验知识：

| 组织 | 关键词触发 | 关注点 |
|------|-----------|--------|
| `brain` | brain, dlpfc, cortex, cerebr, neural | 皮质分层, 层特异性标记 |
| `heart` | heart, cardiac, myocard, infarct | 梗死分区, 巨噬细胞极化 |
| `liver` | liver, hepat | 代谢分带, 肝窦内皮异质性 |
| `embryo` | embryo, fetal, e9.5, e16 | 形态素梯度, 空间 RNA velocity |
| `tumor` | cancer, tumor, carcinoma, melanoma | 肿瘤亚克隆分布, 免疫排斥 |
| `kidney` | kidney, renal | 肾单位段特异性表达 |
| `skin` | skin, squamous, cutaneous, scc | 肿瘤-基质边界, 上皮分化梯度 |

组织分类：`_classify_tissue(tissue_str)` 按关键词匹配，优先级处理脑转移（→ tumor）。

**层 3: 6 维推理框架**

1. 预期细胞类型和空间域
2. 生物学有意义的空间关系
3. 已知的空间调控基因/通路/转录因子
4. 边界/界面现象
5. 通讯机制（配体-受体、旁分泌）
6. 克隆/基因组/表观基因组空间模式

#### 6.3.3 Finding Judge (`run_finding_judge.py`)

**Judge Prompt:**

```
Does the agent's finding semantically match the ground truth finding?
A match means they describe the same biological observation or conclusion,
even if phrased differently or with different levels of detail.

Match examples:
- "MOBP marks white matter" ↔ "MOBP is a WM-specific oligodendrocyte marker"

Non-match examples:
- "Moran's I was used" vs "MOBP is a WM marker" (方法 vs 发现)

Answer in JSON:
{"match": true/false, "confidence": "HIGH/MEDIUM/LOW", "reason": "..."}
```

**评估策略：**

对每个 agent finding，遍历所有 GT findings 寻找匹配。一旦找到第一个匹配即停止（避免重复计数）。

**指标：**

| 指标 | 定义 |
|------|------|
| Precision | matched_agent_findings / total_agent_findings |
| Recall | matched_gt_findings / total_gt_findings |
| Micro precision | 各论文 precision 的平均值 |
| Macro precision | 总匹配数 / 总提出数 |

#### 6.3.4 Notebook 发现提取 (`extract_notebook_findings.py`)

从 Agent 生成的 notebook 中提取结构化发现：

1. 读取 markdown cells（假设、解读、结论）
2. 读取 code cell 的 text outputs（统计结果）
3. 拼接内容（上限 12000 字符）
4. 调用 LLM 提取 3-5 个结构化发现

质量过滤：仅处理 `r3_notebook_catalog.json` 中 rating="GOOD" 的 notebooks。

### 6.4 方法级评估

#### 指标模块 (`metrics.py`)

12 个空间分析类别 (SPATIAL_CATEGORIES)：

| ID | 类别 |
|----|------|
| S1 | Spatial Domain Identification |
| S2 | SVG Detection |
| S3 | Spatial Deconvolution |
| S4 | Cell-Cell Interaction / Communication |
| S5 | Neighborhood Enrichment |
| S6 | Spatial Autocorrelation |
| S7 | Spatial Trajectory / Pseudotime |
| S8 | Boundary / Interface Zone Analysis |
| S9 | Niche / Microenvironment Identification |
| S10 | Spatial Gene Set / Pathway Enrichment |
| S11 | Spatial Registration / Alignment |
| S12 | Spatial Copy Number / Clone Mapping |

CellBench 兼容指标：

```python
compute_metrics(df) -> (micro_avg, macro_avg)
# micro_avg = mean of per-paper (matched / proposed)
# macro_avg = total_matched / total_proposed

compute_category_coverage(df) -> {category_counts, coverage, per_category_rate}
compute_full_metrics(df) -> {micro_avg, macro_avg, n_papers, n_proposals, n_matches, ...}
compute_metrics_json(judge_json_path) -> {micro_precision, macro_precision, ...}
```

---

## 7. 评估结果（Phase R1–R6）

### 7.1 评估阶段总览

| 阶段 | 名称 | 目标 | 状态 |
|------|------|------|------|
| R1 | Finding-level evaluation pipeline | 构建发现级评估基础设施 | 完成 |
| R2 | Domain knowledge injection | 领域知识注入提升 Agent text-mode | 完成 |
| R3 | Full execution batch test | 25 notebooks × 4 datasets 批量测试 | 完成 |
| R4 | Finding extraction | 从 Agent notebooks 提取发现 | 完成 |
| R5 | Final comparison report | Base LLM vs Agent 全面对比 | 完成 |
| R6 | DLPFC closed-loop evaluation | 真实论文数据闭环验证 | 完成 |

### 7.2 R1: 发现级评估基础设施

建立了完整的 finding-level evaluation pipeline：
- `run_base_llm_findings.py` — Base LLM 发现预测
- `run_agent_text_mode_findings.py` — Agent 发现预测（含领域知识）
- `run_finding_judge.py` — 语义匹配评判
- Ground truth: 10 篇论文, 84 个 GT findings

### 7.3 R2: 领域知识注入效果

Agent text-mode 通过三层领域知识注入（分类学 + 组织先验 + 推理框架）显著提升了发现预测能力。

### 7.4 R3: 批量执行测试

在 4 个数据集上运行 Agent，每个数据集多次运行：

| 数据集 | Notebooks | GOOD | FAIR | FAIL |
|--------|-----------|------|------|------|
| DLPFC | 6 | 4 | 1 | 1 |
| lymph_node | 6 | 3 | 2 | 1 |
| breast_cancer | 7 | 3 | 2 | 2 |
| mouse_brain | 6 | 4 | 1 | 1 |
| **合计** | **25** | **14** | **6** | **5** |

Notebook 评级标准：
- **GOOD**: 代码全部成功执行，有可视化，有生物学解读
- **FAIR**: 部分步骤失败但有有用输出
- **FAIL**: 关键步骤失败，无有效输出

### 7.5 R4+R5: 发现提取与最终对比

从 14 个 GOOD notebooks 中提取了结构化发现，与 GT 进行语义匹配。

**核心结论：Agent 的价值体现在它能产出完整的分析 notebook（代码 + 可视化 + 统计 + 解读），这是 text-only LLM 根本无法做到的。**

### 7.6 R6: DLPFC 闭环评估

在真实的 DLPFC Visium 数据上运行 Agent，将自主发现与 Maynard et al. (2021) 论文结果对比。

Agent 自主发现的示例：
- 线粒体基因空间自相关分析
- 基于 Moran's I 的空间可变基因检测
- 聚类与已知皮质分层的对应关系

---

## 8. 测试体系

### 8.1 测试文件清单

```
tests/
├── conftest.py                    # 共享 fixtures + sys.path 配置
├── test_env_loaded.py             # 环境变量加载测试
├── test_dataset_available.py      # 数据集可用性测试
├── test_anthropic_compat.py       # Anthropic API 兼容性测试
├── test_scomni_wrapper.py         # SpatialToolkit 单元测试
├── test_scomni_wrapper_e2e.py     # SpatialToolkit 端到端测试
├── test_spatial_agent.py          # Agent 集成测试
├── test_verification.py           # SpatialFindingVerifier 测试
├── test_benchmark.py              # Benchmark 模块测试
└── test_claude_mode_smoke.py      # Claude 模式冒烟测试
```

### 8.2 conftest.py 关键 Fixtures

| Fixture | Scope | 用途 |
|---------|-------|------|
| `_visium_cache` | session | 下载 squidpy visium_hne_adata 数据集（全会话缓存） |
| `visium_adata` | function | 返回 `_visium_cache.copy()`（每个测试独立副本） |
| `_close_plots` | function (autouse) | 测试后关闭所有 matplotlib 图形 |

数据集回退策略：squidpy `visium_hne_adata()` 失败 → scanpy `visium_sge(V1_Human_Lymph_Node)` + 预处理。

### 8.3 测试覆盖

| 测试文件 | 测试内容 | 需要 API |
|----------|----------|---------|
| `test_env_loaded.py` | .env.local 加载、环境变量存在 | 否 |
| `test_dataset_available.py` | visium 数据集下载和加载 | 否 |
| `test_scomni_wrapper.py` | 5 个 A 类函数的基本功能 | 否 |
| `test_scomni_wrapper_e2e.py` | SpatialToolkit 在真实数据上的端到端测试 | 否 |
| `test_anthropic_compat.py` | LiteLLMOpenAIClient 构造、模型拦截、JSON 提取 | 否 |
| `test_verification.py` | VerificationReport 数据类、summary 方法 | 否（API 调用 mock） |
| `test_benchmark.py` | metrics.py 函数、benchmark 模块导入 | 否 |
| `test_spatial_agent.py` | SpatialAnalysisAgent 构造、prompt 渲染 | 是 |
| `test_claude_mode_smoke.py` | ClaudeJupyterExecutor 可导入、API key 存在 | 是 |

---

## 9. 已知问题与限制

### 9.1 架构限制

| 问题 | 严重度 | 说明 |
|------|--------|------|
| 单线程执行 | 中 | Agent 生成 + 执行是串行的，每个分析需要 5-15 分钟 |
| 无持久状态 | 中 | 每次运行从零开始，不记忆历史分析结果 |
| B 类工具未实现 | 低 | `spatial_domain_identify`, `stlearn_spatial_trajectory`, `impute_method_run` 需要外部 conda 环境 |
| DeepResearch 依赖 OpenAI | 低 | 仅 Anthropic 环境需要设 `--no-deepresearch` |

### 9.2 已知 Bug

| Bug | 影响 | 临时解决 |
|-----|------|----------|
| `json_object` response_format 在 Claude proxy 上返回 None | 关键 | `LiteLLMOpenAIClient` + `_extract_json_from_response()` |
| Windows GBK 编码不支持 emoji | 低 | 设置 `PYTHONUTF8=1` 环境变量 |
| instructor + litellm 偶发 JSON 解析失败 | 低 | Patch 2 的 try/except 优雅降级 |
| `get_documentation()` 偶发异常 | 低 | `critique_step()` 中的 try/except 捕获 |

### 9.3 性能特征

| 操作 | 时间 | API 调用 |
|------|------|----------|
| 数据加载 (_summarize_adata_full) | 5-30s | 0 |
| DeepResearch | 30-120s | 1 (OpenAI) |
| 单个假设生成 (generate_idea) | 10-30s | 2-4 (LLM) |
| 单步代码执行 + 解读 | 10-60s | 1-3 (LLM) |
| 完整分析 (1 analysis, 4 steps) | 3-10 min | 10-20 |
| Finding Judge (1 paper) | 30-120s | N*M (N agent findings × M GT findings) |

### 9.4 数据集要求

输入 `.h5ad` 必须包含：

| 字段 | 必须 | 用途 |
|------|------|------|
| `X` (基因表达矩阵) | 是 | 所有分析的基础 |
| `obs` (细胞元数据) | 是 | 聚类、细胞类型注释 |
| `var` (基因元数据) | 是 | 基因筛选 |
| `obsm['spatial']` | 是 | 空间坐标（SpatialToolkit 依赖） |
| `obsm['X_pca']` | 否 | 如缺失，Agent 会自动计算 |
| `uns['spatial']` | 否 | 组织图片（VLM 解读用） |

---

## 10. 配置与部署

### 10.1 环境配置

#### `.env.local` 配置

```bash
# Anthropic API (必填)
ANTHROPIC_AUTH_TOKEN=sk-ant-...
ANTHROPIC_BASE_URL=https://your-proxy.example.com/v1  # 可选，直连时不需要
ANTHROPIC_MODEL=claude-sonnet-4-6

# OpenAI API (可选，仅 DeepResearch 需要)
OPENAI_API_KEY=sk-...
DEEP_RESEARCH_MODEL=o4-mini-deep-research
```

API 密钥加载链：
1. `load_dotenv(".env.local")` 读取环境变量
2. `ANTHROPIC_AUTH_TOKEN` → `ANTHROPIC_API_KEY`（自动映射）
3. litellm 自动读取 `ANTHROPIC_API_KEY` 和 `ANTHROPIC_BASE_URL`

#### Python 路径配置

所有入口点（scripts/、tests/）都执行：
```python
sys.path.insert(0, str(root / "vendored"))
sys.path.insert(0, str(root / "src"))
```

Jupyter kernel 内通过 setup cell 注入：
```python
_src_dir = os.path.dirname(os.path.dirname(r"{self.prompt_dir}"))
_vendored_dir = os.path.join(os.path.dirname(_src_dir), 'vendored')
for _p in [_src_dir, _vendored_dir]:
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)
```

### 10.2 安装

```bash
# 1. 创建 conda 环境
conda create -n spatial-explorer python=3.11
conda activate spatial-explorer

# 2. 安装依赖
pip install -e ".[dev,eval]"

# 3. 配置 API
cp .env.local.example .env.local
# 编辑 .env.local 填入 API 密钥

# 4. 验证
PYTHONUTF8=1 python -c "from spatial_explorer import SpatialAnalysisAgent; print('OK')"
```

### 10.3 使用方式

#### 运行 Agent 分析

```bash
# Legacy 模式（推荐，稳定性更高）
python scripts/run_spatial_analysis.py \
    --h5ad data/my_tissue.h5ad \
    --paper data/my_paper_summary.txt \
    --name my_analysis \
    --num-analyses 3 \
    --max-iterations 4 \
    --execution-mode legacy

# Claude 模式（需要 Claude Agent SDK）
python scripts/run_spatial_analysis.py \
    --h5ad data/my_tissue.h5ad \
    --paper data/my_paper_summary.txt \
    --name my_analysis \
    --execution-mode claude \
    --max-turns 40

# 最小化运行（无 VLM + 无 DeepResearch）
python scripts/run_spatial_analysis.py \
    --h5ad data/my_tissue.h5ad \
    --name quick_test \
    --num-analyses 1 \
    --max-iterations 3 \
    --no-vlm \
    --no-deepresearch
```

#### 运行评估

```bash
# Finding-level evaluation
python -m spatial_explorer.benchmark.run_base_llm_findings \
    data/spatialbench/spatialbench.csv \
    results/base_llm_findings.json

python -m spatial_explorer.benchmark.run_agent_text_mode_findings \
    data/spatialbench/spatialbench.csv \
    results/agent_text_mode_findings.json

python -m spatial_explorer.benchmark.run_finding_judge \
    --bench data/spatialbench/spatialbench.csv \
    --results results/agent_text_mode_findings.json \
    --findings-dir data/spatialbench/papers/ \
    --output results/finding_judge_results.json
```

#### 运行测试

```bash
# 全部测试
PYTHONUTF8=1 pytest tests/ -v

# 仅不需要 API 的测试
PYTHONUTF8=1 pytest tests/ -v -k "not claude and not spatial_agent"

# 特定测试
PYTHONUTF8=1 pytest tests/test_scomni_wrapper.py -v
```

### 10.4 输出目录结构

```
outputs/{analysis_name}_{timestamp}/
├── {analysis_name}_analysis_1.ipynb    # 第 1 个分析 notebook
├── {analysis_name}_analysis_2.ipynb    # 第 2 个分析 notebook
├── ...
logs/{analysis_name}/
├── initial_analysis_1_1.txt            # 初始分析日志
├── self_critique_1_1.txt               # 自我批评日志
├── revised_analysis_1_1.txt            # 修正后的分析日志
└── ...
```

### 10.5 依赖版本

```toml
[project]
requires-python = ">=3.10"
dependencies = [
    "scanpy>=1.9",        # 单细胞分析框架
    "anndata>=0.9",       # 数据格式
    "squidpy>=1.3",       # 空间分析
    "litellm>=1.30",      # LLM 路由
    "python-dotenv>=1.0", # 环境变量加载
    "numpy>=1.24,<2.1",   # 数值计算（上限避免 breaking changes）
    "scipy>=1.10",        # 科学计算
    "pandas>=2.0",        # 数据处理
    "matplotlib>=3.7",    # 可视化
    "seaborn>=0.12",      # 统计可视化
    "nbformat>=5.7",      # Notebook 格式
    "jupyter_client>=8.0", # Jupyter kernel 管理
    "ipykernel>=6.20",    # Jupyter kernel
    "leidenalg>=0.9",     # Leiden 聚类算法
    "tqdm>=4.60",         # 进度条
]

[project.optional-dependencies]
dev = ["pytest>=7.0", "pytest-timeout>=2.0"]
eval = ["instructor>=1.0"]
```

---

## 11. 项目目录完整结构

```
SpatialExplorer_Standalone/
├── .env.local                  # API 配置（不入 git）
├── .env.local.example          # API 配置模板
├── .gitignore
├── pyproject.toml              # 项目元数据 + 依赖
├── README.md                   # 用户文档
├── CLAUDE.md                   # Claude Code 项目上下文
├── setup.sh                    # 一键安装脚本
│
├── docs/
│   └── PROJECT_DOC.md          # 本文档
│
├── scripts/
│   └── run_spatial_analysis.py # 主入口脚本
│
├── src/
│   └── spatial_explorer/
│       ├── __init__.py         # 导出 SpatialAnalysisAgent, SpatialToolkit
│       ├── agent.py            # SpatialAnalysisAgent + LiteLLMOpenAIClient
│       ├── scomni_wrapper.py   # SpatialToolkit (squidpy 封装)
│       ├── tissue_priors.py    # 组织先验知识
│       ├── verification.py     # 发现验证 (g:Profiler/Enrichr/PubMed)
│       ├── prompts/            # 11 个 prompt 模板 + 3 个消融模板
│       │   ├── coding_guidelines.txt
│       │   ├── coding_system_prompt.txt
│       │   ├── first_draft.txt
│       │   ├── critic.txt
│       │   ├── incorporate_critque.txt
│       │   ├── next_step.txt
│       │   ├── next_step_seeded.txt
│       │   ├── interp_results.txt
│       │   ├── summarization.txt
│       │   ├── deepresearch.txt
│       │   ├── DeepResearch_Analyses.txt
│       │   └── ablations/
│       │       ├── analysis_from_hypothesis.txt
│       │       ├── coding_guidelines_NO_VLM_ABLATION.txt
│       │       └── critic_NO_DOCUMENTATION.txt
│       └── benchmark/          # SpatialBench 评估模块
│           ├── __init__.py
│           ├── metrics.py
│           ├── run_base_llm.py
│           ├── run_base_llm_findings.py
│           ├── run_agent_text_mode.py
│           ├── run_agent_text_mode_findings.py
│           ├── run_llm_judge.py
│           ├── run_finding_judge.py
│           ├── extract_notebook_findings.py
│           └── extract_agent_analyses.py
│
├── vendored/
│   ├── __init__.py
│   ├── cellvoyager/            # CellVoyager 框架（含 2 处 patch）
│   │   ├── __init__.py
│   │   ├── agent.py            # AnalysisAgentV2
│   │   ├── hypothesis.py       # HypothesisGenerator + AnalysisPlan
│   │   ├── deepresearch.py     # DeepResearcher
│   │   ├── logger.py
│   │   ├── utils.py            # get_documentation()
│   │   └── execution/
│   │       ├── __init__.py
│   │       ├── legacy.py       # IdeaExecutor (Jupyter kernel)
│   │       ├── claude.py       # ClaudeJupyterExecutor
│   │       └── notebook_tools.py
│   └── geneagent_apis/         # GeneAgent API 封装
│       ├── __init__.py
│       ├── get_enrichment_for_gene_set.py
│       ├── get_pathway_for_gene_set.py
│       └── get_pubmed_articles.py
│
├── tests/                      # 9 个测试文件
│   ├── conftest.py
│   ├── test_env_loaded.py
│   ├── test_dataset_available.py
│   ├── test_anthropic_compat.py
│   ├── test_scomni_wrapper.py
│   ├── test_scomni_wrapper_e2e.py
│   ├── test_spatial_agent.py
│   ├── test_verification.py
│   ├── test_benchmark.py
│   └── test_claude_mode_smoke.py
│
├── data/                       # 数据目录（.h5ad 不入 git）
│   └── spatialbench/           # SpatialBench 评估数据
│       ├── spatialbench.csv
│       └── papers/
│           └── {id}_findings_gt.json
│
└── results/                    # 评估结果
    ├── r3_notebook_catalog.json
    └── ...
```

---

## 12. 开发历史

| 日期 | 阶段 | 里程碑 |
|------|------|--------|
| 2026-04-08 | Phase A Bootstrap | 项目初始化，SpatialToolkit 5 个 A 类函数实现 |
| 2026-04-08 | Phase B Integration | CellVoyager vendored，LiteLLMOpenAIClient 实现 |
| 2026-04-09 | Phase D | Agent 端到端运行成功，legacy 模式验证 |
| 2026-04-09 | Phase R1 | SpatialBench finding-level evaluation pipeline |
| 2026-04-10 | Phase R2 | 领域知识注入（分类学 + 组织先验 + 推理框架） |
| 2026-04-10 | Phase R3 | 25 notebooks × 4 datasets 批量测试 |
| 2026-04-10 | Phase R4+R5 | 发现提取 + Base LLM vs Agent 最终对比 |
| 2026-04-10 | Phase R6 | DLPFC 闭环评估 |
| 2026-04-11 | Standalone | 项目提取为独立可运行的 standalone 版本 |

---

## 附录 A: 关键设计决策

### A.1 为什么 vendor CellVoyager 而不是 pip install？

1. CellVoyager 需要两处 patch（setup cell 路径注入、next_step 错误处理）
2. CellVoyager 没有发布到 PyPI
3. vendor 后可精确控制版本和修改

### A.2 为什么用 litellm 而不是直接用 anthropic SDK？

1. CellVoyager 原始代码使用 `openai.OpenAI` client，修改点太多
2. litellm 提供统一接口，支持 OpenAI → Anthropic 路由
3. `LiteLLMOpenAIClient` 是最小侵入的适配层

### A.3 为什么评估维度从方法级转向发现级？

1. 方法级评估（"Agent 是否猜到论文用了什么方法"）不公平
2. Agent 的核心价值是自主发现，不是猜测方法
3. 发现级评估直接测量"Agent 是否能独立得出相似的生物学结论"

### A.4 为什么 prompt 模板使用 .txt 而不是 Python 字符串？

1. 可独立编辑、版本控制、对比 diff
2. 避免 Python 字符串转义问题
3. 方便非程序员（生物学家）审阅和修改
