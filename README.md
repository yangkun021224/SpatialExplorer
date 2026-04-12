# Tissue-Aware Spatial Agent

An autonomous analysis agent for spatial transcriptomics that integrates
H&E tissue morphology understanding with multi-scale spatial analysis.

Built on [CellVoyager](https://github.com/zou-group/CellVoyager) (vendored),
extending it with VLM-guided hypothesis generation, hierarchical spatial planning,
and Moran's I validation.

## Key Results (DLPFC)

| Metric | Full Agent | No H&E | Baseline |
|--------|:---------:|:------:|:--------:|
| Spatial validation rate | **76%** | 67% | 43% |
| Genes discovered | 54 | 108 | 118 |
| Images generated | 16 | 11 | 16 |

The tissue-aware agent discovers fewer but more spatially relevant genes — precision over recall.

## Quick Start

```bash
cd F:\Resource\SpatialExplorer_Standalone

# Configure API
cp .env.local.example .env.local
# Edit .env.local with your Anthropic API key

# Run full tissue-aware agent
$env:PYTHONPATH = "src;vendored"
python run_tissue_aware_agent.py --dataset dlpfc --model claude-sonnet-4-6

# Ablation: no H&E morphology
python run_tissue_aware_agent.py --dataset dlpfc --no-tissue-awareness

# Ablation: baseline (no H&E + flat planning)
python run_tissue_aware_agent.py --dataset dlpfc --no-tissue-awareness --flat-planning
```

## Architecture

```
VLM (H&E image) ──→ TissueMorphologyAnalyzer ──→ regions + hypothesis seeds
                                                        │
Paper context ──→ MultiScaleSpatialPlanner ──→ 4 scales (domain → characterization
                                                        │    → communication → integration)
                                                        ▼
                  HypothesisGenerator ──→ hypothesis + code
                                                        │
                  IdeaExecutor (Jupyter) ──→ execute → interpret → next step
                                                        │
                  SpatialValidator ──→ Moran's I verification
```

## Project Structure

```
SpatialExplorer_Standalone/
├── src/spatial_explorer/
│   ├── tissue_aware/               # Core innovation
│   │   ├── morphology_analyzer.py  # VLM H&E analysis
│   │   ├── region_mapper.py        # Spatial clustering + region mapping
│   │   ├── spatial_planner.py      # Multi-scale planning (4 scales)
│   │   └── spatial_validator.py    # Moran's I validation
│   ├── prompts/                    # Rewritten spatial-aware prompts
│   └── benchmark/                  # SpatialBench evaluation
├── vendored/cellvoyager/           # Patched CellVoyager
│   ├── agent.py                    # AnalysisAgentV2 + tissue-aware extensions
│   ├── hypothesis.py               # + morphology context injection
│   └── execution/legacy.py         # + _LiteLLMClientShim, JSON robustness
├── evaluation/                     # Experiment comparison scripts
├── run_tissue_aware_agent.py       # CLI entry point
├── data/datasets/                  # 4 Visium datasets (gitignored)
└── experiments/                    # Results JSON + summary
```

## Datasets

| Dataset | Tissue | Spots | Genes |
|---------|--------|------:|------:|
| dlpfc_151673 | Human DLPFC (cortical layers + WM) | 3,639 | 33,538 |
| breast_cancer | Human IDC breast cancer | 3,798 | 19,690 |
| mouse_brain_anterior | Mouse brain sagittal (anterior) | 2,903 | 16,924 |
| mouse_brain_posterior | Mouse brain sagittal (posterior) | 2,688 | 16,957 |

## API Configuration

Create `.env.local`:
```
ANTHROPIC_API_KEY=your_key_here
ANTHROPIC_BASE_URL=https://api.anthropic.com
ANTHROPIC_MODEL=claude-sonnet-4-6
```

## License

Research use only. Built on CellVoyager (Apache 2.0).
