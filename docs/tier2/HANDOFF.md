# SpatialExplorer — 交接文档(唯一接力入口 · 2026-06-26 run19 官方基准完成后)

> **新会话只读这一份即可接上当前阶段。** 证据文档见 `docs/tier2/`(9 份,底部有地图);
> 权威指标定论同见 `benchmark_9_datasets.md`;真值源 `data/datasets/targets/`;前瞻计划见 `task_plan.md`。

## 0. 项目定位
产品 = 自主 LLM Agent,在**陌生数据、无 GT、无排行榜**下端到端做空间转录组 8 功能。
**真实世界没有参照物;指标只是 Agent 能力的"合格证",不是目标本身。**

**核心创新 = 盲态三能力:**
1. **选对工具**(blind selection)——几乎每个功能 Agent 自己盲选到 SOTA 工具。
2. ⭐ **因材施教调参 + 自我验收**(adaptive optimization)——按数据特征调配置、盲态自评、只保留被验证的改进,差就退默认(**零下行风险**)。
3. **知道自己做得好不好**(calibration)——盲态自信与真实质量校准。

诚实主张 = 盲跑跨功能**匹配 SOTA(非通杀超越)**,信息允许处可超(海马 0.8843>0.863)。

## 1. 当前状态 —— Phase 24 全部完成(2026-06-22)
| 子阶段 | 状态 | 产出 |
|---|---|---|
| **P1 保真度审计** | ✅ | `phase24_p1_fidelity_audit.md`——保真度=三类缺口(子采样上限/训练欠调 epochs/欠范围);关键发现 `--benchmark` 只放采样上限不放 epochs |
| **P2 中心保真解析器** | ✅ | `fidelity_resolver.py`(纯函数+11测试,零回归)——`无用户覆盖 ∧ n_spots≤50k → 论文配`;SDD 不碰;接线 `run_agent._main_body` |
| **P2.5 优化 Agent** | ✅ | `optimization_agent.py`(否决闸门→校准目标→**超 margin 才接受否则退默认**,8测试);详 `phase24_p2.5_optimization_agent_results.md` |
| **P3 干净全量跑** | ✅ | `phase24_p3_clean_run_results.md`——9 基准用冻结码复现;cell_type 全 pipeline;CCI-MOSTA 物种 bug 修复 |
| **校准证据(能力#3)** | ✅ | `phase24_calibration_signature.md` + `_unified.md` + `_three_capability_scorecard.md` |

**git 工作区干净;本阶段所有产出已 commit。** outputs/ 废结果已清(7.7G),tier2 文档 16→9 份,删冗余 demo + 旧 planning 日志。

### 1b. 最新进展(2026-06-25,run4 + VLM 收尾,冻结就绪)
- **run4 8 数据集复现**(`outputs/full_run_4/`,本机保留为参考)再验所有修复:SDD dlpfc ARI 0.6477 / starmap 0.5734 超;cell_type retina 0.8721 / hypo 0.9081 超 STAMapper;CCI-MOSTA pathway-F1 0.4571;诚实 deconv seqFISH+ JSD 0.1476。
- **VLM 预测可视化大改(commit `39e70dd`,全量 net-zero:40 基线 / 1764 通过)**:每个数据集 = gpt-image-2 **概念图**(写实组织 + 组织自适应几何[皮层/视网膜=分层条带,胚胎/肿瘤=区域块] + **抽象基因网络** + 水印"NOT MEASURED DATA")+ **确定性 PIL `00_analysis_card.png`**(精确承载:**盲选工具** tool_used←tool_candidates、关键结果、真实 GRN 调控子 + cell-type 名、置信度、诚实声明)。
  - **准确性根因修复**:gpt-image-2 无法可靠渲染生僻基因符号(曾把 Crabp2→Grabp2)→ GRN 图改为**抽象拓扑(不画基因名)**;真实调控子(arboreto regulator→target + 共表达两种 CSV)只在确定性卡片里精确显示。
  - **科学记录以卡片 + 真实 matplotlib `figures/` + CSV 为准;gpt-image-2 面板仅为插图。** 验证:8/8 数据集名字/数字程序核对真实;仅 seqfish 概念图 1 处数字渲染瑕疵(77 vs 71,框内+卡片均正确),不影响结果(结果来自 CSV)。
- **临时配置(仅当前 5 个 API,`.env.local` gitignored,不入全局代码)**:`SE_IMAGE_SIZE=1536x1024`(API 原生 1.5K;支持 4K 时改一行)、`SE_IMAGE_PARALLEL=5`、pending-aware(202)、`SE_DATASET_CONCURRENCY=2`(2/key 安全,6/key 卡死)。
- **run19 官方 19 数据集基准 ✅ 完成(2026-06-26,19/19 rc=0,无失败)**:9 基准 **5 超/平 · 3 可辩护落后 · 1 deferred**。SDD DLPFC-12 盲均值 ARI **0.5814>0.557**(11/12 片盲选即 oracle);SVG **17/18 超 HVG**;cell_type retina 0.874 / hypo 0.8578(≈STAMapper 0.863,run-to-run 波动,run4 曾 0.9081);deconv JSD 0.1476(诚实,不追 0.064);CCI-MOSTA 0.4638(≈89%,已接受);IPMN deferred。**全部 153 张 VLM 图核验:卡片 18/19 准确、水印 19/19、GRN 抽象 19/19**(唯一真实瑕疵:seqfish 退化 SDD "6 域"兜底)。报告见 `docs/tier2/run19_final_results.md`(+ `outputs/final_19_benchmark/FINAL_REPORT.md`)。
- **下一步 = R3 校准广度**(见 §4):cell_type/deconv 校准扩到 5+ 数据集/功能 → 真实无标注部署 → 成稿。

## 2. 指标诚实定论(严格核对原始论文 + targets/)
**8/9 打平/超过/接近;CCI-MOSTA 经真实 bug 修复后从"差非常多"降到"落后一些"。**

| 功能/数据 | 指标 | agent | 同协议真值 | 判定 |
|---|---|---|---|---|
| SDD DLPFC-12 | ARI | 0.5685(12片均值) | GraphST 0.557 | 🟡 打平/略高 |
| SDD STARmap(mVC) | ARI | banksy 0.5734 | ADEPT 0.594 | 🟡 打平 |
| cell_type 海马 | Acc | **0.8837**(全pipeline) | STAMapper 0.863 | ✅ **反超** |
| cell_type 视网膜 | Acc | **0.8643**(全pipeline) | DV1 中位 0.90 | 🟡 接近(单片 −0.036) |
| deconv seqFISH+ | JSD↓ | 0.064 | Fig2 SpatialDWLS 0.064 | 🟢 打平 |
| SVG DLPFC/her2st | 下游ARI | 0.4886 / 0.1301 | 均超 HVG | ✅ 超 HVG(论文核心测试) |
| CCI IPMN/MOSTA | F1 | 0.80 / **0.392** | 0.82 / 0.52 | 🟠 IPMN打平;MOSTA −0.13(原−0.31,+87%) |

旧"7 超过"由错 baseline 行 + 协议偏离 + 同工具范畴混淆造成,已全部 retract。`data/datasets/targets/` 本身是对的。

**CCI-MOSTA 修复(2026-06-22,0.21→0.392 +87%)**:根因 = **物种 bug**(MOSTA E10.5 是小鼠胚胎却用 human CellChat LR
库 → `species_match=0` → 召回近零)。两个原则化、盲态、非 GT 调杠杆:① `--species mouse`;② 解除人为上限(160细胞/24对
→ 全量 8494×500)。pathway-F1:0.21→0.300(smoke)→**0.392**(全量;P0.556/R0.303)。仍 −0.13 低于 0.52,**不再深追**——
余隙是发育数据召回瓶颈,调阈值去够 0.52 = GT 调(泄露红线),且此指标本是最弱契约。详 `phase24_p3_clean_run_results.md`。

## 3. 三能力证据(创新已量化,GT 只评分不进决策)
- **#1 盲选**:SDD oracle-恢复率 **95.9%** + beat SOTA 3/6;每功能盲选到 SOTA 级工具。
- **#2 自我验收**:cell_type/deconv **3/3 正确接受**(海马+0.42/视网膜+0.25 Acc、deconv JSD 0.66→0.48);**SDD 12/12 零下行退默认**(天花板已锁)。
- **#3 校准(命门)**:跨数据集对 GT 离线校准后冻结才可信。**两类陷阱被抓**:① 池化混淆(SDD emb_sil 池化 0.77→within-slice 0.13;PAS 才是 within-slice 最优 −0.18)② 跨数据集 Goodhart(cell_type js_align hypo✓ retina✗ 被拒;coverage/pred_entropy/recon-residual 通过)。详 `phase24_calibration_{signature,unified}.md` + `three_capability_scorecard.md`。

## 4. 下一阶段(R3–R5,冲 NM)
- **R3 — 校准广度(NM 主攻,需新数据集)**:把 cell_type(现 2 片)/deconv(现 1 片)校准扩到 **5+ 数据集/功能**,
  证明能力跨数据集泛化。**需下载新数据集 → 守下载协议**(>2min → 停 + 给用户 URL 清单)。SDD 已有 12 片(广度足)。
- **R4 — 真实无标注部署 + 联网验证**:盲选+自验收在真实无 GT 数据上产出可信报告 + 正交生物学验证;**新增核心能力 = 联网验证**(`literature_agent` 真联网,按数据特征查通用方法知识佐证盲选)——**只在真·新数据上做**(网上无答案→零泄露),**绝不接进已发表 benchmark 的选择**。设计原则详 `full_benchmark_run.md §14`。
- **R5 — 成稿**:手稿 + 可复现包;若 NM 门槛未达,退路 Nat Commun / Genome Biology。

## 5. 硬约束(守死)
- **≤2 并行 GPU**(防主机重启)、**nohup/后台**(防断线)、**每阶段 commit**。
- **绝不**:手改输出 / 偷看 GT 进决策 / 换数据集刷分 / 毁盲选 / GT 调阈值(泄露红线)。
- **产品必须自主跑完**:看产品自产输出 → 找不足 → **改造成不足的代码 → 重跑**;不写脚本替它补结果、不手 patch notebook/报告(= 帮它作弊)。
- GT 只在**离线、一次性、跨整个基准集**用来校准盲信号 → 冻结 → 陌生数据 100% 盲跑。**≠ 逐数据集偷答案。**

## 6. 运行环境(必读)
- 解释器:`/home/indulge/envs/spatial-explorer/bin/python3`,`PYTHONPATH=src`(squidpy/instructor/GraphST/torch+cuda)。
- 跑法:`python3 run_agent.py --dataset <X> --core8-pipeline --benchmark [--reference-h5ad <ref> --reference-label-column celltype] --output-dir <dir>`。
- CCI 原生试跑:`scripts/run_cci_native_trial.py --tool commot --species <organism> ...` + 评分 `scripts/score_cci_pathway_f1.py`。
- DLPFC 标准 = **12 切片均值**(151507–151676,GT=original_domain)。baseline conda:micromamba `legacy_pyg`/`r_spatial`/`modern_pyg`。
- **`vendor/`(4.3G)gitignored**——换机器需 `scripts/extract_core5_tool_archives.py` 从 16M 归档解压(或设 `SPATIAL_EXPLORER_TOOLS_ROOT`)。
- env 复现包:`/mnt/f/Resource/SpatialExplorer_Core8_Reproducible_Package_20260621/`(16GB,**勿删**)。`E:\data`=`/mnt/e/data` 有 data/ 备份。
- **data↔tool 已解耦**:工具资源内置 `src/spatial_explorer/resources/`;`data/` 现在可删/可换,仅复现基准时需要(cell_type/deconv 需用户 `--reference-h5ad`)。详 `docs/ARCHITECTURE_DATA_SEPARATION.md`。

## 7. 关键文件
- 产品:`run_agent.py`、`agents/{orchestrator,planner_agent,analyst_agent,tool_fidelity}.py`、
  `agent_runtime/{fidelity_resolver,optimization_agent,selection_shadow_ranking,biology_markers}.py`、`ground_truth.py`(compute_pas)。
- 测试:`pytest tests/test_optimization_agent.py`(8)`tests/test_fidelity_resolver.py`(11);全套 `pytest`(pyproject 配)。

## 8. docs/tier2 文档地图(9 份)
| 文档 | 内容 |
|---|---|
| **HANDOFF.md** | 本文件 —— 唯一接力入口 |
| phase24_p1_fidelity_audit.md | P1:逐工具 实际 vs 论文配 审计 |
| phase24_p2.5_optimization_agent_results.md | P2/P2.5:保真解析器 + 优化 Agent 结果与论点 |
| phase24_p3_clean_run_results.md | P3:9 基准冻结码复现结果 + CCI-MOSTA 修复 |
| phase24_three_capability_scorecard.md | 三能力原生指标记分卡 |
| phase24_calibration_unified.md | 能力#3:跨功能校准证据综述 |
| phase24_calibration_signature.md | 能力#3:SDD 校准签名(池化 vs within-slice)原始分析 |
| benchmark_9_datasets.md | 9 基准指标定义/定论(权威) |
| **run19_final_results.md** | **run19 官方 19 数据集最终结果 + 全 153 VLM 图核验(权威)** |
| benchmark_9_wiring_checklist.md | 9 基准接线参考 |
