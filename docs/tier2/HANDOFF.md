# SpatialExplorer — 交接文档(新对话从这里接,2026-06-21 收尾后)

> 新会话**只读这一份**即可接上当前阶段。权威指标定论见 `docs/tier2/benchmark_9_datasets.md`;
> 逐条证据见 `findings.md`;计划见 `task_plan.md` Phase 24;真值源见 `data/datasets/targets/`。

## 当前状态快照(2026-06-21 最新,本轮新增)
**本轮已完成**:
1. **阶段收尾**:删 14GB 废 output(中止的部分跑)+ 10 个 SUPERSEDED/过期文档;tier2 文档精简 11→3 份;改写本 HANDOFF + CURRENT_PROJECT_STATUS + README。
2. **data↔tool 彻底解耦**(用户重点要求):① 工具运行时资源内置进包 `src/spatial_explorer/resources/`(GRN TF 表 + pathway GMT,70KB),解析器 `bundled_resource()`;② 4.3G vendored 工具源码从 `data/derived/core5_tools` **移出**到 `vendor/core5_tools`(`tools_root()` seam,env `SPATIAL_EXPLORER_TOOLS_ROOT`,data/ 兜底);③ **实跑验证**——把 data/ 重命名藏起、从外部路径真跑 core8:**6/8 功能跑通、0 个 data/ 报错、data/ 自还原**。⇒ **`data/` 现在可删/可换**,只在复现基准时需要。注意:cell_type/deconv 需用户 `--reference-h5ad`(非 data/ 依赖)。详见 `docs/ARCHITECTURE_DATA_SEPARATION.md`。
**commit 链**:`6d6e6fd`(收尾)→ `7b4f1c2`(内置资源)→ `a83390c`(移出 4.3G)→ `a528846`(实跑验证)。**git 工作区干净。**
**Phase 24 进度**:**P1 保真度审计 ✅ 完成**(2026-06-21,纯读码零改码)→ `docs/tier2/phase24_p1_fidelity_audit.md`(8 并行只读 agent 逐功能 + 手验锚点)。要点:保真度=**三类缺口**(子采样上限/训练欠调/欠范围截断);**SDD 🟢已满配勿动**(graphst600/stagate1000/banksyλ0.8 + 5-seed PAS 超论文;交接 seeds`0,1,2`过期→`0,1,2,3,4`);deconv🔴最差/cell_type🔴满配非默认/CCI🔴(CellNEST 1 vs 60000);**关键结构性发现 = `--benchmark` 只放采样上限不放训练 epochs**(STAMapper 除外)→ 即便开 benchmark,deconv 仍 epochs=2、CellNEST 仍 num_epoch=1。**P2 改码(Tier-1 保真)✅ 完成**(2026-06-21,TDD 零回归;用户选 Tier-1+中心解析器+顺手修无榜便宜项):新建 `agent_runtime/fidelity_resolver.py`(纯函数+`apply_fidelity_env`,10 测试)——部署路径 `无用户覆盖 ∧ n_spots≤50k → 论文配`(补 `--benchmark` 漏的 epochs/perms 轴),Tier-2 GPU 重活闸在 `force_full` 后,**SDD 不碰**,user env 优先;接线 `run_agent._main_body`(load 后跑前)+ 写 `fidelity_resolution.json` 留痕;COMMOT `cot_nitermax` 加 env 钩子;无榜便宜项 pathway perms 20→1000 + QC scrublet 过滤/上限。**回归=0**(39 失败全为既有清理工件残留,baseline 同样失败 + grep 证不可达)。**遗留**:tissue-aware GMT(缺 GO:BP/KEGG 文件,守下载协议待用户)+ 校准探针(归 P2.5)。**P2.5 优化 Agent ✅ 完成**(2026-06-21 10h 自主、自审自批、8 commits;详 `docs/tier2/phase24_p2.5_optimization_agent_results.md`)。纯函数框架 `agent_runtime/optimization_agent.py`(否决闸门→校准目标→**超 margin 才接受否则退默认**→留痕,8 测试)。**三能力诚实验证**:#1 选工具(既有);#2 自我验收=**有头则改进**(cell_type coverage/pred_entropy 盲选 paper,+0.42/+0.25 Acc;deconv recon-residual 盲选 paper,JSD 0.66→0.48)、**无头则安全退默认**(SDD 12/12 退默认,PAS-min≈oracle 天花板);#3 **校准=命门**——盲信号须跨数据集对 GT 离线校准后冻结才可信(**js_align hypo✓ retina✗ 被校准拒用**;coverage/pred_entropy/PAS/recon-residual 通过)。**框架对坏信号也安全**(最差退默认,不低于默认)。脚本 `scripts/optimization_agent_{sdd_report,fidelity_demo,deconv_demo,celltype_recalibrate}.py`;全回归 39 failed(全既有)/1619 passed/0 新失败。**下一步(待用户回来定)**:① 是否把 calibrated 信号(coverage/entropy/recon-residual)接线进产品 live 流程(S5;集成风险 + 边际价值受 SDD 天花板 & P2 静态满配规则约束——非必须);② P2 live e2e 验证 resolver 真在跑里 fire;③ 更多校准数据集收紧(当前 cell_type 2 片、deconv 1 片)。**新全量跑(P3)仍待上述定。**
**📊 创新已量化+可视化(2026-06-21 续)**:`docs/tier2/phase24_three_capability_scorecard.md` + `figures/phase24_three_capability_scorecard.png`(脚本 `scripts/phase24_three_capability_scorecard.py`/`phase24_scorecard_figure.py`,PNG 被 gitignore 可重生)。**能力原生指标(GT 只评分不进决策)**:#1 盲选 oracle 恢复率 **95.9%**+beat SOTA 3/6;#2 自我验收 3/3 正确+SDD 12/12 零下行;#3 校准 SDD Spearman(emb_sil+0.77/PAS Goodhart)+ cell_type 跨数据集有效性(coverage/entropy✓ js_align✗)。**关键定位**:盲选下游 ARI 被工具天花板锁死(已验证),不可强刷;创新的正确度量=能力原生指标,已量化。进行中:cell_type config 扫描(给 cell_type 也算 oracle恢复率/Spearman,后台 nohup 无 LLM)。
**环境注意**:`vendor/`(4.3G)gitignored,不在 git 里——换机器/新 checkout 需用 `scripts/extract_core5_tool_archives.py` 从 16M 归档重新解压到 vendor/(或设 `SPATIAL_EXPLORER_TOOLS_ROOT` 指向已有副本)。`E:\data`(=`/mnt/e/data`)有 data/ 备份。

