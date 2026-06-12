# Core8 Agent Pipeline Blueprint

This document records the current no-execution framework for routing all 8
SpatialExplorer functions through one Agent planning flow. It is not a real
tool-run report and it is not a paper leaderboard result.

## Purpose

The pipeline blueprint turns a data profile plus optional external resources
into a deterministic Agent plan:

1. inspect dataset capabilities;
2. mark each Core8 function as `ready`, `proxy`, or `blocked`;
3. assign function dependencies in a DAG order;
4. select top-N candidate tools per function;
5. export Planner-compatible steps without running tools.

Input gating is deliberately conservative. Expression-dependent functions
require a real expression matrix before they can be `ready` or `proxy`;
spatial functions additionally require spatial coordinates, reference-based
functions require a trusted reference, CCI requires expression plus either an
LR resource or spatial-contact proxy inputs, and GRN requires expression,
enough cells/genes, and a TF list. Coordinates alone are not enough to mark
SDD, SVG, CCI, pathway, or GRN as runnable.

All 8 functions now use `agent_runtime_selection_policy.v1` for top-N tool
selection. Non-ranking functions (`quality_control`, `pathway_enrichment`,
`gene_regulatory_network`) select only Agent-connected tool IDs recorded in the
Agent Tool Gap Matrix; resource packages and proxy fallbacks such as `msigdbr`
or generic `scanpy` are not selected as standalone tools.

Selected tool records intentionally carry both names:

- `tool_id`: the policy/benchmark-facing tool name.
- `runtime_tool_id`: the Agent adapter ID that a later execution gate can pass
  to deterministic templates.

Examples:

- `pathway_enrichment`: `gseapy -> gseapy_dual`,
  `decoupler -> decoupler_ora`,
  `clusterprofiler -> clusterprofiler_gsea`.
- `gene_regulatory_network`: `pyscenic -> pyscenic_grnboost2`.

Planner preview steps export `runtime_tool_id` values in `selected_tools` and
keep the original mapping in `prompt_context`.

`ToolSelectionContract` now exposes both views as well:

- `top_tool_ids(...)` remains the policy/benchmark-facing order for reports and
  backward compatibility.
- `top_runtime_tool_ids(...)` returns executable adapter IDs and is preferred by
  Planner/Orchestrator execution-facing paths.

The contract also accepts the historical `svg_detection` report name through
the canonical Core8 function name `spatial_variable_genes`, so old selection
artifacts and the new Core8 flow resolve the same SVG candidates.

Newly generated Core function tool-selection reports also write
`runtime_tool_id` into each candidate record. Older reports without the field
remain readable because the contract fills the same mapping at parse time.

Agent runtime dry-run plans and execution manifests now carry both
`tool_id` and `runtime_tool_id` on candidate/command records. Planned command
arguments use `runtime_tool_id` for `--tool`, while `tool_id` remains the
policy-facing audit key.

The same rule now applies to SDD multi-slice adapter plans and the downstream
scoring gate:

- `agent_runtime_sdd_multislice_runner_plan.v1.json` records
  `runtime_tool_id` for every planned command and uses it for `--tool`.
- `agent_runtime_execution_manifest.v1.json` preserves the SDD runner-plan
  runtime ID and rejects an SDD runner plan whose `--tool` argument disagrees
  with `runtime_tool_id`.
- `agent_runtime_scoring_arbitration_gate.v1.json` carries `runtime_tool_id`
  into every future scoring candidate.
- `agent_runtime_consistency_audit.v1.json` fails if a planned execution
  command or scoring candidate is missing `runtime_tool_id`, or if a planned
  task's declared `candidate_count` disagrees with the actual command/scoring
  candidate list length. It also compares planned candidate signatures
  `(rank, tool_id, runtime_tool_id)` across dry-run, execution, and scoring
  layers.

The runtime package now also exposes
`arbitrate_scored_candidates(...)`, a pure post-scoring helper for the future
real-run phase. It consumes already validated metric payloads, respects
metric priority and higher/lower directions, and selects the best top-N
candidate without running tools or scoring code.

