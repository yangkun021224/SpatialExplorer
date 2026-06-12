# SpatialExplorer Agent Workflow and Roadmap

更新时间：2026-06-02

## 项目定位

SpatialExplorer 当前应定位为一个面向未知空间组学数据集的自主分析系统，而不是一个只在带 ground truth 的论文数据集上刷指标的 benchmark runner。

目标流程是：

```text
输入新的空间组学数据集
  -> 自动理解数据格式、平台、坐标、图像、标签、参考数据和任务可行性
  -> 自动选择合适的功能模块和工具候选
  -> 自动规划可执行 workflow
  -> 审查打分，只有高质量方案进入执行
  -> 写代码 / 调模板 / 调工具真实运行
  -> 检查日志、产物、指标和图像
  -> 对可修复错误进行有限轮询修复
  -> 仲裁 primary / secondary / rejected results
  -> 生成综合预测报告
  -> 在原始图像或空间图上绘制预测标注图
```

带 GT 的 SDMBench、BenchmarkST、iSTBench、NAR2025 等论文数据集是能力证明证据，作用是验证工具选择、真实执行、稳定性和结果质量；它们不是系统的唯一使用场景。

## 当前代码真实流程

当前项目已有多 agent 骨架：

```text
数据加载 / 平台适配
  -> DataAnalystAgent 在数据校验失败时介入修复
  -> DataScoutAgent 做数据画像、拓扑判断、工具推荐
  -> PlannerAgent 生成计划
  -> AnalystAgent 审查计划并打分
  -> ModeratorAgent 可选再评分
  -> AnalystAgent 写代码 / 调 verified templates / 执行
  -> 执行失败后代码 fix loop
  -> 一致性检查、工具真实调用检查、ColumnAudit、VLM 检查
  -> 必要时注入 fix step
  -> 保存 result.json、notebook、scout_report、column audit
  -> 外部脚本计算 ARI/NMI/PAS 等结果
```

这说明当前项目不是从零开始：Planner 后的讨论、审查、打分和执行修复机制已经存在。但它还不是完整的“当前工具注册表全功能智能选择 + 结构化报告 + 严格门控 + 独立仲裁 + 绘图”的闭环。

## 与目标流程的主要差距

| 环节 | 当前状态 | 目标状态 |
|---|---|---|
| 数据分析师 | 主要在 quick_validate 失败时介入修复 | 每个新数据集都生成详细 `data_profile_report` |
| 工具选择师 | DataScout 默认主要服务 `spatial_domain_detection` | 按功能模块覆盖当前工具注册表，生成 `tool_selection_report` |
| 规划师 | 可结合 scout report 生成计划 | 接收数据报告 + 工具报告，生成可执行 workflow proposal |
| 审查打分 | Analyst review + Moderator 已有雏形 | 显式 hard blockers + 关键维度门槛，达标才执行 |
| 执行师 | AnalystAgent 同时审查、执行、部分修复 | Executor Agent 独立执行高分方案，不重新发明流程 |
| 修复 | code fix loop + fix step 注入 | 错误分类，小修复本地处理，大问题回规划师 |
| 结果检查 | 一致性、列审计、工具真实调用、部分 VLM | 标准化 output contract 检查和假成功识别 |
| 结果仲裁 | SDD 指标和 accuracy scanner 已有 | 独立 Result Arbiter 选择 primary/secondary/rejected |
| 经验记忆 | 分散在文档、结果和 prior 里 | per-platform/per-dataset/per-task benchmark memory |
| 预测绘图 | 当前不是独立阶段 | Prediction Rendering Agent 独立生成标注预测图 |

## 当前工具功能分类

`src/spatial_explorer/tool_registry/tools.json` 当前有 140 个工具：

