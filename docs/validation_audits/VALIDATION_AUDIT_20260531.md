# Validation Audit - 2026-05-31

本审计只覆盖当前仍保留的 validation paper 线：Hu2024、iSTBench、NAR2025。`MENDER / Nature Communications 2024` 已从独立 validation paper 中删除。

## 总览

| 论文线 | 数据状态 | 指标状态 | 当前结论 |
|---|---|---|---|
| Hu2024 / BenchmarkST | partial local coverage | ARI target 已解析，非 ARI pending | 可做 ARI-only independent validation |
| iSTBench / Genome Biology 2025 | 19 / 19 dataset dirs local | 官方 repo analysis CSV 已规范化为 3006 行 target | 可做 multi-slice validation |
| NAR2025 / gkaf303 | paper/supp local | 指标明确但 target matrix pending | 只能作为 auxiliary pending |

P1 数据准备审计已经生成：

- `docs/validation_audits/DATASET_READINESS_MATRIX_20260531.md`
- `docs/validation_audits/dataset_readiness_matrix_20260531.csv`
- `docs/validation_audits/missing_data_and_metrics_20260531.csv`

P1 结论：`SDMBench` 和 `iSTBench` 的当前 target 已闭环；`Hu2024` 缺非 ARI 指标，且 `MOSTA Embryo` 需要继续核对 h5ad schema / GT 列 / paper target；`NAR2025` 缺 method-level target matrix。

## Hu2024 Dataset Status

| Abbrev | Paper dataset | Protocol | Local status | Local note |
|---|---|---|---|---|
| DLPFC | Human Dorsal Lateral Prefrontal Cortex data | 10x Visium | usable | 12 DLPFC slices exist in canonical SDMBench/Visium inputs and Hu raw DLPFC package. |
| HBCA1 | Human Breast Cancer Block A Section 1 | 10x Visium | usable | Human Breast Cancer Block A section1 matrix and annotation are present. |
| MB2SA&P | Mouse Brain Section 2 Sagittal Anterior and Posterior | 10x Visium | partial | Mouse Brain AP package is present; MA has metadata/GT, MP needs a strict GT policy before use. |
| HER2BT | HER2 Positive Breast Tumors | Spatial Transcriptomics | usable | HER2st counts/spot files are present; labeled coordinate files are present for the paper subset. |
| MHPC | Mouse Hippocampus | Slide-seq v2 | usable | Slide-seqV2 hippocampus h5ad is present; paper-customized GT needs loader registration. |
| Embryo | MOSTA Embryo | Stereo-seq | present_hdf5_pending_schema | New Hu2024 package is present and extractable; five HDF5 h5ad files are local. AnnData schema, GT/annotation column, and Hu2024 paper metric targets still need verification before formal use. |
| MVC | Mouse Visual Cortex | STARmap | usable | STARmap visual cortex BY3 1k h5ad and annotation are present. |
| MPFC | Mouse Prefrontal Cortex | STARmap | usable | STARmap MPFC 3-slice data are present via Hu files / SDMBench / BASS RData. |
| MHypo | Mouse Hypothalamus | MERFISH | usable | MERFISH hypothalamus expression/spatial files are present; SDMBench processed h5ad also exists. |
| MB | Mouse Brain | MERFISH | unverified_archive | Old Hu download has data.zip/scripts.zip for 33-slice MERFISH mouse brain; not canonicalized yet. |

## Hu2024 ARI Coverage

Parsed BenchmarkST reproducibility files produce 35 dataset-level ARI targets across 7 dataset groups:

| Dataset group | Number of rows |
|---|---:|
| DLPFC | 12 |
| HBCA1 | 3 |
| HER2BT | 8 |
| MB2SA&P | 2 |
| MHypo | 6 |
| MPFC | 3 |
| MVC | 1 |

Files:

- `docs/validation_audits/hu2024_ari_leaderboard.csv`
- `docs/validation_audits/hu2024_ari_replicates.csv`
- `docs/validation_audits/hu2024_ari_summary.csv`
- `docs/validation_audits/hu2024_dataset_status.csv`

## iSTBench Status

iSTBench local data and result assets are present:

- Paper and supplementary files: `docs/papers/benchmark/iSTBench_GenomeBiology2025/`
- Downloaded data: `data/datasets/新论文和新的数据集/iSTBench Data/`
- Code and official analysis CSV: `data/datasets/新论文和新的数据集/iSTBench代码/iSTBench-main/`

Current retained audit file:

- `docs/validation_audits/ISTBENCH_AUDIT_20260531.md`

The historical generated iSTBench target-matrix artifacts are not retained in
the current docs tree. Keep this as audit context only; current decision-grade
status is summarized by `docs/CURRENT_PROJECT_STATUS.md` and
`docs/CORE8_FUNCTION_STATUS_MATRIX.md`.

## NAR2025 Status

Local files:

- `docs/papers/benchmark/NAR2025_spatial_domain_supplementary/NAR2025_spatial_domain_benchmark.pdf`
- `docs/papers/benchmark/NAR2025_spatial_domain_supplementary/gkaf303_supplemental_files.zip`
- `docs/papers/benchmark/supplementary/NAR2025_SI/Supplementary Tables.xlsx`
- `docs/papers/benchmark/supplementary/NAR2025_SI/Supplementary Figures.pdf`

Known metric families:

- spatial domain：`ARI, NMI, AMI, SC`
- SVG-related：`MoranI, GearyC, Agreement, AUPR, sensitivity, specificity, precision`
- scalability：`time, memory`

Current limitation:

- These values have not yet been normalized into a retained current target
  matrix artifact.

## Removed Validation Line

`MENDER / Nature Communications 2024` is removed as an independent validation paper because the complete strict target matrix behind the main multi-slice benchmark was not found in a machine-readable source-data form. Any remaining MENDER code or method name should be interpreted only as method support, not as a retained validation paper.
