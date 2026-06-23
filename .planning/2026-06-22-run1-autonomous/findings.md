# Findings — Run-1 深读 + 共性 bug(知识库 · 断线后先读这份 + task_plan.md)

> 完整细节在 `docs/tier2/full_benchmark_run.md`(主活文档)。本文件 = 速查 + 新发现暂存。

## 运行环境(必读)
- 解释器:`/home/indulge/envs/spatial-explorer/bin/python3`,`PYTHONPATH=src`。
- driver:`scripts/run1_rolling_driver.py`(SERIAL,MAX_PAR=1),`nohup … > outputs/full_run_1/driver.log 2>&1 &`。
- checkpoint:`outputs/full_run_1/<key>.DONE`(rc=0 才写);重启后 SKIP 已 DONE。
- 队列 16:dlpfc 12 片(507/08/09/10/669/670/671/672/673/674/675/676)+ celltype_hypo(i==5 后)+ celltype_retina(i==10 后)+ starmap + her2st。
- 重启恢复:`rm -rf outputs/full_run_1/<半截片> <半截片>.log` →(targeted!只删那一片)→ 重启 driver。

## 进度快照(随时更新)
- **🎉 16/16 DONE(Phase 1 完成,driver ALL_DONE @10:35;全 16 notebook+report 完整无半截)**。
- **深读 14/16 完成**;**starmap + her2st 全量深读子 Agent 在跑**(最后 2 个,跑完 = Phase 2 收官 → Phase 3)。
- starmap:SDD banksy 0.5734/K6(≈ADEPT0.594)、SVG 下游 0.477;her2st:SVG 下游 0.130(主)、SDD 0.179/K4(肿瘤难,低属正常)。
- 深读:151673/674/675 ✓(全共性无新类);**celltype_retina 全量深读子 Agent 在跑**(KEY)。
- **celltype_retina 关键指标(全 8 功能执行,0 blocked)**:cell_type **STAMapper Acc 0.8712**(盲选 4 选 1,8 类,10842 细胞);deconv spatialdwls 执行;SDD banksy 0.340/K6(MERFISH 弱 SDD,低属正常);conf Low(执行/QC,非精度)。→ 待深读确认 leakage(注释须盲、GT 只评分)+ OPT-13/14。

## 指标(已确认,benchmark 有效)
- SDD graphst ARI 多片**反超** 0.55:669=0.683/671=0.643/672=0.647/673≈0.63;均值打平/略高 GraphST 0.557。
- SVG banksy 下游 ARI ≫ HVG(每片);cell_type STAMapper Acc **0.881 反超** 0.863(celltype_hypo)。
- deconv 真跑;CCI=0(DLPFC,正常,无 scRNA);K 来自 GT(披露)。

## 共性 bug 编录(OPT-#,详见主文档;此处一句话 + 来源)
- **OPT-0** K 来自 GT(orchestrator.py:839-852)——非 bug,是 benchmark 惯例,披露即可。
- **OPT-2/6** VLM 捏造 CCI 箭头/per-domain 通路面板(core8_visualization.py prompt 构造)。P0。
- **OPT-5** CCI 模板名扫 obs 抓到 GT `celltype`/`original_domain`(analyst_agent.py:1106-1118);应用 orchestrator `latest_celltype_col`。P0。
- **OPT-8①** 解读 NES 符号/“enriched”盖负 NES;**OPT-8②** `top_ora_pathways` 字母前 10 截断丢掉 #1 命中(OXPHOS adjP 1e-18)(pathway_adapters.py:202-239);**OPT-8③** headline 图画 prerank(0-sig)非 ORA。P1。
- **OPT-9** QC doublet 文本解读读 stdout-top12 而非结果文件(真 10 True/max0.72);读图器没问题——根因在文本解读。P2/P3。
- **OPT-10** GRN TF 列表污染 14 非-TF(resources/grn/hs_hgnc_tfs.txt);用 Lambert2018 清洗。P2/P3。
- **OPT-12** VLM 串字(~4/9 片:TMS810/SPECES/Venter VI/Sin/VHM/“dlpfc15510”/DDJJ-CELL);提示词加“逐字/不重叠/完整渲染”。常见、便宜。
- **OPT-13** deconv 成功却被当失败(产品能力描述)。P0。
- **OPT-14** SpaCCI `species` 默认 Human(analyst_agent.py:1203);mouse→0 LR;穿 DataScout species_guess/'auto'。P0。
- **OPT-15** VLM 一致性闸门把捏造 01_overview 标 consistent:true(全 9 片);源头修 OPT-2/6 后加确定性守卫即可,不硬修 LLM 软对比。

## VLM 图系统审计结论(9 片,~63 图)
- **≈36 准 / ≈68 假(≈65% 捏造)**——跨过“不能大部分都不对”红线,必修。
- 准:域数(=GT K)+ top-SVG 基因名。假:CCI 强度值(真=0)、per-domain 通路热图、region 通路空间图、per-domain marker 映射、形态、编造细胞类型/层名。
- **文字推断坐实**:背景是生成艺术、数字是发明的。
- **修复好消息**:DLPFC 真算了 per-domain marker 热图(domain_marker_heatmap_graphst_domains.png),预测图却无视它 → 修法可直接喂真 markers。

## VLM 提示词修法(用户定调:内容管死、风格放开)
- **★核心:提示词作者 Agent** —— 读“推理的文字信息”(findings + analysis_report 解读)编写**更精确**的 image2 prompt(非静态模板硬塞名字)。输入=推理文字+确定性 DATA CONTRACT(护栏);产出=内容锁定/风格自由 prompt。
- 规范 1-6:数据契约从结果文件构造 / 硬约束禁造 / 抑制空面板 / 形态=内容 / 风格自由明文 / 确定性守卫。落点 core8_visualization.py。

## 待深读(Phase 2)
- [ ] dlpfc151674(在飞)— DLPFC 完整核查
- [ ] dlpfc151675 — DLPFC 完整核查
- [ ] dlpfc151676 — DLPFC 完整核查
- [ ] celltype_retina — **全量子 Agent**(cell_type 第 2 片,新数据)
- [ ] starmap — **全量子 Agent**(STARmap SDD,跨平台,新路径)
- [ ] her2st — **全量子 Agent**(SVG 主、TF 类、her2st loader,最可能新 bug)

