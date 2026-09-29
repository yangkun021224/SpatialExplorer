# 预注册：非 Visium 平台交付共识列，还是按 PAS 选列（2026-09-29 05:47，写于运行任何检验数据之前）

**用户授权**：09-29 用户指示"按最合理科学的方法处理"非 Visium 交付列的问题。

## 一、问题与动机

**现状**：
- Visium 上，SDD 计划生效，交付 `consensus_domains`（`Orchestrator._plan_consensus_col`，prereg sdd_v3_deploy_pool_20260925）。
- 其他平台没有计划，交付列由 `Orchestrator._select_best_domain_col` 选出：在各工具列与共识列中取 PAS 最低者，PAS 相差 0.012 以内算平手，平手按标志基因一致性决出。秩否决只作标注，不参与选择。

**事后观察**（动机，**不参与本次判定**）：在 09-28 全量基线中，4 个非 Visium 数据集的共识列都高于交付列：
- STARmap：0.668 对 0.572
- 视网膜：0.520 对 0.340
- MOSTA：0.401 对 0.289
- 下丘脑：0.136 对 0.090

这些数字是看过真值后得到的，不能用来改规则。

**既有记录**：
- `prereg/agreement_as_selector.md`（09-13）已指出：PAS 跟踪的是 BANKSY 的空间平滑，而不是正确性。
- 该文件把"永远用共识"列为对照 C，但没有裁决记录。

## 二、规则（无阈值）

- **A（现行）**：`_select_best_domain_col`，即运行时实际交付的列（`result.json` → report.delivered_domain_col）。
- **C（候选）**：同一运行产出的 `consensus_domains`。它就是 Visium 计划的交付规则，推广到所有平台。

## 三、证据集（事先定死）

**切片**：BenchmarkST 的 8 个非 Visium 切片，本项目从未对它们做过空间域识别。已核对 `outputs/matrix`、`outputs/blind_k/cross_platform` 与全量基线目录。
- `benchmarkst_mhypo_0_04`、`_0_09`、`_0_14`、`_0_19`、`_0_24`（MERFISH 小鼠下丘脑）
- `benchmarkst_mpfc1`、`benchmarkst_mpfc2`、`benchmarkst_mpfc3`（STARmap 小鼠前额叶）
- `benchmarkst_mvc` 与全量基线的 starmap_benchmarkst 是同一切片，已看过，**排除**。

**运行方式**：
- 命令：`run_agent.py --dataset <key> --core8-pipeline --benchmark --no-predict-visual`。
- 代码：commit cd928aa（CellCharter 已确定性），输出到 `outputs/delivery_rule_heldout_20260929/<key>`。
- 每片运行一次。A 与 C 取自同一次运行的同一批分区，是配对比较。
- 分数：Core8 评分写出的 `csv/sdd_metric_scores.csv`，即 ARI 对 `original_clusters`。NMI 同样记录，只作描述。
- 若交付列就是共识列（A = C），该片记为平手。

## 四、判准（数字出现之前定死，带容差）

**同时满足以下 4 条，才采纳 C**（交付共识列推广到所有平台）：
1. **均值**：mean ARI(C) − mean ARI(A) ≥ +0.02。
2. **不靠个别片**：C 胜出（> A + 0.005）的片数 ≥ C 落后（< A − 0.005）的片数。
3. **无灾难片**：没有任何一片 ARI(C) < ARI(A) − 0.10。
4. **样本量**：8 片中至少 6 片完整跑完。跑不完的片如实记录，不补跑、不替换。

**任一条不满足**：否决，保留 PAS 选列，并如实记录"共识在留出集上没有兑现"。

**关于噪声**：
- 本项目的单次运行规则是"效应 < 0.09 的单次结论记为未决"，针对的是跨运行、比较两种配置的情况。
- 这里 A 与 C 出自同一次运行的同一批分区，工具都已确定性；STAGATE 是否确定未单独核验。
- 所以本次按上面的判准直接裁决，不另行重复运行。这一点在此写明，不事后追加。

## 五、采纳后怎么做 / 明确不做的事

**采纳后**：
- `_plan_consensus_col` 在任何平台只要有 `consensus_domains` 就交付它。refine 平滑仍只属于 Visium 计划。
- 用最终代码重跑受影响的全量基线数据集，一并重跑 CellCharter 确定性改动涉及的 6 个：STARmap、HER2ST、seqFISH+、视网膜、下丘脑、MOSTA。
- 主表不受影响：主表的 SDD 行是 DLPFC，本来就交付共识。

**明确不做**：
- 不看结果调容差。
- 不把已看过的 4 个数据集并入证据。
- 不在 C 落败后改试别的选列规则并当作本次结论。

## 六、结果与裁决（2026-09-29 08:57；按上文执行，裁决脚本 `scripts/optimization/adjudicate_nonvisium_delivery.py`）

**运行情况**：8 片全部跑完（rc=0，05:48–08:54），代码为 commit cd928aa。原始记录见 `outputs/delivery_rule_heldout_20260929/verdict.json`。

| 切片 | 现行交付 (A) | A ARI | 共识 (C) ARI | C − A |
|---|---|---:|---:|---:|
| mhypo_0_04 | banksy | 0.4099 | 0.4306 | +0.0206 |
| mhypo_0_09 | banksy | 0.4997 | 0.5568 | +0.0570 |
| mhypo_0_14 | banksy | 0.4217 | 0.4890 | +0.0674 |
| mhypo_0_19 | consensus | 0.5955 | 0.5955 | 0（平手） |
| mhypo_0_24 | consensus | 0.6383 | 0.6383 | 0（平手） |
| mpfc1 | banksy | 0.7796 | 0.7560 | −0.0237 |
| mpfc2 | banksy | 0.4332 | 0.5277 | +0.0946 |
| mpfc3 | banksy | 0.5344 | 0.8024 | +0.2680 |

**判准**：
1. 均值增益 +0.0605，要求 ≥ +0.02，✔。
2. 胜 5、负 1、平 2，✔。
3. 最差一片 −0.0237，下限 −0.10，✔。
4. 跑完 8/8，要求 ≥ 6，✔。

**裁决：采纳 C。** 实施：任何平台只要产出 `consensus_domains` 就交付它（`Orchestrator._plan_consensus_col`）；refine 平滑仍只属于 Visium 计划。

**附带观察**：现行规则选中 BANKSY 的 6 片里，共识 5 片更好、1 片略差。与 agreement_as_selector 的诊断一致：PAS 偏向 BANKSY 的平滑，而不是正确性。
