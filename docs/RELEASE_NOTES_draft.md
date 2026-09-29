# Release notes (draft, 2026-09-28): changes since `freeze-run19-20260625`

257 commits on `trace-st-minimal-merge` since the June run19 release. Draft for review before the final freeze; the
headline numbers are final, the wording of the contribution is not.

## Evaluation: the agent against each benchmark's best published method

Five public benchmarks, each compared with its paper's best single method on the same datasets
(`docs/tier2/headline_table.md`, rules preregistered in `docs/tier2/prereg/` before any score was computed):

| Function | Metric | Agent | Paper's best | Verdict |
|---|---|---:|---:|---|
| SVG (Li & Pinello 2025, 50 datasets) | Kendall | 0.9022 | SPARK-X 0.8848 | exceeds |
| SVG | auPRC | 0.9931 | SPARK-X 0.9939 | reaches (ceiling 0.9958) |
| Cell type (STAMapper, MERFISH hypothalamus) | Accuracy | 0.8801 | STAMapper 0.863 | exceeds |
| Deconvolution (SpatialBenchmarking, 31 of 32 datasets) | JSD | 0.2888 | SpatialDWLS 0.3017 | exceeds (rule adopted post hoc) |
| Deconvolution | PCC | 0.8479 | Cell2location 0.8432 | reaches (rule adopted post hoc) |
| Spatial domains (BenchmarkST, DLPFC-12) | ARI | 0.5544 | GraphST 0.5572 | reaches (post hoc; deployed path) |
| Cell communication (Benchmarking-CCI) | pathway F1 | — | — | not comparable |

- Preregistered results only: 2 exceed, 2 reach, 2 below, 1 not comparable. Post hoc decisions are labelled, and the preregistered rows are kept beside them.
- Blind selection agrees with the paper's best method on SVG in 50 of 50 folds and on spatial domains in 3 of 3.
- Against GraphST re-run under identical conditions, the deployed spatial-domain agent is +0.013 ARI (10 of 12 slices).
  - The paper's GraphST figure is a single seed (41); ours at seed 41 averages 0.5566 over the 12 slices.

## What the agent does differently

- **Learned plans, chosen without the answers (leave-one-out)**, bundled under `src/spatial_explorer/resources/`:
  - SVG: platform-aware rank merging, e.g. SPARK-X + Spanve on Visium.
  - Deconvolution: an RCTD + SpatialDWLS ensemble.
  - Visium spatial domains: GraphST restarts at K−1, K, K+1, then consensus and `refine_label` smoothing.
    The plan's consensus is what the run hands on (it no longer re-picks a single restart by PAS).
- **Fidelity to the benchmark scripts**, each preregistered and reproducible with the old settings via environment variables:
  - SpatialDWLS (`runDWLSDeconv`), STRIDE, scGCO and nnSVG.
  - BASS (`run_BASS`).
  - GraphST (`run_GraphST`: every gene, PCA / mclust seeds 42 / 2020).
  - BANKSY on Visium (its paper's DLPFC settings).

## Robustness

- **LLM calls**: a prompt of 20,000 characters or more is streamed, and a call cut off by the gateway (HTTP 524) is retried streamed. Short calls are unchanged.
- **Memory**:
  - The audit copies of the dataset loaded after the spatial-domain step are released (they pushed D1 past the 30 GB guard).
  - The SDD ladder runs the five self-copying tool templates on the data itself instead of a 3 GB per-rung copy, and restores exactly the column state the copying version left (tested for identical results). BASS's runner releases its per-restart copy before R starts. Neither changes a result.
  - CellCharter's isolated-env worker frees each restart's copy (scvi-tools keeps every AnnData it was set up on) and reads the input per restart. On MOSTA (8,494 × 22,385, dense), where the baseline hit the 30 GB guard, the worker's peak falls to 8.4 GB. The tool, inputs, seeds and parameters are unchanged.
- **Tools in their own environments**: STAMapper's venv (anndata 0.11) could not read a None in `.uns` written by the analysis env's anndata 0.12, which failed every STAMapper member on seqFISH+. It now reads X, obs and var without `.uns` when the normal read fails.
- **BANKSY on whole-transcriptome data** (post hoc, owner's decision): above 2,000 genes the lambda-0.8 runner keeps the 2,000 most variable genes, as BANKSY's examples and our Visium configuration do (it took 16.5 GB on MOSTA's 22,385 dense genes). Of the 19 run19 datasets only MOSTA is affected; `SE_BANKSY_MAX_GENES=0` restores every gene.
- **Reports**:
  - Each DLPFC run is scored against GraphST's 12-slice mean ARI 0.557217, the headline's value (it was a rounded 0.55).
  - HER2ST F1 is scored against ConGI's ARI 0.153215 (Hu2024), and the hypothalamus cell-type runs against STAMapper's 0.863; their reports lacked them.
- **Image generation**: follows the gateway protocol (task polling; no quality field). The AI-illustrated panels can be drawn in a later pass with `scripts/generate_predicted_visuals.py`.
- **Network**: the process inherits the machine's proxy settings; the helper that removed a proxy variable is gone.
- **Tests**: 2555 pass, 35 skipped (2026-09-28 22:29).

## Still open before the final release

- A LICENSE for the project code (owner's choice). Third-party code carries its own licenses (`THIRD_PARTY_NOTICES.md`).
- README and the reproduction guide still describe run19. The environment archive predates this version; see the exact package lists in `docs/env/`.
- The full run19 baseline is done and verified (`outputs/final_19_benchmark_20260928/RUN_NOTE.md`): 19/19 rc=0, DLPFC 12/12 equal to the deployed-path replay (mean ARI 0.5544). The prediction panels are still to be drawn. MOSTA needed `SE_KERNEL_CELL_TIMEOUT_SEC=14400`: its five-tool SDD step runs 8,314 s in one kernel cell.
- Non-Visium SDD delivers the lowest-PAS column. On all four such datasets the consensus scored higher (post hoc; a preregistered test on unscored sections would be needed to change it). Owner's choice.
- The AI-illustrated panels, to be drawn once the image gateway is stable.
- CellCharter's labels vary between runs with the same seed (GPU nondeterminism). On HER2ST, 1 of 5 restarts came out identical across 3 runs; with PyTorch's deterministic mode, 5 of 5 did. Turning that mode on changes the numbers of the six datasets whose pool includes CellCharter (none is a headline row) and needs a rerun of those six. Owner's choice.