Leaderboard scoring gates keep two priority views: paper target-row IDs for
audit provenance and metric-name priority for metric JSON consumption. The
`metric_name_by_target_id` mapping bridges those views for future scored
candidate arbitration.

Scorer preflight now checks both metric output-key support and repeated-metric
direction consistency, so duplicated paper target rows cannot silently mix
`higher` and `lower` directions for the same metric in one task.

Planner category normalization preserves the canonical Core8
`quality_control` name when it is supplied explicitly. Historical natural
language aliases such as `qc`, `preprocess`, and `preprocessing` remain
compatible with the older preprocessing route and still map to the same
quality-control contract.

The exported Planner steps also include
`core8_pipeline_preview_only=true` in `prompt_context`. `Orchestrator.run()`
checks this marker and skips those steps if they are accidentally routed into
the real execution loop. A separate execution gate must remove/replace that
marker before any Core8 blueprint step can run tools.

## Current Flow

```text
DataProfile + Core8PipelineResources
  -> build_core8_pipeline_blueprint()
  -> Core8PipelineBlueprint JSON
  -> build_core8_pipeline_steps()
  -> PlannerAgent AnalysisStep list
  -> Orchestrator.preview_core8_pipeline()
  -> skipped/no-execution AnalysisReport preview
```

`scripts/build_agent_runtime_core8_pipeline_blueprint.py` can build from either
a synthetic planning profile or a saved DataProfile JSON via `--profile-json`.
The JSON path mode reads only the small profile metadata file; it does not open
`.h5ad` data, run DataScout, execute tools, or run scorers.

`run_agent.py core8-preview` is the safe CLI entrypoint for the same framework:

```bash
/home/indulge/envs/spatial-explorer/bin/python run_agent.py core8-preview \
  --out-dir outputs/agent_runtime_core8_preview_smoke_20260609 \
  --top-n 2 \
  --with-reference \
  --with-lr-resource \
  --with-pathway-gmt \
  --with-tf-list
```

This command writes:

- `agent_runtime_core8_pipeline_blueprint.v1.json`
- `agent_runtime_core8_pipeline_preview_report.v1.json`

It does not call `_main_body()`, `Orchestrator.run()`, DataScout, LLM planning,
tool runners, Docker, or scorers.

## Functions Covered

The blueprint covers all 8 canonical functions:

- `quality_control`
- `spatial_domain_detection`
- `spatial_variable_genes`
- `cell_type_annotation`
- `deconvolution`
- `pathway_enrichment`
- `cell_communication`
- `gene_regulatory_network`

## DAG Order

The default recommended order is:

```text
quality_control
  -> spatial_domain_detection
  -> spatial_variable_genes
  -> cell_type_annotation
  -> deconvolution
  -> pathway_enrichment
  -> cell_communication
  -> gene_regulatory_network
```

Blocked functions are removed from `recommended_order`; proxy functions remain
visible and carry explicit warnings.

## No-Execution Boundary

The blueprint never executes tools, scorers, Docker, workflows, or leaderboard
runs. Generated artifacts must keep:

- `executes_tools=false`
- `would_execute=false`

The current generated example is:

- `docs/agent_runtime_core8_pipeline_blueprint.v1.json`
- `docs/agent_runtime_core8_pipeline_consistency.v1.json`
- `docs/agent_runtime_core8_runtime_coverage.v1.json`

## Consistency Audit

The Core8 blueprint has a dedicated no-execution audit:

```bash
/home/indulge/envs/spatial-explorer/bin/python \
  scripts/build_agent_runtime_core8_pipeline_consistency.py
```

The audit checks that:

- the blueprint schema is `agent_runtime_core8_pipeline_blueprint.v1`;
- all 8 canonical functions are present in Core8 taxonomy order;
- `status_counts` and `recommended_order` match the function rows;
- every selected tool comes from `agent_runtime_selection_policy.v1`;
- every selected tool has a non-empty `runtime_tool_id`;
- resource/proxy-only names such as `msigdbr` are not selected as tools;
- `executes_tools`, `would_execute`, and `would_score` are never true.

Current generated audit status:

- artifact: `docs/agent_runtime_core8_pipeline_consistency.v1.json`
- status: `passed`
- functions: `8`
- status counts: `{"ready": 8}`
- issue counts: `{}`

