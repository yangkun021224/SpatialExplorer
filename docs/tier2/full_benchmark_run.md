# 全量基准运行 — 最终策略 / 过程 / 结果(迭代式)

> **本文件 = 全量运行的唯一活文档**(策略 + 每轮过程 + output 结果)。
> 状态:**Run-1 完成 16/16 + 全量深读完毕(2026-06-22)。共性 bug 编录定稿见下 §★。待用户介入讨论后开始第一轮修复。**

---

## ★★ Phase 3/4 定稿 —— 共性 bug 编录 + 逐 bug 修法 + 整体复核(2026-06-22,代码已验证 file:line)

> Run-1 全 16/16 跑通 + 逐片全量深读(12 DLPFC + hypo + retina + starmap + her2st)。**前 16 片无新功能/科学 bug 类别;但补齐的 seqFISH+(deconv 主基准)暴露了 2 个全新 bug(OPT-17 PAS 奖励坍缩、OPT-18 deconv adapter 保真度)——见下表。** 下表每项**已读真源码确认 file:line + 评估修法合理性/回归风险**。**红线:未修任何代码,等用户确认。**

### ① 头号修复(最高杠杆)= 系统根因:解读器拿不到结果文件(双截断顺序 bug)
**机制(已验证)**:`orchestrator.py:1228-1235` 把解读输入建为 `_inp = sr.findings[-2000:]`(stdout **尾** 2000)再 **append** 结果文件摘录;`interpreter_agent.py:108` 只留 `code_output[:2000]`(**头** 2000)。→ stdout≥2000 时 **append 的结果文件摘录被头切删掉**,解读器只剩被截断的 evidence-token。**⚠ 有两处同样的 tail-then-append 副本:`orchestrator.py:1228-1235` 和 `1245-1252` —— 必须两处都修**(否则不完整)。
**一处根因、四处受益**:pathway(OPT-8② 丢 #1 命中)、QC(OPT-9 漏真 doublet 数)、deconv(OPT-13)、cell_type(谎称无法命名标签)。
**修法**:① 各 adapter 打印自己的 JSON 结果路径 + QC token 立即加 `n_predicted_doublets`;② 结果文件摘录改 **prepend / 独立不截断字段**(别被 `[:2000]` 头切删);③ 保留 stdout-token 作 fallback(无 contract 文件的步骤)。**回归**:集中在 QC + `*_FALLBACK`/非 adapter 步 → 需 fallback 兜底。**P0、SOUND-needs-care。**

### ② 共性 bug 编录(代码已验证)
| ID | 现象 | 验证来源(file:line) | 普适性 | 修法 | 合理性/回归 | 优先级 |
|---|---|---|---|---|---|---|
| **OPT-2/6** | VLM 捏造 CCI 箭头 + per-domain 通路/marker 面板(真 CCI=0、通路仅全局) | **症状**在 `core8_visualization.py:158`(communication 面板无 condition);**⚠ 红队纠错:真正修复点=F2 证据闸门 `_eligible()` @629-637**(现按 confidence/blocked 判、非 `len(comm)`);157-166 是已含"don't invent"的提示词文本、改那里没用。注:`comm_matrix` 面板@168 **已有** `condition len>=3`@169(修法模板就在隔壁) | **100%** | 确定性 **suppress-empty**:在 **`_eligible` 629-637(或 `_collect_findings`:90)** gate on `len(comm)>0` + **DATA CONTRACT** 只喂真值;per-domain 喂真 `domain_marker_heatmap` 或改"集体标注" | SOUND(面板独立 PNG、布局不固定);**suppress 必须 key on 数据空、非 confidence**(否则撞 `test_cartographer_evidence_gate.py`);**编辑点≠症状点** | **P0** |
| **OPT-15** | 一致性闸门给捏造面板标 `consistent:true`/`null` | `core8_visualization.py:373-391`(默认 True、空也 True)、仅 `refine=True` 跑(只 overview) | **100%** | 确定性守卫:**面板被画但其 findings 切片为空 → 判 inconsistent**;对所有面板生效 | SOUND;源头(OPT-2/6)修好后此为兜底 | **P1** |
| ⚠ **prompt-author Agent**(用户提案) | 用 Agent 读推理文字写更精确 prompt | —(设计提案) | — | **代码验证判:高回归风险、低 ROI**(加非确定性 + 又走 flaky 网关 + 废 prompt 单测);**DATA CONTRACT 可确定性达成同目标** | **建议缓做/跳过**,改用确定性方案;**需用户拍板** | 待议 |
| **OPT-5** | CCI 用 GT 标签列(非预测列) | `analyst_agent.py:1106-1114`(name-scan);**preferred_groupby 传入@1016 却被 native 路径无视**,只用于 proxy@1403 | **条件性**(GT 列名撞 "celltype"/"*_domain":DLPFC/retina 中、starmap/her2st `label` 不中) | 把 `latest_celltype_col` 接进 1106-1114;**fallback 不能是 GT name-scan**——守卫**只认 GT 词元**(ground_truth/_gt/annotation/original_domain)。**⚠ 不能直接复用 @946 的 `_FORBIDDEN_GROUPBY`(它含 `'cell_type'`,会拒掉合法的预测列 cell_type=CCI 该用的)** | SOUND-needs-care(LOW-MED 回归;非-GT fallback + 别禁 cell_type) | **P0** |
| **OPT-14** | CCI SpaCCI species 默认 'Human' → mouse 0 LR 对(**MOSTA 代码坐实=机制 b**:scout species_guess="mouse" 对、但**没穿到 SpaCCI**) | `analyst_agent.py:1203`(`getenv('..SPACCI_SPECIES','Human')` env 从不设);模板签名 1015-1018 无 species 参、call site 596-599 有 species_guess 却不转发 | **物种**(mouse retina/starmap/MOSTA 致命、human 碰巧对) | **⚠ 红队纠错:不能只切 species**——SpaCCI 的 `vendor/…/SpaCCI-main/R/database.R:34-35` 对 `species=Mouse & database=CellPhoneDB` 是 hard-`stop()`(CellPhoneDB 只有 human 库)→ 单切 species 会**崩溃**不是修。**正确=耦合切 species+database(→CellChat 有 mouse)或把 mouse 路由到 SpaTalk(自带 mouse lrpairs、已有 'auto' @cci_adapters.py:1297-1306)** | **❌ 原评"SOUND 低风险"错误 → 改 needs-care/中风险**(GRN 类比破:GRN 的 mm_mgi 是 drop-in、SpaCCI mouse 库在另一后端) | **P0** |
| **OPT-8①②③** | ①NES 符号(负当 enriched)②字母截断丢 #1 ORA 命中(OXPHOS)③headline 图画 prerank(0 显著)非 ORA | ②`pathway_adapters.py:203,239`(head 无 sort)③`core8_figures.py:323`(`if prerank:` 仅看文件存在) | ②③**100%**;影响取决有无显著项被藏(DLPFC 重/starmap 无害) | ②按 "Adjusted P-value" 排序(列@216 已存)③gate on `n_ora_sig>0` 画 ORA 显著集;**②③合并一次改** | SOUND;**needs-care:静态 caption@1256 会 stale → 同步改**(否则新 figure↔text 不符) | **P1** |
| **OPT-13** | deconv 成功却被当失败/"insufficient output" | 同系统根因(解读器读不到 proportions/RMSE/JSD) | 条件性(retina 本片正确报成功) | 同系统根因①(让 deconv 解读读结果文件) | 随系统根因一起修 | **P1**(并入①) |
| **OPT-9** | QC doublet 文本读 top-12 漏真 True 数/max | token@766 不打印 `n_predicted_doublets`;真值在 `qc_scrublet_doublets.v1.json` | 条件性/高频 | 同系统根因①(QC token 加 n_predicted_doublets + 读 JSON) | 随系统根因一起修 | **P1**(并入①) |
| **OPT-10** | GRN "TF" 是 非-TF(ENO1/PKM/RPL6/SOD1/UBB/YWHAZ…) | `hs_hgnc_tfs.txt` 含 junk;**更正:mouse 列也污染**;**无 species 开关**,5 adapter 全默认 human(grn_adapters:1104…),mouse 仅静默 fallback(:156-158) | **物种**(human 污染显;mouse 碰巧 fallback 用对但列本身也脏) | **外科式删 junk 行(human+mouse 一起)**;**别整体换 Lambert2018**(动全 GRN 输出+破 fallback);加 provenance 头 | 删行 SOUND 低风险;**"别动 mouse"会留张力**(mouse fallback 仍引 4/6 junk)→ 须一起清 | **P2** |
| **OPT-16** | 化妆:manifest 标题贴错面板 / metric-bars target-line 串字 / paper-target 跨文件不一致(0.530vs0.55)/ her2st→"visium" 别名(`platform_aliases.py:8`,有意) | 多处 | 多片化妆 | 修 title→file 映射 / 标注挪位 / target 单一来源 | 便宜低风险 | **P3** |
| **OPT-0** | K 来自 GT(SDD K=输入;SVG metric K 仅评分) | orchestrator:839-852(tagged+盲 fallback);core8_figures:817(不写回 obs) | 100% | **不修**——披露的 benchmark 惯例、非泄露;保留 provenance tag | 删了反而破协议 | **不修** |
| 🔴 **OPT-17(NEW,补齐 seqFISH+ 暴露)** | **盲 PAS 选择器奖励退化坍缩** —— graphst 把 71 spots 全坍成 1 域,**PAS=0 对 1-域是数学最优**→盲选选了坍缩、headline 标 "high"、prose 幻觉 "layered tissue" | 选择器 **`biology_markers.py:161 pas_biology_select`(`best_pas=min(...)` 会挑中 PAS=0 坍缩)** + `result_arbitration.py`(`compute_pas` 数学已自证 1 域→PAS=0) | 条件性(需某工具坍缩才触发;DLPFC/starmap 上 graphst 没坍→**没污染 headline SDD 基准**) | **在选择器**对平凡分区(n_domains≤1 硬罚、=2 旗标)加 floor;**改 `pas_biology_select` 不改 `compute_pas`** | needs-care(改盲信号、须单测护栏防误伤合法低-K=4) | **P1(能力#1 验证漏洞)** |
| 🟠 **OPT-18(NEW,补齐 seqFISH+ 暴露)** | **deconv `giotto_dwls_direct` 偏离正版 SpatialDWLS** → 比例过度平滑、JSD 0.156 vs 0.064(2.4×) | `deconvolution_adapters.py:1804-2013`、`_select_hvg:636-649` | 影响所有 deconv(质量 gap) | 补 3 处:① Gini marker(非全 HVG)② normalizeGiotto(非 raw)③ cluster-aware runDWLSDeconv(非 per-spot 直算) | needs-care(改 deconv 主路;argmax 已 98.6% 对,只是锐度);**非 bounded-smoke**(run 是 FULL) | **P1(deconv 基准质量)** |
| 🔴 **OPT-19(NEW,补齐 IPMN 暴露,代码验证)** | **CCI 导出位置子采样饿死 LR 库** → `adata.X[:500,:2000]`+`var_names[:2000]`(CellRanger chr1 顺序、非 HVG)→ 只剩 3 LR 对 → 12 candidate → 0 significant → **F1=0 vs 0.82** | `analyst_agent.py:1084-1093`(`_max_cells=500/_max_genes=2000` 位置切片) | **打死整个 CCI human 基准**(IPMN F1=0;her2st 同款 candidates=0) | ① 基因子集改 HVG/marker 或**与 SpaCCI LR 库基因取并集**;② 把 `CCI_DERIVE_MAX_CELLS/GENES` 注册进 force_full/--benchmark 提升 | 可修且能恢复(典型 LR 基因 MIF/CD74/TGFBR 在 index 2000 后但过 10% 滤);**fix-blocker=OPT-15 类**(force_full 提了 SpaCCI cap 却没提 DERIVE cap→落空) | **P0(CCI 基准失效根因)** |

> **⚠ 重要更新**:前 16 片(12 DLPFC+hypo+retina+starmap+her2st)**确实无新功能 bug 类别**;但**补齐的 seqFISH+(deconv 主基准)一次暴露 2 个全新 bug(OPT-17/18)** —— 印证"补齐这 3 个被漏数据集"的价值。OPT-17 最重(击中盲选能力本身),但**未污染已发布的 SDD 基准数**(那些数据上 graphst 没坍缩)。

### ②.5 🔴 红队独立复核纠错(2026-06-23,对抗式审计本 catalog 的修法)
> 红队结论:**bug 全是真的(引用 file:line 全确认、SVG>HVG 经实测站得住、OPT-17/19 行号精确),但 catalog 的几条修法不成立/不完整,开修前必须先改:**
1. **OPT-14 修法原错(已在上表改)**:单切 species 会让 SpaCCI 崩溃(CellPhoneDB 无 mouse 库、`database.R:34-35` hard-stop)→ 必须**耦合 species+database 或路由 SpaTalk**;原"SOUND 低风险"→ needs-care。
2. **OPT-2/6 编辑点原错(已在上表改)**:真正闸门在 `_eligible()` 629-637,不是 157-166 提示词文本。
3. **OPT-18 未标的 fix-fix 冲突**:cluster-aware `runDWLSDeconv` 需足量预聚类 spot,但 deconv `max_spots=120`(`deconvolution_adapters.py:1910/~2397`)→ 太少 → R `stop()` 触发 → "JSD 偏高"变"硬崩溃";且 normalizeGiotto 必须排在 `_select_hvg` 之前(HVG 要在归一化后选)。
4. **OPT-5 未标的地雷**:现有 `_FORBIDDEN_GROUPBY`@946 **含 `'cell_type'`** → 若直接复用做 CCI fallback 守卫,会**拒掉合法的预测列 cell_type**(正是 CCI 该用的)→ 守卫须只认 GT 词元(ground_truth/_gt/annotation/original_domain),**别禁 cell_type**。
5. **系统根因有两处副本**:`orchestrator.py:1228-1233` **和 `1245-1249`** 都是 tail-then-append → 只修一处不完整。
6. **B1 显式立项(候选 vs 显著 混淆)**:IPMN 报告把 `n_candidate=12` 读成"12 significant"(真 0 显著)——是 CCI 解读器**把候选数当显著数**的明确错,值得单列(不只归 OPT-2/6)。
7. **B2 归因纠正**:MOSTA=0 **OPT-14 单独已充分**(mouse 基因永不匹配 Human 库,与子采样无关;IPMN 同 500×2000 却有 12 候选=证 OPT-19 单独不致零)→ 别把 MOSTA 说成"OPT-19 叠加致零";**只修 OPT-19 不修 OPT-14,MOSTA 仍 0**。
8. **A4 软化(我又 overstate 了)**:MOSTA "SVG 300.0" **不是瞎编**——是 `-log10(pval)` 下溢封顶(且是 rank1-6 非 9-12),基因真实 → 属**显示封顶/列混淆**的化妆项,非数据造假。
- **usability**:§★(本节)是**唯一定稿**;**第 ~99 行以下的增量日志全部作废**(旧 OPT 行号/优先级与此处冲突,以 §★ 为准)。

### ②.6 🔴 第二红队(独立第二意见)补充(2026-06-23)
> 第一红队抓修法错,第二红队抓**"§②.5 的纠错是注释、没落进行"**(我已据此真改了行:OPT-5 行守卫、§① 第二副本 1245-1252、SVG 记分卡行 86/90),并新增:
1. **🆕 OPT-20(新 bug,pathway 跨物种 GMT)**:mouse 数据(mosta/starmap,4/4)跑 **human `h.all.v7.0.symbols.gmt`**(无 mouse Hallmark),靠 `gene_symbol_transform:uppercase` 粗暴大写映射(丢真 ortholog),**且该 caveat 在 result JSON 里有、却被 analysis_report 丢掉(0 次提及)**。**⚠ 纠正我自己**:§⑥-补 note2 夸"pathway 有 uppercase 回退→都对"是**错的**——它是**有损 hack、不是 GRN mm_mgi 那种干净物种切换**。修=配 mouse GMT(或 ortholog 映射)+ 报告必须保留物种 caveat。**P2**。
2. **🆕 QC 从不算线粒体 `pct_counts_mt`(7/7)**:核心 scanpy QC 指标普遍缺失。缺失-特性、低危。**P3**。
3. **OPT-4 应入册(与 OPT-0 同类、披露)**:`result_arbitration._sort_key/_arbitration_score` 在有 GT 时用 GT `ari/nmi` 作主排序键——和 OPT-0 一样是"披露的 benchmark 惯例",§② 漏列,补记(**不修**,但完整性要列)。
4. **OPT-17 修复点要钉准**:不是改 `compute_pas`,而是**选择器 `biology_markers.py:161 pas_biology_select`(`best_pas = min(...)` 会挑中 PAS=0 坍缩)** + `result_arbitration.py`;floor/惩罚加在选择器。
5. **OPT-8 范围**:字母截断在**结果 JSON 契约本身**(`top_ora_pathways`/`top20_overlap`),故报告 **7/7 都没点名显著通路**(比"仅图"更广)。
6. citation 簿记:OPT-18 范围应为 R builder 1804-1902 + Python 1905-2031(`giotto_dwls_direct` 是 @1888 的 mode 字符串),实质三claim全确认;`deconvolution` 在 --benchmark 下确是 FULL(DECONV_MAX_SPOTS→100k/GENES→5000),**坐实 OPT-18 非 bounded-smoke**(smoke 标签属 QC/pathway)。
> **第二红队裁决**:bug claim 全可信、无捏造;开修前要做的 4 件(OPT-5 行守卫✅已改 / §① 第二副本✅已改 / 补 OPT-20+QC-MT% / 清 SVG 超-HVG 话术✅已改)——**现已全部落进文档**。

### ③ 整体复核(Phase 4):反驳 / fix-fix 冲突 / 顺序
- **⚠ 反驳 1**:**OPT-2b(L215 tissue clause)不成立** —— `_tissue_clause:215-221` 未知返 ""、已知钉死真组织+防改名,是**安全网非捏造源**。→ **VLM 形态错(圆团)来自 image2 自身生成,非 prompt**;形态修须"喂真域图作参考底图"(动 image2 输入,**用户画风可能受影响,需权衡**),改 prompt 文字无效。
- **⚠ 反驳 2**:OPT-10 "human/mouse 干净分离"不成立 —— 无 species 开关、mouse 列也脏、mouse 靠 fallback 碰巧用对。
- **fix-fix(基本协同)**:OPT-8②+③ **必须一起**(同一 adjP 排序 + caption);OPT-5 与系统根因不冲突(数据接线 vs 结果读取);**OPT-2/6 suppress-empty 必须 key on 数据空、非 confidence/route**(唯一真雷,否则撞 `test_cartographer_evidence_gate.py`);OPT-10 human-only 因 mouse fallback 不彻底(须一起清)。
- **无纯钻牛角尖项**;**唯一别碰 = OPT-0**(有意)。

### ④ 建议第一轮修复顺序(待用户确认后才动手;**已纳入补齐新挖的 OPT-17/18/19**)
1. **系统根因①(P0,最高杠杆)** —— 一改修好 pathway/QC/deconv/cell_type 解读层(OPT-8②数据侧、OPT-9、OPT-13)。先做、单测护栏。
2. **CCI 三件套(P0,一起修 CCI)** —— **OPT-14**(物种,仿 GRN `_resolve_tf_names` 回退)+ **OPT-19**(导出改 HVG/与 LR 库基因取并集、把 `CCI_DERIVE` cap 注册进 force_full)+ **OPT-5**(去 GT 泄露,非-GT fallback 守卫)。**CCI 现被 OPT-14+19 双杀,必须一起修**才能让 CCI 基准回升。
3. **OPT-8②+③(P1,合并)** —— ORA 排序 + headline 画 ORA + 同步 caption。
4. **OPT-18(P1)** —— deconv adapter 补 Gini marker + normalizeGiotto + cluster-aware DWLS(对齐正版 SpatialDWLS);需 R/Giotto 改动,回归面较大、单独验证。
5. **OPT-17(P1,改盲信号需谨慎)** —— PAS 对平凡分区(n_domains≤1 硬罚、=2 旗标)加 floor,选择器跳过退化解;**单测护栏防误伤合法低-K**。
6. **OPT-2/6 + OPT-15(P0/P1 确定性部分)** —— suppress-empty(key on 数据空)+ DATA CONTRACT + 一致性守卫;**prompt-author Agent 缓议**。
7. **OPT-10 + OPT-20(P2,物种资源)** —— OPT-10:human+mouse 一起外科删 junk + provenance;**OPT-20:pathway 配 mouse GMT/ortholog 映射 + 报告保留物种 caveat**。
8. **OPT-16 + QC-MT%(P3)** —— 化妆顺手(scout `has_he_image` 误标、显示封顶)+ QC 补 `pct_counts_mt`。OPT-4(GT 排序)同 OPT-0 **不修**、仅入册披露。
→ 修完跑 **Run-2 验证**(问题消失?无回归?指标不降?**SVG 口径按已发表 HVG 重算、别再 overstate**)。

### ⑤-DECIDED 用户拍板结果(2026-06-23)
1. **VLM 修法 → 确定性方案优先**(DATA CONTRACT + suppress-empty + 守卫;prompt-author Agent 暂缓作可选增强)。
2. **物种资源 → 外科式清理**(human+mouse TF 表一起删 junk + provenance;pathway 配 mouse GMT/ortholog;**不**换 Lambert2018)。
3. **VLM 形态 → 文字几何 + 保画风**(prompt 文字描述真实几何;**不**喂参考底图,保留 image2 艺术画风)。
4. **第一轮范围 → P0+P1 核心一起**(系统根因 + CCI 三件套 + pathway OPT-8 + VLM 确定性 + OPT-17/18)→ Run-2 验证;P2/P3(OPT-10/20/16/QC-MT%)留后。
*(CCI 物种工具路径由我定:mouse 走 SpaTalk 'auto' 或耦合 CellChat,不强切 CellPhoneDB。)*

### ⑤ (原)需用户拍板的 3 个决策(已被 ⑤-DECIDED 取代)
1. **prompt-author Agent vs 确定性 DATA CONTRACT**:验证判 authoring agent 高回归/低 ROI;建议先上确定性方案、agent 作可选增强。
2. **OPT-10**:human+mouse 一起外科删 junk(推荐)vs 换 Lambert2018(风险大)。
3. **VLM 形态**:是否接受"喂真域图作参考底图"修圆团形态(可能影响你喜欢的画风)。

### ⑥ Run-1 指标记分卡(盲选值 vs 同协议目标;全 16 片,从 `benchmark_metrics` 抽)
| 片 | SDD ARI(盲选 vs 目标) | SVG 下游 ARI | cell_type/deconv | 备注 |
|---|---|---|---|---|
| dlpfc151507 | 0.476 vs 0.550 (Δ−0.074) | 0.471 | — | 盲选 graphst<oracle stagate0.52(盲选天花板代价) |
| dlpfc151508 | 0.497 vs 0.550 (Δ−0.053) | 0.424 | — | 同上 |
| dlpfc151509 | 0.470 vs 0.550 (Δ−0.080) | 0.450 | — | 同上 |
| dlpfc151510 | 0.482 vs 0.550 (Δ−0.068) | 0.433 | — | 同上 |
| dlpfc151669 | **0.683** vs 0.550 (Δ+0.133) | 0.360 | — | Br5595 K5 |
| dlpfc151670 | 0.586 vs 0.550 (Δ+0.036) | 0.392 | — | |
| dlpfc151671 | 0.643 vs 0.550 (Δ+0.093) | 0.470 | — | |
| dlpfc151672 | 0.647 vs 0.550 (Δ+0.097) | 0.578 | — | |
| dlpfc151673 | 0.648 vs 0.550 (Δ+0.098) | 0.489 | — | Br8100 K7 |
| dlpfc151674 | 0.602 vs 0.550 (Δ+0.052) | 0.423 | — | |
| dlpfc151675 | 0.600 vs 0.550 (Δ+0.050) | 0.449 | — | graphst 盲选逆转 scout 第5 |
| dlpfc151676 | 0.573 vs 0.550 (Δ+0.023) | 0.423 | — | |
| **DLPFC-12 均值** | **≈0.576 vs GraphST 0.557 → 打平/略高 ✅** | 本管线协议下>HVG(**非已发表口径**,见上 SVG 纠错) | — | 507-510 个体低 0.55(盲天花板),但 12 片均值反超 |
| celltype_hypo | 0.090(MERFISH 非 SDD 基准) | 0.625 | **cell_type 0.881** vs STAMapper 0.863 ✅ | 全 8 功能 |
| celltype_retina | 0.340(MERFISH) | 0.788 | **cell_type 0.871**(近 DV1 中位 0.90)| leakage-clean 盲选 |
| starmap | **0.573 vs 0.307 (Δ+0.266) ✅** | 0.477 | — | 超 paper STAGATE 大幅 |
| her2st | 0.179(肿瘤难,诚实低) | **0.130**(本协议>HVG0.092;**已发表口径 marginal vs HVG0.122**) | — | tf 路径干净 |

**记分卡结论**:SDD DLPFC-12 均值打平/略高 GraphST、starmap 大幅超 paper;cell_type 双片打平/反超且无泄露;**SVG ⚠ 见下"自我纠错"**。**指标真实有效**——共性 bug 均在报告/VLM/解读层与非基准功能(CCI/GRN),**不污染 SDD/cell_type 这些有对手的基准数**(CCI 例外,被 OPT-14 物种破坏)。**盲选天花板诚实暴露**(507-510 个体低于目标)——正是能力#3 校准要讲的"知道自己何时不是最优"。

> **⚠ SVG vs HVG 口径(2026-06-23,经自查 + 红队实测两轮校准)——既别 overstate、也别 overcorrect**:
> - **红队实测**(重跑 `compute_svg_downstream_metric` @dlpfc151507):SVG=**0.4715**、HVG=**0.3813**、beats_hvg=True,**两臂同协议**(Banksy λ=0.2 + K-tuned Leiden、同 2000 基因、同归一化)→ **在 run 自己的"空间感知对称协议"下,SVG 确实 > HVG,是公平可复现的内部结果**(我先前自查"baseline=None 不可信"是**过度纠正**:JSON 字段虽空、但指标可复算且成立)。
> - **但 ≠ 已发表 benchmark 级的超越**:run 的协议(Banksy+K-tuned)**不同于** GB2025 标准协议;在**已发表**口径里 **HVG 0.4163 反超 SPARK-X 0.406(DLPFC)= not super**、her2st 0.130 vs HVG 0.122 = marginal。
> - **→ 正确口径**:"**在本管线的空间感知协议下 SVG>HVG(已实测)**,但**不声称在已发表标准协议下超 HVG**"。当作内部协议结果报,**别当 SOTA-beat-HVG 卖点**。`benchmark_metrics` 应补记 `hvg_baseline` 值(现为 None)以便审计。

#### ⑥-补 补齐 3 个基准(seqFISH+/IPMN/MOSTA,Phase 6,SUPPLEMENT ALL_DONE @22:27)
| 基准 | 指标 | 盲选值 vs 目标 | 判定 | 根因(全可修) |
|---|---|---|---|---|
| **deconv · seqFISH+** | JSD↓ | **0.156** vs 0.064 | 🔴 | **OPT-18** deconv adapter 保真(无 Gini marker/无 normalizeGiotto/非 cluster-DWLS;argmax 98.6% 对但比例过平滑)+ OPT-17 SDD 坍缩 |
| **CCI · IPMN HG1**(human) | pathway-F1 | **0.0** vs 0.82 | 🔴 | **OPT-19** CCI 位置子采样 `adata.X[:500,:2000]`(代码验证)→ 3 LR 对/0 显著;GT 退化 nuance |
| **CCI · MOSTA E10.5**(mouse) | F1 | **0.0** vs 0.52 | 🔴 | **OPT-14** 物种(species_guess=mouse 没穿到 SpaCCI→Human DB→0 LR;机制 b 代码坐实)+ OPT-19 latent 叠加 |

**🔄 跨-3 共性错误综述(回应"看 3 个有没有共性"):**
1. **3 个低分全是可修工程 bug、非算法/非泄露**;每个 = 该功能"主路保真度"bug,前 16 片测不到(deconv/CCI 非它们主功能)→ **补齐的核心价值=暴露 OPT-14/18/19**。
2. **🔑 物种处理三态不一(纠正后)**:同一 mouse 问题,3 功能三种处理——**GRN 干净切 mm_mgi(对)**;**pathway 粗暴 uppercase(有损 hack + 丢 caveat=OPT-20,不是"对")**;**CCI 无任何回退→错到 0(OPT-14)**。→ CCI 最该补(仿 GRN);pathway 也要修(配 mouse GMT/ortholog)。**别再说"pathway 都对"**。
3. **OPT-2/6 报告+VLM 造假 = 3/3 复现**:seqfish(VLM 假全脑+假细胞类型)、ipmn(报告谎称"12 significant"实 0 + 假 H&E 区)、mosta(**SVG 表把 rank9-12 瞎编成 score 300.0**,图却是对的 + VLM 画 CCI=0 的箭头 + 编造解剖域名)。
4. **系统根因(解读器读 token 非结果文件)+ scout `has_he_image:true` 误标(CSV/h5ad 建的数据集)= 3/3 复现**。
5. **OPT-17 SDD 坍缩/退化 = 2/3 条件性**(seqfish 坍 1 域、ipmn GT 95% 单类退化;**mosta 健康 18 域 ARI0.307**——证 OPT-17 仅小/退化数据触发)。
6. **mosta 新增透明度 gap**:隐瞒 CUDA seed 失败(2 GraphST+全 5 STAGATE 死)、物种错不报警、CCI route 误标。
7. **OPT-12 串字**(mosta GRN `Tnrsr8`)、**OPT-9/8 复现但 benign/安全**。
**定调**:补齐让 9 基准齐全;**3 个低分都是已定位、可修的工程 bug(OPT-14/18/19 + 共性 OPT-2/6/17),不是科学/算法失败**。CCI 被双杀(OPT-14 mouse + OPT-19 human),deconv 被 adapter 保真度拖低——修复后大概率显著回升(IPMN 的 LR 基因、seqFISH+ 的 argmax 都已证明信号在)。

---

## 0. 目的与迭代哲学
**目的**:让 Agent 在真实 9 基准上**端到端自主跑完整 core8**,用指标当正确性体检,**迭代暴露问题 → 改代码 → 重跑**,直到流程**健壮、完善**。**只有流程健壮后才下载新数据集。**
**迭代**:Run 1 大概率暴露一批问题 → 修 → Run 2 → 可能 Run 3 → … → 健壮。
**红线**:改代码再重跑;绝不手改输出 / 偷 GT 进决策 / 换数据集刷分 / 毁盲选 / GT 调阈值;工具失败诚实记 FAIL,不用替身糊弄。

---

## 1. 关键决议(已与用户敲定)
1. **统一正常入口**:9 基准全部走 `python3 run_agent.py --dataset X --core8-pipeline --benchmark`(**功能由 Agent 自己的门控决定**——这本身是要测的能力)。
2. **DLPFC 12 片** = **每片一个完整、独立的 core8 跑**(12 个独立 run)。
3. **全部重新跑**,不复用任何旧结果(含 MOSTA)。
4. **2 个任务并行**(GPU ≤2;CPU-only 任务可再叠)。
5. **不下载新数据**;缺输入的功能诚实 BLOCKED。
6. **deconv / CCI 走正常流程** = 把它们的基准数据注册成 `--dataset` 条目(见 §4)。

---

## 2. MOSTA 切片对不齐 —— 已解决(读 targets 后)
- **CCI-MOSTA 锚定 = `MOSTA_Fig4C`**:数据 = **`E10.5_E2S1.MOSTA`**(`data/datasets/Cell_Communication/data/E10.5_E2S1.MOSTA_exprsn_df.csv`,即本会话跑 0.392 那片),真值 = `table_s3_pathway_truth.v1.json`,**对手 = COMMOT/SpaCCI F1 0.52**(precision 0.40/recall 0.71)。
- 注册表里的 `stereo_seq_mosta`=**E16.5**,是【SDD】数据集(域标注),**与 CCI 无关**——不是 mismatch,是不同功能用不同片。✅ 已厘清。
- **IPMN = `IPMN_Fig3B`**:3 个样本 LG1/HG1/PDAC3(`IPMN_{LG1,HG1,PDAC3}_exprsn_df.csv`),对手 = **SpaCCI**(Avg_F1 **0.757**;单样本 LG1 0.57 / HG1 0.82 / PDAC3 0.88)。

---

## 3. 数据集 × 主功能 × 对手矩阵(最终)

| # | 数据集(registry / 待注册) | 平台 | 主功能(有对手) | 对手(单一) | 顺带功能 | 状态 |
|--:|---|---|---|---|---|---|
| 1–12 | `dlpfc151507/08/09/10/669/670/671/672/673/674/675/676_visium`(12 片) | Visium | **SDD**(12 片均值)+ **SVG** | SDD: GraphST **0.557**(12 片均值)· SVG: 超 HVG | QC, pathway, GRN | ✅ 已注册 |
| 13 | `starmap_benchmarkst` | STARmap | **SDD** | banksy/ADEPT **0.594** | QC, SVG, pathway, GRN | ✅ 已注册 |
| 14 | `her2st_f1` | ST | **SVG** | 超 HVG | QC, SDD, pathway, GRN | ✅ 已注册 |
| 15 | `celltype_merfish_hypothalamic` | MERFISH | **cell_type** | STAMapper **0.863** | QC, SVG, CCI?, pathway, GRN | ✅ 已注册(+ref) |
| 16 | `celltype_merfish_retina` | MERFISH | **cell_type** | DV1 中位 **0.90** | 同上 | ✅ 已注册(+ref) |
| 17 | **seqFISH+**(待注册) | seqFISH+ | **deconv** | SpatialDWLS **0.064**(JSD↓) | cell_type(先决) | 🔧 §4 注册 |
| 18 | **IPMN**(待注册,3 样本) | — | **CCI** | SpaCCI Avg_F1 **0.757**(HG1 0.82) | — | 🔧 §4 注册 |
| 19 | **MOSTA E10.5_E2S1**(待注册) | Stereo-seq | **CCI** | COMMOT/SpaCCI F1 **0.52** | — | 🔧 §4 注册 |

**说明**:
- **#1–12 一片双指标**:每片 core8 同出 SDD 与 SVG;**SDD-DLPFC 基准 = 12 片 ARI 均值 vs 0.557**;SVG 逐片(超 HVG)。
- **DLPFC 无配套 scRNA 参考** → 12 片上 **cell_type/deconv 会 BLOCKED**(诚实跳过)→ 每片实际跑 **QC/SDD/SVG/pathway/GRN**(5 个,且都偏轻,无重 GPU)。这是门控按 `has_reference_scrna` 自动判的(`core8_pipeline_blueprint.py:227`)。
- **#15/16** 有参考 → cell_type/deconv 门控会开;CCI 视是否有 cell_type 标签。

---

## 4. 让 deconv/CCI 走正常流程 —— 注册为数据集(Run 1 的 Step 0)
**deconv 和 CCI 本就是 core8 的标准功能**(`core8_pipeline_blueprint`:deconv 依赖 cell_type;CCI 依赖 cell_type)。当年它们"特殊"只是因为**没注册成 `--dataset` 条目**。Step 0 把三个补上:
- **seqFISH+**:已有 `st.h5ad` + `sc.h5ad`(`execution_inputs.py:311-347`)→ 注册为 deconv 数据集 + 配 `--reference-h5ad`。
- **IPMN / MOSTA(E10.5_E2S1)**:原始是 CSV;但 `data/derived/agent_runtime_prepared_inputs/cci/` 已有预处理 h5ad(MOSTA 确认存在)→ 注册指向预处理 h5ad(避免现转)。
- 注册后**实跑验证门控是否真把 deconv/CCI 打开**(见 §11 风险)。

---

## 5. 运行机制
- **解释器**:`/home/indulge/envs/spatial-explorer/bin/python3`,`PYTHONPATH=src`。
- **命令**:`run_agent.py --dataset X --core8-pipeline --benchmark [--reference-h5ad <ref> --reference-label-column <col>] --output-dir outputs/full_run_1/X`。
- **配置保真自动**:P2 解析器在 `_main_body` 自动 fire(n_spots≤50k→论文配),落 `fidelity_resolution.json`。**当年"指标假低"根因已自动修。**
- **物种自动**:DataScout 自动判(含 mouse-as-human Ensembl 修正)。
- **2 并行**:GPU ≤2;每任务独立 output 目录(checkpoint),崩了只补跑该片。
- **防断线**:nohup + 看门狗(文件出现/进程退出唤醒)。
- **指标采集**:**直接从 output adata 算**(report.json 偶尔空)。

---

## 6. 第一次失败提炼的注意事项(逐条盯)
| 坑 | 现状 / 怎么盯 |
|---|---|
| Bounded-smoke 假低 | ✅ resolver 自动修;看 `fidelity_resolution.json` 确认 fire |
| Reference 上限众数坍缩 | ✅ ref=30000;cell_type 看预测类数≈GT 类数 |
| `--benchmark` 不放 epochs | ✅ resolver 补;看 deconv/CellNEST epochs |
| CCI 物种 bug | ✅ DataScout 自动判物种 |
| **⚠️ 工具失败→LLM 回退 surrogate** | **现场盯死**:每跑看 run_log 确认真工具(GraphST/STAMapper/commot…)真跑,**非 PCA+KMeans 替身**;发现替身=记 FAIL 查代码 |
| report.json 指标空 | ✅ 从 adata 直接算 |
| 主机重启(GPU 重活) | ≤2 并行 + checkpoint;重启只补未完成 |

---

## 7. 失败 / 分诊策略(Run 1 核心产出 = 一张问题清单)
每个数据集×功能打状态:**PASS**(真工具真跑+指标合理)/ **LAG**(真跑但低于对手,记差距)/ **SURROGATE**(❌替身顶替,必修)/ **BLOCKED**(缺输入诚实跳过,非缺陷)/ **CRASH**(记 traceback,必修)。
**Run 1 目标不是全 PASS,而是把 SURROGATE/CRASH/异常 LAG 全暴露成清单 → 下一轮按清单改代码。**

---

## 8. 执行顺序(Run 1,2 并行)
- **Step 0**:注册 seqFISH+/IPMN/MOSTA-E10.5 三个数据集 + 跑一次冒烟确认能载入。
- **批 1**(轻,先验证管线):`dlpfc151673` ‖ `her2st_f1`(各全 core8)。看 run_log + 指标健康。
- **批 2**:其余 11 片 DLPFC,2 并行滚动(都偏轻)。
- **批 3**:`starmap_benchmarkst` ‖ `celltype_hypo`(后者 GPU 重)。
- **批 4**:`celltype_retina`(GPU 重)‖ `seqFISH+ deconv`。
- **批 5**:`IPMN CCI` ‖ `MOSTA CCI`(CPU-ish)。
- **批 6**:汇总 → 回填 §10 + 出问题清单。

---

## 9. 输出结构
```
outputs/full_run_1/
  dlpfc151507/ … dlpfc151676/   ← 12 片,各 core8 + run_log + fidelity_resolution.json
  starmap/  her2st/  celltype_hypo/  celltype_retina/
  deconv_seqfish/  cci_ipmn/  cci_mosta_e10.5/
  _summary.md                    ← 本轮指标汇总(从各 adata 算)
```

---

## 10. Run 1 结果跟踪(执行时填)
| 数据集 | 主功能 | 状态 | 指标 | 对手 | 判定 | 真工具?(run_log) | 备注 |
|---|---|---|---|---|---|---|---|
| dlpfc 12 片 | SDD(均值) | ⬜ | | GraphST 0.557 | | | 逐片 + 均值 |
| dlpfc 12 片 | SVG | ⬜ | | 超 HVG | | | 逐片 |
| dlpfc(各片) | QC/pathway/GRN | ⬜ | (coverage) | — | | | cell_type/deconv 预期 BLOCKED(无 ref) |
| starmap | SDD | ⬜ | | 0.594 | | | |
| her2st | SVG | ⬜ | | 超 HVG | | | |
| celltype_hypo | cell_type | ⬜ | | STAMapper 0.863 | | | |
| celltype_retina | cell_type | ⬜ | | 中位 0.90 | | | |
| seqFISH+ | deconv | ⬜ | | DWLS 0.064 | | | 先 cell_type 再 deconv |
| IPMN | CCI | ⬜ | | SpaCCI 0.757 | | | 3 样本 |
| MOSTA E10.5 | CCI | ⬜ | | COMMOT 0.52 | | | 重跑(不复用 0.392) |

---

## 11. 剩余不确定 / 风险(Run 1 要验证,本身就是要暴露的)
1. **🟠 门控会不会真把 deconv/CCI 打开**:注册后 DataScout 可能仍判"不支持"而跳过 → 若发生,即 Run 1 第一个待修问题。
2. **🟠 deconv 依赖链**:deconv 依赖 cell_type 先跑;seqFISH+ 两步都吃 sc 参考,能否顺利串起来需实跑。
3. **🟡 IPMN 3 样本怎么聚合**:对手有 Avg_F1(0.757)和单样本;Run 1 先逐样本跑 + 取均值对 Avg。
4. **🟡 注册 h5ad 的标签列名**:CCI/deconv 的 cell_type 列名需对上(`--reference-label-column`)。
5. **🟡 12 片 + 5 核心 + 3 CCI/deconv 的总时长**:2 并行下可能数小时~十几小时;靠 checkpoint 兜重启。

---

## 13. 干净性 / 防泄露验证(Run 1 开跑前已核,2026-06-22)
Run 1 是**盲跑,GT 不进任何决策**,仅离线打分用。代码级机制(只读核实):
- **选工具/选结果列 = 盲选 PAS**(`core8_figures.py:700` "LEAKAGE CONTROL");GT(ARI/NMI)只 SCORE 盲选列,不决定选哪列。曾有"按 ARI 排序选工具"的 oracle 泄露 bug,**已修为盲选**。
- **GT 标签只给离线 scorer**(`compute_ari_nmi`),不喂工具/不进决策。
- **GT-keyed 选择先验默认禁用**(`selection_policy.py:531`,需 `SE_ALLOW_SELECTION_LEAKAGE=1` 才开,不开)。
- ~~**K 盲估**,不取真值域数。~~ **⚠️ 更正(见 OPT-0)**:**簇数 K 在 benchmark 模式下取自 GT**(`orchestrator.py:839-852`,`n_classes_source="ground_truth"`);盲 silhouette 仅部署/无 GT 时 fallback。**方法选择是真盲,但 K 不是**——此前本节"K 盲估"的表述已更正。
- **biology marker 只破 PAS 平局**(用先验 marker,非 GT)。
- 诚实说明:GT 列物理存在于 h5ad(数据本身带),但决策不读;cell_type/deconv 的 reference scRNA 是工具合法输入(≠ spatial GT),不算泄露。
- **实跑铁证(dlpfc151507,2026-06-22)**:两工具 graphst(PAS 0.009,ARI 0.476)vs stagate(PAS 0.036,ARI **0.523**)。Agent 按盲 PAS 选了 **graphst(0.476)**,**没选 ARI 更高的 stagate(0.523)**(报告标其为 `oracle_best`)。→ 主动少拿 0.05 ARI = **若偷看 GT 绝不会如此** = 选择真盲、零泄露。`selection_basis=blind_pas`,GT 仅事后对比。

## 14. 联网验证(networked verification)—— 设计原则与 R4 能力定位(2026-06-22 与用户敲定)
**我们有真联网 Agent**:`literature_agent`(真实 API:EuropePMC / CrossRef / PubMed / Semantic Scholar)。**核心区分:联网"通用方法知识"= 能力;查"这个数据集的具体答案/排行榜"= 泄露。**

| 场景 | 联网怎么用 | 为什么 |
|---|---|---|
| **Benchmark(证明盲选能力,已发表数据集)** | 选工具 = **纯数据驱动盲信号(PAS/计算信号),不接联网**;`literature_agent` 只做**事后引用**(`references_for_report`,run_agent.py:2711),**不参与选择**;**禁止**按"数据集身份+排行榜/最佳分"查询 | 已发表数据集网上有答案 → 若据此选 = 照抄答案,benchmark 失效。**= 现状,干净,保持** |
| **部署 / R4 真·新数据** | **联网验证 = 重点能力**:在用户**未发表**数据上,联网按**数据特征**(组织/平台/拓扑/功能主题)查通用方法知识,**验证/佐证**盲选,并让报告更有据 | 新数据网上**没有这个数据集的答案** → 联网都无法作弊 → "联网知识辅助选/验工具"**铁定是能力、零泄露争议**,且最有说服力 |

**闸门:先判断数据集 新 vs 已发表** → 新=联网自由(无答案可泄);已发表+benchmark=只事后引用、不进选择、不查排行榜。

**R4 行动**:把"联网验证盲选"做成产品在**真新数据**上的**核心卖点能力**(当前 `literature_agent` 已具备,只做引用→升级为特征驱动的选择佐证)。**绝不**把它接进已发表 benchmark 的选择环路。

## 12. 迭代记录
### Run 1 — 执行中(2026-06-22 启动)
**问题清单(实时记录)**:
- **#R1-1【基础设施,非 Agent bug】WSL2 主机重启**:批1 `dlpfc151673 ‖ her2st` 2 并行跑到 SDD/DataScout 时主机重启,两跑被杀。根因推断 = **torch(GraphST,dlpfc)+ TensorFlow(her2st 日志末尾 oneDNN/AVX 初始化)同时抢 GPU → 驱动崩溃 → 重启**(文档既有"GPU 重活触发重启")。
  - **缓解**:① 改 **同框架配对**(torch+torch)或 GPU+CPU,**避免 torch+TF 同跑**;② 重启后靠 checkpoint 干净重跑(已清部分产出)。
  - **处理**:重新配对为 **Pair-A `dlpfc151673 ‖ starmap`**(都 torch SDD);**her2st(TF)延后**到非冲突槽(后续与 CPU 的 CCI 配对)。用户确认"仍 2 并行,但不并行刚刚那两个"。

**进度**:
- **改用滚动调度器** `scripts/run1_rolling_driver.py`(用户要求:一个完成立刻补下一个,**始终 2 并行**,不要等一对都完):始终保持 2 个 core8 在飞;checkpoint(`.DONE`)跳过已完成(主机重启后干净续跑);防冲突(**不 torch+TF 同跑、重活 celltype 不双开**)。
- 调度器启动(PID 6136),**Phase-1 = 16 数据集**(12 DLPFC + starmap + 2 celltype + her2st),首发 `dlpfc151507 ‖ dlpfc151508`,确认恰好 2 个 run_agent 在跑。
- **#R1-2【操作教训,非项目 bug】** 一次 `pkill -f run_agent.py` 命令行含该串、**误杀了自己的 shell**(exit 144);已改用 PID / bracket-trick(`run_agent[.]py --[d]ataset`)操作,不再自杀。
- **Phase-2 = deconv/CCI(seqFISH+/IPMN/MOSTA)待注册后单独跑**(CCI 是 CPU,可与 GPU 并行);Phase-1 完成后处理 → 9 基准齐 → 暂停交用户检查。

- **#R1-3【重要,2 并行的代价】GraphST 间歇性 CUDA 崩溃**:首对 `dlpfc151507 ‖ dlpfc151508` 并行跑 SDD 时,**151508 的 GraphST 崩**(`GRAPHST_RESTART_FAIL: CUDA error: illegal memory access`),而**并行的 151507 的 GraphST 没事**(ARI 0.476)。→ **2 个 GraphST 抢同一张卡 → 其中一个间歇性 CUDA 崩**(非必现,这次 2 中 1 崩)。崩掉的 151508 退到 stagate,且**整片 SDD 被污染**(stagate 0.197 / graphst 0.179,均 LOW;同组 151507 两者都 0.47–0.52 正常)→ **151508 SDD 结果不可信,需 1 并行重跑确认**。
  - **✅ 正面发现**:工具崩溃时 Agent **诚实处理**——`[REPLAN] rejected unsafe fix-step: fallback 列不得伪装成真工具列`,改用**真 stagate** + **盲 PAS 选择**,**没有用替身糊弄**。防泄露/诚实机制在工具失败下稳健。
  - **✅ 已解决(用户拍板 02:46)**:**改串行 `MAX_PAR=1`,禁止并行**(根因 = 2 GraphST 抢卡 CUDA 不足/崩)。停掉并行调度器,**保留 151507(唯一有效)**,删除 151508(污染)+ 151509/151510(半截),**串行重跑**(driver PID 12748,首个重跑 dlpfc151508)。串行更慢(~6–7h)但独占 GPU、无 CUDA 冲突。`scripts/run1_rolling_driver.py` 已改 `MAX_PAR=1`。

**已记录结果(增量)**:
| 数据集 | SDD(盲选) | vs 0.55 | SVG | 真工具 | 备注 |
|---|--|--|--|--|--|
| dlpfc151507 | **0.476**(graphst) | 🟡 −0.07 | 待核 | ✅ graphst 真跑 | 正常;近目标 |
| dlpfc151508(串行重跑) | **0.497**(graphst) | 🟡 −0.05 | 0.424>HVG ✅ | ✅ graphst 真跑 | **#R1-3 已验证**:并行 0.197 → 串行 0.497,证实那是 CUDA 污染非真实难度;串行决策正确 |

**#R1-3 验证闭环**:151508 并行(graphst CUDA 崩→stagate 0.197)vs 串行重跑(graphst 真跑 0.497,confidence low→medium)→ **0.30 的差全是 GPU 抢卡污染**。串行根除。两片有效 SDD 现均 ~0.5(151507 0.476 / 151508 0.497,盲 graphst,近目标 0.55)。

**深度核查(用户要求,逐个 output 全方位审)**:派 QA reviewer 审 `main_notebook.ipynb` 全流程——角度:流程科学性 / 报告↔数据↔csv 一致性 / 图对应 / **VLM 预测图↔真实报告** / 证据落位 / 工具选择 / 泄露。

#### 待优化清单(已 triage:只留必修/共性;牛角尖/难修易坏/已免责的忽略)
> 用户定调:小问题/牛角尖/修了易坏的**直接忽略**;**必修或有共性**的才留,**等多跑几个 output 确认共性后批量修**(当前 n=2,样本小)。

**🎯 必修/共性主题(待更多 output 确认共性 → 批量修):**

| 主题 | 必修项 | 为何留 | 共性判断(待确认) |
|---|---|---|---|
| **A. 泄露(红线,最高优先)** | **OPT-0** K 取自 GT(benchmark)· **OPT-5** CCI 用 GT `original_domain` 分组 | 直接关乎"盲跑/不偷 GT"红线,冲 NM 必须干净 | A 几乎必为共性(每个有 GT 的片 K 都来自 GT;每个 CCI 都用域列)。**OPT-5 在 Phase2 CCI 基准前必修** |
| **B. VLM 预测图不接地/未一致性检查** | **OPT-2** 真 CCI=0 仍画 CCI 箭头+分数 · **OPT-6** 画未计算的"每域 marker 表"且与自身 caption 矛盾 | 正是用户最担心的"预测图↔报告对不上",是**事实性矛盾**(非美观) | 大概率共性(VLM 倾向编造);需看其他片是否复现。配套:对**所有**预测 panel 跑图↔数据一致性检查(现 5/6 panel 没查) |
| **C. 解读器忽略结果 CSV** | **OPT-7** pathway 解读读截断 stdout、没读 `pathway_ora_result.v1.csv` → 报错显著集 | "有证据但没写进对应地方",影响报告可信 | 可能共性(所有 LLM 解读步都可能只看 stdout);需看其他片/其他功能是否复现 |

**🗑️ 忽略(牛角尖/难修易坏/已免责/不重要)**:OPT-1(预测域图形状理想化为 blob vs 层状)、OPT-3(预测梯度 WM marker 位置)——均**已标"AI 示意非实测"免责 + VLM 生成难精确修、易破坏**;m1(基因名注释);OPT-4(`result_arbitration` 的 GT 排名 footgun——**非现行泄露**,降为"可选 cheap 修",不阻塞)。

**共性确认进展(轻量核查,3/16)**:**OPT-0(K 取自 GT)+ OPT-5(CCI 用 GT `original_domain`)在 151507/508/509 → 3/3 复现 = 确认共性**(必批量修)。串行 3/3 片 **0 CUDA 崩**(#R1-3 修复稳)。盲选持续成立(每片 graphst 由 PAS 选、均略低于 oracle stagate)。SDD:507=0.476 / 508=0.497 / 509=0.471(均 ~0.47–0.50,近目标 0.55,blind)。**OPT-2 确认共性**:151508+509 两片 CCI 真实=0 互作,VLM 预测图**都画了域间 CCI 箭头+"strength 0.25–1.00"色标**(2/2 捏造)。**新增 OPT-6-类**:151509 VLM 画"Pathway Activity (per Domain)"热图,但只算了**全局 ORA、没算 per-domain**。SVG markers 面板接地正确。

#### 深度通读复审(3 片 main 笔记本合并;用户要求"找其他重大错误")—— 找到一批**代码/资源级共性 bug**
> **共性根因(最高杠杆,一修治多病):多个 LLM 解读器读「截断的 stdout(前 N 行)」而非完整结果 CSV/JSON → 产出错误/漏报/方向反的结论。** 统一修 = 解读器一律读结构化结果文件。

| ID | 级别 | 功能 | 问题(代码/文件定位) | 复现 |
|---|---|---|---|---|
| **OPT-8** | 🔴MAJOR | pathway | **① 方向读反**:把 NES<0 的**耗竭**通路当"富集/活跃"(507:MYC NES−1.8;508:FATTY_ACID −1.22/GLYCOLYSIS −0.99)——与自己的 VLM 面板 + prerank CSV **相反**。**② 字母截断漏最显著**:`pathway_adapters.py:202-237` `top20_overlap=head(20)∩head(20)`,而 ORA 表**按字母排序**→ 漏掉字母靠后的最显著项(508:OXPHOS adj-P=3.66e-11 被丢)、纳入不显著(APICAL_JUNCTION adj-P 0.06)。修:解读读 significance-sorted CSV + 按 NES 符号判方向 | 507+508(509 通路恰好字母靠前未中招) |
| **OPT-9** | 🔴MAJOR | QC | **doublet 误报且自相矛盾**:只读 top-12 stdout → 报"无 doublet、max≈0.4",真实 13–15 个 True、max≈0.85;还与自己引的 `doublet_rate=15/4788` 矛盾,与 VLM 图(读到 ~0.9)相反 | 507+509(共性) |
| **OPT-10** | 🔴MAJOR | GRN | **出厂 TF 表污染**:`resources/grn/hs_hgnc_tfs.txt` 混入 ~17 个非-TF 管家基因(RPL/RPS/PKM/TPI1/ENO1/UBB…)→ GRN"调控因子"**100% 是污染物** → 整个 GRN 生物学(UBB/TPI1 枢纽)是 artifact。`tf_fallback_used=False` 坐实。修:清洗 TF 表 | 508+509(共性) |
| **OPT-11** | 🟡evidence | SVG | **headline 没写进叙述**:SVG 胜 HVG(0.45>0.27)在 run_log/result.json 有,但 SVG 叙述 cell(49–51)+ validation cell(88)**没写** → "有证据没落地"(用户原话担心) | 509(待看其他片) |

**🗑️ 仍忽略(牛角尖)**:SVG 列名 `feature_name` 描述、QC "ambient" 术语、CCI 工具名 vs proxy 标签、GRN TPI1 off-by-one。
**✅ 复审确认正确**:SDD/SVG/QC 的真实数字全部对得上源文件;盲方法选择一致;真实 per-domain marker heatmap(cell 24)是真算的(非 VLM 编造);SVG 生物学正确(髓鞘簇 + 分泌球蛋白被正确标为意外)。

#### 🏁 共性裁定(4 片后;用户原则:复现=必修,一次性=不修)
**✅ 确认共性 = 必修清单(按修复杠杆排序)**:
1. **解读器读截断 stdout 不读结果文件**(一修治多病)→ **OPT-8①**(通路 NES 符号读反,把耗竭通路当活跃)+ **OPT-9**(QC doublet:真实 9–15 个 True/max~0.85,却报"无/低")。507/508/509/+510 真实数据均有 doublet。**修=解读器一律读结构化结果 CSV/JSON + 按 NES 符号判方向**。
2. **OPT-10 GRN 出厂 TF 表污染** → 3/3 片 regulators 100% 是非-TF 管家基因。**修=清洗 `resources/grn/hs_hgnc_tfs.txt`**(确定性、最易修)。
3. **OPT-0 K 取自 GT**(4/4)+ **OPT-5 CCI 用 GT `original_domain`**(4/4)→ 泄露类,benchmark/Phase2 前必修。
4. **OPT-2 VLM 在真实 CCI=0 时仍画 CCI 箭头**(2/2 CCI=0 片)→ 修=无数据时抑制。
5. **OPT-8② 通路 `head(20)` 字母截断**(`pathway_adapters.py:202-237`,数据相关:508 漏 OXPHOS、510 没中)→ 修=按显著性排序再截。
6. **OPT-12 VLM 预测图视觉质量(字体小/拥挤/重叠串字)**(4/4 共性,用户点出)→ 右侧面板尤其 pathway-per-domain 热图行标签 `HALLMARK_...` 字体过小;151510 的 "Cell-Cell Communication" 标题串字重叠。**修=强化 Cartographer/VLM 提示词:字体大号清晰、标签不重叠不拥挤、板块标题完整渲染、整体可读**。

**🗑️ 一次性 = 不修(按用户原则)**:**OPT-11**(SVG headline 漏写,仅 509;510 写了)、OPT-7(仅 507)、各片独有小错(SVG 列名/QC 术语/GRN off-by-one 等)。

#### 🔬 6-Agent 图文对应专项复核结论(5/6 锁定;用户问"图片标注↔图片是否对应")
**答案:真实计算图干净;图文不符集中在 VLM 预测图。**
- **✅ 真实结果图(`figures/`)**:数字精确、标注↔图片正确、notebook image↔caption md5 一致无错配(SDD/SVG/GRN/pathway 柱值全对)。**唯二真图小瑕**:① `pathway_top_terms.png` 标题写 "Top-N **enriched**" 但含负 NES(耗竭)柱 → **画图代码不分符号都叫 enriched**(OPT-8 升级:真图标题级);② `sdd_metric_bars` 标注与柱值重叠(可读性)。
- **❌ VLM/Cartographer 预测图 = 图文不符重灾区(共性,4–5/5 复现)**:
  - **每域→marker 面板**:把 top-SVG **按序拉链/重复填充**配到域 → **与真实 marker 热图相反**(髓鞘基因实际只在 1 个域却画到 5 个域)。
  - **per-domain 通路热图**:从没算过(只有全局 ORA)。
  - **CCI 箭头+数值强度**:真实 CCI=0 仍画。
  - **画错组织形态**(圆脑/脊髓带中缝 vs 方形 Visium 层状)+ **乱编解剖标签**(Ventricular zone 等)。
  - 标题**串字/小字体**(510 最糟,间歇)。

**必修清单升级(代码/资源定位)**:
- **OPT-5 → CCI 列选择器 guard-gap 代码 bug**(`endswith('_domain')` 无禁用过滤 + `_FORBIDDEN_GROUPBY` 缺 `original_domain`)→ GT 当 cell_type。**Phase2 CCI 基准前必修**。
- **OPT-8** → 解读器读截断 stdout(NES 符号反 + 字母截断漏真显著 OXPHOS/HEDGEHOG)**+ 真图标题代码 "enriched" 不分符号**。
- **OPT-9** → QC 解读只读 top-12 → 与 JSON(9–15 个 True/max0.85)+ 直方图**事实矛盾**(说"无/很低")。
- **OPT-10** → `hs_hgnc_tfs.txt` 污染,regulators 几乎全非-TF(偶 JUND)。5/5。
- **OPT-12** → VLM 标题串字(510 确认)+ 小字体;**修=提示词 + 渲染**。
- 新:**CCI 溯源谎报(508+670,共性)**:标 "proxy" 实跑原生 SpaCCI;且 **cell 74 明说按 `graphst_domains`(盲)分组,实际用 GT `original_domain`** → 报告写的与实跑相反(硬性文字↔数据矛盾,compounds OPT-5)。
- **6/6 复核完成**:670 确认全部共性;**OPT-8① NES 符号反在 510/670 未现 → 确认数据相关**(仅当某耗竭通路被 headline 时犯)。K=5/7 一致性在所有片完美。
- **VLM 预测图须接地到真实计算图**(热图/SVG 网格/真实组织几何),并在无数据时抑制(CCI=0/per-domain 未算)。
**✅ 亮点**:669 **盲 PAS 纠正了 scout-LLM 的错误推荐**(LLM 排 STAGATE#1,PAS 选 GraphST → ARI 0.683 远超)= 盲选真本事。
**🗑️ 一次性不修**:VLM 读图随机错(508 域7 颜色)、`dlpfc15510` typo、Ventricular zone 标签、各片独有小错。

#### 🛠️ 修复方案(Run-1 全跑完后批量执行;**改代码+重跑,不打补丁**)
**A. 最高杠杆 = 解读器一律读"结构化结果文件",不读截断 stdout(一改治 OPT-8/9)**
- pathway 解读:输入换成 **按 adjP 排序的 ORA CSV(取真 FDR<0.05)+ 带符号的 prerank NES**;解读逻辑**必须分 NES 正负**(富集 vs 耗竭),不得把负 NES 说成"活跃"。
- QC 解读:输入换成 **`qc_scrublet_doublets` 全量 JSON/CSV**(`n_predicted_doublets`/`max_score`/分布),不只读 top-12 行。
- 定位:各功能 interpreter/summarizer 喂 LLM 的输入构造处。

**B. 代码/资源一次性确定性修**
- **OPT-10(最易)**:清洗 `resources/grn/hs_hgnc_tfs.txt` —— 删 ~17 个非-TF(核糖体 RPL/RPS、糖酵解 PKM/TPI1/ENO1、UBB、SOD1/PRDX5、YWHAE/Z、UQCRB/PRNP),换权威人类 TF 表(Lambert2018/AnimalTFDB)。
- **OPT-8②**:`pathway_adapters.py:202-237` 的 `top20_overlap` **先按 adjP 排序再截**(或直接取 FDR<0.05);`pathway_top_terms.png` 标题/绘图代码改成**按 NES 符号**(不再一律 "enriched")。
- **OPT-5(⚠️Phase2 前必修)**:CCI 列选择器加**禁用过滤**(排除 `original_domain` 等 GT 列)+ 把 `original_domain` 加进 `_FORBIDDEN_GROUPBY`,优先用盲 `graphst_domains`;并修正 cell 74 的溯源描述(别再谎报用了盲列)。

**C. VLM 预测图 —— 用户定调:风格留给 image2,只修提示词的"内容准确性"(根因全在 `core8_visualization.py`)**
- **OPT-2 CCI 捏造**:comm 面板按"`cell_communication` 是否 executed"选(interactions=0 也算 executed),且 pair 空时回退 `'neighbouring domains'`(L166)→ image2 照画箭头。**修:comm 面板仅在 `interactions>0` 时生成**(传真实测到的 pair),为 0 不画。
- **OPT-6 域→marker 错**:提示词只传**全局 top-5 SVG**(`f['genes'][:5]`)却让 image2"给每个域标 marker"(L138)→ image2 自己 zip/重复乱配。**修:传真实 per-domain marker 映射**(来自 `domain_marker_heatmap`),或去掉"按域标 marker"。
- **错形态**:`_tissue_clause` 传泛化 "brain"(L215)→ 画成鼠脑/圆脑。**修:传真实组织+平台几何**(如 "human DLPFC 皮层条带,方形 Visium capture,非冠状脑")。
- **per-domain 通路面板**:未算就不画(或传真实全局结果,不按域编)。
- **OPT-12**:提示词加"大字清晰、标签不重叠、板块标题完整渲染"。
- **风格不动**(用户喜欢 image2 风格)——只改"喂真实内容 + 空就不画 + 准确性指令"。

**D. 泄露策略 → 用户已定:选项2 = 保留 GT-K + 报告显式披露**(给 K 是 SDD 基准通用惯例,所有方法同 K;诚实点 = 报告/HANDOFF 明说"K 由基准提供、工具/配置选择是盲的")。落地:保留 `n_classes_source="ground_truth"` 标记 + 报告显式标注 K 来源。(OPT-5 的 GT 列禁用属必修,已在 B。)

**执行时机**:Run-1 全 16 片跑完 → 暂停复盘 → 按 A/B/C + D(选项2 已定)改代码 → **Run-2 验证修复**(并看 starmap/her2st/celltype 是否暴露新共性)。

#### 🔩 代码级核实 + 确切修法(亲自读码逐条钉死,2026-06-22)
| bug | 确切位置(已读码) | 确切修法 |
|---|---|---|
| **OPT-5** CCI GT 泄露 | `analyst_agent.py:1106-1118` name-scan obs 第一个含 "celltype" 列(再 fallback `*_domain`),**完全无视** orchestrator.py:1354-1366 已捕获的预测列 `latest_celltype_col`("never GT")→ cell_type 数据抓 raw `celltype`(GT)、DLPFC 抓 `original_domain`(GT) | CCI 模板**改用传入的 `latest_celltype_col`**;name-scan 加禁用过滤(排除 `original_domain`/raw `celltype`,优先 `*_stamapper_labels`/`graphst_domains`)。**Phase2 前必修** |
| **OPT-14** CCI 物种 | `analyst_agent.py:1203` SpaCCI `species` 默认 `'Human'`(1136/1317 也 'human')→ 小鼠 LR 对=0;而 `species_guess` **已在** domain_context(L2691) | 把 DataScout `species_guess` 串进 CCI species 参数(或默认 `'auto'`,cci_adapters L1112 支持自动判) |
| **OPT-8②** pathway 截断 | `pathway_adapters.py:202-203` `prerank/ora.head(20)` + `237-239` `head(10)` **未先按显著性排序**(ORA 表字母序)→ 漏字母靠后的最显著(如 OXPHOS)。注:L215-216 的 `n_ora_sig` 计数是对的,只是**命名集**错 | head 前 `sort_values('Adjusted P-value')`;`top20_overlap`/`top_ora_pathways` 改用 **FDR<0.05 子集** |
| **OPT-8①/9/13** 解读读 stdout | LLM 解读器读截断 stdout/flag(pathway 的 `top20_overlap`、QC top-12 行、deconv "0 new columns")**不读结果文件**;deconv 适配器其实没报错(CSV 真有 20000 行,L222 的 empty 检查未触发) | 解读器一律喂**结果 CSV/JSON**:pathway 带 **NES 符号**的真显著集;QC 真 doublet 数/max(scrublet JSON);deconv 真比例(CSV 非空、argmax-vs-GT 80%) |
| **OPT-10** GRN TF 表 | `resources/grn/hs_hgnc_tfs.txt`(1839 行)**确含 14 个非-TF**(ENO1/PKM/PRDX5/PRNP/RPL6/RPL35/RPS4X/RPS10/SOD1/TPI1/UBB/UQCRB/YWHAE/YWHAZ) | 删核糖体(RPL/RPS/MRP*)+ 糖酵解/管家那批;换 Lambert2018 权威人类 TF 表。**注:小鼠片(celltype_hypo)未犯 → human 表特有** |
| **OPT-2/6/12** VLM | `core8_visualization.py`(comm 面板 L158-166 空时 fallback 'neighbouring domains'、域marker L138 传全局 top-5、tissue L215 泛化 "brain") | 见 §C:接地真实结果 + 空(interactions=0/per-domain 未算)就不画 + 真实组织几何 + 提示词大字不重叠;**风格留 image2** |

#### ⚖️ 批判性复核:牛角尖? 影响? 修法合理?(2026-06-22 自审)
| bug | 牛角尖? | 修复对项目的影响 | 修法是否合理(风险) | 优先级 |
|---|---|---|---|---|
| **OPT-5** CCI GT 泄露 | 否(泄露红线) | **高**:Phase2 CCI 基准有效性 + "盲"诚实性;不修则 IPMN/MOSTA 一旦有互作即泄露 | 合理低险:复用 orchestrator 已捕获的预测列;**唯一风险=fallback 必须退盲列(graphst_domains)不退 GT** | 🔴P0 |
| **OPT-14** CCI 物种 | 否(功能性) | **高**:小鼠 CCI 全废(0 互作)→ 直接卡 MOSTA 基准 + 小鼠部署 | 合理低险:`species_guess` 已在 domain_context,串进去/默认 'auto' | 🔴P0 |
| **OPT-13** deconv 误判失败 | 否(**反而最值**) | **高**:deconv 真有 80% 好结果却被报告当"失败"扔了 → **严重低估产品能力**(demo/NM 大忌) | 合理:同"解读读结果文件"一并修 | 🔴P0 |
| **OPT-8①** pathway 符号反 | 否(科学错误) | 中高:把耗竭通路当活跃 = 错误生物学结论 | 合理:解读尊重 NES 符号 | 🟠P1 |
| **OPT-8②** pathway 截断 | 否(但 pathway 非打分项) | 中:报告漏最显著通路;pathway 是 coverage 非基准 | 合理低险:head 前 sort,行级改 | 🟠P1 |
| **OPT-2** VLM CCI 捏造 | 半(已免责但图文矛盾) | 中高:用户最在意的图文不符 | 合理低险:interactions=0 不画该面板 | 🟠P1 |
| **OPT-6** VLM 域marker 捏造 | 半(已免责) | 中:与真实热图矛盾 | 合理:便宜版(不要求按域标/抑制);接地完整版可选 | 🟠P1 |
| **OPT-10** GRN TF 污染 | 否(但 GRN 非基准 + human 特有) | 中:GRN 输出 100% 伪;但 GRN coverage 非打分,小鼠不犯 | 合理低险:清表;**风险=误删真 TF → 用 Lambert2018 权威表规避** | 🟡P2 |
| **OPT-9** QC doublet | 半(QC coverage,小事) | 低中:QC 叙述事实错;QC 非打分 | 合理:随解读器修法**免费带上** | 🟡P2(免费) |
| **OPT-12** VLM 字体 | **是(最接近牛角尖,纯视觉)** | 低:纯可读性;用户还喜欢风格 | 合理且免费:提示词加一行 | 🟢P3(顺手) |
| **OPT-0** K 取自 GT | 否(但非代码修) | 中:"盲"主张诚实性 | 合理:**只披露**(给 K 是惯例),不动代码 | 🟢P3(改措辞) |

**批判性结论**:
- **没有一个共性 bug 是该直接忽略的纯牛角尖**;最接近的是 OPT-12(纯视觉),但修法是免费的提示词一行,顺手做。
- **最高杠杆单点修**:"解读器读结果文件"一改同治 **OPT-8①/9/13** 三个(含最值的 deconv 误判)。
- **优先级分明**:P0=泄露/功能性(OPT-5/14)+ 产品能力(OPT-13);P1=科学正确性(OPT-8)+ 图文(OPT-2/6);P2/P3=非基准函数报告质量(OPT-9/10)+ 视觉/披露(OPT-12/0)。
- **pathway/QC/GRN 是 coverage 非打分** → 它们的修复改善"报告质量"而非任何指标,故排在泄露+产品能力之后。
- **所有修法都低险、定点、多数确定性**;唯二要小心:OPT-5 的 fallback 别退到 GT、OPT-10 别误删真 TF(用权威表)。
- **真正"动项目根本"的只有 P0 三个**(它们改变产品对外展示的能力与诚实性);其余是打磨。


**进展(5/16,含 151669)**:151669(Br5595,GT K=**5**)→ **SDD graphst ARI 0.683,反超目标 0.55(+0.13,目前最佳片)**;Agent 正确用 K=5(VLM 也画 5 域),证明 K-from-GT 用的是**每片正确的 GT K**。共性复现:OPT-0(5/5)、OPT-2(CCI=0 仍画箭头,3/3)、OPT-5、OPT-9(真实 11 doublet/max0.84)、OPT-10(GRN regs 全非-TF,4/4)。**无新重大错误**;OPT-12 串字此片未现(视觉较干净,串字属间歇,小字体共性)。
**6/16(含 151670)**:151670(Br5595,K=5)→ SDD graphst **0.586 反超 0.55**;SVG 0.392>HVG;OPT-2/5/9/10 全复现(CCI=0 仍画箭头,**4/4**);0 CUDA;无新重大错误。**Br5595 两片(669/670)都反超目标(0.683/0.586),K=5 正确**。SDD 6 片:507=0.476/508=0.497/509=0.471/510=0.482/669=**0.683**/670=**0.586**(均近/超 0.55)。

**151671(8/16,Br5595 K=5)完整核查**:SDD graphst **0.643 反超**(Br5595 三片 669/670/671=0.683/0.586/0.643 全反超);SVG banksy 0.470>HVG 0.384;**全部共性 bug 复现、无新 bug**(OPT-2 CCI=0 仍画箭头/per-domain 通路、OPT-5 original_domain、OPT-8①FATTY_ACID NES−1.54 耗竭+**OPT-8② 触发:最显著 OXPHOS 被字母截断丢**、OPT-9 真 5 doublet/max0.73、OPT-10 GRN regs 全非-TF);VLM 小字无串字;0 CUDA。
**决策(用户定)= 方案 A**:跑完 16 片 → 暂停 → 一次性全修(P0→P3)→ Run-2 验证。后续 DLPFC(672-676)做完整确认核查、3 个非-DLPFC(celltype_retina/starmap/her2st)做全量子 Agent 深读(新路径找新 bug)。**进度:8/16,151672 在飞,余 8 排队;不着急、自动续(checkpoint 抗重启)。**
**151672(9/16,Br5595 K=5)完整核查**:SDD graphst **0.647 反超**;SVG banksy 0.578≫HVG 0.339;全共性复现无新 bug(OPT-8② 又触发 OXPHOS 被截、QC 10 doublet/max0.72、GRN 全非-TF、CCI original_domain+0、VLM CCI 箭头+per-domain 通路含耗竭 P53、字体清晰无串字)。**Br5595 四片 669/670/671/672 全反超(0.683/0.586/0.643/0.647)**。进度 9/16,151673 在飞,余 7(674/675/676 + celltype_retina + starmap + her2st);3 个非-DLPFC 留全量深读。host 稳定(up1:23)、0 CUDA。

**151673 全量深读(10/16,Br8100 K=7,SDD graphst 0.648/NMI0.740 反超)**:**确认全共性、无新功能/科学 bug 类别**(OPT-0/2/5/6/8①②③/9/10/12/15 全复现;OPT-9 真 **24 doublet/max0.835**;OPT-8② 丢 OXPHOS adjP1.43e-12;OPT-5 cell72=original_domain 而 cell71 称 graphst_domains 自相矛盾;OPT-10 "TF"=YWHAZ/RPL6/PKM)。**3 小 NEW**:① VLM **图读器**把 domain4 marker 热图高/低读反(深红实为髓鞘 MBP/PLP1,VLM 漏)→ **修正"图读器永远更准"结论**(偶发、数据相关、不可修);② manifest 把 "Photorealistic" 标题贴错到数据仪表盘 01_overview(化妆,归 OPT-15 簇);③ `sdd_metric_bars.png` target-line 标注重叠串字(化妆,归 OPT-12 簇)。判定:无新 P0/P1,A2/A3 化妆级低优先,A1 只记 nuance。**K=7 全图一致无漂移**。**151674 深读已派(SDD 0.602/K=7 反超)**。进度 **11/16**(151674 完成 rc=0),151675 在飞,余 5(675/676/retina/starmap/her2st)。host up29min 无新重启。

**151674 全量深读(Br8100 K=7,SDD 0.602/NMI0.706 反超;SVG 下游 0.423>HVG0.292)**:确认全共性无新类(OPT-9 真 22 doublet/max0.835;OPT-8② 丢 OXPHOS adjP8.3e-10+KRAS_UP;OPT-8③ 标题"Top10 enriched(prerank)"画 0 显著的 prerank;OPT-8① GLYCOLYSIS NES−1.42 当 enriched;OPT-10 13"TF"全非-TF 全在资源文件;**本片 VLM 无串字**)。**三 sister-slice 项归位**:**A2(manifest 标题)+A3(metric-bars target-line 串字)673+674 都犯=确认 common 化妆;A1(VLM 热图高低读反)674 没犯=一次性**。**新立 OPT-16 化妆簇(P3 低优先、便宜)**:manifest 标题贴错 + metric-bars 串字 + paper-target 跨文件不一致(0.530 vs 0.55)→ 修 title 映射/标注挪位/target 单一来源,等核心修完顺手。**K=7 全图一致**。进度 11/16,151675 在飞(35/86 cell)。

**151675 全量深读(12/16,Br8100 K=7,SDD graphst 0.600/NMI0.686 反超;SVG 下游 0.449>HVG0.356)**:确认全共性无新类(OPT-9 真 19 doublet/max0.835;OPT-8② 丢 OXPHOS adjP1.32e-12 且把非显著 ESTROGEN_LATE/APICAL_JUNCTION 当显著;OPT-12 MT3 图例灰糊;OPT-16 target 不一致 0.530vs0.550)。**A1 确认一次性**(151675 真热图读对,不复发,仅 673)。**亮点(能力#1)**:graphst **盲选 PAS 胜出而 scout 文本排名列其第 5** → 盲信号正确逆转文本先验且超目标,合法盲选无泄露。**共性度小结(DLPFC 11 片+hypo)**:OPT-0/2/5/6/8①②③/9/10/15=100% 复现;OPT-12 串字 ~5/12=common;**11 片 DLPFC 全确认无新功能/科学 bug 类别**——新路径风险集中在 3 个非-DLPFC。进度 **12/16**(151675 rc=0),**celltype_retina 在飞(13th,KEY 非-DLPFC,待全量深读)**,余 151676/starmap/her2st。host up1:10 无新重启。

### ⭐ celltype_retina 全量深读(14/16 时回,首个全 8 功能跑通片,MERFISH mouse retina)
- **🟢 LEAKAGE-CLEAN(关键正面)**:cell_type(STAMapper **Acc 0.8712** 核实,盲选 4 选 1,**空间 GT 从未进预测路径**、只离线评分)+ deconv(spatialdwls,纯表达输入)**均盲态无泄露**。→ **盲选能力对参照型功能(cell_type/deconv)同样成立**,不止 SDD。
- **🆕 系统性根因第 4 次现身**:**cell_type 解读器谎称"无法命名 8 个类别"**,而标签就在 `stamapper_predictions.csv`。= **"解读器读截断 stdout/evidence-token 而非结构化结果文件"**这一 #1 根因(已含 pathway OPT-8②/QC OPT-9/deconv OPT-13)**第 4 次命中**。**修此一根因 = 一次性修 4 功能解读层**(Phase 3/4 最高杠杆、低回归——只改"读哪儿")。
- **OPT-5 更直接**:retina 的 CCI 模板重扫 obs、把 **GT `celltype` 真标签列**接进 SpaCCI 分组(比 DLPFC 抓 original_domain 更直接的泄露),**但被 OPT-14 的 0-interactions 掩盖**(未真正生效)。已存 memory。
- **OPT-14 复现**:mouse 用 Human LR 库 → 0 pairs。
- **复现 OPT-2/5/6/8/12/14/15/16;未复现 OPT-9/10/13**(本片 deconv **正确报成功**)→ 这 3 个**非 100% 普适、数据相关**。
- 真实指标:cell_type 0.8712(近 DV1 中位 0.90 / 旧 0.8643);SDD banksy 0.340/K6(MERFISH 弱 SDD,低正常)。进度 **14/16**(151676 rc=0 末片 DLPFC,SDD 0.573/K7),**starmap 在飞**(2nd 非-DLPFC),余 her2st。host up1:47 无新重启。

**151676 全量深读(末片 DLPFC 收口,Br8100 K=7,SDD graphst 0.573/NMI0.672 反超;SVG 下游 0.423>HVG0.249)**:**catalog 100% 稳定、无新类**(OPT-9 真 35 doublet/max0.830;OPT-8② OXPHOS adjP6.15e-06 从文本丢失;**OPT-8 nuance**:headline 图本片含 OXPHOS 一根 bar 但作非显著 prerank/中游 → 不是没画,是画成不起眼 prerank + 文本不提;OPT-12 本片干净=间歇坐实)。**DLPFC 12 片全收口**:OPT-0/2/5/6/8①②③/15=100% 复现,OPT-9/10 高频,OPT-12 间歇~4/12,**无任何新功能/科学 bug 类别**;SDD/SVG 指标全真、K 全图一致。进度 14/16,starmap 在飞(SDD banksy 0.573/K6 vs ADEPT 0.594 打平、graphst 0.561/K7),余 her2st。

### ⭐ starmap 全量深读(STARmap mouse 视觉皮层,SDD 主)——**无新 bug 类别 + 关键 catalog 精炼**
- **SDD 强**:banksy ARI 0.5734/NMI0.696/K6,**超 paper STAGATE 0.307(+0.266)**、≈ADEPT0.594;**盲选真实**:PAS 选 banksy(0.009<0.022)且 **K=6 由盲-PAS 选出(非强制 GT 的 7)**,盲赢=oracle。SVG 下游 0.477>HVG0.419,生物学对(Camk2n1/Cux2 皮层分层)。
- **🔑 条件性精炼(影响修法,Phase 4 重点)**:
  - **OPT-5 不复发** → starmap CCI **正确用 `banksy_domains` proxy**(非 GT)。**OPT-5 是条件性**:DLPFC(original_domain)/retina(celltype)中招,starmap 没中 → 修法须查清触发条件、确保永远用预测/proxy 列。
  - **OPT-10 是 human 列专属** → starmap GRN **正确用 mouse `mm_mgi_tfs.txt`**;**只需清 human `hs_hgnc_tfs.txt`**(Lambert2018),mouse 列没问题。
  - **OPT-14 是 starmap 头号 bug、完全触发** → mouse 用 Human CellPhoneDB→`possible_lr_pairs=0`→CCI=0 是**物种错配伪零**(非生物零);human 上 Human 默认碰巧对。P0。
- **复发** OPT-0/2/6/9(10 doublet 文本读 top-12 说 0)/OPT-8②③(结构复发但**零影响**:ORA 全不显著)/OPT-15;**未现** OPT-5/10/8①/12。
- **🆕 小 one-off**:scout 对无 H&E 的 STARmap 误标 `has_he_image:true`,但**零下游影响**(topology 正确回退 Moran's I)。良性,低优先。

### 🔑 catalog 普适性分级(starmap+retina 揭示——非全 OPT 都 100%)
- **100% 普适**:OPT-0(K 目标=GT)、OPT-2/6/15(VLM 捏造+闸门误标)、**系统根因**(解读器读截断 stdout 非结果文件,横跨 pathway/QC/deconv/cell_type/CCI)。
- **条件性**:OPT-5(CCI 接 GT,starmap 用对了 proxy)、OPT-8②③(有显著项才有害:DLPFC OXPHOS 严重/starmap 无显著则无害)、OPT-9/13(数据相关)。
- **物种相关**:OPT-10(仅 human 列污染)、OPT-14(mouse 致命/human 碰巧对)。
进度 14/16,starmap 深读完,her2st 在飞(末个)。

### ⭐ her2st 全量深读(末个,HER2+ 乳腺癌 ST,SVG 主)—— **Phase 2 收官 16/16**
- **无新 bug 类别**。**SVG 主指标正确+无泄露+超 HVG**:下游 ARI **0.1301**(重算一致)vs HVG 0.0916(+42%);GT 只用于最终评分,SPARK-X/下游 Leiden 无 GT(cell60/73 禁 GT)。top SVG 生物学对(ERBB2/KRT19/FASN/GRB7)。SDD 低(0.179/K4)是肿瘤难组织诚实结果,真跑无替身。loader/ST/TF 路径干净。
- **🔑🔑 OPT-5 触发条件锁定**:her2st 也不复发(用 graphst_domains)。结合 starmap → **OPT-5 触发 = GT 列名是否撞 name-scan 模式**(扫"celltype"/"*_domain"):DLPFC `original_domain`✓、retina `celltype`✓ 撞 → 抓 GT;starmap/her2st GT=`label`✗ → 用 proxy(对)。**修法 = 显式用 latest_celltype_col 根治**。
- **OPT-0 更锐**:SDD K hardcode vs **SVG-下游-metric K=GT 派生(core8_figures.py:817,"used only for scoring")**——后者评分专用、合法。
- **复发** OPT-0/2/6/8②(丢 #1 MTORC1 adjP2.9e-5)/8③/**10(human P4HB/NME1 非-TF)**/16;**未复发** OPT-5/9/12/14;**OPT-15 降级=manifest-only**(notebook 内诚实声明"未跑一致性核查",误标只在 manifest 标志)。
- **🆕 小 one-off**:① her2st(ST)被 `platform_aliases.py:8` 硬映射成"visium"(工具匹配用,有意)→ 传到标题;② CCI=0 = 2000 基因位置头切片饿死 CellPhoneDB(诚实空,非新 bug)。

## ✅ Phase 2 收官 —— 16/16 全量深读完成
**全程无新功能/科学 bug 类别。** catalog 定型:OPT-0~16 + 系统根因(解读器读 stdout 非结果文件)+ 普适性分级 + OPT-5 触发条件。下一步 Phase 3:逐 bug 来源(读码验证)→ 修法 → 是否合理。
**151672 全量深读(确认全共性、无新 bug 类别)精炼点**:① **OPT-8② 坐实落在 #1 命门**:OXPHOS(adjP **1.12e-18**,比第 2 名强 13 个数量级)被 `top_ora_pathways` 的**字母前 10 截断**丢掉、cell 65 从未提它。② **OPT-8 新角度**:headline 图 `pathway_top_terms.png` 画的是 **prerank(0 显著)**而非 ORA → 结构性展示了"非显著"那套、还把 OXPHOS 降到第 11;标题"enriched"盖在 6 条负 NES 上 + 顶栏标签被截。③ **新:VLM 一致性闸门误报** —— manifest 把捏造的 `01_overview` 标 `consistent:true`(本该抓捏造的检查反而漏过)→ 修 VLM 时一并修该检查。④ **OPT-12 串字 672 也犯**("TMS810"→TMSB10、"SPECES"→SPECIES)→ 比想的更常见。⑤ 亮点:**VLM 读图器(cell 19)读 doublet 范围比文本解读器(cell 18)更准** → 坐实 OPT-9 根因在"文本解读读 stdout"、读图器没问题。真图(SDD0.647/SVG0.578/K=5)全准。

#### 🆕 新角度立项 + 修复评估(151672 深读催生;修不修/怎么修/值不值)
| ID | 新发现 | 需要修吗 | 怎么修 | 值得吗 |
|---|---|---|---|---|
| **OPT-8③** | headline 图 `pathway_top_terms.png` 画的是 **prerank(0 显著)**而非 ORA → 头条展示"非显著"那套,#1 命门 OXPHOS 被降到第 11 | **是**——报告头条等于展示了错误分析 | pathway 出图代码:**headline 改画 ORA 显著集(按 adjP 排序),OXPHOS 等必须出现**;或并列且标清 prerank vs ORA | **值得,且便宜**——并入 OPT-8 pathway 一次性修 |
| **OPT-15** | VLM **一致性闸门误报**:`_vlm_consistency_check` 把捏造的 `01_overview`(假 CCI 网络)标 `consistent:true`(本该抓捏造的检查反而放行) | **半** —— 主修在源头(OPT-2/6 不捏造),闸门只是兜底 | **主**:OPT-2/6 抑制捏造(CCI=0 不画、per-domain 未算不画)→ 闸门无物可放行;**次**:给闸门加**确定性守卫**(interactions=0/未算 → 直接判该面板 inconsistent)。**别去硬修 LLM 图-数对比**(那个难、易钻牛角尖) | **兜底加确定性守卫值得;硬修 LLM 检查不值得**(源头修更优) |
| OPT-8②(强化) | 字母截断**精准砸中 #1**:OXPHOS adjP **1.12e-18**(强第 2 名 13 个量级)被丢、解读全程没提 | 是(已立项) | 见 OPT-8:head 前 sort + 取 FDR<0.05 | **高值**——不修=报告埋掉最重要的生物学发现 |
| OPT-12(更新) | 串字 **2/8 片**(510+672:TMS810/SPECES)→ 比想的更常见,非纯一次性 | 是(便宜) | 提示词加"大字清晰、不重叠、完整渲染" | 值得(提示词一行,顺手) |

**评估小结**:OPT-8③ 并入 pathway 修(便宜高值);OPT-8② 是 pathway 修的**最高动机**(埋掉 #1 发现);OPT-12 升为常见、顺手修;**OPT-15 不单独硬修**——源头(OPT-2/6)修好后闸门基本无用武之地,只加个"空数据=判不一致"的确定性守卫即可,**硬修 LLM 图-数一致性检查属牛角尖、不值得**。

### 🔬 全 9 片 VLM 预测图系统审计(2026-06-22,3 子 Agent 读全部 ~63 张图,逐元素接地 vs 捏造)
**总判定:VLM 图"大部分元素是捏造的"——跨过了"不能大部分都不对"的红线,必须修。** 跨 9 片 ~104 个评分元素:**≈36 准 / ≈68 假(≈65% 捏造)**。
- **准的只有"骨架":** 域数=GT K(8/7/7/7/7/5/5/5/5 全对)+ top-SVG 基因**名字**(各片 rank1-11 全对)。这两类是真数据,VLM 读对了。
- **假的是骨架之上的一切定量/空间/关系结构(文字推断坐实):**
  1. **CCI 假精确数值** —— 每片 01_overview 都画箭头 + 强度值(范围 **0.39–0.85**)+ 0-1 强度图例,而真 CCI `interactions=0`。**最露骨的"凭空造测量值"**,直接违背本片自己的 `cci_result.v1.json` 和报告(报告诚实写了 proxy/0)。
  2. **per-domain 通路活性热图(01)+ region-specific 通路空间图(06)** —— 每片都有,而通路只跑了**全局**单条 ORA/prerank(无 per-domain、无空间)。通路名是真的,per-domain/空间结构是编的;**06"区域特异通路"是最以假乱真的一类**。
  3. **per-domain marker→域 映射(03)** —— 把全局 top-5 SVG 按 rank 1:1 套到各域。**关键反证**:DLPFC 其实**算了真的 per-domain marker 热图**(`figures/domain_marker_heatmap_graphst_domains.png`),但预测图**无视它、复用全局 SVG**,且与真热图矛盾(如 151509 真 domain1=TMSB10/NEFL,预测 D1=SCGB2A2)。→ **修法可直接喂真热图的 per-domain top markers**。
  4. **形态错** —— 圆形/啮齿全脑冠状团块,而非人类 DLPFC 皮层条带(509/510/669/670/671/672 尤明显)。
  5. **编造生物学标签**:celltype_hypo 编出 Tanycytes/OPCs/Pericytes(STAMapper 输出里没有)+"Cell type 1…16"(真 11/12)+ 解剖区名 PVN/DMH/…;**151510 给每个域编皮层层名**(Superficial/Mid/Deep/White matter,无任何标注支撑)。
- **OPT-15 全 9 片复发**:`manifest.json` 把最捏造的 `01_overview` 标 `consistent:true`,02-06 panel `null`(没查)。
- **OPT-12 串字 ~4/9 片**:672(TMS810/SPECES)、671(Venter VI←Layer VI)、celltype_hypo(Sin←Sln / VHM←VMH)、510(标题"dlpfc15510"掉位 + CCI 标题"DDJJ-CELL-CELL"乱码)。→ 确为常见。
- **最坏 3 片 = 509/510/669(mostly-fabricated);507/508/670/672 = mixed;** 无一片"大部分准"。

### 🎯 提示词工程修法 —— "内容管死、风格放开"(回应用户:精确绘图但不指导风格)
**根因**:Cartographer 只拿到**名字清单**(基因名/通路名/工具名/K),缺**定量/空间真值**,于是编出看似合理的定量关系。修法 = **prompt 只喂真的、显式禁造、内容与风格分区**。落点 `agent_runtime/core8_visualization.py`(prompt 构造)。

**★ 核心机制(用户定调 2026-06-22):提示词由"提示词作者 Agent"动态编写,而非静态模板。**
当前是固定模板硬塞名字清单 —— 这正是捏造之源(给名字不给真值 → image2 脑补)。改为:**一个 Agent 读"推理的文字信息"(各功能真实 findings + `analysis_report` 里的解读/推理文本),据此编写更准确、更精确的 image2 提示词**。它把推理结论**翻译成精确、显式、接地的绘图指令**——例如把"CCI 实测 0 个互作""通路仅全局未做 per-domain""真 per-domain markers=domain1:TMSB10/NEFL…"这些**推理出的事实**写成明确的"画什么/不画什么",而不是丢一串裸名字让 image2 猜定量关系。
- **输入**:① **推理文字信息**(per-function findings + 解读报告);② **确定性 DATA CONTRACT**(从结果文件抽取的硬事实,作**护栏**,防止 prompt 作者 Agent 自己再幻觉)。
- **产出**:一份**内容锁定、风格自由**的 image2 prompt —— 只陈述真事实、显式标零/未算、逐字标签、明文授予风格自由。
- **护栏**:prompt 作者 Agent **不得违背 DATA CONTRACT**(确定性部分);其产出的 prompt 再经下面 #6 确定性守卫复核(CCI=0 却写了通信?→ 打回重写)。
- **为什么用 Agent 而非纯模板**:精确性来自**推理**——Agent 能判断"这个功能这次到底算出了什么、哪些是空的、真 per-domain 数据在不在",并据此措辞;模板做不到这种按数据情形自适应的精确表达。

**下面 1-6 = 这个 prompt 作者 Agent 编写时必须落实的内容规范(及其护栏):**
1. **DATA CONTRACT 从结果文件构造(非叙事文本)**:逐功能只写**已算出的事实** —— SDD: K+(可选)真域图作几何参照;SVG: 精确基因名;pathway: **全局**显著项(按 adjP 排序,标注"whole-tissue global");CCI: `interactions==0`→写"**NO cell-cell communication detected**";per-domain markers: **有真热图就喂其 per-domain top markers**,没有就不画。(此为 Agent 写 prompt 的**事实底座 + 护栏**)
2. **准确性硬约束(prompt 明文)**:
   - "只渲染 DATA 段里的事实;**不得编造**任何 DATA 段未给出的数值/强度/百分比/per-domain/per-region 值。"
   - "**没有数值就不画**该量的色标/箭头/强度尺。"
   - "标 `[NOT COMPUTED]`/`[ZERO]` 的:画成 'not detected'/留空,**绝不**填合理值。"
   - "基因/标签字符串**逐字照写**(拼写正确),不缩写、不臆造。"(治 OPT-12 串字)
3. **源头抑制易造假面板**:CCI=0→无通信面板/箭头(或仅一句"none detected");pathway 全局→**无 per-domain 热图、无 region-specific 空间图**,只画 1 张全局条形;per-domain marker 仅当真 DE 存在才画。
4. **形态=内容(非风格)**:用**文字描述真实组织几何**("不规则细长皮层组织、平行分层带,**非**圆形全脑冠状")+(可选,更强)把真域图 `spatial_overview_*.png` 作 image2 参考底图;**只约束形状,不碰画风**。
5. **风格自由(明文授予)**:"配色/纹理/艺术渲染/构图/美观**完全自由**;约束**仅**在内容事实(标签/数值/计数/哪些面板存在),不在风格。"→ 正是用户要的"风格让 image2 自己来"。
6. **修一致性闸门(OPT-15,确定性守卫)**:生成后对 DATA CONTRACT 的**确定性部分**核验(CCI=0 却出现通信?通路全局却出现 per-domain?)→ 命中即判 inconsistent/重生成;**不做 LLM 图-数软对比**(牛角尖)。
**优先级**:**★核心机制(prompt 作者 Agent)= P0 主梁**——它读推理文字信息编写精确 prompt,#1-#6 是它必须落实的规范;其中 #1/#3(源头喂真+抑制空面板)是根治"文字推断"的内核,#2(硬约束)+#4 几何 + #5 风格分区 = prompt 模板要求,#6 守卫做产出复核。同批一次性改。**预期**:骨架保持准、捏造的 CCI/per-domain/region/形态全部消失,**画风不变**,且因 Agent 按数据情形自适应措辞 → 比模板更精确。

**7/16 + #R1-1 重启再现 + celltype_hypo(首个 cell_type 片)**:
- **#R1-1 再现**:主机在 celltype_hypo 跑完(rc=0)、刚 LAUNCH 151671 时**再次重启**(serial 单 GPU 任务也会触发随机 WSL2 重启,非 2-并行所致)→ driver 被杀。**checkpoint 救场**:重启 driver 后 SKIP 7 片、从 151671 续(删了半截的 151671)。**结论:重启无法靠串行根除,但 checkpoint 让续跑无损。**
- **celltype_hypo(7/16,首个全 8 功能片)**:cell_type/deconv 不再 BLOCKED。**cell_type STAMapper Acc 0.881,反超目标 0.863** ✅;deconv 首次真跑(cell2location/tangram);SVG 下游 0.625>HVG;SDD 选 novae、ARI 0.09(MERFISH 非 SDD 基准,偶发低);**confidence=low**(QC scrublet 失败回退 + pathway 0 显著拖低,诚实 min-across);0 CUDA。

**celltype_hypo 深读结论(首个 cell_type 片,暴露 cell_type/deconv 路径新 bug):**
| ID | 级别 | 问题(代码定位) |
|---|---|---|
| **OPT-13** | 🔴**MAJOR新** | **deconv 解读器把成功误报成失败**:报告称 deconv CSV"空/pipeline 失败"还建议装 quadprog,但真实 `deconvolution_result.v1.csv` 有 **20000×12、行和=1、argmax==GT 占 80.25%**(DWLS 真好结果)!解读器读截断 stdout 幻觉出"失败"且自评 confidence=high(自相矛盾)。**同 OPT-8/9 根因(读 stdout 不读 CSV)→ 一并修**。把好结果当垃圾扔了。 |
| **OPT-5↑** | 🔴**代码定位** | **CCI GT-celltype 泄露坐实**:CCI 的 cell_type = GT celltype(500/500;45 处 GT≠预测时 CCI 100% 跟 GT)。根因 `analyst_agent.py:1106-1118` **无视 orchestrator 传的"预测列"参数**(orchestrator.py:1353-1366 还特意注释"never GT"),改去 obs 里 name-scan 第一个含 "celltype" 的列 → 抓到原始 GT。**模板悄悄破了 orchestrator 的防泄露闸**。Phase2 前必修。 |
| **OPT-14** | 🔴**新** | **core8 CCI 物种硬编码**:对小鼠数据传 `species=Human/CellPhoneDB` → LR 对=0 → interactions=0(本片泄露因此"恰好"没出分)。**= MOSTA 物种 bug 在 core8 路径复现 → core8 CCI 不自动判物种**。修=把 DataScout 检出的物种传给 CCI 适配器。 |
| **OPT-2↑** | 🟠 | VLM 还**编造 cell-type 名册**(06_celltype 画 Tanycytes/OPCs/Pericytes 这些 STAMapper 没输出的;07_composition 画"16 种"实际 12/11)+ pathway-activity 瓦片(pathway 0 显著)+ 杜撰解剖核团名(PVN/DMH…)。 |

**复现**:pathway 图标题"enriched"但 0 显著(图文不符)、VLM 小字/串字/泛化 brain 形态。**未复现**:**OPT-10 GRN TF 污染在小鼠没犯**(top regs Klf4/Sox6/Esr1/Isl1 都是真 TF)→ OPT-10 疑为 **human TF 表特有**。
**✅ 真实结果很强(独立核实)**:**cell_type STAMapper Acc 0.881 反超 0.863**(macro_f1 0.638,差距=稀有类非坍缩,诚实报);**deconv 真实 80% argmax-vs-GT、合法单纯形**(只是解读骂它失败);SVG 0.625>HVG;SDD novae 0.09 诚实报低;confidence=low 机制诚实(min)。
**核心升级**:"解读器读结果文件"这一修现在**治 pathway(OPT-8)+QC(OPT-9)+deconv(OPT-13)三处**——杠杆更高了。

**后续 output 的核查方式(省 token)**:不再每片做 89-cell 全量复审;改**轻量定向核查**——只看 OPT-0/2/5/6/7 这几个已知项**是否复现**(确认共性)+ 是否冒出**新的 critical**。全量复审留作抽查。

> **总评(151507+151508):数据接地的分析科学、自洽、诚实;方法选择真盲;主要问题 = K 取自 GT(OPT-0)+ VLM 预测图编造未计算内容(OPT-2/6)+ 解读器没读 CSV(OPT-7)。**

| ID | 级别 | 角度 | 问题 | 优化方向 |
|---|---|---|---|---|
| **OPT-1** | 🔴MAJOR | VLM预测图 | Cartographer 把域图画成 blob/放射状,**与真实 layered 皮层带矛盾**(scout 自判 layered high-conf;真实图是 L1–6+WM 斜带) | 把真实域图几何/topology 标签喂给 Cartographer,预测图须随真实结构 |
| **OPT-2** | 🔴MAJOR | VLM预测图↔数据 | overview 画了域间 CCI 箭头+分数(0.41–0.74)称"来自 CCI 分析",但**真实 CCI=0 interactions**(SPACCI 0 LR)→ 凭空捏造 | `interactions=0` 时**抑制 CCI 箭头**或标"无实测互作" |
| **OPT-3** | 🟡minor | VLM预测图 | 预测的 MBP/PLP1(WM marker)画在下方 L5/L6,真实在右上 WM 角 | illustrative,低优先;同 OPT-1 修 |
| **OPT-4** | 🟡minor | 泄露隐患(非现行) | `result.json→result_arbitration` 有第二套 GT 排名(`strategy:ground_truth_metrics`,用 ARI 选 stagate),与盲选 graphst 不一致。**当前没暴露给用户(报告正确显示 graphst)→ 无现行泄露**,但是隐患:若有消费方读它当"agent 的选择"就变泄露 | 改名 `oracle_offline_scoring` + 断言永不回读进 agent 选择 |
| **OPT-5** | 🟡minor→**Phase2重要** | 跨功能/泄露隐患 | cell 74 称 CCI 按 `graphst_domains` 分组,但 run_log 实际用 `col=original_domain→cell_type`(**用了 GT 域列当 cell-type 源**)。这里 benign(CCI=0 不评分),但**对 IPMN/MOSTA CCI 基准会变泄露** | CCI 接**盲 `graphst_domains`**(非 GT original_domain)+ 改 cell 74 叙述 |

**✅ 已验证良好(151508)**:CUDA 恢复彻底(真 GraphST 训练,无 PCA+KMeans 替身);盲选正确且每步有 Evidence&Validation 说明;诚实(`sdd_metric_bars` 公开显示 graphst 0.497 低于 oracle stagate 0.537 与目标 0.55,无 GT 调);数字全链一致(notebook↔report↔csv↔run_log);gating 诚实(cell_type/deconv 因无参考 BLOCKED);真实图生物学自洽(MBP/PLP1 在 WM);解读谨慎(标注 bounded-smoke);预测图都带"AI 生成示意非实测"免责。

#### 151507 复审追加(含一个🔴CRITICAL,我此前漏判)
| ID | 级别 | 角度 | 问题 | 优化方向 |
|---|---|---|---|---|
| **OPT-0** | 🔴**CRITICAL** | **泄露(K)** | **域数 K=7 取自 GT**(`orchestrator.py:839-852`:`ground_truth_n_classes` 为**主**源,`n_classes_source="ground_truth"`;盲 silhouette 仅 fallback,151507 `suggested_n_classes=None`→用了 GT K)。**方法选择是真盲(PAS),但簇数 K 是 GT 来的**——笔记本"never the ground truth/全盲"的措辞**被夸大**。K 实质影响聚类与 ARI。(注:给 K 是 SDD 基准常规惯例,且代码设计本意是部署无 GT 时回退盲 K;但 benchmark 跑用了 GT-K,须诚实披露) | (a)benchmark 也用**盲 K**(让 benchmark 走与部署同一条盲路径,得"真实部署数")**或**(b)显式披露"K 来自 GT 类数,仅方法选择是盲" |
| **OPT-6** | 🔴MAJOR | VLM预测图↔数据 | `03_domain_identity.png` 画了**每域→marker 映射表**(域1=MBP/PLP1/MT3…),但**从未做过 per-domain DE**(只有全局 SPARK-X 排名);且图**与自己的 caption 矛盾**(cell 39/42 明说"No domain-to-marker mapping is asserted here") | 用真实 per-domain DE/heatmap 给预测图,或去掉具体 marker 标签使图文一致 |
| **OPT-7** | 🔴MAJOR | 证据没写进对应地方 | pathway 解读(cell 65)说"没列出 5 条显著通路",给的 8 条"候选显著"集**大多不是真显著**;真实 5 条 FDR<0.05(Androgen Response/EMT/Estrogen Early/Late/MYC Targets V1)**就在 `pathway_ora_result.v1.csv` 里没被读**——解读 LLM 只看了截断 stdout,没读 CSV | pathway 解读须**读 `pathway_ora_result.v1.csv`**,报准确 5 条显著项+adj-p+overlap 基因 |
| (确认) | — | — | 151507 也确认 **OPT-2(VLM 捏造 CCI 箭头,真 CCI=0)** + **OPT-5(CCI 用 GT `original_domain` 当 cell-type 源)** + 预测图 manifest **5/6 panel `consistent:null` 未做一致性检查**(overview 还误标 true) | 同上;并对**所有**预测 panel 跑图↔数据一致性检查 |

**✅ 151507 也验证良好**:真实数字全链一致(graphst 0.476/0.669、stagate 0.523/0.675、QC 4221×33538、SVG/pathway/GRN 均对得上 CSV);**方法盲选真实**(PAS 选 graphst,公开 oracle 天花板 stagate 0.523);真实结果图正确(GT-vs-pred 显示 DLPFC 斜带层);`02_domains.png` 预测图**确实对应**真实 7 域层状结构;gating 诚实。

> **致用户的更正**:我此前说"K 是盲估、不取 GT"是**错的**(OPT-0)。准确表述:**方法/工具选择是真盲(已证,graphst 由 PAS 选、主动放弃高分 stagate),但 benchmark 模式下簇数 K=7 取自 GT。** 这是深度复审的价值——抓到我漏的一处真实泄露路径。

**深度分析(151507 vs 151508,用户要求)**:
- **结论:151508 的"差"只差在 SDD 一个功能,根因是 GraphST CUDA 崩溃污染,非数据/算法本身。** 6 个执行功能全部 `[OK]`,与 151507 同;只有 SDD 被污染。
- **151507(干净基线,confidence=medium)**:SDD graphst **0.476**/stagate 0.523(盲 PAS 选 graphst,近目标 0.55);SVG banksy>HVG ✅;pathway gseapy(ora_sig=5);CCI=**proxy**(`original_domain→cell_type`,n=500 子采样,coverage 非基准);GRN grnboost2(4186 边/14 TF);cell_type/deconv BLOCKED(无参考)。
- **151508(confidence=low,Agent 自知差)**:SDD **GraphST CUDA 崩**→退 stagate→ARI 0.197(graphst 0.179/stagate 0.197 双 LOW);**但 SVG 0.424>HVG ✅、pathway/CCI/GRN 均正常,与 151507 同级,未受影响**。
- **铁证(为何 0.197 是污染而非真实)**:同个体 Br5292 相邻片,**151507 的 stagate=0.523 vs 151508 的 stagate=0.197**——同工具同组织差 0.33,唯一区别就是 151508 的 CUDA 崩 → 0.197 是崩溃污染,不是该片真实难度。
- **✅ 两个正面能力被验证**:① **诚实**——崩了不伪装(`rejected unsafe fix-step`),改真 stagate + 盲 PAS;② **校准**——自报 `overall_confidence=low`,Agent 知道自己这片差。
- **处理**:151508 只需 **1 并行重跑 SDD** 即恢复(其余 5 功能无需重跑)。这进一步指向 #R1-3 的建议:**SDD/GraphST 独占 GPU(1 并行)**。
- 暴露的问题清单:_(执行后填)_
- 修复:_(填)_
### Run 2 — 待定(Run 1 triage 后规划)

---

## ⑦ 第一轮修复执行结果(2026-06-23,fix/run1-round1 分支,全 TDD)
> 用户拍板范围 P0+P1;授权我自主推进到 **Run-2-ready 即停**(不启动 Run-2,留待讨论)。每个 fix 严格 TDD(RED→GREEN→wire→regression),逐条 commit。详执行日志见 `.planning/2026-06-22-run1-autonomous/progress.md`。

**已提交 12 处修复**:
1. #1a 系统根因双截断(interpreter result_artifacts 独立不截断字段 + orchestrator 两处副本) | 2. #1b/OPT-9 QC token 加 n_predicted_doublets/max | 3. OPT-8②③ pathway ORA 排序 + headline 画 ORA 显著集 + caption 同步 | 4. OPT-17 PAS 退化 floor(选择器跳过 n_domains≤1) | 5. OPT-2/6/15 VLM suppress-empty(`_eligible` 真接 condition)| 6. OPT-6 per-domain→全局/集体措辞 | 7. OPT-5 CCI 按预测列分组、守卫只认 GT 词元 | 8. OPT-19 round-1 CCI 表达选基因 + DERIVE cap 注册 | 9. OPT-14 CCI 物种↔库耦合(mouse→CellChat,避 CellPhoneDB hard-stop)| 10. OPT-18① deconv Gini marker 签名 | 11. 2K 默认(2048×1152)| 12. **OPT-19 round-2 LR-库感知**(保护 LR 基因不被砍切——纯表达会系统性丢低表达 LR 基因;IPMN/MOSTA 均触发砍切)。

**回归门(严谨,基线 diff)**:① 首轮全量 1679 通过 / 41 失败 → 在修复前基线 78755a3 重跑这 41 个:**40 预存在**(audit/manifest/scope/scGCO 等数据&环境依赖)、**仅 1 真回归**(CCI 基因选择)。② 修 OPT-19 round-2 后**最终全量门 = 1684 通过 / 40 失败**:那 1 个真回归已消、**0 新增**、现失败集 ⊆ 已证预存在的 40(集外=0)。**坐实 12 处修复净零回归**。40 预存在分类:30 audit/manifest/scope 报告类 + 3 scGCO(numpy env)+ 2 deconv-supplement(file_count 数据漂移)+ 5 单点(SDD token/platforms/inject/prompt_injection/tools_schema)——均与本轮改的 10 个源文件逻辑无关。

**#1-3 科学裁决(维持现状=最优)**:#1 OPT-18 只做 ① marker、**DEFER ②③**(③ 与 max_spots=120 硬崩冲突、需 Run-2 迭代);#2 OPT-14 **CellChat**(留 SpaCCI 主线、人/鼠各对各 target);#3 Gini **Python 自算**(可 TDD、零 API 漂移、同一统计量 + provenance 诚实标注)。

**未做(用户范围决策 P2/P3)**:OPT-18②③、prompt-author Agent(用确定性 DATA CONTRACT 替代)、OPT-10(TF junk)、OPT-20(mouse pathway GMT)、OPT-16、QC pct_counts_mt。

**关键诚实点**:CCI(OPT-5/14/19)+deconv(OPT-18)仅 helper 层 TDD,**端到端指标回升靠 Run-2 验证**(R 子进程 + 离线打分)。Run-2 = 4 代表数据集(dlpfc151673/seqfish+/ipmn/mosta),driver 已就绪(`scripts/run2_validation_driver.py`),**待用户讨论后启动**。

---

## ⑧ Run-2 验证结果 + Round-2 共性错误编录 (2026-06-23 全自主, 全 8 唯一基准)
> Run-2 跑全 8 唯一基准(12 DLPFC→dlpfc151673 + seqfish+/ipmn/mosta + starmap/her2st/retina/hypo),round-1-fixed 代码。逐片深读(流程+图+VLM图文对应+离线打分 vs Run-1/RED)。详 `.planning/.../progress.md`。

### ⑧.1 引擎层修复全部验证有效 ✅ (round-1 成果)
| 修复 | 验证 | 证据 |
|---|---|---|
| **OPT-14** mouse CCI | ✅✅ 决定性 | mosta 0→50(9 鼠通路 Igf2→Igf2r)、starmap 0→29、hypo 0→50,全 species=Mouse/database=CellChat(Run-1 全 0=CellPhoneDB 崩) |
| **OPT-19r2 + OPT-5** human CCI | ✅ | ipmn 0→50 互作/17 通路,proper-F1 0→**0.214**(Notch/TGF-beta/Wnt 命中) |
| **OPT-18①** deconv | ✅ 部分 | seqfish+ JSD 0.156→**0.148**(Gini marker 263 基因生效;需 DEFER 的②③闭合到 0.064) |
| **OPT-8②③** pathway | ✅ | dlpfc OXPHOS adjP=1.43e-12 命名 + matplotlib「Top 11 ORA」图正确 |
| **OPT-9/#1b** QC | ✅ | dlpfc doublet 24/max0.835 进报告 |
| **SDD/SVG 不回归** | ✅ | dlpfc SDD 0.633(GraphST 随机)/SVG 0.4886;starmap SDD 0.5734/SVG 0.4772;her2st SDD 0.1793/SVG 0.1301 —— 全与 Run-1 一致或随机内 |
| **cell_type** 真分 | ✅ | retina 0.8686、hypo 0.8551(STAMapper 全量 --benchmark;hypo vs Run-1 0.881 = GNN 随机) |

### ⑧.2 Round-2 共性错误编录 (Run-2 暴露的下游 bug, 不污染引擎产出)
| ID | 现象 | 证据(数据集) | 来源(file:line) | 修法 | 合理性/风险 | 优先级 |
|---|---|---|---|---|---|---|
| **R2-D** | CCI pathway-F1 打分器**不读预测 pathway 列**,只用 6 条硬编码 ligand/receptor→keyword 规则 → 把真实恢复误报 F1=0 | ipmn(proper 0.214 但 proxy 0)、mosta | `cci_metrics.py:122 _keywords_for_interaction`+`_LR_PATHWAY_RULES:20`;`score_pathway_f1` 找不存在的 coexpression_score 列 | part1:用预测 `pathway` 列 tokenize 并入 keywords(恢复 ipmn);part2:CellChat↔KEGG 规范化别名(鼠,需有据来源否则缓做,守不刷分) | 打分器=offline 工具非 product;修=纠正读真产出,非 gaming | **P0(否则 CCI 恢复不可见)** |
| **R2-A** | CCI 解读器"insufficient output"(拿不到结果文件)尽管引擎产出 50 互作 → 级联致 VLM CCI 面板被抑制 | dlpfc/ipmn/seqfish/retina/hypo(几乎全 CCI 片) | **核对修正**:#1a 确为 CCI 调了 result_artifacts,但 `orchestrator.py:_result_artifacts_excerpt:178/221` 只读 findings 里**前 max_files=3 个** csv/json,CCI 的输入/中间文件(expression CSV/coords/proportions)排在 cci_result.v1.json **之前**→结果文件被挤出(dlpfc 实证:解读器看到 10000-基因表达阵却没 cci_result)| `_result_artifacts_excerpt` **优先排序 result 文件**(名含 result/*_result.v1.*)再取 max_files | 通用低风险(惠及所有 result 被输入挤出的步骤)| **P1** |
| **R2-C** | VLM pathway 面板**编造精确 FDR 数值**(dlpfc 6.21/4.38/3.27 与 prerank/ORA 真值全不符) | dlpfc(证)、ipmn/her2st(同代码路径) | `core8_visualization.py:81`(只取 Term 名不取值)+`:185`(提示词要 bar legend)→ image2 凭空填;`:237` STRICT HONESTY 只禁编名字不禁编数值 | DATA CONTRACT:VLM 禁渲染精确数值/数值轴(定性);精确数留确定性 matplotlib(已对) | 源头修(不喂无据数值);提示词加 NO-numeric | **P1** |
| **R2-E** | VLM composition/celltype 面板编造解剖+细胞类型;**严重度依赖数据集** | seqfish+ 严重(71 皮层 spot 画整鼠脑+16 类 vs 真 6)、retina 温和(12 类匹配数据+真视网膜分层) | `core8_visualization.py` composition/celltype findings + 提示词 | DATA CONTRACT:约束到实际预测类型 + 不外推组织范围 | 源头修;seqfish 类跨组织外推=主害 | **P1** |
| **R2-B** | VLM pathway 画 prerank(只1显著)非 ORA 显著集(OXPHOS) | dlpfc/ipmn/her2st | `core8_visualization.py:77` `src = pr or ora`(偏 prerank)+`head(4)`无显著筛 | 改 `ora or pr` + 按 adjP 排序取显著(复用 OPT-8②) | 低风险;matplotlib 图已对 | **P2** |
| **OPT-20** | 鼠数据跑 human `h.all.v7.0.symbols.gmt`,无 species caveat,且套肿瘤通路(脑组织 claim KRAS tumor) | mosta/starmap/hypo(全鼠 pathway) | pathway adapter GMT 选择无 species 分支 | 配 mouse Hallmark GMT 或 ortholog 映射 + 报告保留 species caveat | 中等(改 pathway 主路) | **P2** |
| **R2-F** | retina CCI groupby=None → 0 互作(retina-specific,hypo/ipmn/mosta 正常) | retina(仅) | 待查(retina cell_type 列接线/500基因) | 查 retina 预测 cell_type 列为何没传 CCI;低危(retina CCI 非基准) | 低 | **P3** |
| **OPT-10** | GRN junk TF | human 可见(dlpfc);鼠 mm_mgi 干净(starmap Cux2/Egr1 真) | `hs_hgnc_tfs.txt` 含 junk | 外科删 human junk 行 | 低;鼠不可见 | **P3** |

### ⑧.3 Round-2 修复顺序 (TDD, 无暂停)
1. **R2-D**(P0)CCI 打分器读 pathway 列 → CCI 恢复可见(ipmn 0.214,mosta 待 part2)
2. **R2-A**(P1)CCI 解读器纳入 result_artifacts → 解除"insufficient" + VLM CCI 面板恢复
3. **R2-C + R2-E**(P1)VLM DATA-CONTRACT 禁编造数值/解剖/细胞类型(一起,同 core8_visualization)
4. **R2-B**(P2)VLM pathway 用 ORA 显著集
5. **OPT-20**(P2)鼠 pathway GMT/ortholog + caveat
6. **R2-F/OPT-10**(P3)retina CCI groupby 查 + GRN human junk 删
> 每 fix RED→GREEN→wire→regression→commit→回头检查。修完 → Run-3(全 8 或代表集)验证。

---

## ⑨ Round-2 修复 + Run-3 验证 = 完成 (2026-06-23 全自主)
> 第 2 个 analyze→fix→validate 循环。round-2 共性 bug 修复(TDD)+ Run-3(dlpfc/seqfish/mosta)端到端验证。详 progress.md。

### ⑨.1 Round-2 修复(全 TDD,commit)+ Run-3 验证结果
| 修复 | 内容 | Run-3 验证 |
|---|---|---|
| **R2-A** | `_result_artifacts_excerpt` 优先排序 result 文件 | ✅ dlpfc+mosta CCI 解读器 insufficient=0,读到 cci_result.v1.json(50 互作) |
| **R2-B** | VLM pathway findings 用 ORA 按 adjP 排序 | ✅ dlpfc 06_pathway 显 OXPHOS/ADIPOGENESIS/GLYCOLYSIS(非 prerank) |
| **R2-C** | `_NO_FABRICATION_CLAUSE` 禁编造精确数值/数值轴 | ✅ dlpfc pathway 面板纯定性、无假 FDR 数(vs Run-2 假 6.21/4.38/3.27) |
| **R2-E** | 同 clause 禁编造解剖/细胞类型超出数据 | ✅ 机制级(同 clause + 单测;seqfish composition 本次 API 降级未重生) |
| **OPT-20-A** | pathway token surface gene_symbol_transform | ✅ mosta 报告 caveat ×2(uppercase cross-species);Run-2=0 |

### ⑨.2 已知剩余项(状态)
| 项 | 状态 | 理由 |
|---|---|---|
| **R2-G** figure enrichment "skipped" TypeError | **cosmetic, deferred** | 富集实际完成(notebook 21图/8VLM/4figs = Run-1 相同);仅末尾 bookkeeping TypeError 丢 _fig 返回值;3 次隔离复现失败;run_agent 已加 traceback-logging,下次运行廉价修;影响≈0 |
| **R2-D** CCI pathway-F1 打分器词表 | **deferred(用户决策)** | 改 benchmark 打分器=gaming-risk 撞红线"不刷分";CCI 引擎恢复已可证(cci_result.v1.json) |
| **OPT-20-B** 真 mouse Hallmark GMT | **flag(下载)** | 需 MSigDB mh.all GMT 下载,按协议给用户 URL,不静默下载 |
| **R2-F** retina CCI groupby=None→0 | **P3** | retina-specific(hypo/ipmn/mosta 正常);retina CCI 非基准、不计分 |
| **OPT-10** GRN junk TF | **P3** | human 列可见、鼠 mm_mgi 干净;删 junk 需 TF 参考、避免任意删 |

### ⑨.3 两轮循环净结论
- **引擎层(round-1: OPT-5/8/9/14/17/18①/19r2)全部验证有效**:OPT-14 鼠 CCI 0→50(3 数据集)、ipmn proper-F1 0→0.214、deconv 0.156→0.148、SDD/SVG/cell_type 不回归、pathway OXPHOS/QC doublet。
- **报告/VLM 层(round-2: R2-A/B/C/E + OPT-20-A)全部验证有效**:CCI 解读器读结果、VLM pathway ORA+无编数、composition 无假解剖、鼠 pathway caveat。
- **剩余全是 cosmetic/deferred/P3/用户决策**——无高价值未修项。

---

## ⑩ Round-3 自主修复 (2026-06-23,用户回归后再授权自主)
> 用户回归→再授权"自主科学规划,除必须介入才停"。修了能干净自主修的真 bug;R2-D/OPT-20-B 评估为必须用户介入。

| 修复 | 内容 | 验证 |
|---|---|---|
| **R2-G** | figure enrichment 假 "skipped"(富集实完成=cosmetic)→ run_agent print len() 加 `or []` 防御 | ✅ + traceback-logging 兜底 |
| **R2-F** | CCI groupby 回退会泄露裸 GT 'celltype'(STAMapper 基准 GT 名)→ 回退优先 prediction-suffixed 列(celltype_*_labels)| ✅ red-line 加固,53 CCI 测过(latent/unmanifested) |
| **OPT-10** | human GRN TF 列含非-TF junk(ENO1/PKM/RPL6/SOD1/UBB/YWHAZ)→ 换 pySCENIC **curated** 子集(1390,同源,非外来 Lambert)| ✅ junk 清,真 TF 留,25 GRN 测过 |

### ⑩.1 必须用户介入的剩余项(我没动)
> **更新**:R2-D 与 OPT-20-B 均已在 **§⑪** 解锁并修复(用户分别提供了原文方法 / GMT 文件)。下文为 round-3 当时状态记录。
- **R2-D**(CCI pathway-F1 打分器 CellChat↔KEGG 词表):改 benchmark 打分器=**gaming-risk 撞红线**,且应**对齐 Benchmarking-CCI 原文 Pathway_F1 方法**(我不能自创打分逻辑)→ 需你定方向(给原文方法 / 授权原则化 token 匹配 / 维持引擎产出可证即可)。→ **§⑪.1 已修(用户给原文 KEGG 富集法)**
- **OPT-20-B**(真 mouse Hallmark GMT):需 **MSigDB mh.all 下载**(注册门控)→ 需你给 GMT 文件。→ **§⑪.2 已修(用户给 GMT)**
- **retina 实际 CCI=0**(R2-F 之外):retina-specific、非基准、SpaCCI/panel/preferred-threading 复杂 → 低价值 deferred。

### ⑩.2 三轮总结
- round-1(引擎)+ round-2(报告/VLM)+ round-3(R2-F/G + OPT-10)= **20+ bug 全修 + TDD + Run 验证 + 全量门净零回归**。branch 27 commits。
- 剩余仅 R2-D/OPT-20-B(必须你介入)+ retina-CCI-0(低价值)。

## ⑪ Round-4:两个"用户决策"项均解锁并修复 (2026-06-23,用户提供方法/文件后)
> ⑩.1 的两项都因用户输入解锁:OPT-20-B(用户给 GMT)、R2-D(用户给原文 Pathway_F1 方法)。均**对齐原文、非 gaming**,全 TDD + Run 验证。

### ⑪.1 R2-D —— CCI pathway-F1 打分器:对齐 Benchmarking-CCI 原文(KEGG 富集法)✅
- **原文方法**(Ku et al., Genome Biology 2026;27:163,OCR 行 456):"compiled literature-supported signaling pathways specific to each tissue context as a **silver standard** and compared them with the **biological processes associated with the inferred CCIs**" = 对工具检出的 LR interaction 做 **KEGG 通路富集** → 与固定 KEGG silver-standard universe(Additional file 2: Tables S1-S3)在通路层算 P/R/F1。**不是**拿工具自家(SpaCCI/CellChat)通路名去撞 KEGG 真值名(行 457 确认:撞不上→F1=0 是真实结果)。
- **此前 bug**:打分器拿工具 `pathway` 列名(IGF/PTN/MK/CXCL 家族名)撞 KEGG 真值描述 → 词表层错配 → 真实恢复被误报 F1=0。
- **修法**(全 TDD,`cci_metrics.py`):新增 `_extract_lr_genes`(拆复合体去重)、`_kegg_number`(5 位 KEGG 号正则)、`_kegg_predictions_from_enriched`(按 **KEGG 号**跨物种匹配:小鼠 mmuNNNNN == 人 hsaNNNNN)、`score_cci_pathway_f1_via_kegg_enrichment`(gseapy KEGG ORA → 富集通路 → 复用既有 `score_pathway_f1` 的 TP/FP/FN 逻辑)。诚实门:method 标 paper_aligned,但 `benchmark_claim_ready` 需调用方另证 dataset_id + method_config → 默认 False(算指标但不冒充榜单)。
- **验证**(`scripts/r2d_validation_driver.py`,真产出 MOSTA SpaCCI 50 interaction × Table S3〔132 通路/33 正〕):

  | 打分器 | TP | FP | FN | P | R | **F1** |
  |---|---|---|---|---|---|---|
  | (1) 严格名撞(旧·错层) | 0 | 0 | 33 | 0.000 | 0.000 | **0.000** |
  | (2) 原文 KEGG 富集(新) | 16 | 21 | 17 | 0.432 | 0.485 | **0.457** |
  | 原文 SpaCCI MOSTA(Fig4C) | — | — | — | — | — | **0.520** |

  → 引擎**确实恢复了生物学**(0.457 = 原文 SpaCCI 的 **88%**);此前的 0 纯属词表层伪报。唯一同时验证**跨物种 KEGG 号匹配**的案例(鼠数据 → 人 hsa GMT → 鼠 mmu 真值)。dual-report 透明保留 0 vs 0.457。
- **IPMN 未打分**(诚实):其 silver standard(Table S1)是**逐 condition**(IPMN 3 阶段取平均)且**仅正例**,忠实 universe 需逐 condition 负例集 → 超出打分器验证范围;用近似 universe 出数会误导(守不刷分/不臆造)。
- 测试:`tests/test_cci_kegg_pathway_f1.py`(3 纯助手 + 2 离线 gseapy 集成,含诚实门)。

### ⑪.2 OPT-20-B —— 真 mouse Hallmark GMT(用户提供文件后)✅
- 用户给 `mh.all.v2024.1.Mm.symbols.gmt`(MSigDB 2024.1.Mm,50 鼠 Hallmark);bundle 进 `resources/pathway/`。
- `_select_pathway_gmt`(overlap-based):ranking 基因符号与哪个 GMT 重叠多就用哪个(鼠 Tgfb1→mh.all;人 TGFB1→h.all),无硬编码物种旗标;wired 进 `run_gseapy_dual_pathway_trial`。测试 `tests/test_pathway_species_gmt.py`。

### ⑪.3 四轮总结
- 全部 round-1~4 修复 = TDD + Run 验证 + 全量门净零回归。**⑩.1 的两个"必须用户介入"项现已全部解锁并修复**(用户分别提供了 GMT 文件与原文方法)。
- 剩余仅 **retina-CCI-0**(retina-specific、非基准、低价值 deferred)。
- ~~可选后续~~ → **已做(§⑫)**:把 `score_cci_pathway_f1_via_kegg_enrichment` wire 进基准指标流水线,使 CCI 通路-F1 自动按原文法产出。

## ⑫ CCI 通路-F1 接进 benchmark_metrics 流水线 (2026-06-23,用户授权"接着干")✅
> 此前发现:`analysis_report.json → benchmark_metrics` 只有 ARI/NMI/SVG/cell_type,**CCI 通路-F1 根本没接进流水线**(0.392 是独立脚本手跑的)。本次让它像 SDD/SVG/cell_type 一样**自动产出**。

- **新函数** `compute_cci_pathway_f1_metric(out_dir, targets, *, truth_dir, kegg_gmt)`(`core8_figures.py`),wired 进 `enrich_outputs_with_figures`(benchmark_metrics 装配器,与 `compute_celltype_metric` 并列):
  1. glob SpaCCI 互作表(`cell_communication_adapter_bridge/**/*global_result*.csv`,含 ligand/receptor,跨方法/数据集稳定);
  2. **组织特异**真值映射(原文 line 456:silver standard 逐组织):`mosta→Table S3(鼠)`、`dlpfc→Table S2(人)`;**无匹配组织 → 返回 []**(不拿错配真值出数);
  3. 调 `score_cci_pathway_f1_via_kegg_enrichment`(bundle 的 `enrichr.KEGG_2016.gmt`)→ benchmark_metric 记录;诚实门 `benchmark_claim_ready=False`(figures 阶段未断言 method config);never-raises(缺互作/真值/GMT → []),retina 0-互作 自然降级。
- **bundle** `enrichr.KEGG_2016.gmt`(293 通路)进 `resources/pathway/`;`KEGG_2016_GMT` 常量进 `pathway_adapters.py`。
- **真数据验证**(真 mosta run dir + bundle GMT + 真 Table S3):**pathway_f1=0.4571**(P0.432 R0.485 TP16/FP21/FN17,28 LR 基因/46 富集通路)= 复现独立验证 0.457,精确一致。
- **诚实降级验证**(真 run dir):retina/ipmn/her2st/hypothalamic **均返回 0 记录**(有互作表但无匹配组织真值)→ 只有 mosta 出数。
- **逻辑严密性**:CCI 记录 append 进与已证 ARI/NMI/SVG 同一个 `metrics` 列表 → 必随 `result["benchmark_metrics"]` 落进 `analysis_report.json`(与 ARI/NMI 同机制)。
- **端到端重跑确认(金标准)✅**:`run_agent.py --dataset mosta_e105_cci --core8-pipeline --benchmark`(rc=0,全 8 function 执行:5 ready/1 proxy/2 blocked=cell_type/deconv 无 reference 属预期;CCI+GRN OK)→ `analysis_report.json → benchmark_metrics` 现含 `['ARI','NMI','downstream_clustering_ARI','pathway_f1']`,其中 **pathway_f1=0.4571**(P0.432 R0.485 TP16/FP21/FN17,benchmark_claim_ready=false)。证明该指标经产品真入口自动产出;同时整条流水线带 round-1→4 + R2-D + 接线全部改动端到端跑通(改代码再重跑,非打补丁)。
- 测试:`tests/test_compute_cci_pathway_f1_metric.py`(4:真算 + 无匹配组织 + 无互作表 + never-raises)。213 相关测过。
- **诚实定位**:这是**诊断指标**(method paper-aligned,但非榜单 claim);要升级为可 claim 需断言 dataset_id + method_config_present(诚实门已留接口)。

## ⑬ Run-4 全 8 数据集刷新 + post-run4 修复 (2026-06-24)
> 用户授权完整 run-4(12 DLPFC→1 代表 + 7)验证全部累积修复 + 找新共性问题,之后冻结跑 19。

### ⑬.1 Run-4 最终主功能指标(全 8,串行,--benchmark)
| 数据集 | 功能 | 指标 | 结果 | 对标 |
|---|---|---|---|---|
| dlpfc151673 | SDD | ARI/NMI | **0.6477 / 0.7404** | 超 target 0.55/0.64 (+0.10) |
| starmap | SDD | ARI | **0.5734** | 超 STAGATE 0.307 (+0.27) |
| retina | cell_type | Accuracy | **0.8721** | 匹配/超 STAMapper ~0.82-0.86 |
| hypothalamic | cell_type | Accuracy | **0.9081** | **超 STAMapper 0.863 (+0.045)** |
| mosta | CCI | pathway_f1 | **0.4571** | paper SpaCCI 0.52 的 88% |
| dlpfc/her2st | SVG | downstream ARI | 0.4886 / 0.1301 | real-data track |
| seqfish | deconv | JSD | 0.1476(见 ⑬.4) | best-of-16 ref 0.0637 |
| ipmn | CCI | — | 诚实留空(无匹配组织真值) | — |
- 中断一次(mosta 6/8,~01:52,非重启/非崩溃,疑 VLM 重试内存压力)→ checkpoint 协议恢复(删半截 + resume,跳过 5 个 .DONE)。

### ⑬.2 GRN OPT-10 回归修复 ✅ (commit 3c76439)
- run4 暴露:`run_arboreto_grnboost2_adapter` 先按方差截 top-N 基因再交 TF;OPT-10 删掉的高表达伪 TF(ENO1/PKM/RPL6)正是大转录组 top-variance 里仅有的 TF → 选中子集 TF 重叠=0 → fallback。仅 dlpfc(33538 基因)中招,her2st/ipmn/鼠 OK(共性窄,但旗舰 SDD 数据集真回归)。
- 修:`_select_variable_genes` 加 `protect_genes`(保留数据中 TF 过截断,~max_genes//5 上限)+ `_tf_protect_pool`(人+鼠 fallback TF 并集),thread 进 4 个 TF-resolving adapter(scing 无 TF 不动)。镜像 OPT-19。
- 真 dlpfc adata 验证:OLD raise "no TF overlap";NEW tf_names=50。TDD `tests/test_grn_tf_aware_selection.py`。

### ⑬.3 deconv JSD 接进 benchmark_metrics ✅ (commit 8b6f79c)
- 发现:deconv 跑了但 JSD 从未进 benchmark_metrics(full_run_1/2/4 皆空)——与 CCI 接线前同类 gap。
- 修:`compute_deconv_metric`(core8_figures)wired 进 enrich_outputs_with_figures。**关键**:pred 是 rect_index-keyed 带缺口、truth 是 coordinate-keyed → 位置对齐错!必须用 `seqfish10000_rectindex_to_spatialdwls_gt_spot.v1.csv` row-alignment。仅 seqfish 有组成真值(其余返回 [])。真验证 JSD=0.1476。TDD `tests/test_compute_deconv_metric.py`(4)。

### ⑬.4 deconv 质量 gap = 冻结决策(非 bug,task #26)
- run4 单盲跑 SpatialDWLS JSD=0.1476 vs 预计算 best-of-16 ref 0.0637。差距是**配置/marker 基因**(0.0637 是 16 个离线配置里最优,非单盲跑;SpatialDWLS 无 epochs——phase24 "epochs=2" 是 DestVI 的,误植)。诚实立场:报真实 0.1476;追 0.0637 = 配置优化/有刷分风险 → 冻结时用户定。

### ⑬.5 VLM 预测可视化图"太空"——绘图逻辑修复 ✅ (commit c23dc97)
- 用户:VLM 图太干净、推理信息太少(06_pathway 仅 3 通路定性 vs 真图 11 通路带 Combined Score 846/178/78.8)。根因:`_gather_findings` 只取名字 + `_NO_FABRICATION_CLAUSE`(R2-C)禁了所有数字(矫枉过正——R2-C 真正担心的是 image2 **编造**数字因为 findings 没值)。
- 修绘图**逻辑**(唯一剩的绘图问题=用户在换的 image-render API):`_gather_findings` 取真实 pathway Combined Score(优先于 Odds Ratio)+ domain ARI;`_NO_FABRICATION_CLAUSE` **允许** findings 里明列的真实测量值(仍禁编造数字 + 编造生物学/解剖,R2-C tokens 保留);pathway 视图→带真分数的横向 bar chart,domains 视图→图例标真 ARI。OPT-6 保留(不编 per-domain 身份)。真 dlpfc 验证:846.4 + ARI 0.6477 入 prompt。TDD `tests/test_cartographer_richer_panels.py`(5);R2-C 测仍绿。
- **render 仍待用户新 API**:换好 API 重绘即见富面板。

### ⑬.6 当前状态
- **代码侧:GRN + deconv 接线 + VLM 逻辑 全修完并提交**(3 commit:3c76439/8b6f79c/c23dc97)。
- **项目现仅剩**:① 用户的 image-render API(换好重绘 VLM 图);② deconv 质量 gap 冻结决策(#26)。其余 = 预存在基线测试失败(audit/manifest,非本次)+ retina-CCI-0(低价值)。