## ✅ 代码验证子 Agent 结论(~11:30,Phase 3/4 打底,读真源码确认 file:line + 修法评估)
**全部 file:line 已核实(误差≤几行),3 个重要更正:**
- **OPT-5 确认+更锐**:`analyst_agent.py:1106-1114`(scan,在 `_direct_cell_communication_template` def@1015 内)。**模板其实收到了 `preferred_groupby`(=latest_celltype_col)@1016、调用方也传了@594-597,但 native 路径(1015-1408)从不用它**,只转发给 proxy fallback@1403 → 预测列被算出、传入、却被无视。触发条件确认(GT 列名撞 scan)。修:把 latest_celltype_col 接进 1106-1114 的 `_ct_label_col` 推导;**fallback 不能是 GT name-scan**(加 `_FORBIDDEN_GROUPBY` 守卫,proxy 路径@946 已有)。SOUND but needs-care。
- **OPT-14 确认**:`analyst_agent.py:1203` `species='Human'`(唯一大写;别的工具 lowercase/auto)。修:穿 `domain_context["species_guess"]`(orchestrator:836-838 设、:2691 已消费)。SOUND 低风险。
- **OPT-8② 确认**:`pathway_adapters.py:203,239` `ora.head()` 无 sort_values;enrichr 返回字母序。修:按 "Adjusted P-value"(列@216 已用)排序。SOUND 低风险、passthrough 消费者。
- **OPT-8③ 确认**:`core8_figures.py:323` `if prerank:` 仅看文件存在(不看 n_prerank_sig),elif ora 形同死代码。修:gate on n_ora_sig>0 + 按 adjP 排(与 OPT-8② 合并)。needs-care:**静态 caption@1256 会变 stale**(新 figure↔text 不符)。
- **OPT-0 确认两处、非泄露**:SDD K orchestrator:839-852(tagged n_classes_source + 盲 fallback:853-858);SVG metric K core8_figures:817(**仅评分、不写回 obs**)。**无需修、保留 tag**。
- **OPT-10 确认 + 2 更正**:① **mouse 列也污染**(Pkm/Rpl6/Sod1/Ywhaz);② **根本没有 species 开关**——5 个 adapter 全默认 human 列(grn_adapters:1104/1183/1316/1693/2029),mouse 列只在 `_resolve_tf_names:156-158` human 0 重叠时**静默 fallback**触发 → **mouse 是"碰巧"用对、非显式 if species**。修:外科式删行 SOUND;**整体换 Lambert2018 RISKY**(动全 GRN 输出+破 fallback 等价);**"别动 mouse"会留 fix-fix 张力**(mouse fallback 仍引入 4/6 junk)→ 应 human+mouse 一起从单一来源清。
- **🆕 系统根因 = 双截断顺序 bug(比"读 stdout"更锐)**:orchestrator:1228-1235 `_inp = sr.findings[-2000:]`(stdout **尾**)再 **append** 结果文件摘录;interpreter_agent:108 `code_output[:2000]`(**头**)。→ stdout≥2000 时,**append 的结果文件摘录被头切删掉**。QC token(:766)从不打印 n_predicted_doublets、JSON 路径不进 stdout。修:① 各 adapter 打印 JSON 路径 + QC token 加 n_predicted_doublets;② 把结果文件摘录 **prepend/单独不截断字段**;③ 留 stdout fallback。回归集中在 QC + 无 contract 文件的 fallback 步。
- **OPT-2/6/15 确认 + 1 反驳**:
  - **OPT-6 确认**:core8_visualization:157-166 comm 面板无 condition,:160 空括号、:165 占位 'neighbouring domains'(comm_matrix 倒是 gate≥3@169)。
  - **OPT-2a 确认**:137-142 用全局 `f['genes'][:5]` 要 per-domain 标注。
  - **⚠ OPT-2b(L215 tissue clause)反驳**:`_tissue_clause:215-221` 未知时返回 ""、已知时**钉死真实组织+防改名守卫**——是安全网,非捏造源。→ **形态错(圆团)来自 image2 自身生成,非 prompt 误导**;形态修要靠喂真域图/几何,不是改这条。
  - **OPT-15 确认**:`_vlm_consistency_check:373-391` 默认 consistent:True、VLM 空也返 True、宽松解析;只查域数/组织/图例/裁剪、**从不查空数据**;且**仅 refine=True 跑**(:705,713-715),只 overview refine=True(:126)→ 焦点面板全 consistent:null。
  - 修:**确定性 suppress-empty + DATA CONTRACT = SOUND 低风险**(面板是独立 PNG、布局不固定、数据在手);**确定性一致性守卫 SOUND**;**⚠ prompt-author Agent = 最高回归风险、最低 ROI**(加非确定性 + 又一次走 flaky 网关 LLM + 废现有 prompt 单测)→ **建议缓做/跳过**,DATA CONTRACT 可确定性强制。
- **fix-fix**:OPT-8②+③ 一起做(同一 adjP 排序);OPT-5 与系统根因不冲突;**suppress-empty 必须 key on 数据空(非 confidence/route)**否则撞 `test_cartographer_evidence_gate.py`;OPT-10 human-only 因 mouse fallback 不彻底。
- **唯一别修**:OPT-0(有意、披露)。**无纯钻牛角尖项**。

## ⚠ 待与用户讨论的关键决策点(Phase 5 提请)
1. **prompt-author Agent vs 确定性 DATA CONTRACT**:用户原想要"提示词作者 Agent",但代码验证判其**高回归/低 ROI**;确定性 DATA CONTRACT + suppress-empty + 守卫能达同样"内容准确"目标且低风险。**建议:先上确定性方案;authoring agent 作为可选增强**。需用户拍板。
2. **OPT-10 清单**:human+mouse 一起外科删 junk(推荐)vs 换 Lambert2018(风险大)。需用户选。
3. **形态(圆团)**:OPT-2b 反驳后,形态修需"喂真域图作参考底图"(动 image2 输入),用户喜欢的画风可能受影响——需权衡。

