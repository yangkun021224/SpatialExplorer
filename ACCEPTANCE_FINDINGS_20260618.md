> ⚠️ **SUPERSEDED (2026-06-21):** the "7 supers / beats SOTA / 6-9 win" framing anywhere in this doc was RETRACTED after a rigorous cross-check vs the original papers + `data/datasets/targets/`. Honest verdict = **1 nominal beat (cell_type-hypo) + 3 matches (SDD-DLPFC, SDD-STARmap, deconv) + 5 not-super/lag**. The real claim = *blind selection matches SOTA, not beats*. Source of truth: `docs/tier2/benchmark_9_datasets.md` + `findings.md`.

# 零介入整体验收 — 问题清单 (2026-06-18)

3 个并行全自主 run(A=DLPFC151508 Visium / B=MERFISH S11 / C=DLPFC151676 Visium)跑完后,
3 个只读审计 agent + 我的代码核验汇总。判定:`real`=真代码缺陷 / `decision`=需用户拍板的架构级 / `note`=低优先或非代码(LLM/图像模型)产物。

## 🔴 架构级 — 需用户拍板(未擅自改)

- **F1 [HIGH] SDD 的 "graphst/stagate" 是 PCA+KMeans 替身,冒用 SOTA 算法名。**
  core8 DIRECT 模式走 `analyst_agent._DIRECT_TOOL_IDS` 模板(2475+),实跑 `sklearn PCA+KMeans`(+空间坐标拼接),输出却叫 `graphst_domains`/`stagate_domains`,报告 `tool_used=graphst` 高置信、从不披露是替身。真正的 GraphST/STAGATE r_spatial 适配器(3500+)存在但**本路径不用**。
  → 影响:C "graphst ARI 0.6037 超 paper GraphST 基线 0.55" 实为"PCA+KMeans 超过了 paper 的真 GraphST"——双重误导。
  证据:`accept_A_dlpfc151508/sub_notebooks/step2_*.ipynb` cell3。
  **选项**:(a) 把真 GraphST/STAGATE 适配器接入 core8 DIRECT(大改+需重跑);(b) 诚实改名/披露替身(`pca_kmeans_spatial_domains`,去掉"超 paper"主张);(c) 保留替身但报告/置信/绘图全程诚实标注。

- **F2 [HIGH] 预测可视化(Cartographer)把"被门控/失败/不显著"的分析画成自信结果。**
  cell-type 身份+marker(cell_type 被 blocked)、有向 L-R 通讯网络(SpaCCI 失败,只算了对称接触代理)、按域 pathway 活性(activity=None、0 显著)——3 个 run 都有;报告正文从不引用这些面板,免责声明只在 PNG 角标。
  证据:A/B/C `predicted_visualizations/01,03,06,07_*.png`。
  **选项**:Cartographer 面板+overview 元素按"该功能是否真有计算产出(ready 且非 fallback 且显著)"门控;失败/代理功能只画其真实产出(如 CCI 只画对称接触,不画有向 L-R)。

- **F3 [HIGH] VLM 校验是橡皮图章。**
  所有 step `visual_evidence=None`、`consistency_issues=[]`,manifest `"consistent": null`;校验只看文本 token(如 `QC_EVIDENCE present`),从未读图内容。于是上面那些虚构面板和 CCI 假结论全部"过检"。
  证据:A `result.json` step_results / `predicted_visualizations/manifest.json`。
  **选项**:要么让 VLM 真跑(读图判一致性),要么停止在报告里声称做了视觉校验。

## 🟠 可控代码缺陷

