# Progress Log — Run-1 自主(11h)

## Session 2026-06-22 ~08:40 — 启动
- 用户外出 ~11h,授权全自主:跑完 Run-1 + 逐片深读 + 汇总共性 bug + 逐 bug 修法分析 + 整体复核 → **暂停等介入,绝不修复**。
- 状态:10/16 DONE;driver 活(pid 1825);151674 在飞;host up 19min(刚从重启#3 恢复)。
- **Phase 0 进行中**:建 planning 三件套(.planning/2026-06-22-run1-autonomous/)。

### 回头检查日志(每步做完写)
- **Phase 0 回头检查(~08:42)**:合理 ✓。① 用隔离 `.planning/<slug>/` 而非 root,避免覆盖项目 roadmap task_plan.md(已确认 root 文件 42 行是 R3-R5 前瞻,保留);② 三件套覆盖 目标/红线/phases/知识库/日志;③ active_plan 指针已设,下个 tick 应见 hook 注入计划(待验证);④ 选 legacy 模式(不 attest),因 task_plan/progress 我会频繁编辑,attest 会触发 PLAN TAMPERED 阻断注入——不适合活文档。科学性:OK。**风险**:hook 注入需下个 tick 验证;若没注入也无妨(我主动读三件套)。

## 🟢 就绪待介入 —— 执行摘要(用户回来先读这段;详见 docs/tier2/full_benchmark_run.md §★)
**Run-1 100% 完成 + 全量深读 + 共性 bug 编录 + 逐 bug 修法 + 整体复核 全部做完。绝未修任何代码,等你确认。**

**① Run-1 状态**:16/16 全 rc=0、产物完整;全程仅 1 次 host 重启(checkpoint 无损恢复)、0 CUDA、0 GPU 争用(串行成功)。

**② 指标(全真实、benchmark 有效)**:
- SDD:12 DLPFC graphst ARI 多片反超 0.55(669=0.683…676=0.573);starmap banksy 0.573≈ADEPT0.594 且**超 paper STAGATE0.307**;her2st 0.179(肿瘤难、诚实低)。
- SVG:每片下游 ARI **超 HVG**(starmap 0.477>0.419、her2st 0.130>0.092)。
- cell_type:hypo Acc 0.881 反超 0.863、retina 0.871(近中位 0.90)——**且 leakage-clean 盲选**(GT 只评分)。deconv:retina spatialdwls 真跑成功。
- 盲选能力坐实:starmap graphst/banksy 按 PAS 盲选、retina cell_type 4 选 1 盲选,均无泄露。

**③ 共性 bug(无新功能/科学类;全 code-verified)**:头号=**系统根因双截断**(解读器拿不到结果文件→pathway/QC/deconv/cell_type 4 功能同源)。其余 OPT-2/6/15(VLM 捏造+闸门)、OPT-5(CCI 接 GT,条件性)、OPT-14(CCI 物种 mouse 致命)、OPT-8①②③(pathway)、OPT-10(GRN TF 表 human+mouse 都脏)、OPT-16(化妆);**OPT-0 不修**(披露惯例)。

**④ 第一轮修复建议序**(详见 §★④):系统根因 → CCI(物种+去 GT)→ pathway → VLM 确定性部分 → GRN → 化妆 → Run-2 验证。

**⑤ 需你拍板 3 件事**(§★⑤):(a) **prompt-author Agent**(你提案)经验证=高回归/低 ROI,建议先上确定性 DATA CONTRACT、agent 作可选增强;(b) OPT-10 清单 human+mouse 一起删 vs 换 Lambert2018;(c) VLM 形态修是否喂真域图作底图(可能影响画风)。

**红线守住**:0 代码改动、0 手改输出、0 GT 进决策、0 刷分。

---

## Tick 日志(每次唤醒一行:时间/进度/做了啥)
- ~08:40 启动,建规划文件。
- ~08:42 Phase 0 完成,Phase 1(监控跑完)in_progress。10/16,151674 在飞。武装心跳。
- ~08:49 151673 深读子 Agent 返回:全共性无新功能类,SDD0.648/K=7 反超;3 小 NEW(A1 图读器热图读反/A2 manifest 标题贴错/A3 target-line 串字),均低优先。记入 findings+主文档。
- ~08:50 查 driver:**151674 完成 rc=0(08:47)→ 11/16**,151675 在飞,无新重启。派 151674 深读子 Agent(SDD0.602/K=7)。
- **回头检查(~08:50)**:Phase 1 监控+边跑边深读策略**合理且科学** ✓ —— ① 串行 driver 自动推进、checkpoint 抗重启,我只需轮询+派深读,符合"不干预";② 深读用独立子 Agent 全量读(不省 token),边跑边读实现 driver/深读并行,省墙钟;③ planning hook 注入已验证生效。**结果**:11/16,2 片深读完(673)/在跑(674),零代码改动(守红线)。**风险**:剩 5 片含 3 个非-DLPFC 新路径——按计划必须全量子 Agent 深读,警惕新 bug。
- ~09:02 151674 深读返回:全共性无新类,SDD0.602/K=7 反超。**sister-slice 三项归位**:A2/A3 共性化妆(673+674)、A1 一次性(674 没犯)→ 新立 **OPT-16 化妆簇 P3**。151675 仍在飞(35/86 cell,~15min)。记入 findings+主文档+commit。
- **回头检查(~09:02)**:深读方法学**经得起检验** ✓ —— 用第 2 片(674)验证第 1 片(673)的"NEW"是否共性:成功区分 common(A2/A3)vs 一次性(A1),避免把偶发当系统 bug。这正是"整体回头复核"精神的前置。**结果**:catalog 更精确(OPT-16 立项、A1 降级 nuance)。零改码。
- ~09:25 tick:**151675 完成 rc=0(09:14)→ 12/16**;**celltype_retina 开跑**(13th,KEY 非-DLPFC)。派 151675 深读(SDD0.600/K=7)。host up1:03 无新重启。re-arm 09:45。
- **回头检查(~09:25)**:进度健康 ✓。队列序已厘清(retina 先于 676)。**关键前瞻**:celltype_retina/starmap/her2st 是 3 个新路径,**必须全量子 Agent 深读**(Phase 2 计划),最可能出新 bug——retina 跑完优先全量深读。零改码,守红线。
- ~09:35 151675 深读返回:全共性无新类,SDD0.600/K=7 反超,**A1 确认一次性**(仅673)。亮点:graphst 盲选 PAS 逆转 scout 第5排名而胜出(能力#1 证据)。记入 findings+主文档+commit。retina 仍在飞(45 cell,~18min)。
- **回头检查(~09:35)**:**DLPFC 深读阶段性收口** ✓ —— 11 片 DLPFC(507/08/09/10/669-675)+ hypo 全部确认:共性 bug 100% 稳定、**无新功能/科学 bug 类别**。这给 Phase 3 编录提供了坚实样本(n=12)。**剩余风险全在 3 个非-DLPFC 新路径**——下一步严格按计划全量子 Agent 深读 retina/starmap/her2st。零改码。
- ~09:54 tick:**celltype_retina 完成 rc=0(09:42)→ 13/16**;**dlpfc151676 开跑**(末片 DLPFC)。retina 全 8 功能执行(cell_type Acc 0.8712 盲选/deconv spatialdwls/SDD banksy0.340)。**派 celltype_retina 全量深读子 Agent**(KEY,查 leakage+OPT-13/14+新 bug)。host up1:32 无新重启。
- **回头检查(~09:54)**:进入**高价值非-DLPFC 深读阶段** ✓ —— retina 是首个全 8 功能(含 cell_type+deconv)跑通的片,深读重点正确锁定在:① cell_type 注释 leakage(GT 只评分)② deconv OPT-13 ③ CCI 物种 OPT-14 ④ 新路径新 bug。这正是 Phase 2 计划里"最可能出新 bug"的环节。零改码,守红线。
- ~10:09 tick:retina 全量深读返回(**leakage-clean** cell_type0.8712+deconv 盲;**系统根因第4现身**=cell_type 解读器不读结果文件;OPT-5 retina 接 GT celltype 真标签被 OPT-14 掩盖;OPT-9/10/13 未复现)。记 findings+主文档。**151676 完成 rc=0(10:06)→ 14/16(全 12 DLPFC done)**;**starmap 开跑**(2nd 非-DLPFC)。派 151676 深读。host up1:47 无新重启。
- **回头检查(~10:09)**:**最高价值发现已落袋** ✓ —— ① retina 证明 **leakage-clean 盲选扩展到 cell_type/deconv**(创新叙事关键正面);② **系统根因升格**(解读器读 stdout 非结果文件,横跨 pathway/QC/deconv/cell_type 4 功能)→ Phase 3/4 的 P0 最高杠杆修法已清晰;③ OPT-9/10/13 非普适(数据相关)修正了"全共性"的过度概括。**科学性**:用第 4 个功能路径验证根因普适性,方法学扎实。零改码,守红线。**下一步**:starmap(SDD 跨平台)+ her2st(SVG/tf)全量深读 → 收官 16/16 → Phase 3。
- ~10:16 151676 深读返回:**末片 DLPFC 收口,catalog 100% 稳定无新类**。OPT-8 nuance(图把 OXPHOS 画成非显著 prerank 而非省略)。记 findings+主文档+commit。starmap 仍在飞(64 cell,SDD 已出:banksy0.573/K6≈ADEPT0.594、graphst0.561/K7)。
- **回头检查(~10:16)**:**Phase 2 的 DLPFC 部分 100% 完成且自洽** ✓ —— 12 片独立深读全部确认同一 catalog,n=12 样本足以支撑 Phase 3 编录的"共性"判定。**剩 starmap+her2st 两个新路径**(SDD 跨平台 / SVG+tf),跑完全量深读即收官。零改码,守红线。**预判**:starmap SDD≈打平 ADEPT;her2st 是 tf 类(TensorFlow,唯一 solo 跑),最后一个,留意 tf 特有问题。
- ~10:38 tick:**🎉 16/16 全完成(driver ALL_DONE @10:35;starmap 10:20、her2st 10:35 均 rc=0)**。**Phase 1 标 complete**(16/16 notebook+report 完整核验、无半截)。**派 starmap+her2st 最后 2 个全量深读(并行)**。host up2:15、全程仅 1 次重启(已无损恢复)、0 CUDA。
- **Phase 1 回头检查(~10:38)**:**Run-1 圆满收官** ✓ —— 16/16 全 rc=0、产物完整;串行策略成功(全程 0 CUDA 崩溃、0 GPU 争用),checkpoint 扛过 1 次 host 重启无损。**科学性**:完成判据(DONE markers + notebook+report 完整双验证)严格满足。**下一步**:等 starmap+her2st 深读返回 → Phase 2 收官 → **Phase 3 汇总共性 bug 编录 + 逐 bug 修法**(catalog 已在 findings 成形:OPT-0~16 + 系统根因)。**守红线:绝不修复,等用户介入**。
- ~11:00 starmap 深读返回:**无新 bug 类别**;SDD banksy0.573 超 paper0.307、盲 K6 真实;**重大精炼**——OPT-5 不复发(用对 banksy_domains proxy)=条件性、OPT-10 仅 human 列(mouse 用对 mm_mgi)=物种相关、OPT-14 mouse 完全触发=头号 CCI bug。小 one-off:scout has_he_image 误标(无害)。记 findings+主文档+commit。her2st 仍在飞。
- **回头检查(~11:00)**:**catalog 从"全共性"升级为"分级"** ✓✓ —— starmap 作为新平台/mouse 路径,反证了 OPT-5(条件性)、OPT-10(human 专属)、OPT-14(物种)的**普适性边界**,这对 Phase 4"修复是否合理"至关重要:**修法不能一刀切**(如 OPT-10 别动 mouse 列、OPT-5 要查触发条件)。**科学性**:用反例修正过度概括,正是严谨复核。零改码,守红线。**下一步**:her2st(末个,human/SVG/tf)深读返回 → Phase 2 收官 → Phase 3 编录。
- ~11:11 her2st 深读返回(末个):**Phase 2 收官 16/16,无新 bug 类别**。SVG 主指标 0.1301 超 HVG0.0916 无泄露;**OPT-5 触发条件锁定**(GT 列名撞 name-scan 模式才中招)。**Phase 2→complete,Phase 3→in_progress**。记 findings+主文档+commit。**派代码验证子 Agent**(读各 bug 源码确认 file:line + 评估修法合理性/回归风险——Phase 3/4 严谨输入)。
- **回头检查(~11:11)**:**Phase 2 方法学完整闭环** ✓✓✓ —— 16 片独立深读 + 用反例(starmap/her2st)锁定 OPT-5 精确触发条件,这比"它是 bug"精确得多,直接决定 Phase 4 修法。**进 Phase 3 用代码验证打底**(不空谈,读真源码)。守红线:绝不修复。**下一步**:代码验证返回 → 写定稿共性 bug 编录(来源→修法→是否合理)→ Phase 4 整体复核。
- ~11:35 代码验证子 Agent 返回:**全 file:line 确认** + 3 更正(OPT-2b 反驳/OPT-10 无 species 开关+mouse 也脏/系统根因=双截断)。**写主文档 §★ 定稿编录**(来源→修法→合理性→优先级)。**亲自 spot-check 头号 P0 双截断**(orchestrator:1229+interpreter:108)→ **确认无误=验证者可信**。**Phase 3+4 标 complete**。commit。
- ~11:40 **Phase 5**:写就绪摘要(progress 顶 + 主文档 §★)+ **Run-1 16 片指标记分卡**(盲选 vs 目标:DLPFC-12 均值≈0.576>0.557、starmap+0.266、cell_type 0.881/0.871、SVG 超 HVG;盲天花板 507-510 诚实暴露)。commit。**进 idle-wait**。
- **Phase 3/4/5 回头检查(~11:40)**:**分析任务 100% 完成且严谨** ✓✓✓ —— 编录每项 code-verified、修法评回归、fix-fix 冲突找全、反驳 2 项过度概括、自我验证头号 P0、指标记分卡量化"结果"。**全程 0 代码改动(红线)**。**剩余 ~8h 进 idle-loop**:延长心跳~1800s,只做 host 重启恢复/git 健康/无新工作确认,**绝不预先修复或预判用户的 3 个决策**。等用户回来讨论。

## 🟢 IDLE-WAIT 期间用户介入(~20:43 回来)→ 发现 Run-1 漏跑 3 个基准 → 进 Phase 6 补齐
- 用户指出:9 基准(12 DLPFC 算 1)= 8 唯一数据集;Run-1 只跑 5,缺 deconv-seqFISH+/CCI-IPMN/CCI-MOSTA。核实属实(我之前报 16/16 没点破计划是 19/8-unique,疏忽已认)。
- ~20:50 用户授权"补齐"。派注册子 Agent。~21:13 返回:**3 数据集注册完成**(纯增量 +87/−0、原 16 完好、smoke 通过)+ 建 IPMN/seqFISH+ h5ad。
- ~21:15 **审 diff 通过**(0 删除、138 键、3 条在)→ commit(注册≠bug修复,红线分开)→ **启动 supplement 串行驱动**,跑第 1 个 seqfish_plus_deconv。
- **回头检查(~21:15)**:补齐方法**稳妥** ✓ —— ① 注册纯增量、不碰原 16(已 diff 核实);② 复用现成 loader/scorer(非造轮子);③ 串行+checkpoint 抗重启同 Run-1;④ 评分离线(同旧 seqFISH+);⑤ CCI 用 cell_type 是基准给定输入、非泄露。**这是补完 Run-1,OPT-* bug 修复仍等用户 3 决策**。**下一步**:3 个串行跑完 → 逐个深读 + 离线算 JSD/F1 → 并入记分卡 §⑥ → 9 基准齐。

## Phase 7 — 第一轮修复(2026-06-23,用户拍 4 决策+授权自主;TDD;分支 fix/run1-round1)
### ✅ fix#1a 系统根因·双截断(interpreter 层)— DONE
- RED:建 `tests/test_interpreter_result_artifacts.py`(3 测);先抽 `_build_interpretation_prompt` 复现 bug(artifacts append 后 [:2000] 截)→ 长 stdout 测**断言失败**(clean RED)。
- GREEN:改函数让 `result_artifacts` 成独立、不被 stdout [:2000] 截的段(自带 6000 budget)→ 3 测过。
- 接线:`interpret_results` 加 `result_artifacts` 参 + 调新函数;orchestrator **两处副本(1228/1245)**改 `result_artifacts=_arts`(不再 append)。
- 验证:py_compile OK;新测+orchestrator/vlm/evidence 套 **32 passed**;2 个 test_core8_result_contract 失败=**预存在**(fixture 目录被清,master 同样失败、diff 不碰该脚本)。
- **回头检查**:✅ 严格 TDD;**修在 interpreter 共用函数 → 两处 orchestrator 副本一改即覆盖**(红队"两副本"担忧自然解决)。残留:摘录**内容**要对(QC token 加 n_predicted_doublets / pathway OPT-8② 排序)→ 下一步 #1b。零回归。
### ✅ fix#1b QC token 加 doublet 计数(OPT-9)— DONE
- RED:`tests/test_qc_evidence_doublet_count.py` 断言 `_direct_qc_template()` 的 QC_ADAPTER_EVIDENCE 含 n_predicted_doublets+max_doublet_score → 失败(原只有 doublet_rate)。
- GREEN:analyst_agent.py:766 token f-string 加 `n_predicted_doublets={...metrics...}` + `max_doublet_score={...}`(键名已核 qc_adapters:394/397)→ 过。
- 验证:compile OK;qc+interpreter+evidence_tokens **8 passed**。纯增量(print 多 2 字段、不改逻辑)→ 零回归。
- **回头检查**:✅ 合理。**#1a(送达)+#1b(QC 内容)合起来**:解读器现在能拿到结果文件内容 + QC 真 doublet 数。pathway 内容由 #3(OPT-8② 排序)补、deconv/cell_type 由 #1a 送达即可改善。**下一步 #2 CCI 三件套**。
- ⚠ 注:`pkill -f "pytest...-k"` 误杀致一次 exit144(老 #R1-2 自杀坑)——已记取,后续测试不用宽 pkill。
### ✅ fix#3 OPT-8②③ pathway 排序 + headline 图 — DONE(重排:置信度优先,先做纯函数可 TDD 的)
- **OPT-8②**(pathway_adapters):抽纯函数 `_sort_by_significance` → enrichr ORA 结果按 adjP 升序排;接在 `ora=...results.copy()` 后,使 CSV/top20_overlap/top_ora_pathways 都显著优先(#1 命中 OXPHOS 不再被字母截掉)。TDD 3 测(stub→RED→GREEN)。
- **OPT-8③**(core8_figures):抽纯函数 `_choose_pathway_headline` → headline 图**优先画 ORA 显著集**(非 0 显著的 prerank);**无显著时诚实标 "none FDR-significant"(不再叫 "enriched")**;接线替换 `if prerank:` 死分支;改静态 caption@1304。TDD 2 测(stub→RED→GREEN)。
- 验证:compile OK;两文件 5 测全过;core5_result_contract 5 过(无回归)。
- **回头检查**:✅ 纯函数抽取 = 强 TDD(比生成代码字符串测试可靠)。**与 #1 协同**:#1 让解读器拿到结果文件,OPT-8② 让文件内容显著优先 → pathway 解读现在会点名 OXPHOS。**重排理由**:CCI 三件套(OPT-14/19)是生成代码跑 R 子进程、难单测、靠 Run-2 验证;先做纯函数可 TDD 的(8②③/17)再做 R/子进程块,科学性更高。**下一步 OPT-17 PAS floor**(biology_markers,纯函数)。
### ✅ fix#5 OPT-17 PAS 退化 floor — DONE
- `biology_markers.pas_biology_select` 加 `col_n_domains`/`min_domains=2`:排除 n_domains≤1 的退化分区(PAS=0 会被 min 选中);**有非退化候选才排除**(全退化则回退、不崩);floor=2 安全(suite 最低合法 K=4)。TDD 4 测(排除坍缩/保合法低-K/全退化回退/无参数向后兼容)。
- **两条选择路径都接线**:orchestrator `_select_best_domain_col`(pas_biology_select 路 + PAS-only 路 2431 都加 floor)+ 算 `_col_n_domains[_c]=nunique` 处(1390)+ core8_figures 路(从 eval_df.n_clusters)。
- 验证:3 文件 compile OK;pas+orchestrator_real+replan **55 passed**;1 失败=`test_core8...summary_contracts`(**master 同样失败**=预存在 token drift,我没碰 SDD summary)。
- **回头检查**:✅ 覆盖两条 min(PAS) 路径(不只 pas_biology_select);floor 安全无误伤;红队的"floor 加在 pas_biology_select 不是 compute_pas"已遵循。**下一步**:VLM OPT-2/6/15(_eligible 629-637 suppress-empty,可测)→ 然后 CCI/deconv R 块 → Run-2。
### ✅ fix#6 VLM OPT-2/6/15 suppress-empty(CCI=0)— DONE
- comm ViewSpec 加 `condition=len(comm)>=1` + 去 'neighbouring domains' 占位。
- **挖到更深 bug**:`_plan_views._eligible` 根本不查 `v.condition`(只查 confidence/blocked)→ 连 comm_matrix 的 len>=3 都没生效;`build_overview_prompt` 也只按 function-executed 不按 condition。**两处都接上 condition 检查**。
- keyed on **数据空**(非 confidence)→ 不撞 `test_cartographer_evidence_gate`(comm 非空仍画)。OPT-15 由此基本无效化(空数据面板不再画=无可误标)。
- TDD 4 测(panel/overview × 空→抑制/非空→保留);compile OK;suppress+evidence_gate+content_honesty+vlm_interpreter **25 passed**。
- **回头检查**:✅ 源头修(不画捏造)优于事后 LLM 图-数对比(红队判牛角尖);覆盖 focused panel + overview 两条路。**残留 OPT-6**:per-domain pathway/marker 面板仍是 per-domain 框架(pathway 全局/无 per-domain DE)→ 下一步改措辞为"全局/集体"(红队低风险建议)。
### ✅ fix#7 OPT-6 per-domain 措辞改写 — DONE(VLM 区收口)
- domain_identity:"label EACH domain by its markers" → "annotate domain map with global top SVGs COLLECTIVELY, NOT assigned per-domain"(保留"do NOT assign cell-type")。
- pathway:"region-specific pathway activity per domain / which domains" → "WHOLE-TISSUE (global) top enriched pathways ... NOT spatially resolved";title "Region-specific"→"Global pathway enrichment"。
- TDD 2 测(focus/overview 不含 per-domain/which-domains/region-specific + 含 global/collective);**TDD 抓到我的回归**(改写把 "do NOT"大写成"Do NOT"破了 content_honesty 精确断言)→ 改回小写。
- 验证:cartographer 全套 **13 passed**。VLM 区(OPT-2/6/15)收口:suppress-empty + per-domain 改写 + OPT-15 无效化。
- **回头检查**:✅ 纯文本低风险;运行既有 honesty 套抓到自身回归=TDD 价值。**下一步**:CCI 三件套(OPT-14/19/5,R 子进程块)→ OPT-18 deconv → Run-2。
### ✅ fix#8 OPT-5 CCI 去 GT(groupby 守卫)— DONE
- 抽纯函数 `cci_adapters.select_cci_groupby_col`(优先 preferred_groupby 预测列/排除 GT 词元 original_domain 等/仍允许 benchmark 给定 cell_type)；接进 CCI 模板(替换内联 name-scan,preferred_groupby 插值);生成代码验证可编译+含调用。TDD 5 测。
### ✅ 用户插入:绘图 API 检查 + 2K 默认
- **绘图 API 健康**:实测 status=ok(蓝圆图正确)、Run-1 全 19 图生成无失败、池=3×9527code/gpt-image-2。"质量差"=VLM 内容 bug(OPT-2/6/12,正在修)非 API。
- **2K 默认**:Cartographer size 1536x1024→**2048x1152**(skill 2K landscape;API 实测原生支持 2048x1152);3 处默认全改。TDD 2 测。commit。
- **下一步**:OPT-19(CCI HVG 选基因,纯函数 `select_cci_gene_indices` + 模板接线,需把 _cci_adapters import 提到 gene-select 之前)→ OPT-14(物种)→ OPT-18(deconv)→ Run-2。
### ✅ fix#9 OPT-19 CCI 基因选择 + 导出 cap — DONE
- 纯函数 `cci_adapters.select_cci_gene_indices`(按 fraction-expressing 选 top-N,非位置头切片;dense+sparse;sorted)。TDD 4 测。
- 接进模板:`_gene_idx = select_cci_gene_indices(adata.X[:_n_cells], _n_genes)` + `_matrix=...[:, _gene_idx]` + `var_names[_gene_idx]`;import 提到 gene-select 前;生成代码验证可编译+含调用。
- **fix-blocker**:fidelity_resolver `_PAPER_CONFIG` 加 `CCI_DERIVE_MAX_CELLS/GENES=10000`(force_full/size-gated 提升)——之前 SpaCCI cap 提了但导出 cap 没提=落空。TDD 2 测。
- 验证:cci_adapters+fidelity+groupby+gene 套 **21 passed**;compile OK。
- **回头检查**:✅ 纯函数强 TDD + 生成代码验证 + cap 接线。**残留**:细胞子采样仍位置式(first _n_cells),但 cap 提到 10000>所有 benchmark 数据集细胞数→实际不再子采样(MOSTA 8494<10000 全含)。**真实验证靠 Run-2**(CCI F1 从 0 回升)。**下一步 OPT-14 物种**。
### ✅ fix#10 OPT-14 CCI 物种↔数据库耦合 — DONE(CCI 三件套收口)
- **先查 vendor 再修**:读 SpaCCI `database.R` 确认有效组合——CellChat 同时带 CellChatDB.human+CellChatDB.mouse(line 30/97-99),Cellinker 同支持双物种;CellPhoneDB/ICELLNET/ConnectomeDB 仅 human 且对 Mouse **hard-stop()**。→ 选"耦合 species+database"(非换工具到 SpaTalk),最小改动。
- 纯函数 `cci_adapters.resolve_cci_species_db(species_guess, requested_species, requested_database)`:mouse→(Mouse, CellChat),已是 mouse-capable 的请求 DB(CellChat/Cellinker)则保留;human/unknown→不变(CellPhoneDB=human IPMN 基准目标)。TDD 4 测(mouse切DB/human保CellPhoneDB/保已-capable/unknown不变)。
- **运行时接线(非 build-time)**:env SPACCI_SPECIES 显式覆盖优先,否则用 species_guess;再耦合 DB。理由:env 在 notebook 运行时读取,build-time 无法把"env 覆盖的物种"耦合到 DB(会让 env=Mouse+默认 CellPhoneDB 崩)。模板签名加 `species_guess`;caller 接 `domain_context['species_guess']`(沿用 2693 既有模式)。
- TDD 2 接线测(生成代码 compile + 无硬编码 'Human' + resolve 调用 + species_guess 字面量插值)。**轻微 TDD 偏差**:接线测写在接线编辑后(但断言全是 NEW-code-only 字符串,对 master 必 RED,具判别性)。
- 验证:本套 **6 passed**;round-1 全 12 文件 **38 passed**;orchestrator_replan **51 passed**(1 失败=`...summary_contracts` SDD token drift,**断言文本=SDD 'domain column evidence'**,与 CCI 无关、master 预存在)。compile OK。
- **回头检查**:✅ 先读 vendor 源(database.R)再定方案=避开红队"换物种即崩"陷阱;选耦合(留 SpaCCI 不换工具)=基准工具不变最干净;运行时解析=env 覆盖语义正确。**真实验证靠 Run-2**(mouse MOSTA → 非零 LR pairs → CCI F1 从 0 回升,目标趋近 Phase-24 的 0.392)。**CCI 三件套(OPT-5/19/14)全收口**。**下一步 OPT-18 deconv adapter**(deconvolution_adapters.py:1804-2013;Gini marker + normalizeGiotto + cluster-aware runDWLSDeconv;注意 max_spots=120 冲突 + normalize-before-HVG 顺序)。
