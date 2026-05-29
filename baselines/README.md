# Baselines — Multi-Environment Spatial Domain Tool Pool

This directory contains everything needed to run 17 spatial-domain tools (5 from
the main agent pipeline + 12 added in 2026-05-23) as **independent baselines**
for the Nature Methods submission rebuttal.

## Why baselines?

The agent layer is on trial: reviewers will ask whether the LLM-driven
orchestration silently degrades tool output. The baselines answer that by
running every tool **directly** (no agent) with paper-default hyperparameters
on the same datasets and ground truth. The agent ARI vs baseline ARI delta is
the headline rebuttal evidence.

## The 17-tool pool

| Tool        | Env                | GPU | Notes |
|-------------|--------------------|-----|-------|
| GraphST     | spatial-explorer   | ✓   | Existing; covered in `scripts/run_baseline.py` |
| STAGATE     | spatial-explorer   | ✓   | Existing; covered in `scripts/run_baseline.py` |
| BANKSY      | spatial-explorer   | ✓   | Existing; covered in `scripts/run_baseline.py` |
| Novae       | spatial-explorer   | ✓   | Existing; covered in `scripts/run_baseline.py` |
| SpaGCN      | spatial-explorer   | ✓   | Existing |
| CCST        | legacy_pyg         | ✓   | NEW — torch 1.11 + PyG 2.0 |
| conST       | legacy_pyg         | ✓   | NEW |
| SpaceFlow   | legacy_pyg         | ✓   | NEW |
| DeepST      | modern_pyg         | ✓   | NEW — torch 2.1 + PyG 2.4 |
| STAligner   | modern_pyg         | ✓   | NEW |
| SEDR        | modern_pyg         | ✓   | NEW |
| CellCharter | cellcharter_env    | ✓   | NEW — scvi-tools py3.12 |
| MENDER      | mender_env         | ✗   | NEW — CPU-only |
| Nicheformer | nicheformer_env    | ✓   | NEW — torch ≥2.5.1 |
| BayesSpace  | r_spatial          | ✗   | NEW — R 4.3 + Bioc |
| PRECAST     | r_spatial          | ✗   | NEW |
| SpatialPCA  | r_spatial          | ✗   | NEW |

## Directory layout

```
baselines/
├── envs/           # 6 conda environment yamls (one per env above)
├── docker/         # 6 Dockerfiles + docker-compose.yml + base/
├── nextflow/       # main.nf + modules/<tool>.nf for orchestrated runs
├── runners/        # per-tool Python/R scripts (subprocess bridge JSON IPC)
├── tests/          # connectivity smoke tests for each tool
├── tools_src/      # extracted upstream source code (12 tools)
├── docs/           # design notes, troubleshooting
└── README.md       # this file
```

## Reproducibility tiers

1. **Conda envs (`envs/*.yml`)** — fastest local recreate; one command per env.
2. **Docker images (`docker/*`)** — perfectly pinned base image + system libs +
   conda env baked in; no host environment variance.
3. **Nextflow workflow (`nextflow/main.nf`)** — picks `-profile conda` or
   `-profile docker`, runs the full 17-tool sweep across N datasets, emits
   `aggregate.csv`. The same nextflow command on any reviewer's machine
   reproduces the paper numbers bit-for-bit (up to GPU non-determinism).

## Quickstart (after envs are built)

```bash
# Single tool, single dataset (subprocess bridge)
python baselines/runners/cellcharter_runner.py \
    --dataset dlpfc_151673 --seed 42 \
    --out outputs/baselines/dlpfc_151673/cellcharter/

# All 17 tools × 18 datasets (Nextflow)
cd baselines/nextflow
nextflow run main.nf -profile docker --datasets dlpfc_151673,xenium_janesick_breast_rep1 ...
```

See `docs/12工具WSL配置说明文档.md` for the upstream installation spec
this directory implements.
