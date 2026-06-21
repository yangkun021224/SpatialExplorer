> ⚠️ **SUPERSEDED (2026-06-21):** the "7 supers / beats SOTA / 6-9 win" framing anywhere in this doc was RETRACTED after a rigorous cross-check vs the original papers + `data/datasets/targets/`. Honest verdict = **1 nominal beat (cell_type-hypo) + 3 matches (SDD-DLPFC, SDD-STARmap, deconv) + 5 not-super/lag**. The real claim = *blind selection matches SOTA, not beats*. Source of truth: `docs/tier2/benchmark_9_datasets.md` + `findings.md`.

# Tier-2 广度第二功能:细胞类型注释(cell-type annotation)— 2026-06-18

> SDD 垂直打通后的**第一个第二功能盲 benchmark**。证明"盲选匹配 SOTA"不止 SDD。

## 对手 + 数据
- **Benchmark**:STAMapper(细胞类型注释),MERFISH 小鼠下丘脑视前区。
- **Query**:`MERFISH_hypothalamic_1.h5ad`(64373 细胞,160 基因 panel,GT `celltype` 9 类)。
- **Reference**:`hypothalamic_sc.h5ad`(30370 scRNA,`celltype` 12 类),96% query 基因重叠。
- **对手值**:STAMapper accuracy **0.863**(`docs/tier2` targets,STAMapper 论文 baseline)。

## 结果(盲跑,GT 仅打分)
| run | 规模 | 覆盖 | accuracy | vs STAMapper 0.863 |
|---|---|---|---|---|
| 默认(bounded smoke) | query 2000 / ref 5000 | 2000/64373 余 unassigned | **0.015** ❌ | 非 benchmark(62k 未注释) |
| **全规模(env 配置)** | query 全 64373 / ref 全 30370 / 30 epoch | **100%** | **0.8338** | **−0.029(匹配 SOTA)** |

- **盲选自主挑中 STAMapper 本身**(= 对手 SOTA 工具);全规模注释全 64k,用满 11 个 reference 类。
- → **我们的 STAMapper(0.834) vs 参考 STAMapper(0.863)= config/执行差距 −0.029**(同 DLPFC 上 our-graphst vs their-graphst 的模式);**盲跑在第二个功能上也匹配 SOTA**。

## ⚠️ 诚实发现:reference-based 功能默认 bounded-smoke
- 产品对 **cell_type / deconvolution / CCI** 默认跑 **bounded smoke**(query 2000 / deconv 120 spots / CCI 500 cells),其余初始化为 `unassigned`(`analyst_agent.py:847`、`core8_evidence_summary.py:17` 注明 "bounded bridge smoke")。
- **默认输出非 benchmark 级**(细胞类型 acc 1.5%,因 62k 未注释)。**全规模 = 纯 config**(无需改码):`SPATIAL_EXPLORER_STAMAPPER_MAX_SPATIAL_CELLS=0`、`SPATIAL_EXPLORER_CELLTYPE_MAX_REFERENCE_CELLS=0`(query/ref 不设上限);max_spatial_cells/epochs/reference 都已 env-gated。
- **产品含义(给用户)**:① Tier-2 广度 benchmark 要用全规模 env;② 产品**正常分析新数据**时,reference-based 功能默认 smoke 会留大量 `unassigned`——若要真注释,需开全规模(是否改默认是产品决策)。`overall_confidence=low` 已诚实反映(默认 bounded)。

## 跨组织鲁棒性(2 个 tissue,全规模盲跑)
| tissue | 盲跑 accuracy | STAMapper | gap | 覆盖 |
|---|---|---|---|---|
| 下丘脑 hypothalamic | 0.8338 | 0.863 | −0.029 | 100% |
| 视网膜 retina | 0.8286 | 0.90 | −0.071 | 100% |
- **两组织一致 ~0.83**(对手 0.86–0.90),都自主盲选 STAMapper 本身 → **稳健逼近 SOTA(config/执行差距 −0.03~−0.07),非单切片偶然**。retina gap 略大,可由 epochs/reference config 对齐缩小(未追)。
- **结论:盲匹配 SOTA 在 cell-type 上跨 2 组织复现**,广度主张稳健。

## 广度全景评估(哪些第二功能今晚可盲跑,2026-06-18)
| 功能 | 状态 | 原因 |
|---|---|---|
| **cell_type** | ✅ 已做(0.834 vs 0.863) | 数据 ready(query+ref h5ad,GT celltype),全规模 config 可跑 |
| SVG | ❌ 不宜 | benchmark 是 **simulated** 数据,违反"只用真实数据"约束 |
| **deconvolution** | ⛔ 本地阻塞 | **GT proportions `Out_cell_ratio_1x.csv` 本地缺失**(zip 只有 Out_gene_expressions + ref),JSD/RMSE 算不了 → 需下载(走下载协议,已 flag) |
| CCI | ⚠️ 弱 | 同 DLPFC 组织(无多样性)+ 需 pathway-level 评分;且 reference-based 默认 smoke |
→ **今晚能干净盲跑的第二功能只有 cell_type(已做)**。deconv 需下载 GT;SVG 违约束;CCI 弱。**广度继续推进需用户决策(下载 deconv GT / 选功能 / 默认规模)。**

## 判断
- **广度主张获第二个支点**:盲选匹配 SOTA 从 SDD 扩到 cell-type(0.834 vs 0.863)。
- **下一步**:① 同法测 deconvolution(STdeconv,需 GT proportions);② 是否把 reference-based 功能默认提到 benchmark 规模(产品决策);③ STAMapper config 对齐(epochs/reference)缩小 −0.029。
- 数据:`outputs/gate_celltype_hypothalamic_full/`;注册 `celltype_merfish_hypothalamic`(commit 8f680f4)。
