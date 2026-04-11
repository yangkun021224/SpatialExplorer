# SpatialExplorer

**Hypothesis-Driven Autonomous Spatial Transcriptomics Agent**

SpatialExplorer is an AI agent that autonomously analyzes spatial transcriptomics data. Given an `.h5ad` dataset and optional tissue context, it:

1. **Generates scientific hypotheses** about spatial gene expression patterns
2. **Writes and executes analysis code** (Moran's I, ligand-receptor, clustering, etc.)
3. **Iteratively debugs** failed code cells (3-retry mechanism)
4. **Interprets results** with domain knowledge and produces publication-ready notebooks

Built on top of [CellVoyager](https://github.com/Sanofi-Public/CellVoyager) (vendored), extending `AnalysisAgentV2` with spatial transcriptomics-specific prompts, domain knowledge, and the `SpatialToolkit` wrapper around [squidpy](https://squidpy.readthedocs.io/).

## Architecture

```
scripts/run_spatial_analysis.py    # Entry point
  └── SpatialAnalysisAgent         # src/spatial_explorer/agent.py
        ├── HypothesisGenerator    # vendored/cellvoyager/hypothesis.py
        ├── IdeaExecutor (legacy)  # vendored/cellvoyager/execution/legacy.py
        ├── LiteLLM routing        # Anthropic Claude via litellm
        └── SpatialToolkit         # src/spatial_explorer/scomni_wrapper.py (squidpy wrapper)
```

## Quick Start

```bash
# 1. Clone and setup
git clone <repo-url> && cd SpatialExplorer_Standalone
bash setup.sh

# 2. Configure API credentials
cp .env.local.example .env.local
# Edit .env.local with your Anthropic API key

# 3. Download data (place .h5ad files in data/spatial/)
# See "Data" section below

# 4. Run analysis
python scripts/run_spatial_analysis.py \
    --h5ad data/spatial/visium_lymph_node.h5ad \
    --paper data/spatial/visium_lymph_node_background.txt \
    --name lymph_node_test \
    --execution-mode legacy \
    --num-analyses 3 --max-iterations 4
```

## Project Structure

```
SpatialExplorer_Standalone/
├── src/spatial_explorer/          # Core agent code
│   ├── agent.py                   # SpatialAnalysisAgent (extends CellVoyager)
│   ├── scomni_wrapper.py          # SpatialToolkit (squidpy wrapper)
│   ├── tissue_priors.py           # Tissue-specific domain knowledge
│   ├── verification.py            # Finding verification utilities
│   ├── prompts/                   # LLM prompt templates
│   └── benchmark/                 # SpatialBench evaluation pipeline
│       ├── run_base_llm*.py       # Base LLM baseline
│       ├── run_agent_text_mode*.py # Agent text-mode evaluation
│       ├── run_finding_judge.py   # Finding-level semantic judge
│       └── extract_notebook_findings.py  # Extract findings from notebooks
├── vendored/                      # Vendored dependencies
│   ├── cellvoyager/               # CellVoyager framework (patched)
│   └── geneagent_apis/            # Gene enrichment API wrappers
├── scripts/
│   ├── run_spatial_analysis.py    # Main entry point
│   └── r3_batch_runner.sh         # Batch execution script
├── tests/                         # Test suite
├── data/
│   ├── spatial/                   # .h5ad datasets + background texts
│   └── spatialbench/              # SpatialBench GT (10 papers, 84 findings)
├── results/                       # Evaluation results and reports
├── docs/                          # Repair documentation
├── pyproject.toml                 # Package configuration
├── setup.sh                       # One-click setup
└── .env.local.example             # API config template
```

## Data

Spatial transcriptomics datasets (`.h5ad` format) are too large for git. Download and place them in `data/spatial/`:

| Dataset | Tissue | Spots | Genes | Size |
|---------|--------|------:|------:|-----:|
| visium_lymph_node.h5ad | Human lymph node | 4,035 | 19,813 | 242M |
| visium_breast_cancer.h5ad | Human breast cancer | 3,798 | 19,690 | 226M |
| visium_mouse_brain.h5ad | Mouse brain coronal | 2,903 | 16,924 | 162M |
| squidpy_visium_brain.h5ad | Mouse brain (squidpy) | 2,688 | 16,957 | 314M |
| dlpfc/dlpfc_151673.h5ad | Human DLPFC | 3,639 | 33,538 | 83M |
| dlpfc/dlpfc_151507.h5ad | Human DLPFC | 4,226 | 33,538 | 68M |

## Results

### Finding-Level Prediction (Text-Mode)

| Mode | Micro Precision | Micro Recall | Matched/84 GT |
|------|:-:|:-:|:-:|
| Base LLM (Claude Sonnet) | 0.598 | 0.378 | 32 |
| **Agent text-mode** | **0.631** | **0.417** | **35** |
| Delta | **+3.3pp** | **+3.9pp** | +3 |

### Full Execution (Code Generation + Analysis)

| Metric | Value |
|--------|-------|
| Datasets | 5 (lymph node, breast cancer, mouse brain ×2, DLPFC ×2) |
| Total notebooks | **33** (25 batch + 8 DLPFC) |
| GOOD rate | **26/33 = 79%** |
| Total visualizations | **169** images |
| Extracted findings | **130** structured biological discoveries |
| Analysis types | SVG detection, ligand-receptor, domain structure, cell cycle |

### DLPFC Closed-Loop Evaluation (vs Maynard et al. 2021)

Agent autonomously rediscovered published findings from raw Visium data:

| Coverage | GT Findings | Details |
|----------|:-----------:|---------|
| Strict match | **3/10** | MBP/MOBP white matter markers, PCP4 L5 marker, PCA gradient |
| Lenient match | **6/10** | +AQP4 spatial clustering, +broad SVGs, +layer self-enrichment |
| Not coverable | 4/10 | Require external data (snRNA-seq, GWAS, SFARI) |

## SpatialBench

SpatialBench is a benchmark of 10 spatial transcriptomics papers with 84 ground-truth biological findings. The evaluation pipeline:

1. **Base LLM**: Given paper context, predict findings (zero-shot)
2. **Agent text-mode**: Same task with domain knowledge injection (tissue priors + finding taxonomy)
3. **Finding judge**: LLM-as-judge semantic matching (precision + recall)

```bash
# Run evaluation
python -m spatial_explorer.benchmark.run_base_llm_findings
python -m spatial_explorer.benchmark.run_agent_text_mode_findings
python -m spatial_explorer.benchmark.run_finding_judge \
    --predictions results/agent_text_mode_findings_fixed.json \
    --output results/judge_agent_findings_fixed.json
```

## API Configuration

Create `.env.local` in the project root:

```bash
ANTHROPIC_AUTH_TOKEN=your_key_here
ANTHROPIC_BASE_URL=https://api.anthropic.com  # or your proxy URL
ANTHROPIC_MODEL=claude-sonnet-4-6
```

The agent uses [litellm](https://github.com/BerriAI/litellm) for LLM routing. All OpenAI client calls are intercepted and routed through the configured Anthropic endpoint.

## Development

```bash
# Install with dev dependencies
pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Run specific test
pytest tests/test_scomni_wrapper.py -v
```

## License

Research use only. Built on CellVoyager (Apache 2.0).
