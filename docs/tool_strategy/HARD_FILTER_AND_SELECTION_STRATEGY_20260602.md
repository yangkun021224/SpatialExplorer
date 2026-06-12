# Hard Filter and Tool Selection Strategy

更新时间：2026-06-02

## 目的

本文档定义 SpatialExplorer 从 `data_profile.json` 到 `tool_selection_report.json` 的工具选择策略。它是后续运行时代码实现前的设计合同，当前不改变执行流程。

目标不是在当前工具注册表里做一个全局排行榜，而是：

1. 先按数据事实阻断不可能或不科学的工具。
2. 再按功能模块建立候选工具池。
3. 对每个功能模块独立评分、试跑和仲裁。
4. 让当前配置的 review LLM 参与审查、解释、修复建议和边界判断，但不能覆盖硬数据事实。

## 输入和输出

### 输入

- `data_profile.json`: Data Analyst Agent / DataScout 根据真实数据读取、probe code、文件检查生成。
- `tool_capability_matrix.csv`: 当前工具注册表的功能、输入需求、输出合同和风险元数据。
- `task_requests`: 用户目标或 Planner 需要的功能模块，例如 `spatial_domain_detection`、`svg_detection`、`pathway_enrichment`。

### 输出

- `tool_selection_report.json`: 每个功能模块的 hard filter 结果、候选工具、评分、风险、推荐试跑计划和 LLM 审查记录。

## 总体流程

```text
Data Profile
  -> task feasibility checks
  -> capability-matrix hard filters
  -> per-function candidate pool
  -> deterministic scoring
  -> LLM review and critique
  -> trial plan
  -> Planner Agent
```

硬过滤发生在 LLM 之前。LLM 可以指出硬过滤规则可能太保守，或者建议用户补充输入，但不能把缺失输入伪装成已存在输入。

## Hard Filter Rules

| 数据事实 | 阻断对象 | 允许例外 |
|---|---|---|
| `has_spatial_coordinates=false` | spatial domain detection, SVG, spatial statistics, spatial interaction, spatial alignment | 纯 QC、文献检索、表达矩阵基础分析 |
| `requires_expression_matrix=true` 且无表达矩阵 | 表达驱动工具 | 图像-only 或外部知识工具 |
| `has_image=false` | WSI、image foundation model、image-only segmentation、SpaGCN image route | expression-only spatial tools |
| `has_he_image=false` | 明确要求 H&E 的工具，例如 SpaGCN 标准图像路线和 WSI foundation models | 如果工具有 expression-only fallback，必须标记 fallback contract |
| `has_reference_scrna=false` | reference-dependent deconvolution / annotation 作为 primary route | unsupervised proxy labels，但必须标记为 proxy |
| `has_cell_type_labels=false` 且无 domain/group labels | true ligand-receptor communication | 可先运行 SDD，再做 spatial contact proxy |
| `has_batch_labels=false` | true batch correction / sample integration | identity/no-op report |
| `has_multi_slice=false` | multi-slice alignment, cross-slice integration | 单切片空间分析 |
| `has_molecule_coordinates=false` | molecule-level segmentation tools | spot/cell-level expression tools |
| `has_velocity_layers=false` | scVelo and velocity-dependent trajectory | non-velocity trajectory only when biological assumptions exist |
| `has_prior_network=false` | GRN/regulatory tools requiring TF prior, motif DB, ligand-target prior | enrichment from observed gene lists |
| `has_genomic_positions=false` | CNV tools needing gene order / chromosome positions | none for automatic CNV |
| `has_cancer_context=false` | CNV automatic selection | explicit user request with warning and review gate |
| no ranked genes / DE / markers | pathway enrichment | run upstream SVG/DE first |
| missing output contract | any primary executable candidate | supporting-only until contract is defined |
| `supporting_tool=true` | cannot be selected as primary executable | report evidence, annotation support, citation support |

## Per-function Selection Strategy

### 1. Spatial Domain Detection

Required inputs:

- spatial coordinates
- expression matrix
- enough observations for clustering

Candidate scoring:

- platform fit: Visium, MERFISH, STARmap, Stereo-seq and Slide-seq use different priors
- scale fit: spot count and memory class
- sparsity fit: targeted panels and high zero-ratio data need tolerant methods
- topology fit: layered tissue, discrete patches, continuous gradients, mixed topology
- project evidence: representative workflow results and contract pass rate

Trial plan:

- start with 2-3 candidates per dataset, not global top 5
- require canonical domain output in `adata.obs["<tool>_domains"]`
- if ground truth exists, compute ARI/NMI/PAS; otherwise use contract checks, spatial smoothness, marker coherence and LLM report review

LLM role:

- review whether data profile suggests unusual topology
- check whether the selected tools make scientific sense for platform and tissue
- explain why rejected high-ranking tools are not suitable

### 2. Spatially Variable Gene Detection

Required inputs:

- spatial coordinates
- expression matrix
- gene count sufficient for ranking

Candidate scoring:

- statistical assumption fit
- scalability
- species/gene annotation compatibility
- ability to produce ranked table with score and adjusted p-value when available

Trial plan:

- run one robust default plus one alternative when data has high spatial signal
- downstream pathway enrichment only consumes SVG output after contract validation

### 3. Cell Type Annotation and Deconvolution

Required inputs:

- expression matrix
- reference scRNA, marker database, pretrained model, or explicit proxy route

Hard distinction:

- true deconvolution requires reference or method-supported unsupervised deconvolution
- cluster/domain labels are not true cell types unless validated by markers or external knowledge

LLM role:

- inspect marker evidence and database support
- label weak outputs honestly as proxy annotation
- recommend missing reference acquisition when needed

### 4. Cell Communication and Spatial Interaction

Required inputs:

- cell type labels, domain labels, or generated groups
- ligand-receptor resource for true CCC
- spatial neighborhoods for spatial interaction

Strategy:

- if true cell types exist: use ligand-receptor CCC tools
- if only domains exist: run spatial contact proxy and label it as proxy
- if neither exists: request upstream grouping from SDD or annotation

LLM role:

- decide whether proxy interaction is scientifically acceptable for the user goal
- prevent overclaiming ligand-receptor biology when only spatial adjacency was measured

### 5. Pathway, Regulatory, and Gene Network

Required inputs:

- pathway enrichment: ranked genes, DE table, marker list, SVG result, or gene set
- regulatory / GRN: prior network, motif resources, TF list, or single-cell assumptions depending on tool

Strategy:

- pathway enrichment is low-risk after a valid gene list
- GRN/regulatory tools stay high-risk until prior resource contracts are explicit

LLM role:

- inspect gene list quality
- choose database source by species and tissue
- explain biological interpretation with provenance

### 6. Batch, Alignment, Temporal, and CNV

Required inputs:

- batch correction: batch/sample/slice labels
- spatial alignment: multi-slice or paired coordinate/image assumptions
- trajectory: meaningful temporal/lineage/velocity assumptions
- CNV: cancer context plus genomic positions

Strategy:

- absent batch labels produce identity/no-op report, not fake correction
- trajectory and CNV are opt-in or evidence-triggered modules
- high-risk tools require review before execution

LLM role:

- detect when the requested analysis is scientifically underdetermined
- recommend additional metadata rather than inventing temporal or cancer assumptions

### 7. Image, WSI, Foundation Models, and Prediction Rendering

Required inputs:

- image or histology tiles
- pixel-to-spatial mapping when combining with expression data

Strategy:

- WSI/foundation models are evidence or feature extraction tools unless the output contract defines a primary biological result
- Prediction Rendering Agent is separate from analysis tools
- rendering consumes arbitrated report outputs and overlays predictions on original imagery

LLM role:

- translate report conclusions into rendering instructions
- verify that drawing instructions reflect already-arbitrated results
- never create new scientific conclusions through the image-generation step

## Deterministic Scoring Layers

Each candidate that passes hard filters receives a score from these layers:

Before scoring, the selector must distinguish two different statuses:

- `input_eligible`: no required input field is missing.
- `auto_eligible`: input-eligible and not `needs_manual_review`, not `supporting_tool`, not infrastructure.

Only `auto_eligible` primary candidates can enter unattended trial planning. `input_eligible` manual-review tools can be shown to LLM and Planner as possible routes, but they need explicit review or additional evidence before execution.

