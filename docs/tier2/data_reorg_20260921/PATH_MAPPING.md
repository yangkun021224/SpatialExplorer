# 路径映射表（2026-09-21 整理）

**用途**：等数据集与基线确认完毕、开始改代码接口时，按本表逐条替换。
**当前状态**：目录已按新结构就位，**代码尚未改**，所有旧路径均已失效。

## 一、data/ 映射

| 旧路径 | 新路径 |
|---|---|
| `data/datasets/SDD/SDMBench/` | `data/benchmarks/sdmbench/` |
| `data/datasets/SDD/BenchmarkST/` | `data/benchmarks/benchmarkst/` |
| `data/datasets/SDD/NAR2025_Benchmark/` | `data/benchmarks/nar2025/` |
| `data/datasets/SDD/iSTBench/` | `data/benchmarks/istbench/` |
| `data/datasets/SDD/_candidate_2026/canzar_explanatory_benchmark/` | `data/benchmarks/canzar2026/` |
| `data/datasets/Cell_Communication/` | `data/functions/cci/` |
| `data/datasets/Cell_Type_Annotation/` | `data/functions/celltype/` |
| `data/datasets/Deconvolution/` | `data/functions/deconv/` |
| `data/datasets/GRN/` | `data/functions/grn/` |
| `data/datasets/Pathway/` | `data/functions/pathway/` |
| `data/datasets/QC/` | `data/functions/qc/` |
| `data/datasets/SVG/` | `data/functions/svg/` |
| `data/datasets/{breast_cancer,human_heart,human_lymph_node,mouse_brain_*}/` | `data/functions/sdd/<同名>/` |
| `data/datasets/targets/` | `data/targets/` |
| `data/raw_external/paper_best_tools/` | `data/references/tools/` |
| `data/derived/unpacked_benchmarks/` | **已删除**，重新解包后落到 `data/unpacked/` |

**四个基准内部统一为 5 个子目录**（canzar2026 除外，7 个文件平铺）：

| 旧 | 新 |
|---|---|
| `<基准>/<Name>/`（代码仓库） | `<基准>/code/<Name>/` |
| `<基准>/<Name>_dataset/`（数据） | `<基准>/data/<Name>_dataset/` |
| `<基准>/*.xlsx`（指标表） | `<基准>/metrics/` |
| `<基准>/*.pdf`（论文） | `<基准>/papers/` |
| `<基准>/上传1/` 及其他 | `<基准>/misc/` |

例：
`data/datasets/SDD/BenchmarkST/BenchmarkST/BenchmarkST-main/ari_results/`
→ `data/benchmarks/benchmarkst/code/BenchmarkST/BenchmarkST-main/ari_results/`

## 二、outputs/ 映射

| 旧路径 | 新路径 |
|---|---|
| `outputs/run20_trace_st_20260913/` | `outputs/runs/run20_trace_st_20260913/` |
| `outputs/run21_rest7_20260916/` | `outputs/runs/run21_rest7_20260916/` |
| `outputs/tool_dataset_matrix/` | `outputs/matrix/` |
| `outputs/blind_k_dlpfc12/` | `outputs/blind_k/dlpfc12/` |
| `outputs/blind_k_cross_platform/` | `outputs/blind_k/cross_platform/` |
| `outputs/{svg,sdd}_consensus/`、`consensus_*` | `outputs/consensus/` |
| 各探针目录与探针 json | `outputs/probes/` |
| 所有 `*.log` | `outputs/logs/` |
| `baseline_registry.csv` 等 5 个汇总文件 | 仍在 `outputs/` 根 |

## 三、已知需要改的代码点（未改）

| 文件 | 内容 |
|---|---|
| `src/spatial_explorer/sdmbench_registry.py` | `data/datasets/SDD/SDMBench/...`、`unpacked_benchmarks` 路径 |
| `src/spatial_explorer/benchmarkst_registry.py` | 4 个 `_ROOT` 常量 |
| `src/spatial_explorer/unpacked_paths.py` | `UNPACKED_ROOT` |
| `src/spatial_explorer/core5/{smoke,qc_adapters,deconvolution_adapters}.py` | 3 处默认路径 |
| `run_agent.py` | `DATASETS` 里 139 条路径 |
| `scripts/matrix_cell.py` | `--run-dir` 默认值 |
| `scripts/blind_vs_truth_k.py` | `M`、`B` 两个常量 |
| `scripts/*`（其余） | 见改接口时的全量扫描 |

## 四、删除记录（均可重建，已核验）

| 项 | 大小 | 重建方式 |
|---|---|---|
| `data/derived/unpacked_benchmarks/` | 88 G | 跑解包脚本；**32/32 源档案已核验在位** |
| outputs 的表达矩阵 CSV 导出 ×3 类 | 9.4 G | 从 `adata_cache.h5ad` 重新导出 |
| STAMapper `_temp/`、权重检查点、中间态 | 4.0 G | 重跑对应功能 |
| 垃圾（`.DS_Store`/`__MACOSX`/空目录） | — | 无需重建 |

**核验**：data 整理前后逐文件比对，消失的 1,829 组中 1,802 组来自已删缓存、211 组为垃圾、
1 组为 `datasets/README.md` 改名成 `README_datasets.md`。**无计划外丢失。**