| category | count |
|---|---:|
| rest_api | 31 |
| spatial_domain_detection | 21 |
| wsi_analysis | 10 |
| deconvolution | 7 |
| cell_communication | 7 |
| cell_segmentation | 6 |
| quality_control | 6 |
| batch_correction | 5 |
| trajectory_analysis | 5 |
| svg_detection | 5 |
| core_framework | 4 |
| deep_learning | 4 |
| gene_network | 4 |
| cnv_analysis | 4 |
| visualization | 4 |
| literature_search | 2 |
| cell_type_annotation | 2 |
| enrichment_analysis | 2 |
| regulatory_analysis | 2 |
| knowledge_database | 2 |
| spatial_alignment | 2 |
| spatial_interaction | 1 |
| multi_omics | 1 |
| imputation | 1 |
| spatial_statistics | 1 |

后续工具选择不能做全局统一排名，必须做 per-function strategy。例如空间域检测、deconvolution、cell communication、SVG、pathway/regulatory、batch/alignment、image/segmentation、QC 都应有独立候选池、硬过滤条件、评分逻辑、trial plan 和 output contract。

2026-06-02 已新增首版结构化产物：

- `docs/tool_strategy/tool_capability_matrix.csv`
- `docs/tool_strategy/SCHEMA_CONTRACTS_20260602.md`
- `docs/tool_strategy/HARD_FILTER_AND_SELECTION_STRATEGY_20260602.md`
- `docs/tool_strategy/tool_capability_matrix.csv`
- `docs/tool_strategy/TOOL_CAPABILITY_MATRIX_AUDIT_20260602.md`
- `docs/tool_strategy/TOOL_CAPABILITY_MANUAL_REVIEW_20260602.md`
- `docs/tool_strategy/HARD_FILTER_DRY_RUN_AUDIT_20260602.md`
- `docs/tool_strategy/TOOL_SELECTION_REPORT_DRY_RUN_PLAN_20260602.md`
- `docs/tool_strategy/tool_selection_report_dry_run_synthetic_visium.json`
- `docs/tool_strategy/tool_selection_report_dry_run_sdmbench_09_151673.json`
- `docs/tool_strategy/tool_selection_report_dry_run_benchmarkst_mvc.json`
- `docs/tool_strategy/tool_selection_report_dry_run_istbench_starmap.json`
- `docs/tool_strategy/tool_selection_report_dry_run_benchmarkst_mhypo_0_04.json`
- `docs/tool_strategy/data_profile_example_benchmarkst_mvc.json`
- `docs/tool_strategy/tool_selection_report_dry_run_benchmarkst_mvc_profile_json.json`
- `docs/tool_strategy/data_profile_real_starmap_bz5.json`
- `docs/tool_strategy/tool_selection_report_dry_run_real_starmap_bz5.json`
- `docs/tool_strategy/data_profile_real_sdmbench_09_151673.json`
- `docs/tool_strategy/tool_selection_report_dry_run_real_sdmbench_09_151673.json`
- `docs/tool_strategy/data_profile_real_benchmarkst_mvc.json`
- `docs/tool_strategy/tool_selection_report_dry_run_real_benchmarkst_mvc.json`
- `docs/tool_strategy/data_profile_real_istbench_starmap.json`
- `docs/tool_strategy/tool_selection_report_dry_run_real_istbench_starmap.json`
- `docs/tool_strategy/data_profile_real_benchmarkst_mhypo_0_04.json`
- `docs/tool_strategy/tool_selection_report_dry_run_real_benchmarkst_mhypo_0_04.json`
- `docs/tool_strategy/DRYRUN_VS_REPRESENTATIVE_ALIGNMENT_20260602.md`
- `docs/tool_strategy/dryrun_vs_representative_alignment_20260602.csv`
- `docs/tool_strategy/REAL_PROFILE_DRYRUN_VS_REPRESENTATIVE_ALIGNMENT_20260602.md`
- `docs/tool_strategy/real_profile_dryrun_vs_representative_alignment_20260602.csv`
- `docs/tool_strategy/TOOL_SELECTION_CONTRACT_AUDIT_20260602.md`
- `docs/tool_strategy/PLANNER_CONTRACT_SMOKE_AUDIT_20260602.md`
- `docs/tool_strategy/CONTRACT_DIRECT_SDD_FOUR_REP_AUDIT_20260602.md`
- `docs/tool_strategy/contract_direct_sdd_four_rep_audit_20260602.csv`
- `scripts/build_tool_capability_matrix.py`
- `scripts/validate_tool_hard_filters.py`
- `scripts/generate_tool_selection_report_dry_run.py`
- `scripts/build_dryrun_real_alignment.py`
- `scripts/profile_to_tool_selection_dry_run.py`
- `scripts/build_representative_real_profile_reports.py`
- `scripts/audit_tool_selection_contract.py`
- `src/spatial_explorer/tool_registry/tool_selection_contract.py`

