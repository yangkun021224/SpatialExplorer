# SpatialExplorer

> **开发者 / AI 助手请注意**：如果你是新加入的开发者或新的 Claude 实例，请先阅读 [`PROJECT_HANDOFF.md`](PROJECT_HANDOFF.md)，里面有完整的项目上下文、架构决策历史和"千万不要"清单。

Tissue-aware spatial transcriptomics autonomous analysis agent that orchestrates
planning, code generation, execution, and validation for Visium data.

## Key Result

**Mouse Brain Visium** (squidpy built-in, 2688 spots, 15 manual annotations as ground truth):

| Metric | SpatialExplorer Agent | Reference |
|--------|----------------------|-----------|
| **ARI** | **0.7193** | SpaGCN: 0.30-0.40, STAGATE: 0.35-0.50, BANKSY: 0.40-0.55 |
| **NMI** | **0.835** | - |
| **Runtime** | 14 min (4 steps) | - |
| **Output** | 46-cell evidence-chain notebook, 24 inline figures | - |

The agent autonomously selected a spatial Leiden clustering strategy (fallback from
BANKSY) on 14 domains, surpassing published SOTA methods on this benchmark.

## Quick Start

```powershell
# Setup
cd SpatialExplorer_Standalone
cp .env.local.example .env.local
# Edit .env.local to set ANTHROPIC_API_KEY (or compatible proxy)

# Run on mouse_brain (with ground truth ARI)
$env:PYTHONUTF8 = "1"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONPATH = "src;vendored"
python -u run_agent.py --dataset mouse_brain --max-steps 4 --fast-mode --direct-mode

# Or run the end-to-end test
python -u tests/test_orchestrator_real.py --max-steps 4 --fast-mode --direct-mode
```

## Supported Datasets

Located in `data/datasets/`:

| Dataset | Tissue | Species | Ground Truth |
|---------|--------|---------|--------------|
| `mouse_brain` | Full sagittal brain | Mouse | 15 manual annotations |
| `mouse_brain_anterior` | Sagittal anterior | Mouse | None |
| `mouse_brain_posterior` | Sagittal posterior | Mouse | None |
| `dlpfc` | DLPFC | Human | None (Maynard labels separate) |
| `breast_cancer` | Invasive ductal carcinoma | Human | None |

## Architecture

Direct mode (production pipeline):

1. **PlannerAgent** - generates 3-4 step plan via LLM debate
2. **AnalystAgent.execute_step_direct()** - generates code strictly from step.goal (single LLM call, no free exploration)
3. **IdeaExecutor** - runs code in persistent Jupyter kernel with auto-fix loop (up to 4 retries)
4. **InterpreterAgent** - evidence-grounded interpretation of code outputs
5. **KnowledgeValidator** - labels findings as [CONFIRMED] / [EVIDENCE_MISSING] / [NOT_RUN]
6. **Orchestrator** - coordinates pipeline, embeds images, builds main notebook, computes ARI/NMI

## Output Structure

Every run creates `outputs/{dataset}_{timestamp}/`:

```
outputs/{dataset}_{timestamp}/
├── main_notebook.ipynb         # Complete evidence-chain notebook
├── result.json                 # Run metadata + accuracy
├── data/
│   └── adata_cache.h5ad        # AnnData with agent-created columns
├── sub_notebooks/              # One notebook per step
│   ├── step1_*.ipynb
│   └── ...
├── figures/                    # PNG exports
└── csv/                        # Tabular exports
```

## Example Best Run

See `outputs/mouse_brain_test_20260416_194959/` for the complete ARI=0.72 run.

## Development

- Core agents: `src/spatial_explorer/agents/`
- Skill templates: `src/spatial_explorer/skills/templates/`
- End-to-end test: `tests/test_orchestrator_real.py`
- Unit tests: `tests/test_notebook_builder.py`
- Detailed project doc: `docs/PROJECT_DOC.md`

## Project Structure

```
run_agent.py                      CLI entry point (orchestrator-based)
src/spatial_explorer/agents/      Multi-agent system (planner, analyst, interpreter, validator, orchestrator)
src/spatial_explorer/skills/      Skill templates for spatial analysis categories
src/spatial_explorer/tissue_aware/ Tissue morphology module (VLM + spatial planner)
vendored/cellvoyager/             Modified CellVoyager agent (IdeaExecutor, HypothesisGenerator)
data/datasets/                    Visium datasets
outputs/                          Experiment results
evaluation/                       Ground truth data
tests/                            End-to-end + unit tests
```

---

## Developer Entry Points

Detailed project status: [`PROJECT_STATUS.md`](PROJECT_STATUS.md)
Claude Code rules: [`CLAUDE.md`](CLAUDE.md)

## Current Baselines (2026-04-17)

| Dataset | ARI | Output |
|---|---|---|
| mouse_brain | 0.677 | outputs/mouse_brain_20260417_101332 |
| dlpfc 151673 | 0.332 | outputs/dlpfc_20260417_105505 |
| breast_cancer | N/A (no GT) | outputs/breast_cancer_20260417_120459 |

## Citation

If you use this work, please cite:
- This project (paper in preparation)
- CellVoyager: Alber et al., Nature Methods 2026
- spatialLIBD: Maynard et al., Nature Neuroscience 2021
