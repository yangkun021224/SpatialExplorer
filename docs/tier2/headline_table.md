# 主结果总表：智能体 vs 论文最佳单方法

由 `scripts/headline_table.py` 生成；口径见 `prereg/headline_table_20260923.md`。

| 功能 | 指标 | 数据集 | 论文最佳单方法 | 其值 | 智能体 | 判定 | 逐数据集胜 | 逐数据集最优（上限） |
|---|---|---:|---|---:|---:|---|---:|---:|
| deconvolution | PCC（L2 集成，事后采纳） | 31/32 | Cell2location | 0.8432 | 0.8479 | 达到 | 17/31 | 0.8663 |
| deconvolution | JSD（L2 集成，事后采纳）（越低越好） | 31/32 | SpatialDWLS | 0.3017 | 0.2888 | **超过** | 23/31 | 0.2789 |
| spatial_variable_genes | Kendall | 50/50 | SPARK-X | 0.8848 | 0.9022 | **超过** | 39/50 | 0.9095 |
| spatial_variable_genes | auPRC | 50/50 | SPARK-X | 0.9939 | 0.9931 | 达到 | 22/50 | 0.9958 |
| cell_type_annotation | Accuracy | 1/1 | STAMapper | 0.8630 | 0.8801 | **超过** | 1/1 | 0.8630 |
| spatial_domain_detection | ARI (v1) | 12/12 | GraphST | 0.5572 | 0.4502 | 未达到 | — | — |
| spatial_domain_detection | ARI (v2) | 12/12 | GraphST | 0.5572 | 0.5361 | 未达到 | — | — |
| spatial_domain_detection | ARI (v3) | 12/12 | GraphST | 0.5572 | 0.5345 | 未达到 | — | — |
| spatial_domain_detection | ARI (v4，事后，GraphST 对齐前) | 12/12 | GraphST | 0.5572 | 0.5547 | 达到 | — | — |
| spatial_domain_detection | ARI (v4b，事后规则 + GraphST 按基准脚本对齐) | 12/12 | GraphST | 0.5572 | 0.5491 | 达到 | — | — |
| spatial_domain_detection | ARI（部署路径，事后） | 12/12 | GraphST | 0.5572 | 0.5544 | 达到 | — | — |
| cell_communication | pathway F1 | — | — | — | — | 不可比 | — | — |

**细胞类型稳健性**（预注册 `celltype_robustness_20260925`；主表行仍取事先登记的 F 阶段运行）：
- 3 次 5 成员共识的准确率 0.8801 / 0.8876 / 0.8856，均值 0.8844。
- 其中 3 次单独按主表规则为"超过"。均值 ≥ 0.868，"超过"在重复运行间稳健。
- 15 个单成员（单次运行）：0.8779 ± 0.0119，范围 0.8547–0.8934。
