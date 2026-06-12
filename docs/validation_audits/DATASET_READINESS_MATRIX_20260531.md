# Dataset Readiness Matrix - 2026-05-31

本文件是 P1 数据准备审计。它只回答：当前哪些数据集和指标已经准备好，哪些还缺。这里没有跑实验，也没有把数据接入 loader / registry。

## 输出文件

- `docs/validation_audits/dataset_readiness_matrix_20260531.csv`
- `docs/validation_audits/missing_data_and_metrics_20260531.csv`

## 总结论

- `SDMBench`：34 / 34 数据集 ready，主 10 指标 target matrix complete。
- `iSTBench`：19 / 19 数据目录 present，官方 repo target matrix complete；`value` 字段无缺失。
- `Hu2024`：只能作为 ARI-only independent validation；非 ARI 指标缺失。`MOSTA Embryo` 新下载包已确认可解包且包含 HDF5 h5ad，但 AnnData schema / GT 列 / paper target 仍待核对。
- `NAR2025`：Supplementary Table S1 的 30 个真实数据集 metadata 已解析，但 method-level target matrix 仍缺。
- `MENDER`：不再作为 validation paper，未纳入本 P1 矩阵。

## 行数统计

| benchmark | rows |
|---|---:|
| SDMBench / Yuan2024 Nature Methods | 34 |
| Hu2024 BenchmarkST / Genome Biology | 10 |
| iSTBench / Dong2025 Genome Biology | 19 |
| NAR2025 / gkaf303 | 30 |

| formal_use | rows |
|---|---:|
| main | 34 |
| validation_ari_only | 6 |
| pending | 4 |
| validation_multi_slice | 19 |
| auxiliary_pending | 30 |

## 当前可以进入正式后续步骤的数据

| 论文线 | 数据状态 | 指标状态 | 后续动作 |
|---|---|---|---|
| SDMBench | 34 / 34 ready | complete | 可进入 P2 target-to-beat 统计 |
| iSTBench | 19 / 19 present | complete official repo analysis target | 可进入 P2 target-to-beat 统计；P3 后再接 loader |
| Hu2024 | 7 个数据组有 ARI target；`MOSTA Embryo` 当前状态已修正为 present_hdf5_pending_schema | ARI-only + schema/metric pending | 先作为 ARI-only validation；非 ARI、Embryo schema 和 GT policy 需补 |
| NAR2025 | 30 个真实数据集 metadata 已解析 | target matrix missing | 需要补 source/figure target 后才可用 |

## 你需要补统计的缺失指标

这些是现在真正缺的，不包括已经完整的 SDMBench 和 iSTBench。

| 优先级 | 论文线 | 缺失项 | 说明 |
|---|---|---|---|
| P0 | Hu2024 / BenchmarkST | `NMI, AMI, HOM, ASW, CHAOS, PAS, SCS` | ARI 已有；非 ARI 需要从 official supplementary / reproducibility outputs 补，不能用内部运行结果代替 |
| P1 | Hu2024 / MOSTA Embryo | `ann_data_schema, gt_column_policy, ARI_target` | 本地数据包已存在并可解包；现在缺的是 h5ad schema、GT/annotation 列和 paper target，不是重新下载 |
| P1 | NAR2025 / spatial domain | `ARI, NMI, AMI, SC` 的 method x dataset 数值 | Supplementary Table S1 只有 dataset metadata；还缺完整性能 target |
| P2 | NAR2025 / SVG | `MoranI, GearyC, Agreement, AUPR, sensitivity, specificity, precision` | NAR 重心偏 SVG；是否纳入主线需确认 |
| P2 | NAR2025 / scalability | `time, memory` | 缺 method-level 资源消耗 target |

## 不需要你补的指标

- `SDMBench` 主 10 指标已经完整：`NMI, HOM, COM, CHAOS, PAS, ASW, MoranI, GearyC, time, memory`。
- `iSTBench` 官方 target matrix 已完整：integration、clustering、alignment、representation、scalability 均有可用 target；当前 `value` 字段没有缺失行。

## 注意事项

- Hu2024 现在不能写成完整多指标 validation，只能写 `ARI-only independent validation`，直到非 ARI 补齐。
- NAR2025 现在不能进入正式结果表，只能写 `auxiliary pending`。
- 如果某些缺失值只能从图中读出，必须标为 `figure_derived`，不要写成 `raw_source_data`。
- 数据接入项目和 runner 实验必须等 P2 target-to-beat 和 P3 tool readiness 完成后再做。
