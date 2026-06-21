> ⚠️ **SUPERSEDED (2026-06-21):** the "7 supers / beats SOTA / 6-9 win" framing anywhere in this doc was RETRACTED after a rigorous cross-check vs the original papers + `data/datasets/targets/`. Honest verdict = **1 nominal beat (cell_type-hypo) + 3 matches (SDD-DLPFC, SDD-STARmap, deconv) + 5 not-super/lag**. The real claim = *blind selection matches SOTA, not beats*. Source of truth: `docs/tier2/benchmark_9_datasets.md` + `findings.md`.

# SpatialExplorer Tier-2 — 交接文档(新对话框从这里接,2026-06-19)

> 新会话只读这一份即可接上。配套深读:`docs/tier2/gate_decision.md`(SDD 闸门全过程)、
> `docs/tier2/objective_study_findings.md`(目标函数研究)、`docs/tier2/breadth_celltype.md`(广度)。

## 0. 项目创新定位(主张的锚)
产品 = 自主 LLM Agent 端到端做空间转录组 8 功能。**核心创新 = 盲(不偷看答案/排行榜)前提下:
①选对工具 ②用数据特征+生物学知识优化方法 ③无答案也能判断好坏+校准置信度。**
立得住的新颖性 = 泄露受控范式 + **知识引导盲选** + **⭐量化盲选天花板** + 校准诚实。
诚实主张 = 盲跑跨功能**匹配 SOTA**、信息允许处超越、**不通杀(有物理天花板)**。目标 NatComms/GB 级。
**不要再追"通杀超越 SOTA"——已被自己证据否定。**

## 0.5 冲 NM 的路线 + 验收红线(2026-06-19 确认)
**NM 不要"刷分超越 SOTA"(已证伪),要"新能力/新范式 + 社区价值 + 真实部署验证 + 严谨"。**
NM 路线(按序):**Plan A(知识引导选择) → 广度打满 8 功能 → ⭐真实数据部署的"Wow"发现演示(NM 胜负手) → 三证据轨道 figures(自主改进+诚实天花板 / 泄露受控 / 校准诚实) → 论文**。
**广度阶段验收红线(每个 benchmark 都要守)**:落点必须落在**已发表方法分布的上半区/贴近最佳**;
- 贴近最佳(差 ≲0.02–0.05)或高于中位 = ✅ 达标(证明 Agent 能力);
- 低于中位 = ⚠️ 诊断(选错工具? 执行没对齐?);明显垫底 = 🔴 必修。
**9 个 benchmark = 校准锚点(对手),证明"自主盲选+执行达专家级",不需超越,但一个都不能踩红线。** 公平性守死(同协议/同指标/真 K/不偷看)。

## 1. 运行环境(必读)
- 解释器:`/home/indulge/envs/spatial-explorer/bin/python3`(有 squidpy/instructor/GraphST/torch+cuda)。
- baseline 工具 conda 环境**早就装好**(`micromamba env list` 见):`legacy_pyg`(adept,torch1.11+PyG,R 4.2)、`r_spatial`(mclust,R 4.6)、modern_pyg 等。**之前误判"adept 没装"是因为 `conda` 不在 PATH**。
- 产品跑法:`run_agent.py --dataset <X> --core8-pipeline [--reference-h5ad <ref> --reference-label-column celltype] --output-dir <dir>`;SDD restart 数用 env `SPATIAL_EXPLORER_GRAPHST_SEEDS=0,1,2,3,4`。
- 后台跑 + waiter(轮询 pid,退出回唤)保持长任务不断线。**用户对 CPU 敏感**(暂停时先停 CPU 重活;adept 在 4090 上只能 CPU,慢)。

