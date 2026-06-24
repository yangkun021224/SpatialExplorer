# Task Plan — Run-1 完成 + 全量 output 深读 + 共性 bug 修复分析(11h 自主)

> **启动:2026-06-22 ~08:40。用户外出 ~11h,要求全自主、禁断线、禁偷懒、禁省 token。**
> 活文档三件套在 `.planning/2026-06-22-run1-autonomous/`。证据/编录写入本目录 `findings.md`;主 bug 文档仍是 `docs/tier2/full_benchmark_run.md`。

## 🎯 Goal(一句话)
自主**跑完 Run-1 全 16 数据集** → **逐个仔细深读每个 output**(不着急、不偷懒)→ **更新 md、汇总共性 bug、逐 bug 分析修法** → **整体回头复核(每个 bug 来源/修法/修复是否合理)** → **暂停等用户介入**。

## 🚧 红线(死守)
- **绝不修复 Run-1 任何代码**。只分析、只规划修法。**第一轮修复必须等用户 11h 后介入、讨论确认后**才做。
- 不断线:每个 tick 用 ScheduleWakeup 重排下一次唤醒(`<<autonomous-loop-dynamic>>`);**API rate-limit 会直接断对话** → 靠定时唤醒自动重连续跑。
- 主机随机重启:checkpoint 抗重启 → 重启后**只删半截那一片**(targeted)、resume driver。
- 不手改输出、不偷看 GT 进决策、不刷分、不毁盲选。
- 每步做完**回头检查**:这步合理吗?执行科学吗?结果如何?(写进 progress.md)

## Phases
### Phase 0 — Setup(规划+心跳) — Status: complete
- [x] 确认 run 状态(driver 活、10/16、151674 在飞)
- [x] 建 planning 三件套 + 设 active(.planning/.active_plan)
- [x] 武装自主心跳(ScheduleWakeup 自重排,~1200s 兜底 + 子 Agent 完成通知驱动)
- [x] 回头检查 Phase 0 → 见 progress.md(合理:隔离计划未覆盖 root roadmap;三件套覆盖目标/红线/知识/日志)

### Phase 1 — 跑完 Run-1 到 16/16 — Status: complete ✅
- [x] 串行 driver 跑完全 16;driver 10:35 打印 **ALL_DONE**。
- [x] 完成判据满足:16/16 DONE markers + **16/16 notebook+report 完整**(无半截)。
- [x] 回头检查:整 run 历经 host 重启#3(checkpoint 无损续跑)、0 CUDA 崩溃、串行无 GPU 争用;全 16 rc=0。✅

### Phase 2 — 逐片深读(一个一个,thorough) — Status: complete ✅
- [x] 全 16/16 全量深读(12 DLPFC + hypo + retina + starmap + her2st),每片 full notebook+figures+VLM+code+data 交叉核对。
- [x] **全程无新功能/科学 bug 类别**;catalog 定型(OPT-0~16 + 系统根因 + 普适性分级 + OPT-5 触发条件)。
- [x] 回头检查:每片查全维度;新 bug 用反例(starmap/her2st)修正了"全共性"过度概括 → 得出普适性分级。✅
- 每片完成即深读(不等全跑完,边跑边读):full main.ipynb + 全部 figures + VLM 图 + 代码 + 数据交叉核对。
- DLPFC 674/675/676:完整确认核查(共性是否复现、有无新 bug)。
- **celltype_retina / starmap / her2st:全量子 Agent 深读**(新功能/新数据路径 → 最可能出新 bug)。
- 每片findings 写入 `findings.md`(2-action 规则:看完即落盘)。
- 回头检查:每片是否查了全部维度;新 bug 有没有漏。

### Phase 3 — 汇总共性 bug + 逐 bug 修法分析 — Status: complete ✅
- [x] 主文档 §★ 定稿共性 bug 编录:每 bug **来源(已验证 file:line)→ 修法 → 合理性/回归 → 优先级**。
- [x] 代码验证子 Agent 读真源码确认全部 file:line(误差≤几行),3 更正(OPT-2b 反驳/OPT-10 无 species 开关+mouse 也脏/系统根因=双截断)。
- [x] 回头检查:编录覆盖 OPT-0~16 + 系统根因 + 普适性分级;common vs one-off vs 条件性 vs 物种 已分清。✅

### Phase 4 — 整体回头复核(科学性) — Status: complete ✅
- [x] 逐 bug 来源**读码验证**(子 Agent 全覆盖 + 我亲自 spot-check 头号 P0=双截断 orchestrator:1229+interpreter_agent:108 → **确认无误**=验证者可信)。
- [x] 修法回归风险逐项评估;fix-fix 冲突找出(OPT-8②+③ 必合并;suppress-empty 必 key on 数据空否则撞单测;OPT-10 mouse fallback 张力)。
- [x] 反驳 2 项(OPT-2b tissue clause、OPT-10 species 分离),修正过度概括。
- [x] 优先级站得住(系统根因 P0 最高杠杆 → CCI 物种/泄露 → pathway → VLM → GRN → 化妆)。
- [x] 回头检查:复核本身严谨(读真源码 + 反驳 + 自我 spot-check 验证者)。✅

