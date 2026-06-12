# SpatialExplorer Next Conversation Entry

Date: 2026-06-12

This is the single first-read handoff for a new API key or a new Codex
conversation. It supersedes older ad hoc handoff files as the entry point, but
it does not delete the detailed evidence they cite. Read this file first, then
follow the explicit read order below.

## First Command For The New Conversation

Copy this command as the first user message in the new conversation:

```text
请你先完整阅读当前路径 /mnt/f/resource/spatialexplorer_standalone 下的 docs/NEXT_CONVERSATION_ENTRY_20260612.md，然后严格按照其中 Read Order 继续阅读关键文档和核心代码。你必须完全理解 SpatialExplorer 当前阶段：Core8 Agent 框架、94 行 Core8 Agent/tool matrix 与 140-tool registry 的区别、active 9 paper-aligned leaderboards、Representative5 真实结果、claim-ready 与 paper-best win 的区别、环境/数据/outputs 边界、2026-06-12 环境清理结果、Representative5 selection-error audit、以及下一阶段“每个真实数据集尽量跑该功能下全部可行工具”的 preflight/sweep 规划。不要先跑 full Active9，也不要直接启动真实 all-feasible sweep；先核查 git status、阅读 handoff、确认项目结构和文档入口干净，然后给出你对下一步 preflight/all-feasible-tool-sweep 计划的理解和执行方案。
```

The same prompt is also saved as
`docs/NEXT_CONVERSATION_START_PROMPT_20260612.txt`.

## Expected Repository State After This Handoff

This handoff is intended to leave the repository clean enough for a new API key
or new conversation. The next agent should first run:

```bash
git status --short --untracked-files=all
git diff --check
git log --oneline -6
```

Expected recent history should include the earlier grouped closeout commits and
a final handoff/cleanup commit from 2026-06-12. The important earlier commits
visible before this final handoff were:

```text
4fa4807 docs(handoff): add next conversation entrypoint
084fd00 docs(repro): record environment freeze boundaries
698f59d docs(stage): add current evidence and validation reports
616db94 feat(agent-runtime): add core8 execution and scoring framework
008a109 chore(repo): close obsolete history and git noise
```

The cleanup policy for this handoff is conservative. It removes generated
repository noise such as `.pytest_cache`, source-tree `__pycache__`, and
`.benchmarks`. It must not remove `data/`, `outputs/`, environment folders,
leaderboard evidence, or retained stage artifacts.

## Read Order

After this file, read these files in order:

1. `README.md`
2. `docs/README.md`
3. `docs/CURRENT_PROJECT_STATUS.md`
4. `docs/STAGE_REPORT_20260612_REPRESENTATIVE5_CLOSEOUT.md`
5. `docs/REPRESENTATIVE5_SELECTION_ERROR_AUDIT_20260612.md`
6. `docs/NEXT_STAGE_AGENT_SELECTION_OPTIMIZATION_PLAN_20260612.md`
7. `docs/leaderboard10_20260609/README.md`
8. `docs/leaderboard10_20260609/AGENT_RUNTIME_ACTIVE9_STATUS_REPORT.md`
9. `docs/leaderboard10_20260609/AGENT_RUNTIME_LEADERBOARD9_DATASET_METRIC_AUDIT.md`
10. `docs/AGENT_TOOL_GAP_MATRIX_20260606.md`
11. `docs/ENVIRONMENT_AND_REPRODUCING.md`
12. `docs/environment_freeze/core8_minimal_repro_20260608/README.md`
13. `docs/environment_freeze/core8_minimal_repro_20260608/ENVIRONMENT_REPRODUCTION.md`
14. `docs/environment_freeze/core8_minimal_repro_20260608/BUILD_TIME_EXTERNAL_ASSETS.md`
15. `docs/ENVIRONMENT_CLEANUP_20260612.md`

Do not treat files under `docs/archive/` as current status unless a current
document explicitly references them for provenance.