## 🆕 Phase 6 补齐 3 基准(注册完成 ~21:15,已开跑)
**注册纯增量**(run_agent.py +87/−0,135→138 键,原 16 完好,已 commit)。3 个串行跑(`scripts/run1_supplement_driver.py` nohup,checkpoint)。**指标评分=离线**(run 只产预测;之后用现成 scorer 算 JSD/F1,和 Run-1 旧 seqFISH+ 一样)。
| key | 功能 | 数据 | 物种 | 离线评分 + 真值 + 目标 |
|---|---|---|---|---|
| seqfish_plus_deconv | deconv | tangram st 71×10000 + ref sc.h5ad/celltype(6型,9950 基因重叠)| mouse | `core5.deconvolution_metrics.score_deconvolution_composition`;truth `data/derived/deconvolution_trials/seqfish10000_spatialdwls_gt_truth_rectindex_order.v1.csv`;**目标 SpatialDWLS JSD↓ 0.064** |
| ipmn_hg1_cci | CCI | 建自 CSV 1002×19730,cell_type 5 类 | human | `scripts/score_cci_pathway_f1.py --truth-json …table_s1_pathway_truth.v1.json`(18 hsa);**目标 pathway-F1 0.82** |
| mosta_e105_cci | CCI | 预处理 8494×22385,cell_type 18 类 | mouse | 同上 `--truth-json …table_s3…`(132 mmu);**目标 F1 0.52** |
- **关键提醒(深读时)**:① CCI 基准里 cell_type 是**给定输入**(benchmark 本就给细胞类型算互作)→ **不算 OPT-5 泄露**(类比 SDD 给 K)。② **OPT-14 看 MOSTA**:species auto=mouse,要确认 CCI 真拿到 mouse LR 对(非 0);adapter 会 human/mouse 各数 LR 取多者(cci_adapters.py:267-276)。③ seqFISH+ 用 tangram st(非 DestVI ST_10000,后者 var_names 是整数 0 重叠不可用)。
- 跑完每个:**深读 + 离线算指标 + 并入主文档记分卡 §⑥**。

### seqfish_plus_deconv 完成(rc=0 @21:42,全 8 功能跑通)+ 离线评分
- **deconv 离线 JSD = 0.1565**(71×6,**两种对齐法一致**:positional 与 `seqfish10000_rectindex_to_spatialdwls_gt_spot.v1.csv` 都给 0.15647;真值在 rectindex_order、pred 也是 rect_index 0..70 → 对齐正确)。**vs 目标 SpatialDWLS 0.064(越低越好)→ 🔴 偏高 ~2.4×**。per-celltype RMSE:eNeuron 0.257、astrocytes 0.178 最差。
- **不是评分 bug**(对齐验证两遍)。**疑因**:报告有 `bounded_bridge_smoke` 标记 + config=giotto_dwls_direct/5000 基因;Phase-24 那个 **0.064 是 16 次预测里最好的**(全量)。→ **本次盲 deconv 可能跑在受限/smoke 模式 或 marker 选择不同** → 深读子 Agent 正在查(ae11a666)。
- **诚实定调**:真实欠佳结果,不是泄露。**深读已返回:bounded-smoke 假设被推翻**(run 是 --benchmark FULL、1691 ref/71 spots 远低于 caps)。
- **真因 = deconv adapter 保真度 bug(新 OPT-18)**:`giotto_dwls_direct`(deconvolution_adapters.py:1804-2013)三处偏离正版 SpatialDWLS:① 喂全 5000 方差-HVG 而非 Gini marker(_select_hvg:636-649);② 跑 RAW counts 无 normalizeGiotto;③ 直接 per-spot DWLS 而非 cluster-aware runDWLSDeconv。→ argmax 98.6% 对(eNeuron 主导对)但**比例过度平滑**(熵 1.85 vs 官方 0.74、max 比例 0.51 vs 0.82)→ JSD 重罚。**修=adapter 补 marker+归一化+cluster-DWLS**,非放 cap。
- **leakage-CLEAN**(deconv+cell_type 都真盲;GT 比例全程不在 pipeline,只我离线评分用)。✅

### 🔴🔴 seqFISH+ 暴露 2 个全新功能 bug(Run-1 前 16 片都没出过新类!补齐立功)
- **OPT-17(CRITICAL,科学性)= 盲 PAS 选择器奖励退化坍缩**:GraphST 把 71 spots 全坍成 **1 个域**;**PAS=0.0000 对 1-域分区是数学最优**(无空间不一致点)→ 盲 PAS-best 选了这个坍缩 seed、headline 标 "graphst high confidence"、解读 prose 还幻觉 "organised layered tissue"。STAGATE 给 4 域(真),validation 静默改用 stagate。**击中能力#1(盲选)本身**。来源 = PAS 计算(ground_truth.compute_pas)+ SDD 盲选逻辑。**修=PAS 对平凡分区(n_domains≤1 或 ≤2)加 floor/惩罚**。**优先级 P1(能力#1 验证漏洞)**。注:**没污染 headline SDD 基准数**(DLPFC/starmap 上 graphst 没坍缩、给了好 ARI);是潜伏 robustness 洞。
- **OPT-18(deconv adapter 保真度)**= 见上 deconv 真因。来源 deconvolution_adapters.py:1804-2013/_select_hvg:636-649。**修=补 Gini marker + normalizeGiotto + cluster-aware DWLS**。**优先级 P1**(deconv 是有对手的基准,这 gap 真实)。
- **复现的共性**(seqFISH+):OPT-2/6(VLM 幻觉全脑+假 H&E,scout has_he_image:true 误标驱动)、OPT-8①③(human GMT 套 mouse 靠 uppercase 救)、OPT-14(CCI Human DB 套 mouse→0,硬复现)、OPT-15(闸门容忍坍缩 graphst)、OPT-16(cosmetic + cell_type_proportions.csv 实为 deconv 矩阵误标)、**系统根因(deconv/cell_type/SVG 解读都"insufficient output"而全 CSV 在)**。**未现**:OPT-5(CCI 用了预测列 celltype_stamapper_labels,因无 GT celltype 列;机制在但没触发)、OPT-9/10(mouse TF 对)/12/13。
- cell_type:STAMapper **microglia 主导 54%**(最小类!71 细胞图迁移不稳)——不合理但非 bug/非泄露,质量隐忧。

