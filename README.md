# Tissue-Aware Spatial Agent

An autonomous analysis agent for spatial transcriptomics that integrates H&E tissue morphology understanding with multi-scale spatial analysis.

## Key Innovation

Unlike existing LLM agents (e.g., CellVoyager) that only process gene expression matrices, this agent first analyzes H&E histology images using a Vision Language Model to understand tissue architecture, then uses morphological observations to guide spatially-aware hypothesis generation and analysis.

## Key Results

### DLPFC (Human Brain Cortex)

| Metric | Full Agent | No H&E (Ablation) | Baseline (≈CellVoyager) |
|--------|:---------:|:-----------------:|:----------------------:|
| Spatial validation rate | **63-76%** | 67% | 43% |
| Genes selected | 54-58 | 108 | 118 |
| Ground-truth recovery | 92% (11/12) | 92% | 100% |
| Scale completion | 100% | - | - |

### Breast Cancer (IDC)

| Metric | Full Agent | No H&E | Baseline |
|--------|:---------:|:------:|:--------:|
| Spatial validation rate | 90% | 93% | 97% |
| Genes selected | 69 | 111 | 99 |
| Scale completion | 100% | 100% | 100% |

## Quick Start

```bash
cd F:\Resource\SpatialExplorer_Standalone
$env:PYTHONPATH = "src;vendored"
python -u run_tissue_aware_agent.py --dataset dlpfc --model claude-sonnet-4-6 --max-iterations 3 --output-dir outputs/my_experiment
```

### Available Datasets
- `dlpfc` — Human dorsolateral prefrontal cortex (Maynard et al. 2021)
- `breast_cancer` — Human invasive ductal carcinoma (10x Genomics)
- `mouse_brain_anterior` — Mouse brain sagittal section (10x Genomics)

### Ablation Experiments
```bash
# No H&E (disable tissue morphology guidance)
python -u run_tissue_aware_agent.py --dataset dlpfc --no-tissue-awareness --output-dir outputs/no_he

# Baseline (≈CellVoyager, flat planning + no H&E)
python -u run_tissue_aware_agent.py --dataset dlpfc --no-tissue-awareness --flat-planning --output-dir outputs/baseline
```

## Architecture

```
Phase 0: VLM analyzes H&E → tissue regions + hypothesis seeds
    ↓
Phase 1: Multi-scale planner generates 4-layer analysis plan
    ↓
Phase 2: For each scale:
    LLM generates hypothesis → writes code → Jupyter executes → VLM interprets → next step
    ↓
Phase 3: Spatial validation (Moran's I + region consistency check)
```

## Evaluation

```bash
# Quantitative comparison across experiments
python evaluation/compare_experiments.py

# Moran's I spatial validation
python evaluation/validate_findings.py

# Closed-loop evaluation vs Maynard 2021
python evaluation/closed_loop_eval.py
```

## Project Structure

```
src/spatial_explorer/tissue_aware/    Core tissue-aware module
vendored/cellvoyager/                 Modified CellVoyager agent
evaluation/                           Evaluation framework
run_tissue_aware_agent.py             CLI entry point
data/datasets/                        Visium datasets
outputs/                              Experiment results
experiments/                          Analysis results & reports
```

## Citation

If you use this work, please cite:
- This project (paper in preparation)
- CellVoyager: Alber et al., Nature Methods 2026
- spatialLIBD: Maynard et al., Nature Neuroscience 2021
