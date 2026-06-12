# iSTBench Audit - 2026-05-31

本文审计本地 iSTBench 论文、数据、代码和指标文件是否足以替换 MENDER validation 线。

## Verdict

iSTBench 可以替换 MENDER 作为 multi-slice validation。原因：

- 本地有论文 PDF、两个 supplementary PDF、下载链接说明。
- 本地有官方代码仓库。
- 本地有 19 个数据目录，与论文 / README 声称一致。
- 官方 repo analysis CSV 是机器可读的，可直接规范化为 target matrix。

## Local Assets

论文材料：

```text
docs/papers/benchmark/iSTBench_GenomeBiology2025/iSTBench.pdf
docs/papers/benchmark/iSTBench_GenomeBiology2025/Additional file 1 Supplementary Notes Notes S1–S5 and Table S1.pdf
docs/papers/benchmark/iSTBench_GenomeBiology2025/Additional file 2 Supplementary Figures (Figs. S1–S26). (download PDF ).pdf
docs/papers/benchmark/iSTBench_GenomeBiology2025/iSTBench_下载链接.txt
```

数据和代码：

```text
data/datasets/新论文和新的数据集/iSTBench Data/
data/datasets/新论文和新的数据集/iSTBench代码/iSTBench-main/
```

## Dataset Inventory

Historical generated artifact, not retained in the current docs tree:

```text
iSTBench dataset inventory target-matrix CSV
```

确认：

- 19 / 19 个顶层 dataset directory 存在。
- 大多数 integration / clustering 数据集有 `sample_all_data/`、`sample_data/` 和 `IntergrationRe/Metric/`。
- `TNBC` 有 `sample_all_data/` 和 40 个 `sample_data/*.h5ad`，用于 slice representation；本地 data package 没有 `TNBC/IntergrationRe/Metric/`。
- 官方 analysis CSV 提供 TNBC representation 结果，因此 target matrix 仍然能覆盖该任务。

## Official Result CSVs

机器可读结果来自：

```text
Analysis/Integration_and_clustering/result/intergration_re_all.csv
Analysis/Spatial_alignment/result/Alignment_re.csv
Analysis/Spatial_alignment/result/Alignment_sd.csv
Analysis/Slices_representation/result/representation_re.csv
Analysis/Slices_representation/result/representation_re_kmeans.csv
```

These files were historically normalized into a target-matrix CSV, but that
generated artifact is not retained in the current docs tree:

```text
iSTBench target matrix CSV
```

## Metrics Confirmed

| Task | Metrics |
|---|---|
| multi-slice integration | `dASW, dLISI, ILL, bASW, iLISI, GC` |
| spatial clustering | `ARI, NMI, CHAOS, PAS` |
| spatial alignment | `Accuracy, Ratio` |
| slice representation | `ARI, NMI`, plus `Mean / SD / CV` across domain count settings |
| scalability | `time, memory` |

## Remaining Work

1. Add iSTBench dataset registry entries and loader support in code.
2. Decide which iSTBench tasks enter the first experiment wave. Recommended first wave: integration + clustering on 18 datasets.
3. Keep iSTBench reporting separate from SDMBench and Hu2024; do not mix into one global leaderboard.
4. For formal writing, describe the evidence level as `official_repo_analysis_csv`, not `raw_source_data`.