## Runtime Coverage Audit

The Core8/runtime coverage audit makes the boundary between the 8-function
pipeline and the 5-function paper leaderboard explicit:

```bash
/home/indulge/envs/spatial-explorer/bin/python \
  scripts/build_agent_runtime_core8_runtime_coverage.py
```

Current generated audit status:

- artifact: `docs/agent_runtime_core8_runtime_coverage.v1.json`
- status: `passed`
- functions: `8`
- status counts: `{"core8_only": 3, "leaderboard10_scoring_gate": 5}`
- `leaderboard10_scoring_gate`: SDD, SVG, Cell Type, Deconvolution, CCI
- `core8_only`: QC, Pathway, GRN
- all 8 functions now have a single-function contract runner, including
  `scripts/run_agent_function_pathway_contract.py`; this does not add Pathway
  to the current 5-function paper-ranking scorer gate.

This audit is a guardrail: Core8 selection coverage for 8 functions must not be
reported as paper-scoring coverage for 8 functions. QC, Pathway, and GRN remain
outside the current `leaderboard10` paper-ranking gate unless a future explicit
benchmark scope, scorer, validators, and claim gate are added.

## Relation To Core8 Smoke

`scripts/run_core8_combined_bridge_smoke.py` now keeps
`dataset_intake_contract.v1.json` as a readiness/compatibility record, but its
`core8_plan_steps.v1.json` comes from `build_core8_pipeline_blueprint()` and
therefore uses `runtime_tool_id` values. The script replaces
`core8_pipeline_preview_only=true` with `core8_pipeline_execution_smoke=true`
only inside that explicit smoke execution path.

This prevents two divergent Core8 tool-selection routes:

- preview/framework path: no execution, guarded by `preview_only`;
- bounded smoke path: explicit execution smoke, same selected runtime tools.

## Orchestrator Bridge

`Orchestrator.preview_core8_pipeline()` is the current safe bridge from the
blueprint into the Agent layer. It returns an `AnalysisReport` with one skipped
step per ready/proxy function and does not call `AnalystAgent.execute_step()` or
`execute_step_direct()`.

Do not pass Core8 blueprint steps into `Orchestrator.run()` until a separate
execution gate is implemented. Current preview-only steps are guarded and will
be skipped by `run()` rather than executed.

Execution-facing non-preview paths now route all 8 Core8 categories through the
deterministic direct-template boundary when they appear in an Agent plan:

- `quality_control`
- `spatial_domain_detection`
- `spatial_variable_genes`
- `cell_type_annotation`
- `deconvolution`
- `pathway_enrichment`
- `cell_communication`
- `gene_regulatory_network`

This matters because Deconvolution and GRN already had verified Analyst bridge
templates, but they must be selected by Orchestrator as direct adapter work
rather than falling back to free-form CellVoyager execution.

## Relationship To Leaderboard10

`docs/leaderboard10_20260609/` remains the paper-aligned benchmark planning
area for 5 ranking functions. The Core8 blueprint is broader: it is the general
Agent pipeline entrypoint for all 8 functions. Real 10-leaderboard experiments
still require explicit user confirmation and are not triggered by this blueprint.

## Current Verification

Latest focused checks:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_agent_runtime_core8_pipeline_blueprint.py \
  tests/test_build_agent_runtime_core8_pipeline_blueprint.py \
  tests/test_dataset_intake_contract.py \
  tests/test_agent_runtime_selection_policy.py \
  tests/test_agent_runtime_taxonomy.py -q
```

Result: 17 passed.

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_orchestrator_replan.py -q
```

Result: 45 passed.

Latest combined regression:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_agent_runtime_core8_pipeline_blueprint.py \
  tests/test_agent_runtime_core8_pipeline_consistency.py \
  tests/test_build_agent_runtime_core8_pipeline_blueprint.py \
  tests/test_build_agent_runtime_core8_pipeline_consistency.py \
  tests/test_dataset_intake_contract.py \
  tests/test_agent_runtime_selection_policy.py \
  tests/test_orchestrator_replan.py \
  tests/test_run_agent_core8_preview.py -q
