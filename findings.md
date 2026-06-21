# SpatialExplorer 架构理解与发现 (findings)

> 持久研究记录,供跨会话恢复。创建于 2026-06-14。

## ⚠️ 核心工作原则(注意事项 — 最高优先级,2026-06-17)

**产品必须靠自己(+它自己的 API 大模型)完整自主跑完全流程。我只在运行外面工作。**

1. **看产品自产的输出 → 找不足 → 改"造成不足的代码" → 重跑产品 → 再看输出验证。** 能力必须落在**代码**里,因为最终它是通过 API 独立运行的,没有人在回路里。
2. **绝不手工"补结果":** 不写脚本替它调内部组件(如手动 `Cartographer().visualize()`)、不手改 notebook/报告/预测图、不在它运行时"扶"它。**手工补结果 = 帮它作弊**——让输出"看起来能",但产品并没真正具备这个能力。
3. **它有自己的 API 大模型** → 一切大模型/推理/绘图工作是**它的职责**,不是我替它做。
4. **区分"代码不合理"vs"环境瞬时":** 但要警惕把真正的健壮性缺陷(如瞬时 API 故障就丢失整张预测图)**合理化成"环境问题"而放过它**——这也是一种放水。真正自主的产品应自身具备对常见瞬时故障的韧性。
5. 已犯过的错(引以为戒):手工 patch v6 notebook 串联注释;写 `_posthoc_final_predict.py` 手动补 FINAL 预测图。均已纠正。
6. 校验方式:**干净、零介入地重跑 `run_agent`**,批判性审查完整输出,每个不足都当作"改代码"的目标,不找借口、不打补丁。

## 1. 系统是"两条轨道"

- **轨道 A — Live 自主分析流水线**(`run_agent.py` → `agents/orchestrator.py`):真正的"自主分析"。
  DataScout 剖析数据(只读,不看标签)→ Planner/Analyst/Moderator 辩论计划(≤3 轮)→ Analyst 生成 Python 代码在 Jupyter kernel 真跑(失败自动让 LLM 修,≤5 次)→ Interpreter + VLM 跨模态校验 + KnowledgeValidator → 跑完才读 GT 算指标。LLM = Claude Sonnet 4.6(flashapi 代理,多 provider failover)。
  → **这是 Tier 1 产品的主体。**
- **轨道 B — Benchmark Harness**(`agent_runtime/`,~60 模块):确定性、可审计、默认 dry-run。
  selection_policy 选候选 → execution_manifest → executor(唯一真跑,需过 preflight gate)→ scorer_dispatch → scored_candidate_arbitration → claim gate → paper_target 比对。
  → **这是 Tier 2 指标战的主体。**

## 2. Agent 如何"真实调用工具"(关键)

Analyst 生成代码后在 Jupyter kernel 真执行,三种落地形态:
- adapter 直调:如 SVG → `from spatial_explorer.core5.svg_adapters import run_svg_adapter`(`analyst_agent.py:1459`)
- 注册表 code_template:取 `tool["code_template"]` + 运行时覆盖后执行(`analyst_agent.py:3438`)
- subprocess → baselines runner:如 SDD graphst/adept(`analyst_agent.py:2641-2760`);R 工具走 `mclust_via_subprocess`/r_spatial bridge
→ "工具是否接入 Agent" = 有无可用 code_template/adapter/runner,被 Agent 生成的代码真跑出输出。

## 3. 8 功能 + 门控机制(产品核心)

- 8 功能(`selection_policy.RUNNER_SUPPORTED_TOOLS`):QC、spatial_domain_detection、spatial_variable_genes、cell_type_annotation、deconvolution、cell_communication、pathway_enrichment、gene_regulatory_network。(可扩充)
- **门控机制已存在**:`data_scout/dataset_intake.py` 为每功能产出 `FunctionReadiness(status=ready/blocked/proxy, route, reason, depends_on)` + `recommended_order` + `blocked_functions`,依据 has_spatial / has_reference_scrna / has_gmt / has_he_image 等。→ Phase 1/3 验证并补全它。

## 4. 9 榜单(Tier 2,后置)

`agent_runtime/leaderboard_scope.py`:9 active(SDD×2、SVG×2、cell-type×2、deconv×1、CCI×2),1 excluded(deconv_merfish_figure3b,GT 未验证)。每榜单**单功能**。paper target 存 `data/datasets/targets/{function}/*.csv`(含 best_method+target_value),**只在评分时读,不进 LLM prompt**。
保留的 3 个超越 paper 的结果:SPARK-X auPRC(heart_mi)、STAligner NMI/GC(istbench_dlpfc_block_f)——疑似来自 baseline 直跑而非 Agent 盲选,待 Tier2 厘清。

## 5. 现有可复用资产 vs 缺口

**可复用(补全,不重造):**
- orchestrator 多步规划+执行循环;planner/analyst/moderator/interpreter/vlm/knowledge_validator
- dataset_intake 门控;data_scout 剖析+拓扑+防泄露
- tool_registry(150 工具,带 code_template)+ tool_selector(rule/llm/hybrid + data_feature 匹配)
- core5 adapters + baselines/runners(30)+ bridges(R/Julia/python-env/FM,"永不抛异常")
- result_arbitration / claim gate / reproducibility 模块
- `scripts/smoke_test_all_tools.py`(import 连通性)、DATASETS(benchmarkst/istbench/sdmbench/mender 注册的大批真实集)

**缺口(要建):**
- G1 当前"实际能跑"地图(旧 smoke 结果随 outputs/docs 被清)
- G2 L3:"Agent→真实数据→真调用→真输出"逐工具验证(最大工程量)
- G3 产品总驱动:数据集→门控→跑所有支持功能→聚合(orchestrator 现在未必"自动跑全 8 功能并聚合")
- G4 可解释置信度报告成品层
- G5 门控在异构数据类型上的稳健性
- G6 gpt-image2 可视化层(最后)

## 6. 当前未提交核心改动(基线事实,R1)

工作区 dirty(非收尾噪声,是真实功能开发,未 commit):
- 大改:`core5/cci_adapters.py +790`、`svg_adapters.py +513`、`tool_registry/tools.json +369`、`istbench_metrics.py +159`、`baselines/runners/staligner_runner.py +169`、`agents/analyst_agent.py +59`、`core5/cci_metrics.py +63`、`deconvolution_adapters.py +18` 等(14 文件 +2110 行)
- 新增未跟踪:`baselines/runners/{graphst_with_paste,spado}_runner.py`、`agent_runtime/all_feasible_sweep_{execution_package,preflight,summary}.py`(后者属"不要恢复"的 all-feasible scope)
→ 建产品前必须先固化基线(task_plan Q-DIRTY)。

## 7. 既有测试设施的"层级"与局限(重要区分)

- L1 连通性 `smoke_test_all_tools.py`:只验 import/R-library/API-ping/FM 权重目录在。**不经 Agent、不碰数据。**
- L2 合成功能 `functional_smoke.py`:50-spot **合成** AnnData 跑 ~25 工具。**用合成数据 → 违反"严禁模拟",排除。**
- L3 = 用户真正要的:**Agent + 真实数据 + 真输出**。**目前不存在,是 G2。**

## 8. 工具异构性(150 ≠ 同质)

按 category:rest_api 31、spatial_domain_detection 23、wsi_analysis 10、cell_communication 9、svg_detection 9、deconvolution 8、cell_segmentation 6、quality_control 6、batch_correction 5、gene_network 5、trajectory 5、…
availability_status:verified_linux 124 + agent_adapter_available_bounded 8 = ~132 声明可跑;其余 ~18 deferred/pending/deprecated/deployment_in_progress。GPU 需求 30 个。
→ "150 全绿"不现实;按类别定不同"可用"判据(分析工具=吃 h5ad 出结果;api=连通;wsi=吃切片图)。

## 9. 关键科学风险(Tier 2 必须解决)