### ipmn_hg1_cci 完成(rc=0 @21:57)+ 离线评分
- **CCI pathway-F1 = 0.0**(precision/recall/tp 全 0,matched **0/18** truth 通路)vs **目标 0.82 → 🔴 完全失败**。
- CCI result:tool=spacci_global_pvalue,**species=Human(正确,IPMN 是人)**,12 candidate / **0 significant**(p~0.17 全不达显著)。
- **疑因 = CCI 阳性子采样饿死 LR 库**(her2st 同款:bounded 导出取**前 2000 基因 positional**而非 HVG → CellPhoneDB 匹配不到足够 LR 对 → candidate 少 + 不显著)。→ **CCI 基准被两件事打死**:OPT-14(mouse 物种)+ **这个 positional-subsample(human 也中)**。
- **升级**:her2st 当时把"CCI positional-subsample"记为 minor 一次性;**IPMN 坐实它直接打死 human CCI 基准(F1=0)→ 应升为真 bug(暂记 OPT-19)**。深读子 Agent 确认机制中(ae...)。

### ✅ IPMN 深读返回 —— OPT-19 代码坐实 + GT 退化新 nuance
- **OPT-19(CCI positional 子采样,代码验证)**:`analyst_agent.py:1084-1093` `_matrix=adata.X[:500,:2000]` + `var_names[:2000]`——**对细胞和基因都是纯位置头切片**(CellRanger chr1 顺序,非 HVG/marker)。验证:`export_genes == var_names[:2000]` 完全相等;SVG top 基因不在头部(SPINK1@5880)。→ 只剩 **3 个 LR 对** → 12 candidate → adj-p 0.17-0.69 全不显著 → **F1=0**。
  - **可修且能恢复**:典型 LR 基因(MIF 87%/CD74 66%/TGFBR1/2/APP/HLA-A…)都在 index 2000 之后、但都过 10% 过滤——纯被位置 cap 砍掉。`percentage=10` 不是瓶颈。
  - **修法**:① 基因子集改 **HVG/marker 或与 SpaCCI LR 库基因取并集**;② 把 `CCI_DERIVE_MAX_CELLS/GENES` **注册进 force_full/--benchmark 提升**(现在 force_full 提了 SpaCCI 的 10000 cap 却没提 DERIVE,导出仍硬卡 500/2000 → 提升落空,**OPT-15 类 fix-blocker**)。**优先级 P0**(打死整个 CCI human 基准 + her2st 同款)。
- **cell_type 输入正确(非 OPT-5 泄露)**:CCI_CELLTYPE_WIRED col=cell_type,one-hot 100% 匹配;5 类是基准给定输入(类比 SDD 给 K)。✅
- **OPT-2/6 复现(报告造假)**:report 写"detected **12 significant** interactions",而真值 **0 significant**——系统根因(解读器读 `interactions=12` token=候选数,没读结果 CSV 的 significant=False)。
- **OPT-17 在此 + GT 退化纠缠**:graphst PAS 坍到 0.030、ARI 0.043,但 **GT cell_type 95% 是 Epithelial(952/1002)→ 任何分区 ARI 结构性≈0**;真 marker 热图显示 graphst 域**生物学上其实连贯**(domain2 免疫 IGKC/CD74、domain5 上皮 SPINK1)。→ **低分高估了失败**。
- **🆕 新 nuance(GT 退化范畴错误)**:用 95%-单类的 cell_type 标签当 SDD GT 来算 ARI = 范畴错误 → headline "ARI LOW" 误导。建议:GT 退化时不报 SDD-vs-GT ARI。
- 复现 OPT-9(16 doublet/max0.731,报 0/0.465)、OPT-10(human TF 污染 + 300 基因 positional GRN cap)、OPT-15(force_full 没提 DERIVE cap);**未现** OPT-5/12/16。
- per-function:SVG 最干净(SPINK1/MUC5B 教科书 IPMN marker);CCI F1=0 可修;SDD 分数误导(GT 退化)。

### mosta_e105_cci 完成(rc=0 @22:27,SUPPLEMENT ALL_DONE)+ 离线评分
- **CCI pathway-F1 = 0.0**(matched 0/132)vs **目标 0.52 → 🔴**。**species='Human'(MOSTA 是 mouse!)→ possible_lr_pairs=0 → 0 candidate → OPT-14 硬命中**。
- 注册时以为 species 自动判 mouse,实际 CCI 用了 Human DB → 0。深读查:species_guess 本身错 vs 没穿到 SpaCCI(决定 OPT-14 修法)。可能 OPT-19(positional 子采样)也叠加。
- **补齐 3/3 全 🔴,但各有不同的、已定位的、可修的根因**:seqFISH+ JSD0.156(OPT-18 adapter)、IPMN F1=0(OPT-19 子采样)、MOSTA F1=0(OPT-14 物种)。

## ✅ Phase 6 补齐 3/3 跑完 + 评分(SUPPLEMENT ALL_DONE @22:27)
| 数据集 | 指标 | vs 目标 | 根因(可修) |
|---|---|---|---|
| seqfish_plus_deconv | JSD **0.156** | 0.064 | OPT-18 deconv adapter 保真(无 marker/无归一/非 cluster DWLS)+ OPT-17 SDD 坍缩 |
| ipmn_hg1_cci | F1 **0.0** | 0.82 | OPT-19 CCI 位置子采样(代码验证)+ GT 退化 nuance |
| mosta_e105_cci | F1 **0.0** | 0.52 | OPT-14 物种(Human DB on mouse→0)(+可能 OPT-19 叠加,深读查) |
- **补齐净收获:挖出 3 个全新 bug(OPT-17/18/19)+ 复现 OPT-14**——前 16 片零新类。**这 3 个低分都不是算法/泄露问题,是 4 个可修的工程 bug。**
- mosta 深读跑完后 → **跨-3 共性错误综述**(回应用户"看 3 个有没有共性")→ 并入主文档 §⑥ + 收口 Phase 6。