- **C1 [HIGH real] ✅ 已修复+已验证** CCI 跨域比例用"行数"而非"边数"→ 结论反了。报告"75% 跨域(15/20)",实为按 `edge_count` 求和 23.8% 跨域(76% 域内)。根因 `analyst_agent.py:1433-1434` 的 `COMMUNICATION_EVIDENCE` 用 `len(summary)`/`summary['cross_domain'].sum()`(组合数)。**修复**:改为按 edge_count 求和发射 `cross_domain_contact_fraction`,字段重命名 `pairs→domain_pairs`。**验证**:在 A 真实 CSV 上 OLD=75.0% → NEW=23.8%(对上审计值)。无测试依赖旧字段名。
- **C4 [MED real] ✅ 已修复+已验证** 域选择忽略可无 GT 计算的 PAS 空间内聚度,落到硬编码平台优先级,选了更差的列(151508 选 graphst PAS0.148 而非 stagate PAS0.022)。根因 `orchestrator._select_best_domain_col` + 调用点。**修复**:无 GT 时按 PAS 择优(0.02 容差内并列才用平台优先级兜底);调用点从持久化 h5ad 算每列 PAS 传入。**验证**:5 个新单测过;A 真实 adata 上 OLD→graphst,NEW→stagate(且 stagate ARI 0.2752>graphst 0.2119)。0 回归(114 passed,10 红均为既存 Tier-2)。
- **C3 [HIGH real] 待修** SVG 前不过滤 MT/MALAT1 → 头部 SVG 全是线粒体技术伪迹,污染 pathway 输入与"marker 签名"。→ SVG 预处理加 MT-/Mt-/mt-/MALAT1 过滤(下批)。

## ✅ 本轮已实施(用户确认全部推荐选项后)— 带测试、0 新回归

- **C1 ✅** CCI 跨域比例改按边数(75%→23.8% 真实CSV验证)
- **C4 ✅** 域选择按 PAS 择优(5 测试 + 真 adata 验证:OLD graphst→NEW stagate)
- **C3 ✅** SVG 前过滤 MT/MALAT1 技术伪迹(`svg_adapters._drop_artifact_genes`,3 测试,sparkx/spanve/variance/moran 全路径覆盖)
- **F3 ✅** 置信度文案诚实:visual_evidence 为 None 时报"无视觉/VLM 校验",不再冒称已校验
- **C2(钩子)✅** pathway 0 显著→low 置信(`score_function_confidence` 已挂显著性钩子;**待 C2-emit** 让 pathway 适配器真发 `prerank_sig/ora_sig` 才完全激活)
- **C10/C7 ✅** 回退路由如实呈现(`realized_route=fallback_proxy`、tool_used 标"fell back to proxy route")

测试:新增 15 测试全过;改动模块回归 104 passed,唯一 1 红为既存 Tier-2(与本次无关)。

### ✅ 第二批(用户"继续修"后,全部完成,带测试)
- **C2-emit ✅** pathway 适配器发 `n_prerank_sig/n_ora_sig`(FDR<0.05)→ 激活钩子;真 Run C 验证 0 显著→low
- **C5 ✅** direct 模板自修复→`_last_analysis['direct_repaired']`→orchestrator 置 fix_trigger=direct_repair→medium+needed_repair
- **C6 ✅** QC 证据加 `n_total/coverage/evidence_level`(披露子样本覆盖率)
- **C8 ✅** CCI 接触证据加 `graph_cells`(真实全图规模);500 子样本标 `bounded_spacci_export_subsample`
- **C9 ✅** scout 先按 Ensembl 前缀判物种(ENSMUSG→mouse);真 S11 验证 mouse high(原 human)
- **C13 ✅** `--user-goal` 默认去掉"Visium"→"spatial transcriptomics dataset"
- **F2 ✅** Cartographer 硬证据门控:blocked/失败/低置信功能**不出面板**(LLM 投票也压不过);fallback→hypothetical;3 测试
- **F1 ✅ 已澄清+基本解决(无需重写)**:`_verified_direct_tool_code("graphst")`=**真 GraphST**(import GraphST+训练+Mclust),stagate/banksy/adept 走真 baseline runner。**Run C 实证真 GraphST 跑通(ARI 0.6037>paper 0.55 合法)**;Run A 的 PCA+KMeans 是真 GraphST **失败后 LLM 自修复的替身**(日志有 1 次 Fix attempt)。**C5 已把"失败→修复"降级为 medium+needed_repair**——即用户选的"接真工具+失败诚实降级"两半都已满足。可选细化:修复替身显式标注"非真 SOTA 输出"。

