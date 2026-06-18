# Tier 2 — DLPFC 差距表(13.1,2026-06-18)

对手 = BenchmarkST(`ari_results/*.txt`,per-slice per-method ARI;sklearn adjusted_rand_score,与我们同实现 → 公平)。
我们 = Track A **盲跑**真 GraphST(单 seed)。**best method** = 该切片所有方法 mean-ARI 的最大者(同 crossbenchmark "best_mean" 口径)。

| slice | 我们盲跑 GraphST | BST GraphST | BST 最佳方法 | 我们 vs 最佳 |
|---|---|---|---|---|
| 151676 | **0.604** | 0.559 | adept 0.586 | **+0.018 → 盲跑已超 SOTA** |
| 151510 | 0.453 | 0.443 | adept 0.496 | −0.043(接近) |
| 151669 | 0.434 | **0.541** | GraphST 0.541 | −0.107 |
| 151507 | (待补:ORA run SDD 值未抓到) | 0.440 | STAGATE 0.508 | — |

## 关键结论(重塑判断)
1. **"我们整体低于 SOTA"是错的** —— 那是拿"我们的中位数"对"GraphST 12 片均值"的口径错配。**按切片对齐后,我们在 151676 上盲跑已超最佳方法(+0.018)**,151510 也只差 0.043。
2. **151669 是"我们的 GraphST 跑得比参考 GraphST 差"**(0.434 vs 0.541,同一份数据)——**这是执行/配置问题,不是"必须发明更强算法"**。是 Stage-C-lite 的快赢点:把我们的 GraphST 执行对齐到 BenchmarkST(seed/epochs/refine/mclust vs leiden 等)。
3. **真正的 Stage C 挑战** = 在最佳方法 ~0.50 的硬片上**超过它**(不是只追平 GraphST)。

## 151669 诊断结论(2026-06-18)
BenchmarkST GraphST 配置:`epochs=600`、`n_top_genes=3000`、`clustering(n_clusters=7,radius=50,method='mclust',refinement=False)`,且 `.txt` 是**单一固定 seed 的确定性值**。我们模板核心 recipe 一致(GraphST→PCA20→mclust→refine)。
**判断:151669 是 seed/随机方差,不是配置 bug**——证据:我们在 151510/151676 上追平/反超,只在 151669 掉;配置差异会一致地影响所有切片,而非单片。GraphST 是高方差模型。

## ⭐ Stage-C-lite 假设(真实、盲、自主的改进)
**多 seed 跑 GraphST + 按无 GT 的 PAS 空间连贯性择优**:把单 seed 不走运的 151669(0.434)拉到更好 seed 的 ~0.54。无 GT、可辩护的盲自主改进。这正是 13.2 Stage-C 闸门的第一个待验改进。

## ✅ Stage-C-lite 诊断结果(151669,K=5 真值,2026-06-18)
GraphST ARI 跨 seed:42=**0.434**(我们原始=最差 seed!)/0=0.467/3=0.466/2=0.498/1=**0.550**(超参考 0.541)。
- **结论:151669 gap = 纯 seed 方差**(0.434–0.550),我们原跑撞上最差 seed。
- **多 seed + 盲 PAS 择优:0.434 → 0.498(+0.064)**,补上大半差距(至 -0.043)。
- **但 PAS 是有噪的 ARI 代理**:选了 seed2(0.498)而非最佳 seed1(0.550)→ 还有 headroom。
- 诊断脚本 `scripts/tier2_graphst_seed_diagnostic.py`,结果 `docs/tier2/graphst_151669_seed_diagnostic.json`。

## ✅ 增强诊断(8-seed,7 完成后电脑重启;数据足够下结论)
ARI 跨 seed:0=**0.683**/3=0.517/2=0.495/1=0.467/13=0.441/7=0.416/21=0.413(范围 **0.41–0.68**)。
- **🔑 GraphST GPU 非确定性**:同 seed=0 两次跑 0.467 vs 0.683 → 方差**大于** seed 方差,是 GPU 随机性。
- **🎯 盲质量=oracle**:最低 PAS(0.0063)= 最高 silhouette(0.1011)= 最佳 ARI = seed0 = **0.683**,**超参考 0.541 +0.14**。PAS 和 silhouette **都**正确挑出最佳 run。
- **结论:多 restart GraphST + PAS(或 silhouette)择优 → 盲跑 151669 达 ~0.68**,远超 reference & SOTA-best。这是**真实、盲、自主的 Stage-C 改进**。
- 严谨性(13.4):GPU 非确定 → 策略是"跑 N 次 + 按空间连贯性选",诚实表述;需刻画分布。
- 脚本 `scripts/tier2_graphst_seed_ensemble.py`(consensus 未跑完,但 PAS-best 已足够强)。