## 2. 已完成(本阶段,master 已 commit)
**SDD Stage-C 闸门 = CONDITIONAL GO**(详见 gate_decision.md):
- F1 坐标 bug 修复(f209d3a):array 索引→像素坐标,151669 0.48→0.68;F2 上报泄露自查自纠(07b5017)。
- 工具通用多 restart+PAS(91d3550):graphst+stagate+banksy。
- 6 片 DLPFC:median gap −0.015,beat 2/6(BST-best=GraphST 的片都赢);adept 修复(rpy2 抓错系统R<4.0→绑 legacy_pyg R 4.2;mclust 子进程剥离泄露 R 变量)→ adept 能跑但高 PAS 盲选不中。
- **广度 cell-type 跨 2 组织匹配 SOTA**(hypothalamic 0.834/0.863,retina 0.829/0.90);reference-based 功能默认 bounded-smoke(query~2000),全规模=env config(无需改码)。

**⭐ 目标函数研究(本会话核心,b0e638b,见 objective_study_findings.md)**:
- 通用 GT-free 信号(pas/emb_sil/expr_sil/marker/balance/agree)**都不追踪 ARI(跨片翻转)**;没有盲准则稳过当前 pas_min(均值 0.541,beat 2/4);连 oracle 也只 beat 3/4(151507 池内无赢家)→ **盲选天花板已量化**。
- **生物学弱监督是唯一方向一致信号**(已知 DLPFC 层 marker→伪标签→一致性):修好 151507 陷阱(0.40→0.49)、151676 反超 SOTA(0.598)。但粗、均值略低、混 PAS 会重引陷阱。
- 脚本:`scripts/tier2_objective_{study,analyze,biology}.py`;数据:`docs/tier2/objective_study.json`(4片×8seed 信号面板)。

## 3. ✅ Plan A 已完成(2026-06-19)→ 下一步 = Phase 15 广度
**Plan A 闭环**(详见 `biology_validation.md` + `biology_validation_PREREG.md` + `biology_selection_codemap.md`):
- 12 片 × 8 seed 全跑;**裁决 = B(门控)**,严格对照预注册门(P1 held-out 非劣过;失败限于 K=5 panel 过覆盖,K 不匹配可盲检)。
- **已落地产品(两站点,TDD)**:`agent_runtime/biology_markers.py`(panel/agreement/gate/glue)+ `orchestrator._select_best_domain_col`(+col_marker_agreement)+ `core8_figures`(上报站,新 basis `blind_biology`,+marker_panel 参数)。门控:markers present + K 一致才开,否则回退 PAS(无回退风险)。
- **in-product 净效应(12 片)**:K=5 门控关 Δ=0(零伤),K=7 Δ=+0.0123,全 12 Δ=+0.0082;**诚实权衡**:换 2 个 SOTA-best beat 换均值↑/稳健↑/救陷阱,所有 pick 仍在 median 红线上(= 匹配 SOTA 主张,非通杀)。
- commit:ef7940b(裁决)/6449456(14.3)/9753329(14.4)。测试:biology 8 + SDD 11 全过,零新回归。

**下一步 = Phase 15 广度**(见 `breadth_redline.md` + task_plan Phase 15):
1. 只 ~4 功能有真榜单(SDD✅/cell_type✅ 已达标;**deconv / CCI 待补**)。SVG=模拟/QC/pathway/GRN=无榜单 → 诚实"覆盖/定性"。
2. deconv(seqFISH+ GT proportions,JSD/RMSE)、CCI(全规模 env + 异组织)逐个红线校验。守红线:落已发表上半区/不垫底;公平(同协议/真 K/不偷看)。
3. **每步回头检查**,阶段 commit,不钻牛角尖,不通杀执念;GPU 任务分片 checkpoint 防重启丢失。

## 4. 关键文件
- 产品:`run_agent.py`、`src/spatial_explorer/agents/{orchestrator,analyst_agent}.py`、`src/spatial_explorer/agent_runtime/core8_figures.py`、`src/spatial_explorer/ground_truth.py`(compute_pas)。
- adept:`baselines/runners/adept_runner.py`(R_HOME 修复)、`baselines/runners/_common.py`(mclust 子进程 R 剥离)。
- 研究:`scripts/tier2_objective_*.py`、`docs/tier2/objective_study*.{json,md}`、`docs/tier2/gate_decision.md`、`docs/tier2/breadth_celltype.md`。
- 计划:`task_plan.md` Phase 13 + 研究专题;`progress.md` 时间线。
