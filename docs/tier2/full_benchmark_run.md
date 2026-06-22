# 全量基准运行 — 方案 / 过程 / 结果(迭代式)

> **本文件是"全量运行"的唯一活文档**:方案 + 每轮执行过程 + output 结果,都记在这里。
> 状态:**Run 1 方案待用户审核**(2026-06-22)。审核通过后才执行。

---

## 0. 目的与迭代哲学

**目的**:在真实的 9 个基准数据集上,让 Agent **端到端自主跑完整 core8 流程**,用基准指标当"正确性检查",**迭代暴露问题 → 改代码 → 重跑**,直到 Agent 整理流程**健壮、完善**。**只有流程健壮后,才去下载其他数据集。**

**迭代哲学**(用户明确):
- 第一次全量大概率暴露一批问题 → 修复 → 第二次 → 可能第三次 → … → 健壮。
- 重点不是"一次刷出漂亮指标",而是**把流程跑健壮**;指标是流程正确性的体检报告。

**红线(不可违反)**:改"造成问题的代码"再重跑,**绝不**手改输出 / 偷看 GT 进决策 / 换数据集刷分 / 毁盲选 / GT 调阈值。工具失败就诚实记录失败,不打补丁、不用替身糊弄。

---

## 1. 范围(Run 1)

- **9 个基准指标**,每个对比**一个对手**(下表)。
- **每个数据集尽量多功能**:跑 `--core8-pipeline`,**由 Agent 自己的 DataScout 门控决定**哪些功能可跑(这本身就是要测的能力)。缺输入的功能**诚实跳过**(不伪造)。
- **不下载新数据**。cell_type/deconv 需要的参考 scRNA 用已注册的;空间数据集没有配套参考的跨界功能跳过。

---

## 2. 数据集 × 功能矩阵 + 对手(每指标一个对手)

| # | 数据集(registry名) | 平台 | 主功能(有对手) | 对手(单一) | 顺带功能(免参考) | 跑法 |
|--:|---|---|---|---|---|---|
| 1 | `dlpfc151673_visium` | Visium | **SDD** + **SVG** | SDD: GraphST(12片0.557)· SVG: 超 HVG | QC, pathway, GRN | core8 |
| 2 | `starmap_benchmarkst` | STARmap | **SDD** | banksy/ADEPT 0.594 | QC, SVG, pathway, GRN | core8 |
| 3 | `her2st_f1` | ST | **SVG** | 超 HVG | QC, SDD, pathway, GRN | core8 |
| 4 | `celltype_merfish_hypothalamic` | MERFISH | **cell_type** | STAMapper 0.863 | QC, SVG, (CCI?), pathway, GRN | core8 + `--reference-h5ad` |
| 5 | `celltype_merfish_retina` | MERFISH | **cell_type** | DV1 中位 0.90 | 同上 | core8 + `--reference-h5ad` |
| 6 | seqFISH+(deconv 输入) | seqFISH+ | **deconv** | SpatialDWLS 0.064 (JSD↓) | — | 专用(execution_inputs 的 st/sc h5ad) |
| 7 | IPMN(CCI 输入) | — | **CCI** | 0.82 (pathway-F1) | — | core8 或 `run_cci_native_trial`(human) |
| 8 | MOSTA E10.5(CCI 输入) | Stereo-seq | **CCI** | SpaCCI/COMMOT 0.52 | — | `run_cci_native_trial --species mouse`(已得 0.392) |
| — | DLPFC 12 片(SDD 均值) | Visium | **SDD-12** | GraphST 0.557 | — | SDD-only 多片轻量跑(验证复现 0.5685) |

**说明**:
- **#1 一跑双指标**:DLPFC 的 core8 跑同时产出 SDD-DLPFC 和 SVG-DLPFC 两个指标。
- **SDD-DLPFC 基准 = 12 片均值**。Run 1 用 #1(151673 单片)做"多功能展示 + 单片 SDD";另起一个**轻量 SDD-only 12 片跑**复现 12 片均值 0.5685(避免对 12 片各跑全 core8 的重负担)。
- **deconv/CCI 是专用接线**(非 core8 `--dataset` 条目):seqFISH+ deconv 走 `execution_inputs` 的 st/sc h5ad;CCI 走 `run_cci_native_trial` + `score_cci_pathway_f1`。**待执行时确认**:这两类能否也并入 core8(若不能,记为一个"流程健壮性缺口"留给下一轮修)。
- **MOSTA CCI 已跑**(本会话,species=mouse,0.392)→ Run 1 直接引用,不重跑。

---

## 3. 运行机制

- **解释器**:`/home/indulge/envs/spatial-explorer/bin/python3`,`PYTHONPATH=src`。
- **命令骨架**:`python3 run_agent.py --dataset <X> --core8-pipeline --benchmark [--reference-h5ad <ref> --reference-label-column celltype] --output-dir outputs/full_run_1/<X>`。
- **配置保真自动化**:P2 保真解析器在 `run_agent._main_body` **自动 fire**(n_spots≤50k → 自动上论文配),**无需手设 bounded-smoke env**。每跑落 `fidelity_resolution.json` 留痕。
- **物种**:DataScout 自动判物种(含 mouse-as-human Ensembl 修正)→ CCI 等自动用对的库。
- **并行 ≤2 GPU**(防主机重启);CPU-only 任务(如 commot CCI)可与 GPU 任务并行。
- **防断线**:nohup 后台 + 看门狗(文件出现/进程退出即唤醒)。
- **checkpoint**:**每数据集独立 output 目录**,一个崩了不影响其他;崩溃后只补跑那个。
- **指标采集**:**直接从每跑的 output adata 算**(盲选列 vs GT);`report.json` 的 `benchmark_metrics` 偶尔为空(序列化时序),不依赖它。

