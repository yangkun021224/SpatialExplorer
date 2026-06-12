# SpatialExplorer Data Paths

更新时间：2026-06-03

## Short Answer

当前项目数据主要放在仓库内：

```text
data/datasets/
data/derived/unpacked_benchmarks/
data/derived/core5_tools/
outputs/core5_smoke_20260603_phase1/
```

外部总资源备份目录是：

```text
/mnt/f/Resource/dataset/
```

但当前 `run_agent.py` 和 registry 真实读取的 SDD 代表数据，主要不是从 `/mnt/f/Resource/dataset/` 直接读，而是从本项目内的 `data/datasets/` 或 `data/derived/unpacked_benchmarks/` 读。

Windows 对应路径：

```text
F:\Resource\SpatialExplorer_Standalone\data\datasets
F:\Resource\SpatialExplorer_Standalone\data\derived\unpacked_benchmarks
F:\Resource\datasets
```

## Four Current SDD Representative Datasets

| dataset key | benchmark | actual current input path | GT column | loader |
|---|---|---|---|---|
| `sdmbench_09_151673` | SDMBench | `data/derived/unpacked_benchmarks/SDMBench/001_SDMBench_10x_visium_datasets_43f813eb44/151673.h5ad` | `Region` | direct h5ad |
| `benchmarkst_mvc` | BenchmarkST | `data/derived/unpacked_benchmarks/BenchmarkST/020_BenchmarkST_Mouse_Visual_Cortex_dataset_for_ST_studies_b448d715ae/STARmap_mouse_visual_cortex__extracted_8a70833d6d/STARmap_mouse_visual_cortex/STARmap_20180505_BY3_1k.h5ad` | `label` | direct h5ad |
| `istbench_starmap` | iSTBench | `data/datasets/SDD/iSTBench/iSTBench_dataset/Data/STARMap/sample_all_data/Slices_combind_data.h5ad` | `original_domain` | iSTBench combined h5ad |
| `benchmarkst_mhypo_0_04` | BenchmarkST | `data/derived/unpacked_benchmarks/BenchmarkST/018_BenchmarkST_Mouse_Hypothalamus_dataset_for_ST_studies_444ad7e743/mHypothalamus__extracted_b08d938410/mHypothalamus` | `original_clusters` | BenchmarkST tabular adapter |

These are the datasets used by the retained outputs:

```text
outputs/contract_direct_sdd_smoke_sdmbench_09_151673_20260602
outputs/contract_direct_sdd_smoke_benchmarkst_mvc_rerun_20260602
outputs/contract_direct_sdd_smoke_istbench_starmap_20260602
outputs/contract_direct_sdd_smoke_benchmarkst_mhypo_0_04_20260602
```

## Current Core5 Resource Pool

The current downloaded resource pool is:

```text
data/datasets/
├── SDD/                    # raw/archive SDD bucket, keep until registry sync
├── SVG/
├── Deconvolution/
├── Cell_Communication/
├── QC/
└── Pathway/
```

Audit:

```text
data/datasets/dataset_collection_manifest.csv
data/datasets/DATASET_COLLECTION_AUDIT.md
```

Derived tool-source working copies:

```text
data/derived/core5_tools/
```

Latest core5 smoke outputs:

```text
outputs/core5_smoke_20260603_phase1/
```

## Why SDD Is Both A Function And A Folder Now

`SDD` is a task/function name:

```text
spatial_domain_detection
```

Historically it was not a dataset folder. After the 2026-06-03 resource collection, `data/datasets/SDD/` is now used as a raw/archive bucket for SDD benchmark resources.

The SDD benchmark datasets come from several benchmark families:

```text
SDMBench
BenchmarkST
iSTBench
NAR2025
```

Runnable SDD inputs still mostly live under benchmark-specific derived paths such as `data/derived/unpacked_benchmarks/`; `data/datasets/SDD/` should be treated as source/archive evidence until registry paths are synchronized.

## Current Dataset Containers

Main local project containers:

```text
data/datasets/SDD/BenchmarkST/
data/datasets/SDD/iSTBench/
data/datasets/SDD/NAR2025_Benchmark/
data/datasets/SDD/SDMBench/
data/datasets/visium/
data/datasets/xenium/
data/datasets/stereo_seq/
data/derived/unpacked_benchmarks/
data/derived/core5_tools/
```

External backup/source container:

```text
/mnt/f/Resource/dataset/
```

Current code registries:

```text
src/spatial_explorer/sdmbench_registry.py
src/spatial_explorer/benchmarkst_registry.py
src/spatial_explorer/istbench_registry.py
src/spatial_explorer/mender_registry.py
run_agent.py::DATASETS
```

## How To Check A Dataset Path

Use:

```bash
PY=/home/indulge/envs/spatial-explorer/bin/python

$PY - <<'PY'
import run_agent
for key in ["sdmbench_09_151673", "benchmarkst_mvc", "istbench_starmap", "benchmarkst_mhypo_0_04"]:
    ds = run_agent.DATASETS[key]
    print("\n", key)
    for field in ["benchmark", "platform", "h5ad_path", "data_path", "combined_h5ad_path", "current_data_path", "source_archive_path", "ground_truth_col", "loader_kind"]:
        if field in ds:
            print(field, ds[field])
PY
```

## Dataset Organization Rule Going Forward

For new Nature Methods core-function datasets, use this structure:

```text
data/datasets/<benchmark_or_source_name>/
data/derived/unpacked_benchmarks/<benchmark_or_source_name>/
data/derived/benchmark_index/
```

Recommended metadata fields for every new dataset:

```text
dataset_key
benchmark/source
platform
raw source URL
local raw archive path
local runnable path
GT/reference availability
coordinate columns
image availability
function target: SDD/SVG/deconvolution/CCI/pathway/QC
metric target
loader kind
```

Do not create a generic `data/SDD/` folder. Use benchmark/source family plus registry metadata.