## Project Goal

SpatialExplorer is an Agent framework for spatial-transcriptomics workflows.
The intended final system should:

- inspect a user-provided spatial transcriptomics dataset;
- infer dataset modality, format, task suitability, and available metadata;
- route the dataset through a scientific multi-function workflow;
- let the Agent choose appropriate tools rather than hard-coding a single tool;
- execute selected tools through controlled adapters and runners;
- score outputs when ground truth or paper targets are available;
- produce a claim-bounded analysis report with evidence, uncertainty, and
  reproducibility details;
- later add report visualization and image-generation assistance only after the
  scientific workflow is reliable.

The current stage is not the final product. The current stage focuses on
whether the Agent framework, tool routing, scoring, and claim gates are
scientifically reliable enough before running larger paper-aligned experiments.

## Current Stage In One Sentence

SpatialExplorer is in Core8 Agent/runtime integration plus five-function
paper-aligned representative validation. The framework can run and score a
real Representative5 batch, but the scientific performance is not yet strong
enough to claim paper-best superiority.

## Functions And Evaluation Scope

The Core8 function set is:

1. quality control
2. spatial domain detection
3. spatial variable genes
4. cell type annotation
5. deconvolution
6. cell communication
7. pathway enrichment
8. gene regulatory network

The current paper-ranking evaluation scope is only five functions:

1. spatial domain detection
2. spatial variable genes
3. cell type annotation
4. deconvolution
5. cell communication

QC, Pathway, and GRN are tracked for route coverage and evidence boundaries in
this stage. They are not part of the current paper-ranking comparison unless
the user explicitly changes the scope.

## Tool Matrix Status

The current Agent/tool matrix is:

```text
functions=8
tool_rows=94
agent_connected=82
metric_evidence=74
proxy_or_fallback_rows=5
needs_agent_route=0
blocked_or_environment_only=8
```

The current full install/connectivity smoke is:

```text
tools_tested=140
pass=136
fail=0
skip=4
```

The four skipped rows are network/geoblock checks, not local install failures.

The old `docs/tool_strategy/TOOL_TAXONOMY_139.md` document has been removed.
Current registry-level references are the 140-tool `tools.json`, regenerated
`baselines/docs/TOOL_ENV_MATRIX.md`, and regenerated
`docs/tool_strategy/tool_capability_matrix.csv`.

Latest environment cleanup record:

```text
docs/ENVIRONMENT_CLEANUP_20260612.md
```

Current per-tool source of truth:

- readable: `docs/AGENT_TOOL_GAP_MATRIX_20260606.md`
- machine-readable: `docs/agent_tool_gap_matrix_20260606.v1.json`

Older function-level Core8 matrix files are retained only as bridge evidence:

- `docs/CORE8_FUNCTION_STATUS_MATRIX.md`
- `docs/core8_function_status_matrix.v1.json`

## Active Leaderboard Scope

The selected paper-ranking package is under:

```text
docs/leaderboard10_20260609/
```

The directory name is historical. The active scope is 9 leaderboards, not 10.
`deconv_merfish_figure3b` was excluded by user decision because paper-exact
spot-level MERFISH composition truth was not verified.

Current active audit:

```text
docs/leaderboard10_20260609/AGENT_RUNTIME_LEADERBOARD9_DATASET_METRIC_AUDIT.md
docs/leaderboard10_20260609/agent_runtime_leaderboard9_dataset_metric_audit.v1.json
```

Audit status:

```text
active_leaderboards=9
target_rows_total=191
audit_status=passed
error_counts={}
```

The full active9 batch has not been launched after this closeout.

## Representative5 Result

Representative5 means one real representative dataset per paper-ranking
function, with top-4 candidate tools and post-run arbitration.

Latest gate:

```text
outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/postrun_gatefix_20260612_svg_truth_kendall_rearbitrated/agent_runtime_postrun_claim_gate.v1.json
```

Latest paper target gap report:

```text
outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/postrun_gatefix_20260612_svg_truth_kendall_rearbitrated/representative_top4_paper_target_gap_report.v1.json
```

Latest selection error audit:

```text
docs/REPRESENTATIVE5_SELECTION_ERROR_AUDIT_20260612.md
docs/representative5_selection_error_audit.v1.json
```

Summary:

```text
representative_claim_ready=5/5
paper_targets_beaten=5/16
top1_metric_best_hit=1/5
topN_metric_best_coverage=5/5
candidate_count=20
ranked_candidates=18
blocked_candidates=2
full_active9_run_started=false
```

Per-function representative results:

| function | leaderboard | selected claim-ready tool | selected metrics | paper targets beaten |
|---|---|---|---|---:|
| SDD | `sdd_dlpfc_12_slices_crossbenchmark` | `graphst` | ARI=0.525692, NMI=0.659742, PAS=0.013976, CHAOS=0.058697 | 3/8 |
| SVG | `svg_01_10x_visium_mouse_brain` | `nnsvg` | Kendall=0.782379, auPRC=0.997953 | 0/2 |
| Cell Type | `celltype_merfish_hypothalamic` | `singler` | accuracy=0.843661, median_accuracy=0.849481 | 0/1 |
| Deconvolution | `deconv_seqfish_figure3a` | `rctd` | JSD=0.082980, RMSE=0.122832 | 1/2 |
| CCI | `cci_mosta_s37b_detail` | `spacci` | precision=0.338983, recall=0.606061, f1=0.434783 | 1/3 |

Critical interpretation:

- `5/5 claim-ready` means artifacts, scorer inputs, post-run gates, and
  selected representative claims are valid.
- It does not mean the Agent beats the best paper baseline.
- Current scientific performance remains weak: only `5/16` collected paper
  target rows are beaten.
- Top-N coverage is good: top-4 contains the metric-best candidate in all 5
  representative tasks.
- First-choice ranking is weak: top1 hits the metric-best candidate in only 1
  of 5 tasks.
- Selection-error audit result: `selection_priority_error=4`,
  `metric_tradeoff_error=3`, `resource_or_runtime_block=1`, and
  `tool_capability_limit=5`. The current bottleneck is not candidate discovery;
  it is top1 prioritization, per-metric arbitration/configuration, and
  claim-ready tools still trailing paper-best rows.

## Claim Boundary Vocabulary

Use these distinctions consistently:

- `claim-ready`: artifacts, scorer inputs, validator output, and claim gate are
  valid for a stated narrow task.
- `paper-best win`: Agent metric beats the collected best paper target row.
- `route evidence`: tool can be invoked or bridged and writes the expected
  contract/artifact schema.
- `bounded metric evidence`: real or paper-derived small task metrics exist,
  but not necessarily full paper reproduction.
- `proxy/fallback`: useful plumbing evidence, but not a native tool pass.
- `blocked`: missing resource, missing ground truth, unsupported metric, or
  invalid scientific premise.

Never report Core8 route coverage as a global benchmark score. Never report
Representative5 `5/5 claim-ready` as a Nature Methods-level result.

## Code Architecture

Main code roots:

- `src/spatial_explorer/agent_runtime/`: active paper-aligned Agent runtime,
  planning, selection, executor, scorer dispatch, claim gates, post-run
  arbitration, active9 status, and reports.
- `src/spatial_explorer/core5/`: function-level adapters and metrics for SVG,
  SDD-related contracts, Cell Type, Deconvolution, CCI, QC, Pathway, GRN, and
  result contracts.
- `src/spatial_explorer/tool_registry/`: tool registry, matching, and legacy
  selection helpers.
- `src/spatial_explorer/bridges/`: Python/R/Julia/foundation-model bridge
  helpers.
- `scripts/`: builders and runners for reports, manifests, audits, scorer
  inputs, real-run readiness, representative packaging, and tool contracts.