```

Latest run in this phase: 77 passed.

Latest builder/profile-json regression:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_agent_runtime_core8_pipeline_blueprint.py \
  tests/test_build_agent_runtime_core8_pipeline_blueprint.py \
  tests/test_dataset_intake_contract.py \
  tests/test_agent_runtime_selection_policy.py \
  tests/test_orchestrator_replan.py -q
```

Result: 64 passed.

Latest runtime-contract hardening checks:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_tool_selection_contract.py \
  tests/test_core_function_tool_selection_report.py \
  tests/test_tool_selection_contract_real_reports.py \
  tests/test_planner_contract_real_reports.py \
  tests/test_agent_runtime_selection_policy.py -q
```

Result: 23 passed.

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_qc_agent_bridge.py \
  tests/test_cell_type_agent_bridge.py \
  tests/test_svg_agent_bridge.py \
  tests/test_pathway_agent_bridge.py \
  tests/test_cci_agent_bridge.py \
  tests/test_deconvolution_agent_bridge.py \
  tests/test_grn_agent_bridge.py -q
```

Result: 95 passed, with third-party deprecation warnings only.

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_orchestrator_replan.py \
  tests/test_planner_morphology.py -q
```

Result: 78 passed, with third-party deprecation warnings only.

The Orchestrator consistency gate now checks Deconvolution and GRN output
explicitly:

- Deconvolution accepts `DECONVOLUTION_ADAPTER_EVIDENCE` or the transparent
  `DECONVOLUTION_NO_REFERENCE` blocker.
- GRN accepts `GRN_ADAPTER_EVIDENCE` or the transparent
  `GRN_PROXY_EVIDENCE` fallback.

Latest combined Core8/contract/Orchestrator focused run:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_orchestrator_replan.py \
  tests/test_planner_morphology.py \
  tests/test_agent_runtime_core8_pipeline_blueprint.py \
  tests/test_agent_runtime_core8_pipeline_consistency.py \
  tests/test_run_core8_combined_bridge_smoke_script.py \
  tests/test_run_agent_core8_preview.py -q
```

Result: 100 passed, with third-party deprecation warnings only.

Latest Planner/Orchestrator contract matrix run:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_planner_contract_real_reports.py \
  tests/test_planner_morphology.py \
  tests/test_orchestrator_replan.py -q
```

Result: 84 passed, with third-party deprecation warnings only.

Latest Agent runtime dry-run/manifest run:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_agent_runtime_execution_manifest.py \
  tests/test_agent_runtime_leaderboard_dryrun.py \
  tests/test_agent_runtime_task_contract.py \
  tests/test_agent_runtime_preflight_gate.py \
  tests/test_agent_runtime_scoring_arbitration_gate.py \
  tests/test_agent_runtime_scorer_preflight.py -q
```

Result: 30 passed.

Latest runtime policy/runtime-ID propagation run:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_agent_runtime_scoring_arbitration_gate.py \
  tests/test_agent_runtime_consistency_audit.py \
  tests/test_agent_runtime_execution_manifest.py \
  tests/test_agent_runtime_scorer_preflight.py \
  tests/test_agent_runtime_preflight_gate.py \
  tests/test_agent_runtime_sdd_multislice_runner_plan.py -q
```

Result: 38 passed.

Latest pure scored-candidate arbitration run:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_agent_runtime_scored_candidate_arbitration.py -q
```

Result: 5 passed.

Latest runtime tool-ID contract subset:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_agent_runtime_task_contract.py \
  tests/test_agent_runtime_execution_manifest.py \
  tests/test_agent_runtime_leaderboard_dryrun.py -q
```

Result: 16 passed.

Current leaderboard10 dry-run remains no-execution:

```text
dry_run_tasks=10
planned_commands=32
status_counts={"blocked": 1, "needs_resource_review": 1, "planned": 8}
policy_runtime_differences=0
```

Latest combined no-execution framework regression:

```text
agent_runtime/core8/preview group: 60 passed
tool_selection/planner/orchestrator group: 94 passed, third-party warnings only
direct bridge template group: 95 passed, third-party warnings only
```