首版矩阵和 hard-filter 策略是保守文档层，不是 runtime selector。质量门已通过：当前 registry 行数与唯一 tool id 一致，且无空 output contract。manual review 已从 35 行复核收敛到 29 行；剩余项集中在 CNV、trajectory、WSI/FM、deep learning、gene network、regulatory analysis 等专业假设强的工具。hard-filter dry-run 已确认普通空间表达 profile 会保留 SDD/SVG 候选，缺空间坐标会阻断空间结构工具；dry-run 已区分 `input-eligible` 与 `auto-eligible`，前者不等于自动执行许可。

2026-06-02 后续补强：`profile_to_tool_selection_dry_run.py` 已支持两类真实输入：直接 h5ad，以及通过项目 `data_io.load_dataset(...)` + `loader_kwargs` 读取的 BenchmarkST tabular 数据。`build_representative_real_profile_reports.py` 固化了四个代表数据集的真实 DataProfiler -> dry-run tool_selection_report 批处理入口。四个代表数据集已经跑通真实 DataProfiler -> dry-run tool_selection_report 链条，真实 profile dry-run 与 guarded representative workflow 的 SDD top1 对齐结果为 `4/4`：DLPFC/Visium 选择 `graphst`，BenchmarkST MVC、iSTBench STARmap、BenchmarkST MHypo/MERFISH 选择 `banksy`。这仍然是选择策略 sanity check，不是 runtime Planner 集成，也没有执行全注册表工具。

2026-06-02 contract 补强：新增 `ToolSelectionContract`，把 dry-run JSON 固化为 Planner 可消费的边界对象。它只接受 `tool_selection_report.dry_run.v1`，可以输出 top tool ids、compact planner summary、以及 scout-like recommendation dict；blocked 或 review-only function 不会导出为自动推荐。当前仍未改变 Planner runtime 行为，下一步才是设计受控接入点和 gating。

2026-06-02 Planner 受控接入：Planner 已新增可选 `tool_selection_contract` 参数。接入规则是保守的：contract summary 会进入 Planner prompt；当 plan step 没有显式工具时，contract top candidates 会进入候选池前列；如果用户/LLM 在 step name/goal 中显式指定工具，则 contract 不覆盖。Orchestrator 和 `run_agent.py` 已增加可选传参通道，CLI 参数为 `--tool-selection-report <json>`。默认不启用；启用后仍不直接执行 dry-run 排名，后续还要经过 Planner、review/gating、执行和结果审计。

2026-06-02 smoke 回头检查：尝试用 `benchmarkst_mvc` + `--tool-selection-report` 做 `max_steps=1` 普通 Planner runtime smoke。数据加载、DataAnalyst、contract 加载成功，Planner 生成的 SDD step 包含 contract top1 `BANKSY`，但流程在后续 Analyst review/LLM 路径长时间无输出，未进入 notebook/tool execution，已中断并记录在 `PLANNER_CONTRACT_SMOKE_AUDIT_20260602.md`。随后新增离线真实 contract smoke，使用真实 `benchmarkst_mvc` report 验证 Planner 无显式工具时候选池为 `banksy,bass,graphst`，prompt 包含 contract summary。

2026-06-02 direct-SDD contract smoke：已把 contract 接入现有 direct SDD fast path，优先级为 `ToolSelectionContract > DataScout > platform defaults`。重新运行 `benchmarkst_mvc` + `--tool-selection-report` + `--direct-mode --no-scout --max-steps 1`，成功跳过 Planner debate，生成 `Spatial Domain Detection with BANKSY + BASS`，真实导入 `banksy`，产出 `banksy_domains`，指标为 ARI `0.5587` / NMI `0.6769` / PAS `0.01657`，与 guarded representative BANKSY 结果一致。该 smoke 证明 contract 可以驱动真实一跳 SDD 执行，但不代表全流程多步骤规划已经完成。