- `tests/`: unit and contract tests. The current final closeout test subset is
  listed below.
- `docs/leaderboard10_20260609/`: active paper-aligned leaderboard package.
- `docs/environment_freeze/`: environment reproduction and resource-boundary
  documentation.
- `baselines/`: baseline protocol/runners and source assets. Environment
  folders and logs are intentionally not part of git.

Important runtime modules:

- `agent_runtime.selection_policy`: static/hybrid candidate priors and runtime
  capability handling. This is the main next-stage optimization target because
  top1 selection is weak.
- `agent_runtime.executor`: controlled execution path. It requires explicit
  confirmation and passing preflight/dependency gates; it blocks unsafe command
  paths and can postprocess outputs through scorers.
- `agent_runtime.scorer_dispatch`: scoring dispatch for SVG, SDD, Cell Type,
  Deconvolution, and CCI. It writes metric payloads and claim-gate fields.
- `agent_runtime.postrun_claim_gate`: post-run claim readiness and paper target
  separation.
- `agent_runtime.paper_target_gap_report`: paper-target win/loss accounting.
- `agent_runtime.llm_ranking_overlay` and related selection-evidence builders:
  used for API/LLM-assisted ranking experiments.
- `agent_runtime.representative_selection_error_audit`: no-execution audit
  explaining Representative5 top1/topN, metric-best, paper-target, blocker,
  and claim-boundary gaps.

## Pipeline Logic

The intended Agent workflow is:

1. Intake a dataset and infer modality, organism, technology, spatial layout,
   expression matrix shape, metadata columns, labels, and available ground
   truth.
2. Decide which Core8 functions are applicable.
3. For each function, build a candidate tool set from the registry and runtime
   capabilities.
4. Rank tools using static priors plus dataset-sensitive and evidence-sensitive
   policy. The next stage should improve this step.
5. Select top-N candidates, usually top4 for representative paper tasks.
6. Build an execution manifest with exact runner script, inputs, outputs,
   expected artifacts, scorer inputs, and metric targets.
7. Run through the controlled executor only after explicit confirmation and
   passing preflight/dependency gates.
8. Validate artifacts with schema-specific validators.
9. Score outputs using function-specific scorer dispatch when valid truth or
   paper targets exist.
10. Apply post-run claim gate, keeping claim-ready separate from paper-best
    wins.
11. Arbitrate candidate results and write a report with evidence, uncertainty,
    blockers, and next actions.

## Environment And Data Boundaries

Do not treat local data and outputs as portable environment content.

Portable source/reproducibility docs:

- `docs/ENVIRONMENT_AND_REPRODUCING.md`
- `docs/environment_freeze/README.md`
- `docs/environment_freeze/core8_minimal_repro_20260608/README.md`
- `docs/environment_freeze/core8_minimal_repro_20260608/ENVIRONMENT_REPRODUCTION.md`
- `docs/environment_freeze/core8_minimal_repro_20260608/BUILD_TIME_EXTERNAL_ASSETS.md`

Protected local directories:

- `data/datasets/`: local benchmark datasets and downloaded resources.
- `data/derived/`: derived local truth/metric/evidence files.
- `outputs/`: retained run outputs and claim-gate evidence.
- `.venv/`, `.venvs/`, external conda/venv environments.
- `docker/core5/vendor/` and other local vendor/cache payloads.

These are not meant to be committed as portable source. If a tool needs a large
external resource, document the resource, link, expected path, and size in the
environment/resource docs rather than embedding the payload.

The user previously defined external resource threshold guidance: large build
or runtime resources should be documented separately; the final practical
threshold used in docs is around hundreds of MB, with 300 MB as a minimum
meaningful large-resource floor.

## Current Scientific Weak Points

The next conversation must not confuse route completeness with scientific
superiority. Current weaknesses:

- Top1 tool selection is poor: only 1/5 representative tasks selected the
  metric-best candidate first.
- SVG representative misses both collected paper-best targets despite being
  claim-ready.
