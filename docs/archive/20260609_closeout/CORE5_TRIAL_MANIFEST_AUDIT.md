# Core5 Trial Manifest Audit

更新时间：2026-06-03

本文件是正式运行 Core5 paper-dataset trials 之前的核对记录。当前只做资源、指标、baseline、工具可用性审计；未启动真实 benchmark 执行。

## Scope

Core5 指五个非 SDD 核心功能：

| function | first trial | current status |
|---|---|---|
| QC | `qc_dlpfc_spotsweeper_stability` | 可先做 basic QC adapter；空间感知 QC 仍需补 SpotSweeper/SpatialQC |
| SVG | `svg_simulation_aupr_kendall` | 数据和指标表齐全；需要解包模拟数据并接多环境 adapter |
| Deconvolution | `deconv_seqfish_merfish_simulated` | seqFISH+/MERFISH 数据和 source-data 表齐全；需要解包和多环境 adapter |
| Cell communication | `cci_ipmn_pathway_f1` | IPMN 小数据和 F1 指标明确；可先用已可用工具跑 |
| Pathway enrichment | `pathway_svg_to_hallmark_dlpfc` | 依赖上游 SVG/SDD 输出；可先做 known-pathway recovery 验证 |

Manifest artifacts:

- `scripts/build_core5_trial_manifest.py`
- `data/derived/core5_trials/core5_trial_manifest.json`
- `data/derived/core5_trials/core5_trial_manifest.csv`
- `docs/CORE5_TRIAL_MANIFEST.md`

Validation command:

```bash
/home/indulge/envs/spatial-explorer/bin/python scripts/build_core5_trial_manifest.py
/home/indulge/envs/spatial-explorer/bin/python -m pytest tests/test_build_core5_trial_manifest.py tests/test_core5_result_contract.py -q
```

Latest result: `11 passed`.

## Cross-Check Summary

| function | dataset evidence | metric evidence | baseline status | risk before real run |
|---|---|---|---|---|
| QC | DLPFC 151673 h5ad exists; QC clean doc says no extra benchmark dataset required | local before/after audit, spatial filtering bias, downstream ARI shift | no single multi-tool leaderboard | Do not claim paper leaderboard performance; use stability and bias only |
| SVG | simulation archives exist | Excel Table S1 Kendall, Table S2 auPRC, Table S3 runtime/memory | verified top mean auPRC/Kendall from sheet | Need unpack and map method output score polarity correctly |
| Deconvolution | seqFISH+, MERFISH, methods, evaluation zips exist | Excel Figure 3A/3B JSD/RMSE | verified key JSD/RMSE values from sheet | Need exact ground-truth extraction from archives before scoring |
| CCI | IPMN LG/HG/PDAC CSV files exist | curated `CCI_Benchmark_Metrics.xlsx`; source pathway table exists | verified IPMN Avg F1 values from sheet | Need reproduce pathway scoring rules, not just LR pair count |
| Pathway | SVG smoke ranked genes and DLPFC h5ad exist | known pathway recovery, NES/FDR/top-k overlap | PaaSc AUC reference is method-paper evidence, not direct DLPFC baseline | Treat as biological validation until a direct benchmark dataset is added |

## Per-Function Audit

### QC

Evidence paths:

- `data/datasets/QC/QC_FINAL_CLEAN.md`
- `data/derived/unpacked_benchmarks/SDMBench/001_SDMBench_10x_visium_datasets_43f813eb44/151673.h5ad`

Decision:

- Primary trial uses DLPFC 151673 because it is already configured in the SDD evidence path.
- Primary metric is `downstream_ari_shift`, direction `higher_or_stable`.
- QC does not have a clean single leaderboard comparable to SDD/SVG/deconvolution/CCI. The correct claim is stability and bias reduction, not "ranked benchmark win".

Tool split:

- Available now: `scanpy`, `scrublet`, `giotto`
- Pending/source-collected: `spotsweeper`, `spatialqc`

Audit conclusion:

- Trial is reasonable as a first contract trial.
- It must output a before/after `qc_result.v1` audit and downstream SDD stability evidence.

### SVG

Evidence paths:

- `data/datasets/SVG/SVG_Benchmarking_data/simulation_data.zip`
- `data/datasets/SVG/SVG_Benchmarking_data/02_snakemake_simulate_data.tar.gz`
- `data/datasets/SVG/13059_2025_3731_MOESM2_ESM.xlsx`
- `data/datasets/SVG/SVG_Benchmarking-main/SVG_Benchmarking-main/README.md`

Excel audit:

- `Table S1`: Kendall correlation across simulated datasets.
- `Table S2`: auPRC across simulated datasets.
- `Table S3`: memory and runtime.
- `Table S4`: SVG-to-SDD evaluation.
- `Table S5`: spatial ATAC evaluation.

Verified top mean values from local Excel:

| metric | top method | mean | min | max |
|---|---|---:|---:|---:|
| Kendall | SPARK-X | 0.8848 | 0.7042 | 0.9797 |
| Kendall | nnSVG | 0.8001 | 0.2432 | 0.9960 |
| auPRC | SPARK-X | 0.9939 | 0.9819 | 0.9986 |
| auPRC | nnSVG | 0.9863 | 0.8890 | 0.9989 |

Tool split:

- Available now: `moran_i`, `squidpy`, `spanve`, `spatialde`, `somde`, `scgco`, `nnsvg`
- Pending/source-collected: `sparkx`, `spark`, `spagcn`, `spagft`, `gpcounts`, `sepal`, `boost_gp`

Audit correction:

- Use `nnsvg`, not `nsvg`.
- Manifest candidate list is a benchmark target list; actual execution must respect `available_now_tools`.

### Deconvolution

Evidence paths:

