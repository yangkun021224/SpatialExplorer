# 主结果总表：智能体 vs 论文最佳单方法

由 `scripts/headline_table.py` 生成；口径见 `prereg/headline_table_20260923.md`。

| 功能 | 指标 | 数据集 | 论文最佳单方法 | 其值 | 智能体 | 判定 | 逐数据集胜 | 逐数据集最优（上限） |
|---|---|---:|---|---:|---:|---|---:|---:|
| deconvolution | PCC | 31/32 | Cell2location | 0.8432 | 0.8061 | 未达到 | 9/31 | 0.8663 |
| deconvolution | JSD（越低越好） | 31/32 | SpatialDWLS | 0.3017 | 0.3192 | 未达到 | 8/31 | 0.2789 |
| spatial_variable_genes | Kendall | 50/50 | SPARK-X | 0.8848 | 0.8848 | 达到 | 18/50 | 0.9095 |
| spatial_variable_genes | auPRC | 50/50 | SPARK-X | 0.9939 | 0.9939 | 达到 | 27/50 | 0.9958 |
| cell_type_annotation | Accuracy | 1/1 | STAMapper | 0.8630 | 0.8801 | **超过** | 1/1 | 0.8630 |
| spatial_domain_detection | ARI (v1) | 12/12 | GraphST | 0.5572 | 0.4502 | 未达到 | — | — |
| spatial_domain_detection | ARI (v2) | 12/12 | GraphST | 0.5572 | 0.5361 | 未达到 | — | — |
| cell_communication | pathway F1 | — | — | — | — | 不可比 | — | — |