- Cell Type representative SingleR is strong but still below collected STAMapper
  paper target.
- Deconvolution RCTD beats RMSE but misses JSD.
- CCI SpaCCI is claim-ready but below paper F1/Recall, while another top4
  candidate can be metric-best for Precision.
- The completed selection-error audit shows top4 coverage is already `5/5`;
  therefore the next optimization should improve ranking/configuration and
  blocked-tool handling rather than simply adding more candidates.
- Some tools remain bounded-route or retained-prediction evidence only, not
  current original-algorithm full paper reproduction.

## Next Stage Plan

Primary goal: optimize Agent tool selection and per-function configuration
before launching the full active9 paper-aligned run.

The user's latest scientific direction before this API switch was to plan an
all-feasible-tool sweep, not to execute it immediately. The sweep means
function-matched tools with compatible runners/adapters/contracts for each real
dataset; it does not mean blindly running all 140 registry tools on every
dataset. The immediate next action should be a preflight plan that lists, for
each of the 5 representative datasets and then the remaining 4 active
leaderboards, which tools are runnable now, which are near-runnable with small
adapter/config fixes, and which are blocked by missing resources or invalid
scientific fit.

### Planned All-Feasible Sweep Scope

The sweep should be function-matched. It should not run unrelated categories
or all 140 registry entries on every dataset.

Current feasible or near-feasible pools to preflight:

| function | current candidate pool for preflight |
|---|---|
| SDD | `adept`, `banksy`, `bass`, `bayesspace`, `ccst`, `const`, `deepst`, `graphst`, `mender`, `novae`, `precast`, `sedr`, `spaceflow`, `spacel`, `spagcn`, `spatialmgcn`, `spatialpca`, `stagate`, `stlearn`; `nicheformer` only after checkpoint and gene-ID prerequisites; `bayestme` is not native SDD |
| SVG | `moran_i`, `nnsvg`, `scgco`, `spanve`, `spark`, `sparkx`, `spatialde`, `somde` |
| Cell Type | `celldex`, `celltypist`, `celltrek`, `rctd`, `scanpy`, `scanvi`, `sctype`, `seurat`, `singler`, `spatialanno`, `stamapper`, `tangram` |
| Deconvolution | `tangram`, `rctd`, `spotlight`, `card`, `spatialdwls`, `spatialdecon`, `destvi`, `cell2location`, `stdeconvolve`, `spicemix`, `stereoscope`, `stride`, `nmfreg`, `dstg`, `berglund`, `sd2` |
| CCI | `cellchat`, `cellnest`, `cellphonedb`, `commot`, `commot_lr_coexpression`, `commot_native_spatial_communication`, `spacci`, `spatialdm`; registry rows `instant`, `liana`, and `nichenetr` need CCI contract adapters before they are runnable in this sweep |

Important runner files for the preflight:

- `scripts/run_agent_function_sdd_contract.py`
- `scripts/run_agent_function_svg_contract.py`
- `scripts/run_agent_function_cell_type_contract.py`
- `scripts/run_agent_function_deconvolution_contract.py`
- `scripts/run_agent_function_cci_contract.py`
- `scripts/run_agent_runtime_executor.py`
- `src/spatial_explorer/agent_runtime/execution_manifest.py`

Recommended short-term steps:

1. Use the completed no-execution selection error audit from Representative5
   as the optimization baseline. It identifies 4 selection-priority errors,
   3 metric-tradeoff errors, 1 runtime/resource blocker group, and 5
   claim-ready-but-below-paper capability/configuration gaps.
2. Improve `agent_runtime.selection_policy` and related hybrid policy builders
   to account for dataset technology, organism, available labels, metric type,
   required output schema, and known tool-resource constraints.