## 0. 项目定位(主线,2026-06-21 重定)
产品 = 自主 LLM Agent,在**陌生数据、无 GT、无排行榜**下端到端做空间转录组 8 功能。
**真实世界没有参照物;指标只是 Agent 能力的"合格证",不是目标本身。**

**核心创新 = 盲态三能力:**
1. **选对工具**(blind selection)——已验证:几乎每个功能 Agent 自己盲选到 SOTA 工具。
2. ⭐**因材施教调参 + 自我验收**(adaptive optimization)——**本阶段要新建的"优化 Agent",最强卖点**:
   按数据特征调算法配置、盲态自评、只保留被验证的改进,差就退回默认(零下行风险)。
3. **知道自己做得好不好**(calibration)——盲态自信与真实质量校准。

诚实主张 = 盲跑跨功能**匹配 SOTA(非通杀超越)**,信息允许处可超(海马 0.8843>0.863)。
**不再追"7 超过"——已被自己证据否定。**

## 1. 指标诚实定论(2026-06-21,严格核对原始论文 + targets/)
**1 名义反超 + 3 打平 + 5 不超/落后**:

| 功能/数据 | 指标 | agent | 同协议真值 | 判定 |
|---|---|---|---|---|
| SDD DLPFC-12 | ARI | ~0.50–0.55 | GraphST 12 片 0.557 | 🟡 打平/略低 |
| SDD STARmap(mVC) | ARI | banksy 0.573 | ADEPT 0.594 | 🟡 打平 |
| cell_type 海马 | Acc | **0.8843** | STAMapper 0.863 | ✅ **反超** |
| deconv seqFISH+ | JSD↓ | 0.064 | Fig2 SpatialDWLS 0.064 | 🟢 打平 #1 |
| SVG DLPFC/her2st | 下游ARI | 弱 | HVG 已强(0.416/0.122) | 🔴 不超 |
| cell_type 视网膜 | Acc | **0.8643**(全pipeline) | DV1 中位 0.90 | 🟡 接近(单片 −0.036) |
| CCI IPMN/MOSTA | F1 | 0.80 / **0.392** | 0.82 / 0.52 | 🟠 IPMN打平;MOSTA −0.13(原−0.31,+87%) |