- DATASET_PRIORS 硬编码 `dlpfc→graphst +1.2`、`auprc→sparkx +0.6` 等 = 数据集/指标→最优工具查表 = **隐性 tool leakage**(`selection_policy.py:252-294`)。
- 策略文档 Stage B "从排行榜第 1 名开始" = 显式 tool leakage;与愿景"盲选"矛盾 → 必须分离主张①复现 vs ②盲选发现。
- Stage C LLM 针对该数据集改算法 = test-set 过拟合风险 → 需公平评估协议。

## 10. Phase 0 流程诊断结论(2026-06-14, istbench_starmap, opus 探针)

**轨道 A 核心机器端到端可跑,且产出真实工件:**
- load(3190×166, GT=original_domain 4类, slices=3) → DataAnalyst(passed) → Morphology(无H&E优雅跳过) → DataScout(profile: scale=medium/sparsity=low/platform=starmap/species=mouse; topology=layered高置信; SDD工具排名 BANKSY8.2/GraphST7.6/CCST/BASS/STAGATE) → 辩论(Planner4步→Analyst9/10→Moderator8.0,1轮批准) → 3步执行(SDD BANKSY+GraphST 29s / DE 5s / niche CellVoyager) → 产出 scout_report.json、domain_signatures.csv、rank_genes.png、step1/2 notebook、adata_cache。

**确认的缺口/问题(Phase 0 产出):**
- **G3 坐实**:当前是"单目标→计划→步骤",**不是**"门控出支持功能→自动跑全部支持的功能→聚合"。scout_report 只为 SDD 一个功能给了 tool_recommendations。
- **G5 坐实**:`dataset_intake.py` 的 8 功能 readiness 存在但**未接入** live 流程。
- **plan 超预算**:4>max_steps=3,丢了 preprocessing/SVG 步(说明步预算/功能覆盖需为产品重设计)。
- **pathway 证据缺失**:Step2 DE 跑通但 "no pathway-enrichment evidence found"(功能质量问题)。
- **R2 在轨道A也存在**:tool_selector 用 `pilot_prior[starmap]=+1.20` 等平台→工具先验(产品层OK,Tier2盲选需处理)。

**结论**:不必重建轨道 A;Phase 1 重点是在其上加 **G3 多功能总驱动**(接 dataset_intake 门控 → 跑所有支持功能 → 聚合报告 G4),并修步预算/pathway 等步级问题。

## 11. 深挖核实(Session 2 重读源码,精确化)