3. Add explicit per-function configuration profiles:
   - SDD: multi-slice handling, number of domains, spatial coordinates,
     subjob aggregation, CHAOS/PAS support.
   - SVG: simulated truth vs method-output truth, gene-scope alignment, score
     direction, Kendall/auPRC support.
   - Cell Type: reference availability, label granularity, organism, marker vs
     reference-transfer semantics.
   - Deconvolution: reference availability, topic vs named cell-type outputs,
     row alignment, coordinate alignment, composition normalization.
   - CCI: ligand-receptor database, cell-type labels, multi-slice handling,
     alias normalization, F1/Precision/Recall target semantics.
4. Rerun Representative5 top4 only after the framework changes. Use real API/LLM
   selection evidence if the user asks for LLM-driven selection.
5. Compare claim-ready and paper-target wins again. Do not run full active9
   until the user confirms and the representative quality is acceptable.
6. For the all-feasible sweep, start with a dry-run/preflight artifact only:
   one table per active dataset with candidate tools, runner script,
   input requirements, expected outputs, scorer availability, resource blockers,
   and safe parallelism. Ask for confirmation before launching expensive real
   runs.

Medium-term steps:

1. After the all-feasible preflight is reviewed, run the 5 representative
   real datasets across all feasible function-matched tools with controlled
   parallelism and strict claim gates.
2. Use the results to improve selector/configuration policy without leaking
   paper target answers into the candidate selection prompt.
3. After improved Representative5, run the remaining active9 datasets with the
   same frozen selection/scoring policy.
4. Produce one report per leaderboard and one aggregate paper-target gap report.
5. Only after the 9-leaderboard analysis is stable, consider broader unseen
   dataset workflow demonstrations and visualization/reporting agents.

Long-term goal:

1. Build the complete Core8 spatial transcriptomics analysis workflow for
   user-provided datasets.
2. Add visual prediction/report generation only after the scientific workflow
   is reliable and claim boundaries are enforced.

## What Not To Do Next

- Do not run full active9 as the first action in the new conversation.
- Do not directly launch the all-feasible real sweep before producing and
  reviewing its preflight plan.
- Do not re-add MERFISH Figure 3B unless paper-exact spot-level composition
  truth is validated.
- Do not claim Nature Methods readiness from Representative5.
- Do not delete `data/`, `outputs/`, `docs/leaderboard10_20260609/`,
  `docs/environment_freeze/`, or retained evidence roots.
- Do not use `git reset --hard`, `git checkout --`, or blanket `git clean`.
- Do not commit API keys or secrets. The only acceptable key-like hit in scans
  should be placeholder text in `.env.local.example`.
- Do not treat proxy/fallback rows as real Agent-connected native tools.
- Do not confuse old `leaderboard10` directory naming with current 9-scope.

## Verification Commands

Before claiming a new stage is complete, run a fresh verification set. Current
lightweight core gate:

```bash
PYTHONPATH=src /home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_agent_runtime_active9_status_report.py \
  tests/test_agent_runtime_real_run_readiness_handoff.py \
  tests/test_core5_result_contract.py \
  tests/test_agent_runtime_selection_policy.py \
  tests/test_agent_runtime_executor.py \
  tests/test_agent_runtime_scorer_dispatch.py \
  tests/test_baseline_unified_dispatcher.py \
  tests/test_llm_utils.py -q
```

The latest closeout run passed:

```text
96 passed, 7 warnings
```

Also run:

```bash
git status --short --untracked-files=all
git diff --check
```

Run a local secret scan that excludes `.git/`, `data/`, `outputs/`, virtual
environments, baseline environments, and Docker vendor payloads. The expected
benign hit is the placeholder token line in `.env.local.example`; real API keys
must not be committed or copied into docs.

## Final Current Instruction To The Next Agent

Start by verifying that the repository is still clean. Read this handoff and
the read-order documents. Then continue with Agent selection/configuration
optimization and all-feasible-tool-sweep preflight planning, using
Representative5 as the feedback loop. Do not launch full active9 or an
expensive real all-feasible sweep until the user explicitly approves it after
reviewing the preflight plan.