| Layer | Purpose | Example features |
|---|---|---|
| input fit | match data facts to required inputs | platform, input level, coordinates, images, labels |
| scale fit | avoid tools unsuitable for data size | `n_obs`, `n_vars`, memory class, runtime class |
| output contract fit | prefer tools with clean downstream interface | canonical obs column, ranked table, proportion matrix |
| empirical prior | use project evidence as small prior | representative workflow pass rate, metric history |
| risk penalty | reduce fragile tools unless needed | high failure risk, manual review, missing contracts |
| diversity bonus | avoid trying three near-identical tools | statistical, graph, deep, Bayesian families |

The score is a ranking aid, not a scientific conclusion. Final acceptance depends on real execution output and result arbitration.

## LLM Review Boundary

The configured review LLM should act as inspector, analyst, decision reviewer, and repair advisor:

- inspect `data_profile` and candidate report
- identify missing evidence, contradictory assumptions, or overconfident choices
- suggest trial order and fallback route
- write concise rationale for Planner Agent
- help repair environment or code after concrete failure logs

LLM must not:

- promote a tool blocked by missing hard inputs
- invent reference labels, images, batch labels, velocity layers, genomic positions, or ground truth
- treat supporting API tools as primary executables
- declare success before output contracts and artifacts pass checks

If LLM disagrees with a hard filter, the report records:

```json
{
  "hard_filter_overrides_requested": [
    {
      "tool_id": "string",
      "reason": "string",
      "needed_user_or_data_action": "string"
    }
  ],
  "hard_filter_overrides_accepted": []
}
```

Automatic execution remains blocked until the missing data fact becomes true or the user explicitly authorizes an exploratory run.

## Planner Handoff

Planner Agent receives:

- `data_profile.json`
- `tool_selection_report.json`
- user goal

Planner must produce a workflow that:

- only uses candidates from accepted function reports
- defines expected artifacts for every step
- includes validation checks after every execution step
- scores plan quality before execution
- sends low-confidence or high-risk workflows to review instead of direct execution

Recommended gate:

- plan score >= 8: eligible for Executor
- plan score 6-8: revise or run limited trial
- plan score < 6: block and request better data/tool selection

## Implementation Order

Runtime integration should be incremental:

1. Keep this document and the capability matrix as review artifacts.
2. Add a deterministic hard-filter function with unit tests.
3. Validate on the four representative datasets without changing Planner behavior.
4. Add `tool_selection_report.json` generation in dry-run mode.
5. Let Planner consume the report only for low-risk functions: SDD, SVG, pathway enrichment, CCC proxy.
6. Add high-risk modules after manual-review tools are resolved.

Current dry-run artifacts:

- `scripts/generate_tool_selection_report_dry_run.py`
- `docs/tool_strategy/tool_selection_report_dry_run_synthetic_visium.json`
- `docs/tool_strategy/data_profile_example_benchmarkst_mvc.json`
- `docs/tool_strategy/tool_selection_report_dry_run_benchmarkst_mvc_profile_json.json`
- `scripts/profile_to_tool_selection_dry_run.py`
- `docs/tool_strategy/data_profile_real_starmap_bz5.json`
- `docs/tool_strategy/tool_selection_report_dry_run_real_starmap_bz5.json`
- `scripts/build_dryrun_real_alignment.py`
- `docs/tool_strategy/DRYRUN_VS_REPRESENTATIVE_ALIGNMENT_20260602.md`

The current dry-run report validates hard filters, auto/manual split, and platform-aware deterministic candidate scoring. The score is a review/trial-order aid based on risk, verified availability, output contract presence, platform compatibility, benchmark priors, and representative project priors. It does not replace LLM review, trial execution, result arbitration, or Planner gating.

## 回头检查

- 合理性：硬过滤基于数据事实，不基于工具名偏好，符合项目定位。
- 科学性：每个模块都区分 true analysis、proxy analysis 和 supporting evidence，避免过度声明。
- 工程性：当前文档不改变运行时行为，后续可逐步转成 tests、dataclass、JSON schema 和 selector code。
- 风险控制：LLM 参与审查和修复，但不能越过缺失输入事实。