旧"7 超过"由**错 baseline 行**(avg/mean/wrong-figure)+ **协议偏离**(SVG tuned-Leiden/best-of-two)+
**同工具范畴混淆**("超过 STAMapper"时其实在跑 STAMapper)造成,已全部 retract。
`data/datasets/targets/` 本身是对的——旧 docs 选了宽松行。

**CCI-MOSTA 注(2026-06-22 修复完成,0.21→0.392 +87%)**:旧 0.21/~0.40 的根因 = **物种 bug**——MOSTA E10.5
是**小鼠胚胎**,却用了 **human** CellChat LR 库(`species_match_counts={'human':0}`,LR 全不匹配 → 召回近零)。
两个原则化、盲态、非 GT 调杠杆:① `--species mouse`;② 解除人为上限(默认 160 细胞/24 对 → 全量 8494 细胞×500 对)。
pathway-F1 进程:**0.21(bug)→ 0.300(mouse smoke)→ 0.392(mouse 全量)**(P0.556/R0.303;TP10/FP8/FN23,共33正例)。
全量把 precision 0.86→0.56 换 recall 0.18→0.30,净 F1 升。**仍 −0.13 低于 0.52**(原 −0.31)。**不再深追**:余隙是
E10.5 发育数据的召回瓶颈,且调显著性阈值去够 0.52 = GT 调(泄露红线),而此指标本是最弱契约(`not_benchmark_pathway_f1`)。
详 `phase24_p3_clean_run_results.md`。

## 2. 本阶段核心 = 新建"优化 Agent"(Phase 24)
当前 ~11 个 LLM 角色 Agent(Orchestrator/Planner/Analyst/DataScout/Moderator/Interpreter/
knowledge_validator/literature/vlm_interpreter/Cartographer 等),**但没有一个负责"按数据特征调算法配置→试→自评→留或退"。这就是要补的。**
- **落点**:`agents/tool_fidelity.py`(552 行,已存在脚手架);复用 `agent_runtime/selection_shadow_ranking.py`
  + `all_feasible_sweep_execution_package.py` 的盲选打分,把搜索空间从 {工具} 扩成 {工具 × 配置}。