2026-06-02 四代表 contract direct-SDD：已将同一 contract fast path 扩展到四个代表数据集，全部使用 `--no-scout`，因此候选来源为 `ToolSelectionContract`。4/4 完成 `1/1` step、`0` Planner debate rounds、ColumnAudit OK。结果：`sdmbench_09_151673` -> `graphst_domains` ARI `0.6465`; `benchmarkst_mvc` -> `banksy_domains` ARI `0.5587`; `istbench_starmap` -> `banksy_domains` ARI `0.6361`; `benchmarkst_mhypo_0_04` -> `banksy_domains` ARI `0.4304`。详见 `CONTRACT_DIRECT_SDD_FOUR_REP_AUDIT_20260602.md`。

2026-06-02 Result Arbiter 首版：新增 `result_arbitration_report.v1`，对完成的 SDD `result.json` 做仲裁，输出 primary / secondary / rejected。新 `run_agent.py` 运行会在 `result.json` 内写入 `result_arbitration`；四个已保留代表输出因为早于该 runtime 字段，通过独立审计 JSON/CSV 补齐。四代表审计结果：`sdmbench_09_151673` 选择 `graphst_domains` 为 primary、`banksy_domains` 为 secondary；其余三个代表数据集选择 `banksy_domains` 为 primary。详见 `RESULT_ARBITRATION_FOUR_REP_AUDIT_20260602.md`、`result_arbitration_four_rep_20260602.json` 和 `result_arbitration_four_rep_20260602.csv`。

2026-06-03 Core5 环境完成：剩余 5 个核心功能所需的隔离环境已经配置到可进入下一步的状态。已 fresh import 验证：
`core5-python` 覆盖 `anndata/scanpy/squidpy/scrublet/gseapy/decoupler/tangram/cellphonedb/commot/spatialdm/Spanve`；
`core5-python-legacy-svg` 覆盖 `SpatialDE/somde/scGCO/pygco`；
`core5-r-apt` 覆盖 `GSVA/SpatialExperiment/nnSVG/CARD`；
`core5-r-giotto` 覆盖 `GiottoUtils/GiottoClass/GiottoVisuals/Giotto`。
注意：当前可用的主 Giotto archive 仍是 `Giotto 1.1.2`，helper packages 是现代 split-suite 包。环境状态见 `docs/CORE5_ENVIRONMENT_STATUS.md` 和 `docs/CORE5_INSTALL_AUDIT_20260603.md`。

2026-06-03 contract 执行路由补强：`ToolSelectionContract` 的 scout-like recommendation 现在会为已验证 Core5 工具附加 `execution_route`，把工具选择结果连接到具体 Docker 镜像：
modern Python -> `spatialexplorer/core5-python:latest`；
legacy SVG -> `spatialexplorer/core5-python-legacy-svg:latest`；
R/Bioconductor/CARD -> `spatialexplorer/core5-r-apt:latest`；
Giotto local suite -> `spatialexplorer/core5-r-giotto:latest`。
这是执行前契约层，不等于多功能真实 workflow 已经跑完。下一步应做 Core5 representative smoke：先验证 contract 能为 SVG/deconvolution/cell communication/pathway/QC 输出正确 route，再按任务逐步启动真实执行。

## 目标 Agent 分工

### 1. Data Analyst Agent

职责：理解数据，而不是选工具。

输出：

```text
data_profile.json
data_profile_report.md
```

应覆盖：

- 平台：Visium、MERFISH、STARmap、Slide-seq、Xenium、CosMx、Stereo-seq 等
- 粒度：spot / cell / molecule / image / multi-slice
- AnnData schema：obs、var、obsm、uns、layers、obsp
- 空间坐标、图像、GT、scRNA reference、cell type labels、batch/slice 信息
- 规模、稀疏度、基因数、细胞/spot 数、表达矩阵类型
- 可做任务与不可做任务
- 数据风险：低基因 panel、坐标异常、标签泄漏风险、batch 缺失等