### Phase 6 — 补齐 9 基准缺的 3 个数据集(用户 2026-06-22 ~20:50 授权"补齐")— Status: complete ✅
- [x] 注册 + 建 h5ad + 串行跑 + 离线评分 + **全 3 全量深读(notebook+图+VLM)** + 跨-3 共性综述(主文档 §⑥-补)。
- [x] 结果:seqFISH+ JSD0.156(OPT-18)/IPMN F1=0(OPT-19)/MOSTA F1=0(OPT-14)——全 🔴 但全可修工程 bug。
- [x] **补齐净挖 3 个全新 bug OPT-17/18/19 + 坐实 OPT-14 机制 b**(前 16 片零新类)。
- [x] 回头检查:3 指标离线评分对齐验证;OPT-14/19 代码读行确认;OPT-17 用 mosta 反例证条件性(健康不坍);共性综述覆盖。✅ **零生产代码改(只加了数据集注册=补完 run)**。
> **用户发现:9 基准(12 DLPFC 算 1)= 8 唯一数据集;Run-1 只跑了 5(DLPFC/starmap/her2st/hypo/retina),缺 deconv-seqFISH+、CCI-IPMN、CCI-MOSTA 这 3 个主基准。** 确认无其他遗漏。
- 区分:这是**补完 Run-1**(注册数据集),**非** OPT-* bug 修复(那批仍等讨论)。
- 就绪度:seqFISH+ st/sc h5ad ✓、MOSTA 预处理 h5ad ✓、**IPMN 只有 CSV→需建 HG1 h5ad**;评分器现成(scorer_dispatch/_score_deconvolution/_score_cci)。
- [ ] 实现子 Agent:建 IPMN-HG1 h5ad + run_agent.py DATASETS 加 3 条(仿 celltype_retina[deconv]/starmap[h5ad_direct] 模式)+ smoke 验证解析/加载/评分可达。
- [ ] 审 diff → 串行跑 3 个(run_agent --dataset X --core8-pipeline --benchmark [--reference-h5ad sc])。
- [ ] 各全量深读 + 并入主文档编录/记分卡 → Run-1 真正 19 运行 / 9 基准齐。
- 回头检查:注册是否仿对模式、3 个指标(JSD/F1)是否真算出、有无引入回归到原 16。

### Phase 8 — 收口:OPT-19 LR-库感知(唯一剩余必改)+ #1-3 科学裁决 → Run-2-ready 即停 — Status: in_progress
> 用户 2026-06-23:"我不知道下一步…你自己合理科学规划…不频繁停止…superpowers/planning-with-files…每步回头检查…可以进入 run2 的时候才停下来讨论。"
> 触发:全量回归门 = **唯一 1 个真回归**(`test_cci_template_derives_expression_csv_from_current_adata`),基线 diff 证 40/41 预存在。该回归暴露 OPT-19 真缺陷:纯表达 top-N **系统性丢真 LR 基因**(IPMN 19730→10000、MOSTA 22385→10000 都触发砍切;LR 基因非管家、多落被丢的低表达半区)→ Run-2 CCI 会白跑。
- **#0(必做)**:OPT-19 改 **LR-库感知** = `(adata 命中候选 LR 库的基因) ∪ (按表达 top-N 补足预算)`。先调研 Python 侧可加载哪些 LR 基因列表(CellPhoneDB/CellNEST/SpaCCI CellChat),再 TDD 改 `select_cci_gene_indices`(或加 LR-aware 变体)+ 诚实修通失败测试 + 接线模板。
- **#1 OPT-18 范围裁决**:① Gini marker 已做;**DEFER ②③**(③ 与 max_spots=120 硬崩冲突、需 Run-2 迭代)= 科学保守,维持现状,不盲改。
- **#2 OPT-14 库裁决**:CellChat(已做)= 最小改、留 SpaCCI 主线、人/鼠各对各 paper target;维持。
- **#3 Gini 实现裁决**:Python 自算 Gini(可 TDD、零 API 漂移、同一统计量);维持 + 强化 provenance 诚实标注。
- **结束条件**:全量回归复核(仅剩预存在失败)→ **停在 Run-2-ready,不启动 Run-2**,呈交用户讨论。
- 回头检查:每步(调研/RED/GREEN/wire/regression)后核"合理?科学?结果?"。