### ✅ MOSTA 深读返回 —— OPT-14 机制(b)代码坐实 + SDD 健康(无 OPT-17)
- **OPT-14 = 机制(b):species_guess 对、但没穿到 SpaCCI**(代码验证):scout `species_guess:"mouse"`(high,mouse Title-case 基因)→ 但 `analyst_agent.py:1203` `species=getenv('...SPACCI_SPECIES','Human')`(env 从不设)→ 永远 Human;模板签名(1015-1018)无 species 参,call site(596-599)有 species_guess 在 scope 却不转发。→ Human CellPhoneDB 套 mouse Title-case → 0 LR 对 → F1=0。
- **🔑 GRN 是修法模板**:GRN 的 `_resolve_tf_names`(grn_adapters.py:147-176)**人类列匹配 0 基因时自动回退 mm_mgi_tfs.txt** —— 这就是**为何 GRN 物种对、CCI 物种错**。修 CCI = 仿 GRN 的经验回退 / 用 'auto'。
- **OPT-19 也叠加**(latent):`adata.X[:500,:2000]` 位置切片即使物种修了也会饿死 mouse LR 库 → **CCI 修法须 species + HVG 基因选择两手都要**。
- **SDD 健康、无 OPT-17、无退化 GT**(对比 seqfish/ipmn):graphst **18 个均衡域**,ARI 0.307/NMI 0.544/PAS 0.040(真血)。**→ OPT-17 是条件性**(小/退化数据才坍;MOSTA 18 真器官域不坍)。
- **新发现**:① **OPT-2 SVG 报告数值造假**——表里 rank9-12(H19/Tnni1/Ckb/Myh7)写成 score=300.0/p=0(图是对的 280.95/251/247/244,**prose 表瞎编 300、排序自相矛盾**);② **OPT-12 GRN 串字** `Tnrsr8`(真 Gtf2a2→Rps8);③ **SDD 隐瞒 CUDA 失败**(2 GraphST + 全部 5 STAGATE seeds 死于 CUDA error,只 graphst seed2 活,透明度 gap);④ species='Human' 静默错、无 provenance 警告;⑤ CCI route 误标 proxy 而实跑 spacci;⑥ VLM 画 CCI 箭头(CCI=0)+ 编造解剖域名(cell_type 被 BLOCK)。
- 复现 OPT-2/6/8(安全 uppercase)/9(benign)/12/14/19;**未现** OPT-5/10(mouse TF 对)/15/16/17。cell_type+deconv 正确 BLOCKED(无 ref)。

## 🔄🔄 跨-3 补齐数据集 共性错误综述(回应用户"看 3 个有没有共性")
**3 个全 🔴,但全是可修工程 bug、非算法/泄露。共性如下:**
1. **每个低分 = 一个该功能"主路保真度"bug**(前 16 片测不到,因 deconv/CCI 不是它们主功能):seqFISH+ deconv→**OPT-18**(adapter 无 marker/无归一/非 cluster);IPMN/MOSTA CCI→**OPT-19**(位置子采样)+ MOSTA 再加 **OPT-14**(物种)。
2. **🔑 物种处理不一致(最 actionable 共性)**:mouse 数据(seqfish/mosta)上,**pathway 有 uppercase 回退、GRN 有 mm_mgi 回退 → 都对;唯独 CCI 无任何回退 → 物种错到 0**。同一"mouse"问题,3 功能两个有兜底一个没有 → **CCI 补物种回退(仿 GRN)= 一处修复点**。
3. **OPT-2/6 报告+VLM 造假 = 3/3 复现**:seqfish(VLM 假全脑+假细胞类型)、ipmn(报告谎称"12 significant"+假 H&E 区)、mosta(**SVG 表瞎编 300.0** + VLM 画 CCI=0 的箭头 + 编造解剖域名)。
4. **系统根因(解读器读 token 非结果文件)= 复现**:seqfish"insufficient output"、ipmn"12 significant"、mosta(较轻)。
5. **scout `has_he_image:true` 误标 = 3/3**(CSV/h5ad 建的数据集)→ 驱动 VLM 画假 H&E(部分)。
6. **OPT-17 SDD 坍缩/退化 = 2/3 条件性**(seqfish 坍 1 域、ipmn GT 退化;**mosta 健康**)。
7. **透明度 gap(mosta 新)**:隐瞒 CUDA seed 失败、物种错不报、route 误标——属"不诚实暴露执行问题"小类。
**结论**:补齐验证了——共性 bug(OPT-2/6/9/12/systemic + scout 误标)在新数据照常复现;且**新数据的"主功能保真度"bug(OPT-14/18/19)正是补齐才暴露**。CCI 被 OPT-14(mouse)+OPT-19(human/positional)双杀,而**物种回退缺失是和 GRN/pathway 对比下最干净的修复杠杆**。

## 🔴 红队复核纠错(2026-06-23)—— bug 全真,但修法有真错(开修前已修正)
**红队结论:bug 全确认(引用全对、SVG>HVG 实测站得住、OPT-17/19 行号精确),但 catalog 几条修法不成立——已全部改进主文档 §②.5:**
1. **OPT-14 修法原错(最危险)**:单切 species 会让 SpaCCI **崩溃**(`SpaCCI/R/database.R:34-35` 对 Mouse+CellPhoneDB hard-stop;CellPhoneDB 无 mouse 库)→ 正确=**耦合 species+database(→CellChat)或路由 SpaTalk**;原"SOUND 低风险"→ needs-care。**我先前 GRN 类比是错的。**
2. **OPT-2/6 编辑点原错**:真闸门在 `_eligible()` 629-637,不是 157-166 提示词。
3. **OPT-18 fix-fix 冲突**:cluster-DWLS vs `max_spots=120` → 会硬崩;normalize 须先于 _select_hvg。
4. **OPT-5 地雷**:`_FORBIDDEN_GROUPBY`@946 含 'cell_type' → 复用会拒掉合法预测列;守卫只认 GT 词元。
5. **系统根因两处副本**(orchestrator 1228-1233 + 1245-1249),原只引一处。
6. B1 候选-vs-显著混淆显式立项;B2 MOSTA=OPT-14 单独充分(非 OPT-19 叠加);A4 "300.0"是 -log10 封顶非造假(我又 overstate)。
7. **SVG 口径再平衡**:红队实测 SVG0.4715 vs HVG0.3813 **同协议**→ **run 内协议下 SVG>HVG 是真的**(我先前"baseline=None 不可信"是过度纠正);但**非已发表协议级超越**(GB2025 HVG>SPARK-X)→ 当内部协议结果报。
8. §④ 确认**不陈旧**(已含 OPT-17/18/19)。usability:§★ 唯一定稿,~99 行下作废。
**验证价值**:对抗式红队**在开修前抓出"OPT-14 修法会崩溃"**——这就是用户问"修复方法合理吗"的意义。**第 2 个红队(a361db4)仍在跑**(冗余重试,等第二意见)。