Sonnet 4.6 可参与生成 probe code 和解释 schema，但结论必须来自真实读取和检查。

### 2. Tool Selector Agent

职责：根据数据特征和任务目标推荐工具候选，不直接执行。

输入：

```text
data_profile.json
tool_capability_matrix
historical benchmark memory
task objective
```

输出：

```text
tool_selection_report.json
tool_selection_report.md
candidate_trial_plan.md
```

约束：

- 没有图像不能推荐图像依赖工具作为主方案
- 没有 scRNA reference 时，reference-dependent deconvolution 不能作为主工具
- spot/cell/molecule 粒度必须匹配工具输入合同
- LLM 可以分析候选理由，但不能绕过 hard filters
- 排名高的工具不等于对当前数据合适，必须结合平台、粒度、panel、目标任务和历史实测

### 3. Planner Agent

职责：把数据报告和工具推荐组织成完整 workflow proposal。

Planner 不应该直接执行，也不应该替代 Tool Selector。

输出：

```text
workflow_proposal.json
workflow_proposal.md
```

应包含：

- 分析目标
- 步骤顺序
- 每步输入输出
- 候选工具和备选工具
- 评价指标
- 失败恢复策略
- 资源预算
- 终止条件

### 4. Plan Review / Moderator Agents

职责：审查规划师方案，达标才进入执行。

建议门槛：

```text
overall mean score >= 8
data_fit_score >= 8
tool_selection_score >= 8
output_verifiability_score >= 8
no hard blocker
```

建议评分维度：

- 数据适配性
- 工具选择合理性
- 步骤顺序
- 结果可验证性
- 失败恢复策略
- 科学严谨性
- 资源消耗合理性

`6.5-8.0` 应回到 Planner 修改；`<6.5` 应拒绝并重新规划。

### 5. Executor Agent

职责：执行高分方案。

它可以写代码、调用 verified templates、调用 bridge/tool runner、保存日志和产物，但不应随意改变工具组合。如果发现重大不合理，应报告并回到 Planner，而不是在执行阶段偷偷改路线。

### 6. Repair Agent

职责：分类并修复执行错误。

小修复可本地处理：

- 路径、字段名、坐标列、矩阵格式、参数类型、缺少中间文件

大问题必须回 Planner：

- 工具不适合该数据
- 输入关键条件缺失
- 评价指标无法计算
- 需要替换主工具或改变任务路线

每个工具应有有限修复预算，不能无限重试。

### 7. Result Checker Agent

职责：检查输出是否合法，识别假成功。

检查项：

- 输出文件是否存在
- 输出字段是否正确
- obs 行数是否与输入一致
- cluster/cell type label 数量是否合理
- 是否全是单一标签或大量 NaN
- 是否真实调用了指定工具
- 是否只是 fallback
- 图像、CSV、h5ad、notebook 是否一致

### 8. Result Arbiter Agent

职责：决定最终 primary result。

有 GT 时优先使用：

- ARI
- NMI
- PAS / CHAOS / ASW 等空间指标
- 工具真实调用率
- 完成率和修复次数

无 GT 时使用：

- 工具共识
- 空间连续性
- marker gene 合理性
- cluster 稳定性
- 图像一致性
- 生物学可解释性
- 不确定性和异常检测

输出：

```text
result_arbitration_report.json
result_arbitration_report.md
```

字段：

```text
primary_result
secondary_results
rejected_results
reasoning
confidence
known_limitations
```

### 9. Report Agent

职责：生成综合预测报告。

报告应区分：

- 数据事实
- 工具实测结果
- 模型/LLM 推断
- 有 GT 定量证据
- 无 GT 预测结论
- 不确定性和建议复核点

### 10. Prediction Rendering Agent

这是新加入的独立功能。

职责：根据最终报告和仲裁结果，在原始图像或空间图上绘制预测标注图。

输入：