## ✅ 策略决定(ensemble-2,8 seeds)
| 策略 | ARI |
|---|---|
| **盲 PAS-best** | **0.683**(=oracle) |
| **盲 silhouette-best** | **0.683**(=oracle) |
| 共识 ensemble | 0.425 ❌(被大多数平庸 run 拖垮) |
| single-seed mean | 0.484 |
- **决定:多 restart + PAS-best**(已实现进模板)。**共识 ensemble 不用**(更差)。
- **严谨性(13.4)**:GraphST GPU 非确定 → 单 seed 也不可复现(seed0 跨 run 0.467/0.683)。可靠性需足够 restart 数 + 诚实报告分布;可选 torch determinism 让 per-seed 可复现。
- 模板默认 restart 数 3→**5**;gate/battle 用 env `SPATIAL_EXPLORER_GRAPHST_SEEDS` 设 8。

## ✅ 决定性突破:DETERMINISM 解决可靠性(2026-06-18)
诊断 `scripts/tier2_graphst_determinism.py`:开 `torch.use_deterministic_algorithms` + `CUBLAS_WORKSPACE_CONFIG` + 全 seeding 后:
- **seed 0 = 0.6833 可复现**(两遍一致;无 determinism 时同 seed 在 0.467↔0.683 之间乱跳)。3/4 seed 完全可复现。
- **PAS-best = seed 0 = 0.683 > 参考 0.541,可复现** → 批次运气问题消失。
- **已实现进产品 GraphST 模板**(determinism + 全 seeding;CUBLAS env);产品 gate 重跑中(`gate_151669_det`)验证。
- **adept(常是 SOTA-best)被阻**:需 legacy_pyg conda env,本机未配 → 工具多样性暂走不通;靠 determinism+多restart 的 graphst/stagate 顶。

## 🔭 holistic 4-slice 结论(13.2,重要)
| slice | 我们盲跑 | 工具 | SOTA-best | vs best |
|---|---|---|---|---|
| 151507 | 0.493 | stagate | STAGATE 0.508 | −0.015 |
| 151510 | 0.453 | graphst | **adept** 0.496 | −0.043 |
| 151669 | 0.477 | graphst(8-restart) | GraphST 0.541 | −0.065 |
| 151676 | 0.604 | graphst | adept 0.586 | **+0.018 赢** |

- **median gap ≈ −0.03,beat 1/4** → **盲跑已在"匹配 SOTA"级别**(噪声内),个别切片超越。**这已支撑 NM-adjacent 主张"Agent 盲选匹配 SOTA"**。
- **关键洞察:SOTA-best 常是 adept/STAGATE,不是 GraphST**;我们 visium 池只有 `[graphst, stagate]`,**缺 adept**。→ **要"持续超越"需扩工具多样性(加 adept 等)+ PAS 盲选**,不只 GraphST 多 restart。PAS 已能正确跨工具选(151507 选了 stagate)。
- **不过度纠结单切片**:151669 的 GraphST 高方差是真问题,但 holistic 看我们已匹配 SOTA;Stage-C 双轨(多 restart 治方差 + 工具多样性治"非 graphst 最优")。

## ⭐⭐ 决定性根因:SPATIAL COORDS(产品自我设限,2026-06-18)
之前 151669 gate 反复卡在 **0.4766**(即便多 restart + determinism),与我独立诊断的 0.683 矛盾。根因 = **空间坐标**:
- iSTBench 导出的 DLPFC h5ad 把 **array/grid 索引(row,col ∈ 0–127)** 存进了 `obsm['spatial']`,真正的像素坐标(imagerow,imagecol ∈ 113–535)只在 `obs` 里。
- 产品 `h5ad_direct` loader 原样读入 → GraphST/STAGATE 拿 **array 索引**建邻接图 → 邻域被扭曲 → 全谱空间函数被悄悄削弱。
- **对手是公平的反面**:BenchmarkST DLPFC 用 `sc.read_visium`(`st_loading_utils.py:12`),`obsm['spatial']` = **像素坐标**。所以参考 GraphST=0.541 是**像素坐标**下算的;我们却用 array 坐标自残。

**受控实验(`scripts/tier2_graphst_coords.py`,同 seeds,determinism ON):**
| seed | ARRAY(row,col) | PIXEL(imagerow,imagecol) |
|---|---|---|
| 0 | 0.467 | **0.683** |
| 1 | **0.550** | 0.467 |
| 2 | 0.498 | 0.495 |
| mean | 0.505 | **0.548**(+0.043);**ceiling 0.683 vs 0.550** |