## 🔴🔴 第二红队(独立第二意见,2026-06-23)—— 抓出"我的纠错没落进行" + 2 新 bug(已全改)
- **关键教训**:我的 §②.5 是**注释、没改进对应行** → 文档自相矛盾(OPT-5 行还说复用 @946 守卫、记分卡行还写"超 HVG")。第二红队抓到 → **我已真改行**:OPT-5 守卫(只认 GT 词元、别禁 cell_type)、§① 加第二副本 1245-1252、SVG 记分卡行清话术、OPT-17 修复点钉到 `biology_markers.py:161 pas_biology_select`。
- **新 bug**:**OPT-20**(pathway human GMT 套 mouse 4/4、uppercase 有损 hack、caveat 被报告丢;**纠正我"pathway uppercase 都对"的错判**——它不是干净回退)P2;**QC 从不算 `pct_counts_mt`**(7/7)P3;**OPT-4**(result_arbitration 按 GT 排序)同 OPT-0 入册不修。
- **两红队共识**:bug claim 全可信、零捏造;**修法经两轮抓错(OPT-14 会崩/OPT-2-6 改错地方/OPT-5 地雷/§① 漏副本/OPT-18 fix-fix 冲突/SVG overstate/pathway 误判)现已全部修正** → 文档自洽、可开 round-1。catalog 现 OPT-0~20 + OPT-4。

## 新发现暂存(Phase 2 边读边记)
### dlpfc151673 深读完成(~08:49,Br8100 K=7,SDD graphst 0.648/NMI0.740 反超)
- **确认全共性、无新功能/科学 bug 类别**:OPT-0/2/5/6/8①②③/9/10/12/15 全复现。OPT-9 真 **24 True doublets/max0.835**;OPT-8② 丢 OXPHOS adjP **1.43e-12**;OPT-5 cell72 写 `original_domain`、cell71 却称 groupby=graphst_domains(自相矛盾);OPT-10 “TF”=YWHAZ/RPL6/PKM(非 TF,cell76 自己承认)。
- **3 个小 NEW**:
  - **A1(注意!一次性但重要)**:VLM **图读器**把 domain4 高/低读反(cell31 说 domain4 NEFM/MT-CO1 深红,实为深**蓝**;真深红是髓鞘组 MBP/PLP1/CRYAB/CNP,被漏)。→ **图读器并非永远比文本解读可靠**;这是数据相关、偶发,非固定 bug,但**修正"图读器一定准"的结论**。
  - **A2(小 common 化妆)**:`manifest.json` 把 `title:"Photorealistic spatial organization"` 贴到 01_overview(其实是数据仪表盘合成图;真照片级在 cell82)。672 也见过类似 → 归 OPT-15 manifest 标签簇,化妆级。
  - **A3(小 common 化妆)**:`sdd_metric_bars.png` 红色 target-line 标注**重叠串字、部分不可读**(值是对的)。672 也见(“red target-line overlaps”)→ 化妆级,归 OPT-12 cosmetic 簇。
- **判定**:无需新 P0/P1;A2/A3 化妆级(common 但 nitpicky,低优先);A1 偶发不可修(LLM 图读限制)只记 nuance。SDD/SVG 指标真实可靠。

### dlpfc151674 深读完成(~09:00,Br8100 K=7,SDD graphst 0.602/NMI0.706 反超;SVG 下游 0.423>HVG0.292)
- **确认全共性、无新类**:OPT-0/2/5/6/8①②③/9/10/15 全复现。OPT-9 真 **22 doublet/max0.835**;OPT-8② 丢 OXPHOS adjP **8.3e-10** + KRAS_UP;OPT-8③ headline 图标题"Top 10 enriched (prerank NES)"画 prerank(0 显著)非 7 个 ORA 显著;OPT-8① GLYCOLYSIS NES=−1.42(负/耗竭)却当"enriched"且传到 predicted-viz 文本;OPT-10 13 个"TF"全非-TF 且全在 hs_hgnc_tfs.txt(污染在资源文件);OPT-12 **本片无串字**(VLM 文本干净)。
- **三件 sister-slice 项归位**:**A2(manifest 标题贴错)+ A3(metric-bars target-line 串字)→ 673+674 都犯 = 确认 common 化妆**;**A1(VLM 热图高低读反)→ 674 没犯 = 一次性/数据相关**(674 的 VLM 热图读对了 MBP/PLP1~140/MOBP~20)。
- **新小项**:paper ARI target 跨文件不一致(`sdd_metric_bars.png`=0.530 vs result.json/run_log=0.55)——非承重,化妆/一致性。

## 🆕 OPT-16(化妆/标签簇,common,**低优先 P3**,便宜可修)
合并 A2/A3 + target-value 不一致 + manifest panel `consistent` 误标(与 OPT-15 相邻):
- manifest 把 "Photorealistic" 标题贴到数据仪表盘 01_overview(真照片级是另一张);
- `sdd_metric_bars.png` 红色 target-line 标注重叠串字、部分不可读;
- paper-target 数值跨文件不一致(0.530 vs 0.55)。
- **修法**(便宜):修 manifest title→file 映射;target-line 标注挪位/缩字;target 值**单一来源**(从 protocols/targets 读一次)。**不牛角尖但低优先**,等核心 P0/P1 修完顺手。