### Phase 7 — 第一轮修复(11/12 完成,仅余 OPT-19 升级见 Phase 8)— Status: ~complete
> 决策:VLM 确定性方案 / 物种外科式清理 / 形态文字几何保画风 / 范围 P0+P1。详 §⑤-DECIDED。
- 方法学:**每 bug 先写 fail-first 单测 → 改 → 测过 → Run-2 验证指标升+无回归**;**新建 fix 分支**(现在 master)。
- 顺序(§④ 修正版):① 系统根因(两处副本 1228/1245 + interpreter:108 + adapter 打印 JSON 路径 + QC 加 n_predicted_doublets)② CCI 三件套(OPT-14 mouse 路由 SpaTalk/CellChat + OPT-19 HVG/LR-并集 + DERIVE cap 注册 + OPT-5 去 GT 守卫只认 GT 词元)③ OPT-8②③ ④ VLM OPT-2/6/15(_eligible 629-637 suppress-empty + DATA CONTRACT + 守卫 + 形态文字几何)⑤ OPT-17(biology_markers:161 加 floor)⑥ OPT-18(deconv adapter:补 marker/normalize/cluster,注意 max_spots=120 冲突)→ Run-2。
- 回头检查:每个 fix 单测 + Run-2 不降其余指标。

### Phase 5 — 暂停等用户 — Status: complete(分析全完成 + 2 红队 + 用户拍板)✅
- [x] 写"就绪待介入"总结(progress.md 顶部执行摘要 + 主文档 §★②③④⑤⑥:全 16 状态/指标记分卡/共性 bug/修法/风险/第一轮顺序/3 决策)。
- [x] Phase 1-4 全 complete;**红线守住:0 代码改动**。
- [ ] **idle-loop**:定时唤醒只做"host 重启恢复 / git 健康 / 无新工作确认",**绝不动代码**。延长心跳(~1800s)。
- [ ] 用户介入 → 讨论确认 3 决策 → 才进第一轮修复(新阶段)。
- **5-Q 自检(断线重连用)**:① 在 Phase 5 idle-wait;② 等用户;③ 目标=分析完、待确认才修;④ findings.md;⑤ progress.md 顶部摘要。

## 5-Question Reboot Test(断线重连后先答这 5 问)
1. Where am I? → 见本文件 in_progress phase。
2. Where going? → 剩余 phases。
3. Goal? → 上面 🎯。
4. Learned? → `findings.md`。
5. Done? → `progress.md`。

## Errors Encountered
| Error | Attempt | Resolution |
|-------|---------|------------|
| (host reboot #3 ~08:14) | 1 | targeted 删 151674 + resume driver(checkpoint 救场)|

## 🌙 11 小时全自主授权 (用户 2026-06-23 离家前)
> "完成 run2 剩下数据集 + 仔细逐个分析 output(不偷懒/不省token)→ 更新 md 总结共性 bug + 逐条修法分析 → 整体回头核对(每错来源/修法/是否合理)→ **直接修复 run2(不需介入!)** → 跑 run3 → run3 完再同样循环,直到我介入。不断线(rate-limit 会断对话→一直轮询/loop 重连)。superpowers+planning-with-files,每步回头检查。"
> **与之前最大不同:本轮授权直接修复,不暂停讨论。**

### 自主循环结构 (each ScheduleWakeup tick 推进一格)
- **Phase 9 (in_progress)** — Run-2 补齐全 8 唯一基准:
  - supplement driver 跑 4 片(starmap/her2st/retina/hypo);**每片一 .DONE 就立即深读**(流程+图+VLM图文对应+离线打分 vs Run-1),不等全齐。
- **Phase 10** — 全 8 片深读完 → 跨片汇总共性 bug → 更新 docs/tier2/full_benchmark_run.md(§⑧ round-2 catalog)+ progress.md;每 bug 写 file:line 来源/修法/合理性/回归风险 → 整体回头核对。
- **Phase 11** — round-2 TDD 修复(无暂停):优先级 R2-D(打分器词表,否则CCI恢复不可见)> R2-A(CCI解读器纳入result_artifacts)> R2-C/E(VLM DATA-CONTRACT 禁编造数值/解剖/细胞类型)> R2-B(VLM pathway 用ORA)> OPT-20(鼠pathway GMT/ortholog)> OPT-10(GRN junk TF)。每 fix RED→GREEN→wire→regression→commit→回头检查。
- **Phase 12** — Run-3(代表集,round-2-fixed 代码)→ 深读 → 共性 → round-3 修 → Run-4 → … 循环至用户介入。
- **断线韧性**:每 tick 末 ScheduleWakeup(`<<autonomous-loop-dynamic>>`);rate-limit 断对话 → 唤醒自动重连续跑;主机重启 → checkpoint(.DONE)+删半截+resume driver。
- **红线(守)**:改代码再重跑不打补丁/不偷看GT进决策/不刷分/不毁盲选/API key仅.env.local/每阶段commit/serial(MAX_PAR=1)。
- **回头检查**:每步问"合理?科学?结果?"写 progress.md。

### Phase 13 — Round-3: 剩余真 bug 自主修(用户 2026-06-23 回归后再授权自主)
> R2-D(打分器 gaming-risk,需对齐 Benchmarking-CCI 原文法)+ OPT-20-B(需 MSigDB 下载)= 必须用户介入,保持 flagged。
> 自主修能修的真 bug:R2-F(retina CCI groupby=None,查是否 OPT-5 过度拒绝=通用)→ OPT-10(GRN human junk,需 TF 参考)。每步 TDD + 回头检查。
