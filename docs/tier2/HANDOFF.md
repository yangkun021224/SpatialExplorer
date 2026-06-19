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

## 3. 🎯 下一步 = Plan A(用户已批准,接着干这个)
**验证"生物学弱监督选择"是不是稳健净提升,是则做进产品。**
1. **扩验证**:把 `tier2_objective_study.py` 跑到**全 12 片 DLPFC**(现有 151507/510/669/676,补 151508/151670/151671/151672/151673/151674/151675),`tier2_objective_biology.py` 看 biology-select vs pas-select 跨 12 片的净表现 + 方向一致性是否保持。**避免只在 4 片上过拟合准则。**
2. **(可选)再找 1 个有已知 marker 的组织**(如小鼠脑层/海马)验证 biology 杠杆跨组织成立。
3. **若净正**:把生物学弱监督做进产品选择逻辑(`orchestrator._select_best_domain_col` / `core8_figures` 选列)——marker 列表由 LLM agent 按组织提供(契合"Agent 用知识优化")。然后重跑 gate 看 holistic 是否更稳健。
4. **每步回头检查**(合理/科学/结果),阶段 commit,不钻牛角尖,不通杀执念。

## 4. 关键文件
- 产品:`run_agent.py`、`src/spatial_explorer/agents/{orchestrator,analyst_agent}.py`、`src/spatial_explorer/agent_runtime/core8_figures.py`、`src/spatial_explorer/ground_truth.py`(compute_pas)。
- adept:`baselines/runners/adept_runner.py`(R_HOME 修复)、`baselines/runners/_common.py`(mclust 子进程 R 剥离)。
- 研究:`scripts/tier2_objective_*.py`、`docs/tier2/objective_study*.{json,md}`、`docs/tier2/gate_decision.md`、`docs/tier2/breadth_celltype.md`。
- 计划:`task_plan.md` Phase 13 + 研究专题;`progress.md` 时间线。