### dlpfc151675 深读完成(~09:35,Br8100 K=7,SDD graphst 0.600/NMI0.686 反超;SVG 下游 0.449>HVG0.356)
- **确认全共性、无新类**:OPT-0/2/5/6/8①②③/9/10/12/15/16 全复现。OPT-9 真 **19 doublet/max0.835**;OPT-8② 丢 OXPHOS adjP **1.32e-12** 且报告把非显著 ESTROGEN_LATE/APICAL_JUNCTION 当显著;OPT-12 **本片 MT3 图例标签灰糊**("hgu"乱码);OPT-16 target 值不一致(ARI 0.530 vs 0.550 / NMI 0.642 vs 0.643)。
- **A1 确认一次性**:151675 真 marker 热图读对(domain1 髓鞘组 +2.25、domain7 SAA1/FABP4),不复发 → A1 仅 673。
- **亮点(能力#1 证据)**:graphst **盲选 PAS 胜出**,而 scout 文本排名把它列第 5 → 盲信号正确逆转文本先验、且超目标。合法盲选,无泄露。

## 共性度更新(截至 151675,DLPFC 11 片 + hypo)
- OPT-0/2/5/6/8①②③/9/10/15 = **100% 复现**(每片);OPT-16 化妆 = 多片;**OPT-12 串字 ~5/12**(510/671/672/hypo/675)= 确认 common。
- 一次性(非共性):A1(673 VLM 热图读反)、各片具体乱码字符串、具体 CCI 假值数字。
- **无任何新功能/科学 bug 类别**(11 DLPFC 全确认);新路径风险集中在 3 个非-DLPFC。

### ⭐ celltype_retina 全量深读完成(~10:00,KEY 非-DLPFC,全 8 功能执行)
- **🟢 LEAKAGE-CLEAN(关键正面结论)**:cell_type(Acc **0.8712** 核实,**空间 GT 从未读入预测路径**,只离线评分)+ deconv(纯表达输入)**都是盲态、无泄露**。→ 证明盲选能力**对参照型功能(cell_type/deconv)同样成立**,不止 SDD。盲选 stamapper(4 选 1:stamapper/rctd/tangram/singler)。
- **🆕 重要新发现 = 系统性根因再现(第 4 个功能)**:**cell_type 解读器谎称"无法命名 8 个类别标签"**(报告写"Insufficient output to name the 8 labels"),但标签**就在 `stamapper_predictions.csv` 里**。→ 这是**"解读器读截断 stdout/evidence-token 而非结构化结果文件"**这一 #1 系统根因的**第 4 次现身**(已有 pathway OPT-8②/QC OPT-9/deconv OPT-13,现 + cell_type)。**修这一个根因 = 一次性修 4 个功能的解读层** —— Phase 3/4 最高杠杆。
- **OPT-5 在 retina 更直接**:CCI 模板**重扫 obs、把 GT `celltype` 列(真细胞类型标签!)**接进 SpaCCI 分组(非预测列)——比 DLPFC 抓 original_domain 更直接的泄露;**但被 OPT-14 的 0-interactions 掩盖**(没真正泄露生效)。已存 memory `project_cci_celltype_wiring_gt_leak.md`。
- **OPT-14 复现**:retina=mouse,CCI 用 Human LR 库 → 0 pairs(物种 bug)。
- **复现**:OPT-2/5/6/8/12/14/15/16。**未复现**:OPT-9(QC doublet)、OPT-10(GRN TF)、OPT-13(deconv 成功被当失败——本片 deconv **正确报成功**)→ 这 3 个**非 100% 普适**(数据相关)。
- **其他小**:8 类 macro-F1 因类不均衡而低于 accuracy(指标选择 nuance,非 bug);CCI intent/actual wiring 文字不符(OPT-5 簇);化妆项(OPT-16 簇)。
- **指标真实**:cell_type Acc 0.8712(接近 HANDOFF 旧 0.8643 与 DV1 中位 0.90);deconv 执行;SDD banksy 0.340/K6(MERFISH 弱 SDD,低正常)。

## 🔑 系统性根因升格(Phase 3/4 核心)
**#1 根因 = 各功能"解读器/报告层读截断 stdout 或 evidence-token,而非结构化结果 CSV/JSON"**:
- pathway(OPT-8② 字母截断丢 #1 命中)、QC(OPT-9 读 top-12 漏真 doublet 数)、deconv(OPT-13 成功当失败)、**cell_type(新:谎称无法命名标签)**。
- **统一修法**:让所有功能的解读/报告步骤**直接读各自的 `*_result.v1.json` / `*.csv`**(已落盘、完整),不再依赖被截断的 stdout/evidence-token。**一处理念、四处收益**,是 P0 最高杠杆(且低回归风险——只改"读哪儿")。
- VLM 图侧的对应物 = OPT-2/6(prompt 喂名字清单缺真值→脑补)→ 由"prompt 作者 Agent + DATA CONTRACT"治理。

### dlpfc151676 深读完成(~10:20,末片 DLPFC,Br8100 K=7,SDD graphst 0.573/NMI0.672 反超;SVG 下游 0.423>HVG0.249)
- **确认 catalog 100% 稳定、无新类**(第 12/12 DLPFC 收口)。OPT-9 真 **35 doublet/max0.830**;OPT-8② OXPHOS adjP **6.15e-06** 从文本 overlap 列表+解读丢失;**OPT-8 nuance**:headline 图本片**含 OXPHOS 一根 bar 但作非显著 prerank**(NES+1.05 中游)→ 不是"图里没有",是"图把 #1 ORA 命中画成不起眼的 prerank 项 + 文本完全不提";OPT-12 **本片干净**(再证间歇)。系统根因再确认(文本读 stdout 非结果文件)。
- **DLPFC 12 片全收口结论**:OPT-0/2/5/6/8①②③/15=100% 复现;OPT-9/10 高频;OPT-12 间歇(~4/12);**无任何新功能/科学 bug 类别**。SDD/SVG 指标全真实可靠、K 全图一致。

### ⭐ starmap 全量深读完成(~11:00,STARmap mouse 视觉皮层,SDD 主)
- **无新 bug 类别**(新平台路径干净处理)。SDD **banksy ARI 0.5734/NMI0.696/K6**,**超 paper STAGATE 0.307 达 +0.266**、≈ADEPT 0.594;**盲选真实**:banksy 按 PAS(0.009<graphst0.022)胜出,且 **K=6 是盲-PAS 选出(非强制 GT 的 7)**——分辨率扫描盲选了 6 域解;盲赢=oracle 最佳。SVG 下游 **0.477>HVG0.419**,生物学正确(Camk2n1/Cux2/Mobp 皮层分层)。
- **🔑 重要 catalog 精炼(影响修法)**:
  - **OPT-5 不复发**:starmap CCI **正确用 `banksy_domains`(agent 产物)**,非 GT label。→ **OPT-5 是条件性的**(DLPFC 抓 original_domain、retina 抓 celltype、starmap 却对了)→ 修法须查清"何时抓 GT vs 抓 proxy"。系统有"SDD 总留可用簇列以免下游回退 GT"的保护,starmap 命中了。
  - **OPT-10 是 human 列专属**:starmap GRN **正确用 mouse `mm_mgi_tfs.txt`(1721 TF)**,species-correct。→ **OPT-10 修法只针对 `hs_hgnc_tfs.txt`(human)**,mouse 列没问题。(残留:Tsnax 非经典 TF hub = MGI 过宽 + 无 motif 剪枝,已 caveat。)
  - **OPT-14 是 starmap 头号 bug 且完全触发**:mouse 用 Human CellPhoneDB → `possible_lr_pairs=0` → SpaCCI 没跑 → CCI=0 **纯属物种错配伪零**(非生物学零);解读器还误framing 为"明确零互作"(没读 JSON 里 `species:"Human"`=系统根因)。human DLPFC 上 Human 默认**碰巧对**。
- **复发**:OPT-0(K 目标=GT 但盲 PAS 选 K6 muted)/OPT-2/6/9(10 doublet,文本读 top-12 说 0)/OPT-8②③(结构复发但**零影响**:ORA 全不显著、无可隐藏)/OPT-15。**未现**:OPT-5、OPT-10、OPT-8①、OPT-12。
- **🆕 小 one-off**:`scout_report.json` 对无 H&E 的 STARmap 误标 `has_he_image:true`,但**零下游影响**(topology 正确回退到 Moran's I 数据特征)。良性平台误标,低优先。
- 指标真实:SDD/SVG/QC(10 doublet)/pathway(0 显著,诚实)/GRN(7716 边)全核对一致。

## 🔑🔑 catalog 条件性精炼(Phase 3/4 关键 —— 不是所有 OPT 都 100% 普适)
- **OPT-5(CCI 接 GT)= 条件性**:DLPFC✓(original_domain)、retina✓(celltype)、**starmap✗(用对 banksy_domains)**。→ 修法核心:查清触发条件(name-scan 何时撞到 GT 列 vs 用对 proxy),确保永远用预测/proxy 列。
- **OPT-10(GRN TF 污染)= human 专属**:human(hs_hgnc_tfs.txt)✓污染、**mouse(mm_mgi_tfs.txt)✗干净**。→ 只清 human 列(Lambert2018)。
- **OPT-14(CCI species)= mouse 致命/human 碰巧对**:mouse(retina/starmap)完全触发→0;human(DLPFC/her2st)默认 Human 碰巧对。→ P0,穿 species_guess。
- **OPT-9/13 = 数据相关**(非每片);**OPT-8②③ 影响取决于是否有显著项被隐藏**(DLPFC OXPHOS 严重,starmap 无显著则无害)。
- **100% 普适的只有**:OPT-0(K 目标=GT)、OPT-2/6/15(VLM 捏造+闸门)、系统根因(解读器读 stdout 非结果文件)。

### ⭐ her2st 全量深读完成(~11:10,末个!HER2+ 乳腺癌 ST 平台,SVG 主)——**Phase 2 收官**
- **无新 bug 类别**。**SVG 主指标正确+无泄露+超 HVG**:下游 ARI **0.1301**(独立重算一致)vs HVG 0.0916(+42%),`beats_hvg=True`;GT 只用于最终 adjusted_rand_score,SPARK-X 输入无 label、下游 Leiden 无 GT(cell60/73 明令禁 GT 列)。top SVG 生物学对(ERBB2/KRT19/KRT7/FASN/GRB7)。SDD 低(graphst0.179/K4)是**肿瘤难组织诚实结果**(83% 单类 GT),真跑 GraphST/STAGATE 无替身。loader/ST/TF 路径干净(TF 仅良性 oneDNN/absl INFO)。
- **🔑🔑 OPT-5 触发条件锁定(关键修法依据)**:her2st **也不复发**(CCI 用 graphst_domains,GT `label` 没被选)。结合 starmap → **OPT-5 触发 = GT 列名是否撞 name-scan 模式**(analyst_agent.py:1106-1118 扫"celltype"或"*_domain"):DLPFC `original_domain`✓撞、retina `celltype`✓撞 → 抓 GT;starmap/her2st GT=`label`✗不撞 → 落到 proxy(对)。**修法 = 显式用 orchestrator 的 latest_celltype_col,根治所有情形**。
- **OPT-0 更锐**:SDD K hardcode(cell22)与 **SVG-下游-metric 的 K=GT-派生(core8_figures.py:817,注释"k comes from GT, used only for scoring")**是两回事——后者是评分专用(合法 benchmark 审计)。
- **复发**:OPT-0/2/6/8②(丢 #1 MTORC1 adjP2.9e-5+MYC_V1)/8③/**10(human:P4HB/NME1/ENO1 非-TF,P4HB 假 hub)**/16。**未复发**:OPT-5、OPT-9(QC 文本本片诚实)、OPT-12、OPT-14(human DB 本就对)。**OPT-15 借降级=manifest-only**:manifest 标 consistent:true,但 notebook 内每个 VLM 块**诚实声明"未跑一致性核查"**→ 误标只在 manifest 标志、不在 notebook 断言(比别片弱)。
- **🆕 小 one-off(2,均有意设计)**:① her2st 是 ST 平台却被 `platform_aliases.py:8` 硬映射成 "visium"(为工具匹配)→ 传到标题/scout/VLM,化妆/有意;② CCI=0 机制 = 导出 2000 基因是 var 的**位置头切片**(非高变)+ 仅 4 粗域 → 饿死 CellPhoneDB,诚实空结果非新 bug。

## 已深读清单(Phase 2)—— ✅ 全 16/16 完成
- [x] **全 12 DLPFC ✓** + celltype_hypo ✓ + celltype_retina ✓ + starmap ✓ + **her2st ✓**
- **Phase 2 收官**:16/16 全量深读完成,**全程无新功能/科学 bug 类别**;catalog 定型(OPT-0~16 + 系统根因 + 普适性分级 + OPT-5 触发条件)。→ **进 Phase 3(汇总编录+逐 bug 修法)**。