- 原始 H&E / tissue image / spatial coordinate plot
- primary result 和 secondary results
- 区域、domain、cell type、marker、niche、communication hotspot、uncertainty 等结果
- 报告中的预测结论和置信度
- 绘图规范

输出：

```text
prediction_render_plan.json
annotated_prediction_figure.png
annotated_prediction_figure_metadata.json
```

原则：

- 科学底图优先由确定性代码生成，例如 matplotlib、scanpy、squidpy
- `gpt-image-2` 用于解释性视觉增强：高亮区域、箭头、边界、标签、综合展示图
- 图像模型不能自由生成科学结论，只能根据已仲裁结果绘制
- 生成图必须保留 prompt、输入图、结果来源和版本记录

### 11. Visual QA Agent

职责：检查预测绘图是否忠实反映报告。

检查项：

- 标注区域是否和真实坐标/结果一致
- 颜色和图例是否匹配
- 是否有虚构结构
- 是否错误覆盖原始组织结构
- 图像是否和报告结论冲突

若出现高置信度冲突，应回到 Prediction Rendering Agent 或 Result Arbiter。

## 推荐实现顺序

### Phase 1：文档和结构化合同

状态：首版完成。

1. 已建立 `tool_capability_matrix.csv`
2. 已定义 `data_profile.json` schema
3. 已定义 `tool_selection_report.json` schema
4. 已定义 `workflow_proposal.json` schema
5. 已定义 `plan_review_report.json` schema
6. 已定义 `execution_result.json` schema
7. 已定义 `result_arbitration_report.json` schema
8. 已定义 `prediction_render_plan.json` schema
9. 已定义 `visual_qa_report.json` schema

回头检查：schema 是否能覆盖当前 4 个代表真实流程和当前工具分类。

### Phase 2：扩展 DataScout / ToolSelector

1. DataScout categories 从 SDD 扩展到所有核心功能模块
2. 每个功能模块建立 hard filters
3. 每个功能模块建立 output contract
4. Tool Selector Agent 使用 Sonnet 4.6 做候选解释和 trial plan

回头检查：不能因为 LLM 推荐而绕过硬约束；不能只选择全局排名最高工具。

### Phase 3：强化规划审查门控

1. 增加 hard blockers
2. 关键维度低于 8 时拒绝执行
3. 区分 reviewer 和 executor 角色
4. 审查失败时回 Planner，不直接使用低分计划

回头检查：代表数据集上不降低当前 completed rate 和 SDD 指标。

### Phase 4：独立 Result Arbiter

1. 收集每个工具 trial result
2. 统一判定合法输出、假成功、fallback、失败
3. 有 GT 用指标仲裁，无 GT 用稳定性/共识/图像/生物学合理性仲裁
4. 输出 primary/secondary/rejected

回头检查：当前代表结果应仍选择 DLPFC GraphST、MVC BANKSY、STARmap BANKSY、MHypo BANKSY。

### Phase 5：Prediction Rendering Agent

1. 先用确定性代码生成科学底图
2. 再用 `gpt-image-2` 做解释性标注图
3. 加 Visual QA Agent 检查图像和报告一致性
4. 记录 prompt、输入、输出和 provenance

回头检查：图像不能改变分析结论，只能表达已经仲裁的结果。

### Phase 6：真实流程验证

1. 在 4 个代表数据集跑完整新流程
2. 对比当前代表排行榜
3. 扩展到更多 SDMBench / BenchmarkST / iSTBench 样本
4. 沉淀 per-platform/per-dataset/per-task memory

回头检查：新增智能流程必须提升泛化和稳定性，不能牺牲当前 verified templates 的可靠性。

## 当前不能误解的边界

- benchmark 数据集是证明系统能力的证据，不是项目唯一目标。
- 预测报告可以包含 LLM 综合判断，但必须区分数据事实、工具结果和模型推断。
- `gpt-image-2` 绘图是表达层和解释层，不是科学结论生成层。
- 执行师只执行高分方案；如果方案有重大问题，应回到 Planner，而不是临场改变路线。
- 所有工具选择都必须经过 hard filters、capability matrix、真实 trial 和结果仲裁。