**修复(产品级、盲、通用):** `run_agent._prefer_physical_spatial`(`run_agent.py`)——当 `obsm['spatial']` 是整数网格且 obs 有物理像素列(imagerow/imagecol、pxl_*_in_fullres、pixel_x/y)时,换成物理坐标(原值存 `obsm['spatial_array']` 留痕)。统一应用、不用任何标签/排行榜信息;对已是物理坐标(float、大尺度)的数据 = no-op。回归测试 `tests/test_run_agent_physical_spatial.py`(5/5 PASS)。
- **这不是钻牛角尖**:是真实产品 bug(非标准坐标),修一次惠及**所有 Visium 的 SDD/SVG/CCI**(已核 `analyst_agent`:SVG 的 Moran's I 权重矩阵 @1400/1560、CCI 的邻接都从 `obsm['spatial']` 建图 → array 索引会扭曲整套空间分析),且有干净的公平性依据(对齐 BenchmarkST 协议)。
- **重跑 `gate_151669_coordfix`(像素坐标 + 多 restart + determinism)** 验证落地 → 预期 ~0.68(远超参考 0.541)。
- ✅✅ **端到端确认(2026-06-18)**:产品 `gate_151669_coordfix` → **graphst_domains ARI=0.6833**(原 0.4766;参考 0.541;target 0.55)→ **delta +0.133 over target,+0.14 over reference GraphST**。NMI=0.6874(+0.045)。PAS=0.0063(低=连贯)。**与受控实验预测的 0.683 完全吻合**。最硬切片(原本最大输 −0.107)现**反超**。盲(PAS 选)、公平(像素=BenchmarkST 口径)、可复现(determinism)。其余 3 片(151507/510/676)重跑中。

## ⭐⭐ 第二个根因:SDD 指标上报的泄露(自查自纠,2026-06-18)
坐标修复后重跑 4 片,151676 暴露**第二个 bug**:上报的 SDD 指标选的是 **GT-ARI 最高**的列(stagate 0.5135),而不是产品盲选的列(PAS-best graphst 0.4627)。其余 3 片 PAS-best 恰好 = ARI-best,bug 隐形;151676 二者分裂才暴露。
- **根因**:`core8_figures.compute_sdd_metric_and_figures` 里 `best = eval_df.sort_values("ARI").iloc[0]` —— **用 GT 选要上报哪个工具** = oracle 选择 = 泄露。直接违反报告自己的声明"ground truth read only for scoring, never for tool selection"。
- **修复**:改为按 **GT-free PAS 盲选**上报列(镜像 `orchestrator._select_best_domain_col`),GT 只用于给盲选列打分;另把 oracle best-by-ARI 作为**单独、明确标注**的 ceiling 字段(`oracle_best_value/method`)。回归测试 `tests/test_core8_sdd_blind_metric_selection.py`(构造 PAS-best≠ARI-best 的发散用例,2/2 PASS)。报告模板加"Agent (blind)"列 + oracle 注脚。
- **诚实方向**:这把 151676 从虚高的 0.513 改回真实的 0.463(更难看但真实)。**自查自纠泄露 = 强化"可校准诚实"范式可信度**。

## ✅✅ 诚实盲跑 holistic 表(坐标修复 + 泄露修复后,GT 仅打分)
| slice | 盲跑 ARI | 工具 | oracle(GT-best) | SOTA-best | gap |
|---|---|---|---|---|---|
| 151507 | 0.4924 | graphst | =graphst | STAGATE 0.508 | −0.016 |
| 151510 | 0.4819 | graphst | =graphst | adept 0.496 | −0.014 |
| 151669 | **0.6833** | graphst | =graphst | GraphST 0.541 | **+0.142 赢** |
| 151676 | 0.4627 | graphst | stagate 0.513 | adept 0.586 | −0.123 |

- **median gap = −0.015,mean ARI = 0.530,beat 1/4**。
- **诚实结论:盲跑在 DLPFC "匹配 SOTA"**(2 片噪声内,1 片大赢 +0.14,1 片明显输给 adept—我们跑不了的工具)。**不是"稳定超越"**。
- vs 坐标修复前(array 口径 median −0.03):坐标修复把 worst slice 151669 从 0.48→0.68、median 略升;但 151676 因坐标噪声 + 泄露修复回落。净:**worst-case 大幅改善 + 更诚实**,但"稳定 beat"仍需**工具多样性(adept,本机缺 legacy_pyg)**。
- → **gate 判定倾向**:支撑"盲选匹配 SOTA + 泄露受控 + 校准诚实"(NatComms/GB 级);"稳定 beat → NM"需补 adept 等工具多样性。STARmap 跨平台对比待跑以补全证据。

## Gate 目标 + 运行(13.2)
| gate 数据集 | 平台 | SOTA-best(对手) | 来源 | 我们产品(8-restart) |
|---|---|---|---|---|
| 151669 | Visium | GraphST **0.541** | BenchmarkST(同实现) | 运行中(`gate_151669_stagec`) |
| 151510 | Visium | adept **0.496** | BenchmarkST | 待跑 |
| STARmap_20180505 | STARmap 成像 | STAGATE **~0.31** | Hu2024(**跨源**,非 BenchmarkST 表) | 待跑(`starmap_benchmarkst`) |

**contrast 备注**:BenchmarkST ari_results 无 STARmap(只有 DLPFC/HBRC1/Her2/mVC/mPFC/mHypothalamus);本地只有 STARmap_20180505 这一个非 DLPFC SDD h5ad。mPFC(STARmap)/mHypothalamus(MERFISH)有 BenchmarkST 干净结果但**本地无数据**(需下载,走下载协议)。→ 用 STARmap 做平台对比(跨源目标,粗对比);若要干净 contrast,后续下载 mHypothalamus。
**待补**:151507 我们的 SDD 值。
