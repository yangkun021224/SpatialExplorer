# Baseline Connectivity Status

All 12 spatial-domain detection baselines successfully run on DLPFC 151673 (Visium, n=3639 spots, k=7).

Last verified: 2026-05-23 18:09 (Linux/WSL2, RTX 4090 / forced CPU where required).

| Tool | Env | Method | ARI | NMI | Elapsed (s) |
|---|---|---|---|---|---|
| BayesSpace | r_spatial | MCMC, Visium prior | 0.4592 | 0.5959 | 342.3 |
| CellCharter | cellcharter_env | scVI + GMM | 0.4417 | 0.5157 | 38.5 |
| DeepST | modern_pyg | GraphAuto + Augmentation | 0.5644 | 0.7013 | 425.8 |
| SEDR | modern_pyg | DGI + DEC | 0.5344 | 0.6574 | 28.1 |
| SpatialPCA | r_spatial | Spatial-aware PCA + walktrap | 0.4859 | 0.6815 | 684.8 |
| PRECAST | r_spatial | Probabilistic embedding | 0.4341 | 0.5597 | 70.8 |
| conST | legacy_pyg | DGI + DEC + contrastive | 0.3795 | 0.5775 | 271.6 |
| STAligner | modern_pyg | STAGATE + mclust | 0.3375 | 0.5361 | 464.6 |
| SpaceFlow | legacy_pyg | DGI + KMeans on emb | 0.3165 | 0.4426 | 495.8 |
| CCST | legacy_pyg | DGI on kNN + KMeans | 0.2997 | 0.4745 | 289.8 |
| Nicheformer | nicheformer_env | PCA+KMeans fallback (no HF ckpt) | 0.2005 | 0.3573 | 11.6 |
| MENDER | mender_env | unsupervised leiden + MENDER | 0.1669 | 0.3154 | 17.8 |

## Architecture

Six conda envs isolate incompatible torch/PyG/R chains:

- `cellcharter_env` (py3.12, torch 2.3+)
- `mender_env` (py3.9, CPU-only)
- `modern_pyg` (py3.10, torch 2.1 + PyG 2.4)
- `legacy_pyg` (py3.8, torch 1.11 + PyG 2.0 + cu102 → forced CPU on sm_89)
- `nicheformer_env` (py3.10, torch 2.5)
- `r_spatial` (R 4.3.3 + Bioconductor + conda gcc/gfortran)

Each tool has a Python runner in `baselines/runners/<tool>_runner.py` that:
1. Loads adata via `_dataset_loader.py` (no scanpy_helpers dependency)
2. Runs tool-specific preprocessing + training in subprocess
3. Emits a uniform `result.json` with `ari`, `nmi`, `method`, `tool_version`, `error`

For R-side tools, `r_tool_runner.py` is a Python wrapper that:
- Dumps adata to MTX + obs.tsv + var.tsv + spatial.tsv (no zellkonverter dependency)
- Calls the matching `.R` script via Rscript subprocess
- Forces R env via `R_ENVIRON_USER=/dev/null` to bypass user `~/.Renviron` pollution

## Known workarounds documented in code

- **legacy_pyg + RTX 4090 (sm_89)**: torch 1.11 cu102 wheels lack kernels for sm_86+. All three legacy_pyg runners set `CUDA_VISIBLE_DEVICES=""` at module top, before any torch import.
- **STAligner upstream bug**: `train_STAGATE` references `save_loss` in body without declaring it as a kwarg. Injected via `train_STAGATE.__globals__.setdefault("save_loss", False)`.
- **STAligner upstream bug**: `Transfer_pytorch_Data` referenced but not imported in `train_STAligner.py`. Patched inline.
- **WSL2 + STAGATE backward at epoch ~996**: forced CPU via `CUDA_VISIBLE_DEVICES=""`.
- **MENDER reindex bug**: `AnnData.concatenate(batch=...)` appends "-0" to obs_names. Strip suffix before reindex.
- **SpaceFlow segmentation crash**: leidenalg in this legacy build crashes on weighted custom graphs. Bypass with KMeans on saved embedding (z_dim=50).
- **R user lib pollution**: `~/.Renviron` may set `R_LIBS_USER=/home/indulge/R/library` (R 4.6 user lib) which loads ABI-incompatible Rcpp into our R 4.3 conda env. Always set `R_ENVIRON_USER=/dev/null` when invoking r_spatial Rscript.
- **R compiler chain**: source-package installs (RhpcBLASctl, CompQuadForm, harmony, DR.SC, PRECAST, SpatialPCA) need conda `gcc_linux-64`/`gxx_linux-64`/`gfortran_linux-64` on PATH; otherwise R picks up the `x86_64-conda-linux-gnu-cc` alias but can't actually find it.
- **zellkonverter avoidance**: `readH5AD` pulls basilisk + Miniconda, which fails offline. Use MTX/TSV bundle format instead.