---

## 4. 第一次失败提炼的注意事项(执行时逐条盯)

| 坑 | 现状 / 执行时怎么盯 |
|---|---|
| **Bounded-smoke 假低指标** | ✅ resolver 自动修;执行时看 `fidelity_resolution.json` 确认论文配真的 fire 了 |
| **Reference 上限众数坍缩**(多类 panel) | ✅ resolver 设 ref=30000;cell_type 跑完看预测类数 ≈ GT 类数(别全是众数) |
| **`--benchmark` 不放 epochs** | ✅ resolver 补;看 deconv/CellNEST 的 epochs 是否上去了 |
| **CCI 物种 bug** | ✅ DataScout 自动判;MOSTA 已 standalone 修好 |
| **⚠️ 工具失败 → LLM 回退 surrogate** | **唯一要现场盯死的**:每数据集看 `run_log` 确认真工具(GraphST/STAGATE/STAMapper…)真跑完,**不是 PCA+KMeans 替身**。发现替身=记 FAIL,查代码 |
| **report.json 指标空** | ✅ 已知 → 从 adata 直接算 |
| **主机重启**(GPU 重活) | ≤2 并行 + checkpoint;重启后只补跑未完成的 |

---

## 5. 失败 / 分诊策略(Run 1 的核心产出 = 一张问题清单)

每个数据集×功能跑完,打一个状态:
- **PASS** — 真工具真跑完 + 指标合理(≈或超对手)。
- **LAG** — 真跑完但指标低于对手(记差距,留待分析是否流程问题 vs 真实天花板)。
- **SURROGATE** — 工具失败被替身顶替(❌ 算流程缺陷,必修)。
- **BLOCKED** — 缺输入诚实跳过(记原因;非缺陷)。
- **CRASH** — 崩溃(记 traceback,必修)。

**Run 1 的目标不是全 PASS,而是把 SURROGATE/CRASH/异常 LAG 全暴露成一张清单 → 下一轮按清单改代码。**

---

## 6. 输出结构

```
outputs/full_run_1/
  dlpfc151673/        ← core8 全功能 + run_log + fidelity_resolution.json
  starmap/
  her2st/
  celltype_hypo/
  celltype_retina/
  deconv_seqfish/
  cci_ipmn/
  sdd_dlpfc12/        ← 轻量 12 片 SDD
  _summary.md         ← 本轮指标汇总(从各 adata 算,填进下面 §8)
```
(MOSTA CCI 结果在 `data/derived/cell_communication_trials/cci_mosta_s3_commot_mouse_fullscale_20260621/`,引用即可。)

---

## 7. 执行顺序(Run 1,≤2 并行)

按"轻→重 + 先验证管线再上重活"排:
1. **dlpfc151673 core8**(SDD+SVG 双指标,最有信息量,先确认管线健康)
2. **her2st core8** ‖ **starmap core8**(2 个 SDD/SVG 空间数据集,并行)
3. **celltype_hypo core8** → **celltype_retina core8**(GPU 重活,串行防重启)
4. **deconv seqFISH+**(专用)‖ **CCI IPMN**(CPU-ish,可与上面并行)
5. **SDD 12 片轻量跑**(验证 0.5685)
6. MOSTA CCI:引用已有 0.392。
7. 汇总 `_summary.md` + 回填本文件 §8。

---

## 8. Run 1 结果跟踪(执行时填)

| 数据集 | 功能 | 状态 | 指标 | 对手 | 判定 | 真工具?(run_log) | 备注 |
|---|---|---|---|---|---|---|---|
| dlpfc151673 | SDD | ⬜ | | GraphST 0.557 | | | |
| dlpfc151673 | SVG | ⬜ | | 超 HVG | | | |
| dlpfc151673 | QC/pathway/GRN | ⬜ | (coverage) | — | | | |
| starmap | SDD | ⬜ | | 0.594 | | | |
| her2st | SVG | ⬜ | | 超 HVG | | | |
| celltype_hypo | cell_type | ⬜ | | STAMapper 0.863 | | | |
| celltype_retina | cell_type | ⬜ | | 中位 0.90 | | | |
| seqFISH+ | deconv | ⬜ | | DWLS 0.064 | | | |
| IPMN | CCI | ⬜ | | 0.82 | | | |
| MOSTA | CCI | ✅引用 | 0.392 | 0.52 | 🟠 −0.13 | commot 真跑 | 本会话已跑 |
| DLPFC-12 | SDD均值 | ⬜ | | 0.557 | | | 轻量复现 |

---

## 9. 迭代记录

### Run 1 — 待执行(方案审核中)
- 计划日期:待定(用户审核通过后)
- 暴露的问题清单:_(执行后填)_
- 修复:_(填)_

### Run 2 — 待定
_(Run 1 triage 后规划)_
