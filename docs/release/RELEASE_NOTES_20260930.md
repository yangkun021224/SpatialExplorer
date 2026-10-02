# Release notes: `freeze-release-20260930-p1`, changes since `freeze-run19-20260625`

Drafted on 2026-09-28, 257 commits after the June run19 release. The release was frozen on 2026-09-30
(`freeze-release-20260930`) and patched to `-p1` on 2026-10-01; its archives are listed in `RELEASE_20260930.md`. The
headline numbers are final; the wording of the contribution is still a draft.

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
  - Every other platform: the step's consensus is delivered too, no longer the lowest-PAS column (prereg `sdd_nonvisium_delivery_20260929`: on 8 BenchmarkST sections never scored before, mean ARI +0.061, 5 wins, 1 loss, 2 ties; adopted by its preregistered criteria).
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
- **Reproducibility**: CellCharter's isolated-env worker runs under the same determinism settings as the in-kernel tools (they never reached its process). Same seed and input now give identical labels: 5 of 5 restarts across 3 runs, from 1 of 5.
- **Time limits**: the spatial-domain step's kernel cell gets twice its pool's projected cost, never less than the executor's 7,200 s. A verified template that still times out fails as a timeout; it is no longer handed to the LLM to rewrite into a fallback, as happened on MOSTA.
- **Tools in their own environments**: STAMapper's venv (anndata 0.11) could not read a None in `.uns` written by the analysis env's anndata 0.12, which failed every STAMapper member on seqFISH+. It now reads X, obs and var without `.uns` when the normal read fails.
- **BANKSY on whole-transcriptome data** (post hoc, owner's decision): above 2,000 genes the lambda-0.8 runner keeps the 2,000 most variable genes, as BANKSY's examples and our Visium configuration do (it took 16.5 GB on MOSTA's 22,385 dense genes). Of the 19 run19 datasets only MOSTA is affected; `SE_BANKSY_MAX_GENES=0` restores every gene.
- **Reports**:
  - Each DLPFC run is scored against GraphST's 12-slice mean ARI 0.557217, the headline's value (it was a rounded 0.55).
  - HER2ST F1 is scored against ConGI's ARI 0.153215 (Hu2024), and the hypothalamus cell-type runs against STAMapper's 0.863; their reports lacked them.
- **Image generation**: follows the gateway protocol (task polling; no quality field). The AI-illustrated panels can be drawn in a later pass with `scripts/generate_predicted_visuals.py`.
- **Network**: the process inherits the machine's proxy settings; the helper that removed a proxy variable is gone.
- **Tests**: 2589 pass, 35 skipped at `-p1` (2026-10-01).

## Patch `-p1` (2026-10-01)

- The BASS and R tool runners (`baselines/runners/_common.py`, `r_tool_runner.py`) find conda through
  `SPATIAL_EXPLORER_CONDA_ROOT`, else `~/miniforge3`, instead of the baseline machine's path.
- `run_agent.py` sets `PYTHONNOUSERSITE=1` before any kernel or tool starts (`env_paths.isolate_user_site`), so
  packages pip-installed into `~/.local` cannot shadow an environment's own. None of the 19 final runs was affected.
- Only the code archive and the history bundle were rebuilt; the data, results and environment archives are unchanged.

## Done before the release

- The environment archives were built for this version on 2026-09-30, alongside the exact package lists in `docs/env/`.
- `trace-st-minimal-merge` was merged into `master`, now the default branch, on 2026-09-30 (owner's decision).

Done since the draft: the AI-illustrated prediction panels for all 19 runs (135 native 3840×2160 images; see the "Prediction panels" section of `outputs/final_19_benchmark_20260928/RUN_NOTE.md`). The image bridge's strict path (`SE_IMAGE_STRICT=1`) sends each image once, on its own key, and stops or records the request id on any failure. Notebooks link the panels by relative path. MIT LICENSE; a README for this release; the full run19 baseline, verified, with the six datasets affected by CellCharter determinism and the consensus rule rerun on the final code (`outputs/final_19_benchmark_20260928/RUN_NOTE.md`).