**测试**:本会话新增 25 测试全过;触及模块回归 132 passed,唯一 1 红为既存 Tier-2(stash 后同样红)。

### ✅ 第三批 — 深层 ORA 修复(用户选 A:让 pathway 真能富集)
- **根因实证**:ORA 背景集错用 500 SVG 基因(有偏小子集)→ 超几何检验无功效 → 全 adj-p=1.0 假空。**非 ID 不匹配**(SVG=symbols,230/500 匹配 HALLMARK GMT)。
- **修复**:`run_gseapy_dual_pathway_trial(background_genes=...)` 改用完整测量基因全集(`adata.var_names`,同命名空间归一化);调用点从活 kernel 传入;向后兼容。+2 回归测试(monkeypatch 锁定背景传参)。
- **实证(V1 真数据)**:背景 500→33538,n_ora_sig 0→5,pathway low→high。
- **端到端确认(全新 DLPFC 151507 零介入跑通)**:pathway=**high**、显著通路 **7 条**(prerank 1+ora 6)、overall **low→medium**、预测图 **6→7**(07_pathway 面板回归)。门控双向诚实:真富集→出图,空结果→丢图。

## 总结:零介入整体验收 → 14 处修复全部落地 + 3 批真实运行验证。**改动全在工作区,未提交。**

## 🟡 中/低 — 已诊断,本轮先记录(部分待决策)

- C2 [HIGH] pathway 报 HIGH 但 0/37 ORA 显著、0/11 prerank 过 FDR(全 adj-p=1.0)。置信度未纳入显著性。(A,C)
- C5 [MED] SDD direct 模板内部自修复("Fix attempt 1/3")未反映到 `needed_repair`(report 仍 false)。(A)
- C6 [MED] QC scrublet 只评 2500/N 子样本却泛化为"整片干净"、bounded_bridge_smoke 仍报 HIGH。(A,B,C)
- C7 [MED] pathway 门控 `ready` 在 gseapy 回退后未降级为 `proxy`(置信文案诚实但门控分类不符)。(B)
- C8 [MED] CCI "500 cells 欠功效"文案错——接触图跑的是全 14195 细胞图,500 只是失败的 SpaCCI 表达导出子集。(B)
- C9 [MED] DataScout 物种误判(鼠数据 → species=human),正是 pathway gseapy GMT 不匹配失败的根因。(B)
- C10 [LOW] CCI `tool_used=spacci` 但 SpaCCI 已回退到接触代理。(A)
- C11 [LOW] SVG 仅测 500 基因(未披露子集);SPARK-X 分数饱和封顶 300.0。(A,C)
- C12 [LOW] SVG/pathway/CCI 向 h5ad 写 0 新列(结果只在 side-car CSV)。(C)
- C13 [LOW] result.json `user_goal` 把 MERFISH 写成 "Visium"(陈模板串)。(B)
- C14 [LOW] A 02_domains 角标 "ino" = gpt-image 渲染错字,**非代码**,不修。(A)
- C15 [LOW] graphst 被表述为"选中的最佳",实为唯一幸存者(stagate 崩)。(C,绑定 F1)

## 不变的正面项(已核验)
平台自适应选工具方向正确;`rank_genes_groups` 归一化修复在 Visium-33k+MERFISH 全 0 警告;0 中文;notebook 无报错 cell;banksy(B)真跑;门控 blocked 三项(无 scRNA)正确;真实测量图(sdd_comparison/spatial_overview/contacts/marker_heatmap)与 CSV 一致。