- **盲态验收信号(命门)**:**不猜,用 9 基准实测校准**——对每个候选盲信号算「盲信号 vs 真指标」秩相关,
  留能预测真值的、扔不能的。SDD 信号文献(SDMBench)已验证可用:PAS↓ / CHAOS↓ / Moran's I / ASW↑。
  信号**分功能**(deconv 用重构残差↓、SVG 用选中基因 Moran's I + 子采样稳定性、cell_type 用 marker 自洽 + 置信熵)。
- **机制 = 两段式**:否决闸门(域数合理、不许糊成一团)杀退化解 → 幸存者按**校准权重**排序 →
  盲态好过一个 margin 才接受,否则**退回默认**。
- **4 条铁律**:①只用盲信号、不碰 GT ②配置搜索小、有机理依据、数据特征驱动(**非暴力网格**,暴力 best-of-N = SVG 注水本质)③盲态超 margin 才接受 ④全程留痕(配置/盲分/决策)= 校准证据。
- **诚实边界(底线)**:GT 只在**离线、一次性、跨整个基准集**用来验证盲信号是否可信 → 冻结 → 陌生数据 100% 盲跑。**≠ 逐数据集偷答案。**

## 3. 阶段进程(Phase 24)
- **P1 保真度审计**(纯读码,零风险):逐工具列「实际配置 vs 论文满配」。已知欠调:deconv DSTG/SD2 `epochs=2`、
  CCI CellNEST `num_epoch=1`;cell_type 已有 benchmark 满配支(`epochs=50`,海马走它得 0.8843)。
- **P2 改码**:补保真(通用规则,如 `n_spots<50k→满配`)+ 装校准探针(每跑记录盲自信 + 候选排名)。
- **P2.5 新建优化 Agent**,SDD/DLPFC-12 试水(盲信号文献已验证 + 欠调痕迹明显 + 12 片立看泛化)。
- **P3 一次干净全量**:9 基准 + 3 无榜功能(QC/pathway/GRN)+ 真实数据图,独立不干预。
- **P4 反向分析** → 改码 → 必要重跑;算三能力指标:选择准确率 / 校准度(Spearman)/ 保真度(vs 论文值)。
- **P5 陌生数据"Wow"演示** + main.ipynb 专业报告 + env 复现包收尾。

## 4. 承接的关键事实(从已删旧文档载入,git 历史可查)
- **盲选天花板已量化**(原 objective_study_findings):通用 GT-free 信号跨片会翻转方向,连 oracle 也只
  beat 3/4 → "不通杀"有**物理依据**;优化 Agent 必须尊重这个天花板(这正是它需要"退回默认"的根本理由)。
- **生物学弱监督**是少数方向一致的盲信号(已知层 marker → 伪标签 → 一致性),可作优化 Agent 候选盲信号之一;
  已落地 `agent_runtime/biology_markers.py` + `orchestrator._select_best_domain_col`(门控:marker present + K 一致才开,否则回退 PAS)。
- **工具保真度 = 最大合法杠杆**:海马满 reference → 0.8843 > 论文 0.863 已证——**跑满配 ≠ 作弊**。

## 5. 运行环境(必读)
- 解释器:`/home/indulge/envs/spatial-explorer/bin/python3`,`PYTHONPATH=src`(有 squidpy/instructor/GraphST/torch+cuda)。
- 跑法:`python3 run_agent.py --dataset <X> --core8-pipeline --benchmark [--reference-h5ad <ref> --reference-label-column celltype] --output-dir <dir>`。
- DLPFC 标准 = **12 切片均值**;12 片已全注册(151507–151676,GT=original_domain)。
- baseline conda 环境已装(micromamba:`legacy_pyg`/`r_spatial`/`modern_pyg`)。
- **纪律(守死)**:≤2 并行 GPU(防重启)、nohup(防断线)、每阶段 commit;**绝不**手改输出 / 偷看 GT / 换数据集刷分 / 毁盲选。
- env 复现包:`/mnt/f/Resource/SpatialExplorer_Core8_Reproducible_Package_20260621/`(16GB,**勿删**)。

## 6. 关键文件
- 产品:`run_agent.py`、`agents/{orchestrator,planner_agent,analyst_agent}.py`、`agents/tool_fidelity.py`(**优化 Agent 落点**)、
  `agent_runtime/{selection_shadow_ranking,all_feasible_sweep_execution_package,core8_pipeline_blueprint,biology_markers}.py`、`ground_truth.py`(compute_pas)。
- 权威文档:`docs/tier2/benchmark_9_datasets.md`(指标定论)、`data/datasets/targets/`(真值源)、`findings.md`、`task_plan.md` Phase 24、`progress.md`。