**门控精确规则**(`core8_pipeline_blueprint._capabilities` + `_function_blueprints`):
- capability 检测:expression_matrix(n_obs>0&n_vars>0)、spatial_coordinates(bbox>0)、reference_h5ad(profile.has_reference_scrna 或 resources.reference_h5ad 存在)、pathway_gmt/tf_list/ligand_receptor/he_image/atac/...(资源文件存在)、enough_cells_for_grn(n_obs≥50&n_vars≥50)。
- 每功能 status:QC=ready if expr;SDD/SVG=ready if expr+spatial;cell_type/deconv=ready if expr+**reference_h5ad**(否则 blocked);pathway=ready if expr+(spatial 或 gmt)、proxy if 仅 expr;CCI=ready if **LR资源**、proxy if spatial(spatial_contact_proxy)、否则 blocked;GRN=ready if **tf_list**+enough_cells。
- **istbench_starmap 精确复盘**:ready(4)=QC/SDD/SVG/**pathway**(有spatial→ready,route=pathway_from_svg_gene_ranking);proxy(1)=**CCI**(有spatial无LR→spatial_contact_proxy);blocked(3)=cell_type/deconv(无reference)/GRN(无tf_list)。(上次误记 pathway 为 proxy,实为 pathway ready、CCI proxy。)

**执行模式**:`_DIRECT_EXECUTION_SKILL_CATEGORIES` 含全部 8 功能 → core8 流水线每功能走 **DIRECT(确定性模板)**,只有非核心技能(niche 等)走 CellVoyager。

**代码冗余(待清理,非bug)**:存在两个 blueprint→steps converter——
- `core8_pipeline_blueprint.build_core8_pipeline_steps`(预存,preview 用,prompt_context 标 `preview_only=true`,用 `runtime_tool_id`)——被 `preview_core8_pipeline`/__init__导出/旧测试/scripts 使用。
- `core8_pipeline_runner.build_core8_steps`(本会话新建,execution 用,用 `tool_id`——执行路径正确,run 已验证,加 proxy 标注)——被 `run_core8_pipeline` 使用。
→ 语义差异(tool_id vs runtime_tool_id)真实;后续应合并为一个带参数的 converter。

## 12. Phase 3.1 SVG→pathway handoff 根因 + 修复(已修)

**双根因**(orchestrator):
1. **adapter token 命名不匹配**:每功能有基础 token(`X_EVIDENCE`,模板print)+ adapter token(`X_ADAPTER_EVIDENCE`,core5 adapter print)。走 adapter 路径(SPARK-X/gseapy/spacci...)只print adapter token,但 `_local_direct_step_summary` 的 evidence_tokens 映射只认基础 token → "evidence token not found" → 置信度被误降。
2. **消费型步误求 SVG 证据**:SVG 一致性检查(`_detect_consistency_issues` 区)对 goal 含 "svg" 的步都要求输出含 SVG 关键词;但 pathway/CCI 等**消费型**步 goal 含 "from SVG ranking" 却只消费上游不重算 → 误报 issue → 触发浪费的 FIX 步(用 Moran 重算 SVG)。

**修复**:① fallback_tokens 加全 7 功能的 `_ADAPTER_EVIDENCE`(SVG/pathway/cell_type/CCI/QC + deconv/GRN 原有);② SVG 一致性 goal-关键词触发排除消费型步(pathway/CCI/deconv/GRN)。
**验证**:重跑 istbench_starmap → 5/5(FIX 步消失)、SVG→🟢高、pathway 无 consistency issue;+ 3 evidence-token 单测 + 67 回归 green。
**残留**:overall=medium 因 CCI proxy(无 LR 资源,正确);CCI=proxy 是真实门控,不是 bug。

## 13. Phase 3.2b 斑马鱼 cell_type/deconv 实跑 + 三个修复

注册 `zf10_embryo`(data/derived/zf10_embryo_prepared.h5ad,3000spot,obsm spatial 从 spatial_x/y 构造,GT=bin_annotation)+ 参考 zf10_scRNA(celltype_new)。门控正确:reference→cell_type/deconv ready(6 ready/1 proxy/1 blocked GRN)。7/7 步跑完。**但回头检查发现 cell_type/deconv 实际回退/失败,且报告误标 high。** 三个 bug + 修复:

1. **置信度不诚实(G4 bug,最严重)**:tool-failure 回退仍 print 基础 token + 步骤优雅完成 → 误判 high。**修**:`core8_report.score_function_confidence` 检测 findings 里 `_FALLBACK/NO_REFERENCE/failed to complete/subprocess failed`,**且 gating_status!=proxy** 时 → low(proxy 门控的代理是计划内→保持 medium)。
2. **STAMapper 崩(cell_type 回退)**:QC 写 `adata.uns['qc_doublet_adapter']['output_h5']=None`(scrublet 无h5)→ null 编码 → STAMapper venv 旧 anndata 读不了。**修**:analyst QC 模板 output_h5/output_csv `or ''`。
3. **deconv 失败(用错 label)**:deconv 模板默认 label=`celltype_subset`(不存在);只设了 CELLTYPE_LABEL_COLUMN 没设 DECONV。**修**:run_agent core8 分支也设 `SPATIAL_EXPLORER_DECONV_LABEL_COLUMN=_ref_label`。

验证重跑 outputs/phase3b_zf10_fixed 进行中(预期 cell_type/deconv→真用参考→high)。
**重要教训**:产品"能跑完"≠"功能真成功";诚实置信度报告是抓这种隐性回退的关键防线。

## 14. Phase 2 工具广度状态(zf10 强制替代工具运行)

**已验证经 Agent 真跑(EVIDENCE,high)的工具**:
- QC=scrublet · SDD=graphst(+banksy 见过)· SVG=sparkx · cell_type=stamapper · deconv=spatialdwls · pathway=gseapy(prerank+ora)· CCI=spacci(proxy)。

**发现的问题(Phase 2 待办)**:
1. **spanve SVG adapter bug**:`KeyError: 'feature_name'`(强制 SVG=spanve 时)——adapter 在斑马鱼数据上找不到 'feature_name' 列(基因名/var 列处理)。待修。
2. **cell_type/deconv 工具覆盖未生效**:强制 SPATIAL_EXPLORER_CELLTYPE_TOOL=tangram / DECONV_TOOL=tangram,实际仍跑 stamapper/spatialdwls(覆盖被过滤或 blueprint selected_tools 优先)。需查覆盖逻辑(SVG/CCI 覆盖机制 vs cell_type/deconv 不同)。
3. **(已修)报告 tool_used**:原取 selected_tools[0](rank-1),改为从 findings 的 `tool=` 解析真实执行工具。

→ Phase 2 后续:逐个验证 rank-2/3 替代工具(spanve/nnsvg/spark、banksy/stagate、rctd/tangram/singler、card/rctd、commot/cellphonedb),修 bug,产出完整 L3 工具矩阵。每次 1 run,可并行。

## 15. Phase 8 进行中(流程完善性)
- **8.1 报告原因分析深度化**(实现中):orchestrator.py:1128 DIRECT 步 = 模板摘要(provenance)+ 追加 `interpreter.interpret_results` 生物学解读;**跳过 SDD**(域标签无可解读生物内容,设计意图,测试 `test_template_direct_sdd_step_uses_local_interpretation` 保护)、SDD-fast-path、空输出;deconv/GRN 不在 local 集本就走 else rich 路径。回归 70 passed。**验证成功**(outputs/phase8_interp_zf10):cell_type/SVG/CCI/pathway/QC 的'原因分析'现含 provenance+生物学解读(如 cell_type 出结构化 STAmapper 报告);SDD 按设计保持本地模板。
- **8.2 Visium 验证集已选定**:`data/datasets/SDD/iSTBench/iSTBench_dataset/Data/DLPFC_sample3/original_data/151673.h5ad`(3611×33538,obsm spatial 有,GT=original_domain 7层 L1-L6+WM,**原始计数**,Maynard2021 经典)。无匹配人脑 scRNA 参考→cell_type/deconv 将 blocked,但足以验证 Visium 平台的门控+执行+报告。注册为 h5ad_direct platform=visium 即可。

## 16. Phase 8.4 平台误判根因(待修)
`data_profiler._guess_platform(n_obs,bbox_w,bbox_h)` 窄启发式:visium 需 500≤n_obs≤8000 且 2000≤bbox_max≤25000。DLPFC(像素坐标 bbox<2000)、zf10(bbox~28000)都落区间外→unknown。但 data_profiler.py:228 已有:若 `adata.uns["spatial_metadata"]["platform"]` 存在则用它(conf=definitive)。**h5ad_direct 加载分支不设 spatial_metadata** → 退回坏启发式。
**修法**:`run_agent._load_data` 对注册了 platform 的集设 `adata.uns.setdefault("spatial_metadata",{})["platform"]=ds_platform`(平台是合法输入元数据,非泄露——泄露指的是工具/GT)。低风险,8.2 验证后做。

## 17. Phase 8.5 待办精确化(供新会话快速修+验证)
- **spanve KeyError 'feature_name' 根因+修法**:`core5/svg_adapters.py:71` `_format_spanve_table` 做 `result_df.reset_index().rename(columns={"index":"feature_name"})`;spanve 的 result_df 索引**有名字**→reset_index 用索引名作列名而非 'index'→rename 空操作→`table["feature_name"]` KeyError。**修**:`table=result_df.reset_index(); table=table.rename(columns={table.columns[0]:"feature_name"})`(取首列,robust)。**已修+验证**(commit fix svg spanve):直接 run_svg_adapter(spanve,zf10) 排名300基因无 KeyError;+2 单测。
- **cell_type/deconv 工具覆盖**〔已澄清〕:代码审查确认覆盖逻辑正确(analyst:781-793 读 CELLTYPE_TOOL→prepend→`_CELLTYPE_KNOWN_TOOLS`(含tangram)过滤→[0];deconv 同)。Phase 2'未生效'系瞬态(env 未进那次 kernel)。**实证**:直接跑 `run_cell_type_adapter(tangram, zf10, ref, label=celltype_new)` 成功(训练298基因+预测+csv)→ tangram 是可用替代。
- **8.3 跨功能串联**(架构,新会话):功能各自读缓存 adata;需让 cell_type 标签→CCI/deconv 真复用。涉及执行循环/adata 状态传递,建议充分上下文做。

## 18. Phase 8.5 L3 工具矩阵(真实数据直接 adapter 验证)
已验证可跑(真实 zf10/DLPFC,直接调 adapter 或经 Agent):
- SVG: sparkx ✅、spanve ✅(已修)、moran_i(fallback路径用过)
- cell_type: stamapper ✅、tangram ✅
- deconv: spatialdwls ✅、tangram ✅(mode=clusters, 8类)
- QC: scrublet ✅ | SDD: graphst/banksy ✅ | pathway: gseapy ✅ | CCI: spacci ✅(proxy)
→ SVG/cell_type/deconv 已 ≥2 工具。**剩**:R 系(nnsvg/rctd/card/singler)、cell2location(GPU)、CCI(commot/cellphonedb)、SDD(stagate/sedr 经 runner)——建议**新会话并行批量 sweep**(用户硬件支持并行),产出全矩阵。

## 19. Phase 8.5 完整 L3 工具矩阵(并行 sweep, zf10 真实数据, 直接 adapter)
| 功能 | 可用(PASS) | 失败 |
|---|---|---|
| SVG | sparkx,spanve,moran_i,nnsvg,somde,scgco (6) | spark=TIMEOUT(>420s,原版SPARK慢) |
| cell_type | stamapper,tangram,rctd,singler,celltypist,scanvi (6) | sctype=R subscript out of bounds |
| deconv | spatialdwls,tangram,card,destvi,spotlight,stride (6) | rctd=R PSOCK socket(并行集群) |
| QC/SDD/pathway/CCI | scrublet / graphst,banksy / gseapy / spacci(proxy) | (rank-1 已验,未扫替代) |
**结论**:3 核心功能各 6 工具可经 adapter 在真实数据跑,远超≥2。失败 3 例均 env/数据相关非根本。工具:`scripts/verify_tool_matrix.py`(可复用)。
**剩(可选)**:SDD 替代(stagate/sedr 经 baselines runner subprocess,异路径)、CCI 替代(commot/cellphonedb,adapter 签名不同)、QC 替代;spark 超时可加长重试;rctd-deconv PSOCK 可设 R 串行。

## 20. Phase 8.3 跨功能串联 — 调研结论 + 设计(实现留新会话)
**现状**:CCI proxy `_direct_groupby_code(preferred)`(analyst:902)优先级=[preferred]+[graphst_domains,stagate_domains,banksy_domains,…,leiden_for_de],按存在性选 `groupby_col`,再 `adata.obs[groupby_col]` 分组。
- ✅ **SDD→CCI 串联已存在**:上游 SDD 产出的 *_domains 列在优先级里,CCI 自动用域标签分组(跨功能数据交接确实发生)。`domain_context.latest_domain_col` 由 orchestrator 在 SDD 后线程给下游。
- ✅ SVG→pathway 已修(§12)。deconv 用自带 reference(非上游 cell_type),不需上游串。
- ❌ **缺口 cell_type→CCI**:上游 cell_type 步产出的标签列(如 `celltype_stamapper_labels`)未作为 CCI 的 preferred groupby;而细胞类型是 LR 通讯生物学正确分组(比域更合适)。`_FORBIDDEN_GROUPBY` 含 'cell_type' 是防 GT 泄露,但产出列名 'celltype_*_labels' 不含 'cell_type' 下划线模式→可过守卫。
**设计(新会话实现)**:① orchestrator 在 cell_type 步后,把产出的 cell-type 列记入 `domain_context['latest_celltype_col']`(类比 latest_domain_col);② analyst CCI preferred 选择(~566-571)优先用它;③ 守卫仍须挡 GT(original_domain/bin_annotation/ground_truth_*),仅放行 agent 产出标签。④ 验证:带 reference 的数据集跑 cell_type+CCI,确认 CCI 按 cell type 分组。
**风险**:改动 leakage 敏感 groupby + 跨步状态,需充分上下文 + 回归(防破坏域串联/守卫)。

## 21. Phase 8.3 cell_type→CCI 串联(已实现+验证)
**实现**:① orchestrator(~1252)在 cell_type 步后从 `CELLTYPE_ADAPTER_EVIDENCE: output_col=` 解析产出列→`domain_context['latest_celltype_col']`(独立于 latest_domain_col,故 pathway/DE 仍用域);② analyst `_verified_non_sdd_code_override` 的 cell_communication 分支优先用 latest_celltype_col(无则回退域)。
**验证**(zf10+reference):`[Context] cell-type col for CCI grouping: 'celltype_stamapper_labels'`;CCI `groupby_col=celltype_stamapper_labels`(n_groups=4),非域。7/7步。67 回归。
**守卫**:产出列 'celltype_*_labels' 不含禁用子串('cell_type' 有下划线/'ground_truth'/...)→ 过 `_FORBIDDEN_GROUPBY`;GT 列不入优先级不被选。仅 agent 产出列被捕获,非 GT。
→ **流水线真正连贯**:认细胞类型→喂细胞通讯(生物学正确)。Phase 8 全部完成。

## 22. Phase 9 输出质量缺口(用户从 output 发现,2026-06-16)— 纯完善,不碰指标
**根因(已查 output):**
1. **预测图太卡通**:core8_visualization 的 prompt 要"flat vector schematic + dot-grid"→动画风。用户要**写实**、最好**基于原始/真实数据图**绘制。gpt-image-2 支持 /v1/images/edits(可喂真实图)。
2. **notebook 几乎无图**:(a) DIRECT 模板多用 `plt.savefig`(存盘)不 `plt.show()`/inline → 执行后 sub-notebook 无 image/png;(b) `embed_images_from_notebook`(orchestrator:1375)只读 inline image/png → 嵌不进;(c) 模板很少画结果图(QC/SDD/SVG 只 CSV;pathway 出 PDF 非 PNG;仅 CCI 1 张 PNG)。老 main_notebook 有 21 张是因旧步骤 plt.show() 内嵌。→ VLM 也因没图发挥不了。
3. **报告证据薄**:report 的"原因分析"泛泛(如 SDD 只说"executed verified template; produced domain column"),**不引用哪张图/哪个csv/哪个数/外部依据**。需 cite 具体 artifact(csv/figure 路径+关键数)+ 外部参考(联网)。
4. **无联网 Agent**:代码库无 web-search/fetch。但有 semanticscholar/biopython(literature)+ mygene/omnipath(knowledge_db)工具 + prompts/deepresearch.txt + KnowledgeValidator(离线)。需建联网 Agent,每步可调(验证/假设/查资料/给URL证据)。

**Phase 9 计划(纯完善,不碰指标):**
- 9.1 预测图写实化:prompt 改写实(histology/显微风,去点阵卡通);进阶=基于真实 spatial plot 做 image edit。
- 9.2 notebook 嵌图:(a) 每步把新产出的磁盘 figures/*.png 嵌入 sub-notebook+main_notebook(robust,不依赖 inline);(b) 让 DIRECT 模板每功能产≥1 张结果 PNG(SDD域图/SVG/cell_type空间图/deconv比例/pathway PNG);(c) pathway 存 PNG 不只 PDF。
- 9.3 报告证据增强:每功能 cite 产出 artifact(csv/figure 路径)+ 关键数值 + interpretation;给"哪张图/哪个数证明"。
- 9.4 联网 Agent:新建 web/文献 Agent(semanticscholar API / web fetch),每步可调做验证/查参考/给URL,融入报告证据。最大件,可独立子阶段。
**红线**:只用真实数据、走 Agent、可追溯、密钥在 .env.local、严禁进指标阶段。

## 23. Phase 9 收尾 + "empty message.content" 根因(已修+全 e2e 验证,2026-06-16)
**根因(困扰多次的 scout/core8 阻塞):** 网关把 `claude-sonnet-4-6` 路由到**会做 thinking 的模型**。小 `max_tokens` 时,模型把整个预算花在内部推理上,`finish_reason=length` 截断 → `content` 为空。决定性证据:同一 scout topology prompt,`max_tokens=500`→content_len=0/finish=length;`=1500`→完整 JSON/finish=stop。简单 prompt 偶尔能在小预算下成功(推理少),所以表现得像"瞬态"。
**修复(两层,质量提升非 workaround;用户明确"别在乎 token、重 output 质量"):**
1. 中心化自愈 `llm_utils._completion_with_retry`:空 content + `finish_reason=='length'` → 同 provider 自动加大 `max_tokens`(4k/8k/16k)重试,再失败才 failover。覆盖所有走该函数的调用。
2. 抬高偏小预算:topology 500→2000;interpreter/knowledge_validator/moderator/vlm/planner/tool_selector/skill_manager/repair 全 →1500-2000。(仅 scripts/run_finding_judge.py 的 300 未改 = metrics 脚本非产品路径,且自愈也兜底。)
3. 回归测试 `test_completion_with_retry_escalates_tokens_on_length_cutoff`(6 llm_utils 全绿)。
**全 e2e 验证(istbench_starmap, --core8-pipeline --predict-visual --with-literature, 198s, rc=0):** scout 成功→Core8 5/5 完成。产出核验:main_notebook 5 张嵌入图;figures/ 5 张真实图(2 空间域 BANKSY/GraphST + SVG柱 + pathway柱 + 域间接触);analysis_report.md 10 个 PubMed URL/5 文献区块/6 处证据指标+可查证明文件路径;predicted_visualization.png 2.87MB **写实 H&E 风**(7 GraphST 域标注+CCI内嵌+通路图例+诚实声明)。→ 用户 4 问题全部在 output 中兑现。

## 24. Phase 10 — 排行榜真实数据集跑指标 + notebook 展示质量大改造(2026-06-16, Session 4)
**用户新指示(政策放宽 + 新质量诉求):** ① 可做指标对比(只是不跑全量数据集/指标);② 现阶段=单真实数据集**跑出指标** + **完善 output** + **不断完善框架**;③ **notebook 展示质量是 Nature Methods 级核心交付**——见用户金标准 `F:\Resource\ipynb参考标准`。

**金标准 notebook 结构(`ipynb参考标准/main_notebook.ipynb`,45 cell,实测):**
- 41 markdown + 4 code;**图全部以 base64 内联进 markdown cell**(21 张),每图一个 cell,标题 `![Step N: <title> — Figure M](data:image/png;base64,...)`;code cell 0 张 image 输出(图不靠 inline output,靠 markdown 嵌入,鲁棒)。
- 叙事弧:顶部 `# 标题` + **Plan Debate Record + Approved Plan** → 每步 `## Step N: <title>` → 长 code cell(234/517/347 行)→ **多张带标题的图**(Step1=12, Step2=3, Step3=6)→ `### Interpretation` → **`### Visual Evidence (VLM)`** → `### Validation`;末尾 `## Summary` + `## Accuracy Validation`。
- Step2 含 **GraphST/STAGATE/Novae 四联空间域对比(含 Ground Truth)+ ARI/NMI 柱图**(GraphST 0.434/STAGATE 0.405/Novae 0.381)→ 指标可视化本就是金标准一部分。
- 长 code cell 是用户要折叠的对象(ipynb 支持 `metadata.jupyter.source_hidden`)。

**当前 output 差距(实测 leaderboard run 的 step1_quality_control.ipynb):** 5 cell、**0 张图**(磁盘 figures/ 也空——QC 模板不出图)、无折叠、无 Interpretation/VLM/Validation 叙事。差距巨大。

**Phase 10 改造清单(待 Explore 代码图精确定位后实施):**
1. **每功能 DIRECT 模板产多张结果图**存 figures/(QC: violin/scatter/doublet hist;SDD: 每法空间域图+GT 叠加+ARI/NMI 柱;SVG: top基因空间图网格+HVG散点;pathway: 富集柱;CCI: 互作热图/网络)。
2. **鲁棒嵌图**:每步把 figures/*.png 以 base64 嵌成带标题 markdown cell(进 sub + main notebook)。
3. **每步叙事**:Interpretation(InterpreterAgent)+ Visual Evidence(VLM 读图)+ Validation 三段 markdown。
4. **长 code cell 折叠**:`metadata.jupyter.source_hidden=true`(>~40 行)。
5. **去中文**:输出向代码(DIRECT 模板/core8_report/figure 标题/notebook builder markdown)全英文(Nature Methods 硬要求)。
6. **指标进 SDD 步**:计算 ARI/NMI vs GT 并出柱图(统一"跑出指标"+ 金标准)。

**OOM 框架短板(实测):** iSTBench DLPFC **多切片**(sample1, 17985×33538)QC 后 adata_cache **densify 到 9.6GB**,Step2 GraphST(TF)加载即 OOM 静默 kill(无 traceback)。→ 多切片需内存高效化(保 sparse / 避免多份 dense / 子采样)记为框架 TODO。**展示用单切片 `dlpfc151673_visium`(3611×33538, proven 5/5)**,Hu2024 单切片 SDD 目标另算(151507 STAGATE ARI 0.5076 等);iSTBench 多切片目标 ARI 0.5184(BANKSY)留内存修复后。

## 25. Cartographer 绘图师 Agent — 设计与 2.0 升级蓝图(2026-06-17, Session 4 模块审查)
**模块 = `agent_runtime/core8_visualization.py`,Agent 名 = `Cartographer`(制图师)。** 把可解释报告"制图"成多视角空间预测图,嵌入 notebook。

**1.0 现状(已实现+提交 a695105/0b483ea/b4b6035):**
- 后处理智能绘图:读报告+真实结论(从 CSV via `_gather_findings`)→ **动态选视图**(声明式 `ViewSpec` 注册表 `DEFAULT_VIEWS`,可 `register_view` 扩展,加新功能=加一条数据零控制流改动)→ image2 基于真实结论绘制 → VLM 校验+精修 → VLM 逐图解读 → 嵌 `predicted_visualizations/` 子目录(`NN_key.png`+manifest.json)+ main_notebook **末尾一个区**。
- 每视图 = `ViewSpec(key,title,function,focus(findings,nd),overview_element,condition,refine)`;`function` 触发该视图(None=overview)。baristaseq→7-8 张(域架构+域身份、基因梯度×2、通讯网络+强度矩阵、通路)。组织上下文(脑)+字体清晰+优雅降级(单图失败不影响整组)。4 单测(含扩展性)。

**2.0 升级蓝图(用户 2026-06-17 拍板,待实现):核心 = "可视化与置信度/证据成正比,由 LLM 智能判断画多少/怎么画/放哪"。**
> 理念:绘图师不追求多,而是"用最合适的图,把报告里**站得住脚**的信息忠实可视化"。强证据高置信→多角度;弱证据低置信→少画/不画/强存疑。让画图本身也诚实。

架构 **Plan→Draw→Validate→Explain→Place**:
- **① Plan(LLM 决策,最大升级)**:输入=每功能的置信度/门控/指标/证据文件/解读 + findings + 视图目录(注册表)。LLM 逐功能判断"够重要/够高置信/证据够足/文字够准到值得可视化吗?多画一张增值还是噪音?"→ 输出绘图计划(选哪些视图+聚焦+为什么+标注口吻)。**护栏**:failed/low 默认不画;proxy/medium 谨慎单张+加重存疑;high+强证据(如 SDD ARI=0.72 经 GT 验证)才可多张。多出的图必须高置信+充分证据撑。注册表=可扩展"目录",LLM=从目录智能挑+定参。
- **② Draw / ③ Validate**:不变(真实结论绘制 + VLM 校验精修;反复不过→放弃,不塞烂图)。
- **④ Explain(图—文—据,已认可)**:每图下文字=画的是什么 + 依据本步哪些真实结果(置信度/指标/证据文件)+ 预测/示意了什么 + 诚实声明。
- **⑤ Place(混合按步+强标识,用户选)**:`ViewSpec.function` 一物两用(触发+定位)→ 聚焦图按 function 插到对应 `## Step N` 之后,overview 放末尾总结。Cartographer 升级为"读懂 notebook 步骤结构、智能定位"。每张按步预测图包醒目 "🎨 AI PREDICTION — illustration, NOT measured data" 标识防混淆。
- **视觉区分强度**:不一刀切,Plan 步让 LLM 按该功能置信度/证据定标注口吻/视觉框定(高置信→"Predicted structure(GT 验证)"较肯定;proxy/中→"Hypothetical illustration(代理,存疑)"更谨慎),统一底线诚实标识强度随置信度由 LLM 调。
- **红线**:AI 示意图与真实数据图清晰区分(强标识);只可视化报告真有的结论;失败/低置信不过度可视化。

## §26 — M6 orchestrator 跨功能串联审计(2026-06-17, Phase 12)
真实运行 istbench_merfish_s7 期间审计 orchestrator 的核心职责(证据捕获 + 跨功能状态串联)。**结论:设计正确诚实,无新 bug。**
- **证据捕获**:`_extract_produced_columns` 从 findings 提取产出列(PRODUCED_COLUMN 标签 / adata.obs[..]= / key_added=),排除预存名。稳健。
- **跨功能线程(producer, orchestrator.py:1240-1340)**:
  - `latest_domain_col` **仅** SDD 步刷新(1284)→ 防止后续 cell_type 步用 celltype 列覆盖、把 pathway/DE 引到错误 groupby。
  - `latest_celltype_col` 单独捕获(1263-1276,从 CELLTYPE_ADAPTER_EVIDENCE output_col=)→ 供 CCI 按细胞类型分组(Phase 8.3)。
  - 只捕获 agent 产出列,**绝不捕获 GT**(代码+注释双重强调)。
  - n_clusters 漂移安全检查(P0-3,非阻塞 warning)。
- **消费端(analyst_agent.py:582-593)**:CCI 优先 `latest_celltype_col`(有 cell_type 才有),否则回退 `latest_domain_col`(域);pathway/DE 恒用域。**与 §核8 报告 `_chaining_note` 修复完全一致**,端到端串联自洽。
- M5 修复活效验证(本 M6 run):DataAnalyst "Validation PASSED — no intervention"(quick_validate 误报已消除)。

## §27 — M8 data_scout/dataset_intake 审计(2026-06-17, Phase 12)
真实运行 istbench_dlpfc_s2_151671(**Visium**,33538基因,5层域,首个非MERFISH运行)期间审计。**结论:模块健康,无需改代码。**
- **确定性剖析器(data_profiler)**:Visium 上验证正确——platform=visium 检测对、n_obs=4093/n_vars=33538、species=human、Moran's I top20=0.130(status ok)。平台检测跨 MERFISH/Visium 泛化良好。
- **拓扑分类器(topology_classifier, LLM)**:无效标签优雅回退 mixed/low;non-dict 按设计 raise ValueError(`test_classifier_non_dict_response_raises` 钉死),被 run_agent:2118 try/except 捕获→优雅降级(整 scout 丢弃但管线继续)。
- **观察(非bug,不改)**:LLM 拓扑失败会丢弃整个 scout(含成功的确定性剖析)。可隔离 LLM 拓扑使其只降级 topology。但这是**刻意的、被测试钉死的设计**,且已有 run_agent 层优雅降级;为假设性 LLM 故障改动被测契约属钻牛角尖→**遵循现设计**。
- DataAnalyst 在 Visium 上正确跳过("already stable")。
- 已有充分测试(8+ 文件:test_data_profiler/test_data_scout_agent/test_topology_classifier/test_platform_gating 等)。

## §28 — M9 core8_pipeline_runner 审计(2026-06-17, Phase 12)
**结论:模块健康,在产品活路径上,无需改代码。** 75行纯转换器 `build_core8_steps`(blueprint→AnalysisStep list)。
- 确认是**活路径**:orchestrator 可执行 core8 管线(execute_core8_pipeline,line 1580)用它;`build_core8_pipeline_steps` 只用于无执行 preview(1621)。
- 正确性:recommended_order(ready/proxy,blocked排除)、selected_tools(tool_id rank序)、depends_on、prompt_context(proxy 加 NOTE 降级标记)、predefined=True。纯函数无 I/O/LLM/kernel。
- 已有 5 测试(blocked跳过/DAG序/工具+类别传播/proxy标记/全blocked空)全过。每次真实运行端到端验证步骤正确执行。

## §29 — M11 selection_policy 审计 + 系统性 Tier-2 fixture 修复(2026-06-17, Phase 12)
真实运行 istbench_merfish_s10(374基因8域)。**M11 结论:selection_policy 代码健全。**
- 排序合理(非任意):pathway 候选 gseapy>decoupler>clusterprofiler>fgsea、CCI spacci>cellphonedb>commot>spatalk、SDD graphst>banksy>stagate>spagcn(BASE_PRIORS 反映 benchmark 表现);capability_audit 诚实标注 registry/runner 可用性;最终选择由 DIRECT 执行按 ARI 数据驱动(非锁定 prior)。
- s10 运行:SDD=banksy ARI=0.7304/NMI=0.7781、rank_genes_groups 0警告、CCI groupby=banksy_domains、0中文、pathway 诚实low(MERFISH小panel)。
- **发现并修复系统性问题(commit b6c56d8)**:2026-06-14 docs 清理(c5769ca "prune historical docs/audits")误删 ~46 个 .json/.csv **测试数据 fixture**(docs/leaderboard10_20260609/ + docs/tool_strategy/),留下 selection/scorer/handoff/arbitration/execution-manifest 等 Tier-2 审计测试 FileNotFoundError 红。从删除前提交逐一恢复(真实文件非捏造)。**Tier-1 产品不依赖这些文件**(运行正常)。
- **遗留(DEFERRED 至 Tier-2 阶段,不在 Tier-1 审计钻牛角尖)**:约 19 个 Tier-2 审计测试仍红——部分是源码动态构造路径引用的未捕获缺失文件、部分是 stale fixture 的 AssertionError(fixture 内容与演进后的代码不符)。属延后的 Tier-2 指标战基础设施,非 Tier-1 产品问题。

## §30 — Phase 19 评分架构图(2026-06-20,10h 自主运行)
**目标**:9 个 benchmark 指标从数据就绪→真算(现 2/9 = SDD-DLPFC ARI 0.633、deconv-seqFISH+ JSD 0.064)。
- **数据集注册表 = `run_agent.py:210 DATASETS`**。已注册可直接 `--dataset` 跑:`starmap_benchmarkst`(GT=`label` 7区)、`celltype_merfish_hypothalamic`(GT=`celltype` 9类,需 `--reference-h5ad .../MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad --reference-label-column celltype`)、`celltype_merfish_retina`(GT=`celltype` 7类,ref `mouse_LD_P60.h5ad`)、`stereo_seq_mosta`。**未注册需加 loader+注册**:her2st、IPMN(最难,放后)。
- **两条评分路径**:
  1. `build_core8_figures` → `benchmark_metrics`(报告/notebook 指标)= SDD ARI/NMI + 我新加的 SVG-下游 ARI(`compute_svg_downstream_metric`,top-N SVG 基因→KMeans→ARI vs gt_col)。
  2. `scorer_dispatch.py`(executor 调用)= 规范 per-function 评分:SVG-Kendall(**模拟真值**)、SDD-ARI、cell_type-Accuracy(`score_cell_type_predictions`,pred 列 `predicted_celltype`→`cell_type_metrics.v1.json`)、deconv-JSD、CCI-F1(`cci_metrics.py` `cell_communication_pathway_f1.v1`)。需 prediction 产物 + truth 路径才触发。
- **SVG 两指标互补**:scorer_dispatch=Kendall-on-sim;我的=ARI-on-real(下游)。不重复。
- **策略**:**跑已注册数据集** → 指标经现有 scorer 自动产出;不逐个手写 scorer。
- **ARI 原语** `ground_truth.compute_ari_nmi`;DLPFC GT 列=`original_domain`(7类 L1-6+WM),STARmap=`label`,cell_type=`celltype`,pred=`predicted_celltype`。

## Phase 22.6 独立验证(fresh 重跑 vs 之前 7 超过)
- **#1 her2st fresh ✅**(538837d + --benchmark):SVG下游 **0.1301 > HVG 0.0916** beats_hvg=True + 20图。用 top2000_SVG+Leiden(best-of-two)。比旧 bench 0.0819 还高(无界基因修复生效)。**超过独立复现成功**。SDD-her2st graphst 0.1793(非 headline)。
- 机制保证:① 种子固定(random_state 遍布适配器)② 7超过多为"代码修复确定性结果"(SVG方差预筛/CCI crosswalk),非运气 ③ 盲选在 bench 一贯选对工具。
- 安全网:outputs/_fallback/ 存旧有效值,每个 fresh vs fallback 对比诊断;有 gap 就查根因(选错工具?种子?真回归?),绝不造假。

## Phase 0 修复 #1: GRN 从不运行(根因+修复,2026-06-21)
- **根因**:GRN ready ⟺ caps["tf_list"](blueprint.py:498);cis_target/atac/peak 全 optional。run_agent:2540 `tf_list=args.tf_list` 默认 None → caps False → status="blocked"(blocked_reasons=['TF list is required'])。TF list 文件一直在盘上,只是没默认接。
- **验证假设**:Core8PipelineResources(tf_list=None)→blocked;给 hs_hgnc_tfs.txt→ready。✅
- **修复**:run_agent.py 资源构建处,--tf-list 缺省时默认接 hs_hgnc_tfs.txt(adapter 自动加鼠列表按基因名匹配物种)。
- **执行就绪**:grnboost2/genie3 只需 expr+TF(都有);pyscenic 重路径有 32.8G feather。执行级待 Phase1 终验。

## Phase 0 修复 #2: CCI 退化 proxy(根因+修复,2026-06-21)
- **追踪**:report "fell back to proxy" ← `_ADAPTER_FALLBACK in findings`(core8_report.py:261)。findings 真错误:`ValueError: SpaCCI adapter requires DLPFC composition columns or a cell_type column`(cci_adapters.py:923)。
- **根因**(数据流 bug):analyst 导出给 CCI 的表达 CSV 只有 x/y/cell/基因,**漏了 cell_type 标签列**。cell_type 功能跑出 celltype_stamapper_labels 但没传播到 CCI 输入 → spacci 找不到 → 退 proxy。
- **修复**:analyst_agent.py CCI 导出处,补 `cell_type` 列(优先 celltype 注释列,退而用 _domains 标签)。DAG 顺序保证 cell_type 在 CCI 前跑,标签可用。
- **次要**:gating "proxy"(无外部 LR 资源)是另一回事,但 agent 仍试 native;commot 用内置 CellChat DB,不受影响。本修复让需要细胞类型的 native 工具(spacci/spatalk/cellphonedb)能真跑。
- 验证:模块导入✓ 片段编译✓;执行级 Phase1 终验。

## Phase 0 修复 #3: predict-visual 默认开(2026-06-21)
- run_agent.py:--predict-visual 改 default=True + 加 --no-predict-visual 可关。gpt-image-2 实测能用(1MB PNG)。验证:默认 True ✓。

## Phase 0 状态(3 个核心缺陷修复完成,单元级验证)
- #1 GRN unblock ✓ | #2 CCI cell_type 数据流 ✓ | #3 predict-visual 默认 ✓
- 执行级端到端待 Phase 1 全跑终验(GRN 真跑 pyscenic/grnboost2、CCI 真跑 native 不退 proxy、每功能出 gpt-image-2 预测图)。
- 第4项 seqfish 注册 + CCI/deconv 专用基准评分 = 属于"基准接线/run-setup",比单纯修 bug 复杂(deconv JSD 评分没接进 core8 pipeline,走专用 scorer);Phase1 run-setup 处理。

## Phase 0 验证完全成功(her2st 端到端,2026-06-21)
3 修复全部端到端确认:① GRN=arboreto_grnboost2 真跑(7446边/25TF,进 executed)② CCI=spacci 原生(CCI_CELLTYPE_WIRED graphst_domains→cell_type,不退 proxy)③ predict-visual=7张 gpt-image-2 图(Cartographer 6 panels)+18 真实数据图。predict_visual 干净完成不卡。→ 放心铺全量。

## 2026-06-21 关键基准核对:DLPFC SDD 对手数值修正(用户质疑 0.66)
- **从 BenchmarkST 原始逐切片数据(ari_results/GraphST.txt)实算**:GraphST DLPFC 12切片均值=**0.5572**(逐切片 0.440-0.658)。STAGATE=0.5026,ADEPT=0.5300。
- **tool_registry 的 "DLPFC_ARI": 0.66 是错的/虚高**;benchmark_9_datasets.md 的 baseline 0.557 才对(=0.5572)。
- **诚实对比口径**:我的 12切片均值 vs GraphST 0.5572。agent 盲选 graphst → 理论上 ≈GraphST 水平。但我单切片 151673=0.5935 < GraphST 的 151673=0.638 → 我的 graphst 可能略欠调 → 12切片均值可能略低于 0.557 = 打平或略落后。12切片跑完见真章。
- **教训**:基准对手数值要从原始数据/论文核对,不能信 tool_registry 二手值。其它 baseline(STARmap 0.307/cell_type 0.863/CCI 0.757 等)也应同样核对。

## 2026-06-21 DLPFC SDD ARI 跨基准核对(用户要求严格,读原始 xlsx)
- **BenchmarkST_ALL_metrics_clean.xlsx ARI sheet**: GraphST DLPFC 12切片均值=0.5572(SOTA;ADEPT 0.530/STAGATE 0.503...）。
- **NAR2025_metrics.xlsx 02_ARI_matrix_full**: GraphST DLPFC 12切片均值=0.5450(也是 SOTA)。
- **SDMBench**: 不报 ARI(只 NMI/CHAOS/PAS/MoranI/GearyC),且不测 GraphST → ARI 对比不适用。
- **iSTBench**: 用 3 个 patient 样本(非 12 切片）→ 不同口径。
- **结论**: DLPFC SDD ARI SOTA = GraphST ~0.545–0.557(非 tool_registry 的 0.66)。agent 盲选 graphst → 最好打平~0.55。单切片 151673=0.5935 是虚高对比。

## 2026-06-21 STARmap SDD ARI 核对(BY3_1k=MVC,同口径)
- 我的 STARmap = STARmap_20180505_BY3_1k = 鼠视觉皮层 MVC。
- **BenchmarkST 'MVC' 行 ARI**: SOTA=ADEPT 0.5943 > GraphST 0.5369 > CCST 0.496...STAGATE 仅 0.2832。
- **NAR2025 'STARmap_MVC' 行**: SOTA=Seurat/BayesSpace 0.5500,STAGATE 0.5200,GraphST 0.34。
- **BY3_1k 真实 ARI SOTA ≈ 0.55–0.59**(非项目说的 STAGATE 0.307,那是错 baseline)。
- 我 banksy=0.5734 → 夹在两基准 SOTA 间 = **打平/竞争,非超过**。
- **结论:SDD 两个(DLPFC+STARmap)严格核对后都是「打平」,不是「超过」。之前的超过是错 baseline 虚高。**

## 2026-06-21 SVG 核对(子代理,源=Genome Biology 2025;26:285 Table S4)
- **匹配的基准确认**:GB2025 "SVG_Benchmarking" 用 downstream clustering ARI + HVG 作 baseline(agent 的"vs HVG"口径对)。另有 NAR2025 SVG 是 AUPR-vs-consensus(不同指标,排除)。
- **published Table S4(13059_2025_3731_MOESM2_ESM.xlsx)真值**:
  - DLPFC 151673: **HVG baseline 均值 ARI=0.4163,排第 2/15!** 只有 SpatialDE2(0.4269)超它;**SPARK-X=0.4058 反而低于 HVG**。
  - HER2 F1: **HVG 均值 0.1217,排第 4/15**,超过大多数 SVG 方法。
- **结论:"SVG 超过 HVG"对这两个切片基本不成立** —— published 协议里 HVG 是强 baseline,超过大多数 SVG 方法(含 SPARK-X)。agent 的 0.4886/0.1301 是用了 tuned-Leiden+best-of-two+非2000基因的**协议偏离**值,且"beats_hvg"是 vs agent 自己重算的 HVG(自指,非 vs published 0.4163)。
- **判定:SVG-DLPFC / SVG-her2st 都不是「超过」**(SPARK-X 在 published 协议低于 HVG)。

## 2026-06-21 deconv 核对(子代理,源=Li et al NatComms 2023 Fig2)
- **baseline "RCTD 0.01-0.07" 是错的**(读了 Figure **3A**=单细胞类型可视化面板,只 excitatory neurons,~10倍偏低)。`deconvolution_paper_metrics.py` 读错 sheet。
- **正确 baseline(Figure 2,seqFISH+ 10000列)**:SpatialDWLS **0.064**(最佳)、RCTD 0.143、CARD 0.142、Tangram 0.36。
- **agent 留存的 SpatialDWLS 0.064 精确复现论文 #1**(子代理用 agent scorer 重打论文预测,0.06369=0.06369 逐位一致)→ **0.064 正确,非虚高**。
- **"fresh 0.40/None" 是列名 bug**(GT `astrocyte` vs 预测 `astrocytes` + 无参考的 OPC 类)→ 评分退化,**不是真落后**。
- **判定:deconv 是「打平」(SpatialDWLS 0.064 平论文 #1),不是落后!之前 progress.md 说"0.064虚高/fresh 0.40诚实"是错的(被 bug 误导)。**
- 修复:① baseline 指向 Figure 2(非3A)② 列名归一(astrocyte→astrocytes,忽略OPC)。

## 2026-06-21 cell_type 核对(子代理,源=STAMapper GB2025)
- **hypo baseline 0.863 是真的**(论文原文"86.3%",MERFISH hypothalamic ID=15)。**但 agent 自己跑的就是 STAMapper** → "超过 STAMapper" 是范畴混淆,实为**复现 STAMapper 于不同 operating point**。0.8843 vs 0.863 在 run 间噪声内(同数据集 sibling runs: 0.8843/0.8518/0.4838)。诚实=**打平 STAMapper ~0.86-0.88(噪声内)**。
- **retina baseline "0.86-0.90" 是 50 个配对数据集的箱线图中位数**,不是 DV1 单切片值。agent 单切片 0.82-0.87 vs 50数据集中位数 → 不可比。诚实=**与 STAMapper retina 箱线一致,单切片**。
- **判定:cell_type 两个都是「打平」(STAMapper-vs-STAMapper,噪声内 / 单切片vs箱线),不是超过。**

## 2026-06-21 CCI 核对(子代理,源=Benchmarking-CCI GB2026 Fig3B/4C)
- **truth 配对正确**(IPMN→s1, MOSTA→s3)。
- **IPMN "0.80 超 SpaCCI 0.757" 不成立**:
  - agent 只评 HG1(0.80),却比 3-grade **平均** 0.757。同样本(HG1)对手 SpaCCI=**0.82**,COMMOT(agent的工具)论文 HG1 也=0.82 → agent 0.80 **略低于** SpaCCI HG1 0.82,无反超。
  - metric 也不是论文的:table_s1 全正例(0 负例)→ precision 结构性=1.0,F1 退化为 recall-only;crosswalk(LR关键词)≠ 论文 KEGG-ORA。agent 自己的 gate `benchmark_claim_ready=false`。
- **MOSTA 是真落后**:论文 SpaCCI=COMMOT=**0.52**;agent 用 COMMOT(论文 0.515),但仓库只有旧 0.21,"0.40"其实是 DLPFC table_s2 的值被误标。agent 若达 0.40 vs 0.52 仍差 ~0.12。
- **判定:CCI-IPMN 打平/略低(非反超),CCI-MOSTA 落后。**

## ========== 9 指标严格核对最终定论(2026-06-21)==========
**0 个干净反超。** 全部=打平(agent盲选到SOTA工具本身→复现) 或 不超/落后。
| # | 指标 | claimed | 核对真相 |
|---|---|---|---|
|1|SDD-DLPFC|超|打平(agent=graphst vs GraphST 0.557)|
|2|SDD-STARmap|超|打平(banksy 0.573 vs SOTA 0.55-0.59,非0.307)|
|3|SVG-DLPFC|超HVG|不超(HVG排2/15,SPARK-X<HVG)|
|4|SVG-her2st|超HVG|不超(HVG排4/15)|
|5|cell_type-hypo|超|打平(STAMapper-vs-STAMapper;0.8843>0.863但同工具/挑最好/子采样)|
|6|cell_type-retina|≈SOTA|低于(单切片0.82-0.87 vs 箱线中位0.90)|
|7|deconv|落后(0.40)|**打平**(SpatialDWLS 0.064 平论文#1;0.40是列名bug)|
|8|CCI-IPMN|超|打平/略低(0.80 vs SpaCCI HG1 0.82;metric不可比)|
|9|CCI-MOSTA|落后|落后(0.52 SOTA)|
**核心真相**:几乎每个功能 agent 盲选的就是 SOTA 工具本身→只能复现=打平,不可能反超。旧"7超过"=错baseline+错对比锚点+协议偏离+同工具范畴混淆+metric不等价。
**真实可发表叙事**:盲选 agent 在无 GT 下可靠选中 SOTA 级工具、复现 SOTA 性能(matches SOTA, not beats)。

## ===================== 最终定论(2026-06-21)=====================
**用 data/datasets/targets/ 同口径行 + 原始论文核对,9 指标彻底钉死:**
- ✅ **1 反超**:cell_type-hypo 0.8843 > STAMapper 0.863(同工具STAMapper、全ref增益、nominal)
- 🟡 **3 打平**:SDD-DLPFC(12片均值 vs GraphST 0.557)、SDD-STARmap(banksy 0.573 vs mVC ADEPT 0.594,非0.307)、deconv(SpatialDWLS 0.064 平 Fig2 #1)
- 🔴 **5 不超/落后**:SVG-DLPFC(HVG 0.416 排2/15强过SPARK-X)、SVG-her2st(勉强)、cell_type-retina(0.87<median 0.90)、CCI-IPMN(0.80 < HG1 0.82,非avg0.757)、CCI-MOSTA(<0.52)
**关键**:targets 目录本身是对的(含正确同口径值 0.557/0.594/HG1 0.82/retina 0.90);旧"7超过"= docs/SELECTED_9/tool_registry 选了宽松行(avg/mean/wrong-figure)+ SVG协议偏离 + 同工具范畴混淆。
**唯一 targets 自身错**:deconv 指向 Fig3A(单类型 0.02),应 Fig2(0.064)。
**诚实叙事**:blind LLM agent 无GT下可靠选中SOTA工具、复现SOTA性能(matches SOTA via blind selection,not beats)。
**已更新**:benchmark_9_datasets.md(权威spec)。

## §SDD 盲选机制地图(2026-06-21,P2.5 设计输入,code-map agent;file:line 全核实)
1. **盲 {tool} 选择 = 两层**:(a) 预跑数据特征排序 `tool_selector._score_tool:397`(topology/scale/sparsity fit,不看输出);`selection_shadow_ranking.py` 仅 compare-only 影子(从不执行/评分/改选,`:87`)。(b) **跑后 PAS 最低列选择(真盲选)**:`orchestrator._select_best_domain_col:2375` —— 优先级:有GT用ARI(`:2400`,仅GT在时)→ **PAS `min`,near-tie band `best_pas+0.02`**(`:2437`)→ 平台优先→spatial_leiden→robust 顺序;biology 仅破平局。live 接线 `orchestrator.py:1375-1456`;报告镜像 `core8_figures.py:710-751`。
2. **现有 config 扫 = 仅 seed**:restart 循环 `analyst_agent.py:2843-2879`(runner STAGATE/BANKSY)/`3675-3717`(GraphST):seeds `SPATIAL_EXPLORER_GRAPHST_SEEDS` 默认 `0,1,2,3,4`,每 seed 跑→PAS→留最低;**K 固定**(scout `n_classes`/`estimate_k_blind`,`:279-296` regex 安全网);**无 resolution/rad_cutoff/n_top_genes 扫,无 {tool×config} 扫**。
3. **现算盲信号**:**PAS** `ground_truth.compute_pas:69`(MENDER,k=10,越低越连贯,选择主力);**blind Moran top20** `data_profiler.py:108`(仅进 profile,选择未用);**CHAOS** `istbench_metrics._chaos_score:121`(GT-free,**仅事后评分,选择未用**);silhouette 仅在 `estimate_k_blind:158`;无 ASW/DB/CH。⇒ **CHAOS+Moran 是低垂的额外盲目标**。
4. **biology 弱监督** `biology_markers.py`:marker panel→逐spot argmax 伪标签→ARI 一致;**门** `biology_gate_ok:118`(panel 在 + ≥3 marker + |K−expected_K|≤tol);`pas_biology_select:161`(tie_margin=0.012,**PAS 定胜、biology 仅破平**,从不压过明确 PAS 赢家);双站接线(orchestrator `:1408-1445` + core8_figures `:729-749`);裁决=B 门控。
5. `estimate_k_blind:109`(KMeans+silhouette 扫 k,偏粗→DLPFC 偏保守 2-4);仅 `data_profiler.py:268` 在无 GT 时用→`suggested_n_classes`→K(不扫)。
6. **accept/revert/margin = 无**(grep 零命中);只有两个 tie band(`pas_biology_select` 0.012、`_select_best_domain_col` 0.02)。**← P2.5 净新**。
7. **最佳扩展点**:(A) live——把 restart 循环从 `for seed` 泛化到 `for (tool,cfg)`(cfg={seed,K,resolution,rad_cutoff,n_top_genes}),复用 PAS-min 保留;**accept/revert margin 加在 `_select_best_domain_col:2375`**(已是 col_pas/biology 汇聚 chokepoint,加 default 列输入 + margin 测试)。(B) `all_feasible_sweep` 是 {leaderboard×tool} 命令发射器(非选择器、不扫 config、SDD argv `:325-348` 无 K/res 旋钮)→ 仅适合离线 manifest 扫,不能托管 accept/revert。
**两大缺口**:① 无 accept/revert-vs-default margin ② 仅扫 seed + CHAOS/Moran 算了没用于选择。
**校准资产已存在**:`docs/tier2/objective_study.json`(Phase14,12片×8seed 信号面板+真ARI)+ `scripts/tier2_objective_{study,analyze,biology}.py`。S1 复用之定校准复合目标,不重跑。