- `data/datasets/Deconvolution/data/seqFISH+.zip`
- `data/datasets/Deconvolution/data/MERFISH.zip`
- `data/datasets/Deconvolution/data/methods.zip`
- `data/datasets/Deconvolution/data/evaluation & visualization.zip`
- `data/datasets/Deconvolution/41467_2023_37168_MOESM6_ESM.xlsx`
- `data/datasets/Deconvolution/DECONV_CLEAN_FINAL.md`

Excel audit:

- `Figure 3A`: seqFISH+ 10000 genes, JSD/RMSE.
- `Figure 3B`: MERFISH 100 um, JSD/RMSE.
- `Supp.Fig 11`: real datasets, Pearson.
- `Supp.Fig 19`: Visium datasets, Pearson.

Verified key baselines from local Excel:

| dataset/sheet | best method by primary metric | primary metric | secondary |
|---|---|---:|---:|
| Figure 3A seqFISH+ | RCTD | JSD 0.01 | RMSE 0.21 |
| Figure 3A seqFISH+ | SpatialDWLS | JSD 0.02 | RMSE 0.18 |
| Figure 3B MERFISH | STdeconvolve | JSD 0.06 | RMSE 0.12 |
| Figure 3B MERFISH | DestVI | JSD 0.17 | RMSE 0.13 |

Tool split:

- Available now: `tangram`, `card`, `spatialdwls`
- Pending/source-collected: `stereoscope`, `spotlight`, `rctd`, `cell2location`, `destvi`, `stdeconvolve`, `stride`

Audit conclusion:

- seqFISH+/MERFISH are the correct first trials because they have simulation ground truth.
- Real Visium/Slide-seq/Stereo-seq Pearson trials should be second-stage because they are marker-correlation validations, not direct GT proportion recovery.

### Cell Communication

Evidence paths:

- `data/datasets/Cell_Communication/data/IPMN_LG1_exprsn_df.csv`
- `data/datasets/Cell_Communication/data/IPMN_HG1_exprsn_df.csv`
- `data/datasets/Cell_Communication/data/IPMN_PDAC3_exprsn_df.csv`
- `data/datasets/Cell_Communication/CCI_Benchmark_Metrics.xlsx`
- `data/datasets/Cell_Communication/CCI_FINAL_CLEAN.md`
- `data/datasets/Cell_Communication/paper_information/13059_2026_4063_MOESM2_ESM.xlsx`

Verified IPMN baseline from local `CCI_Benchmark_Metrics.xlsx`:

| method | LG1 | HG1 | PDAC3 | Avg F1 |
|---|---:|---:|---:|---:|
| SpaCCI | 0.57 | 0.82 | 0.88 | 0.757 |
| CellNEST | 0.57 | 0.82 | 0.88 | 0.757 |
| COMMOT | 0.46 | 0.82 | 0.88 | 0.720 |
| CellPhoneDB_v3 | 0.43 | 0.89 | 0.82 | 0.714 |

Additional checked sheets:

- DLPFC S36B: CellPhoneDB_v3 Avg F1 0.494, SpaCCI 0.492.
- MOSTA Figure 4C: COMMOT and SpaCCI F1 0.52.
- Xenium Figure 5E: SpaTalk and SCOTIA F1 0.67.

Tool split:

- Available now: `commot`, `cellnest`, `cellphonedb`, `cellchat`, `spatialdm`
- Pending/source-collected: `spacci`, `spatalk`, `scotia`, `nichede`

Audit conclusion:

- IPMN is a good first CCI trial because files are smaller and Avg F1 targets are explicit.
- Execution must implement pathway-level precision/recall/F1 against the paper's pathway evidence table; an LR coexpression smoke is insufficient for benchmark claims.

### Pathway Enrichment

Evidence paths:

- `data/datasets/Pathway/PATHWAY_FINAL_CLEAN.md`
- `outputs/core5_smoke_20260603_docker_representative/svg/svg_result.v1.csv`
- `data/derived/unpacked_benchmarks/SDMBench/001_SDMBench_10x_visium_datasets_43f813eb44/151673.h5ad`

Metric decision:

- Primary metric is `known_pathway_recovery`, direction `higher`.
- Secondary metrics should include NES, FDR, top-k pathway overlap, and domain-pathway consistency.

Reference values:

| source | method | metric |
|---|---|---|
| PaaSc method paper | PaaSc | AUC 0.99 |
| PaaSc method paper | GSEA | AUC 0.92 |
| PaaSc method paper | GSVA | AUC 0.91 |

Tool split:

- Available now: `gseapy`, `fgsea`, `gsva`, `clusterprofiler`, `decoupler`
- Pending/source-collected: `paasc`, `aucell`

Audit conclusion:

- This is currently a validation and reporting function rather than a paper-dataset leaderboard trial.
- For Nature Methods-level evidence, later add a direct pathway benchmark dataset or use CCI/pathway evidence tables where pathway truth sets are explicit.

## Gate Before Real Tests

Before launching real Core5 trials:

1. Unpack the selected archives into stable derived paths and record checksums/manifests.
2. For each function, write a minimal adapter that emits the corresponding `*_result.v1` schema.
3. Implement metric calculators before running tools:
   - SVG: auPRC/Kendall with score polarity handling.
   - Deconvolution: JSD/RMSE against extracted GT proportions.
   - CCI: pathway precision/recall/F1 against curated pathway truth tables.
   - QC: before/after audit plus downstream SDD ARI shift.
   - Pathway: known pathway recovery with NES/FDR/top-k overlap.
4. Run small contract trials first, then expand to paper-scale batches.
5. Keep benchmark claims separated from smoke claims.

## Current Decision

Proceed next to adapter and metric-contract implementation. Do not start full real benchmark execution until the above gates are satisfied.
