# SpatialExplorer Schema Contracts

更新时间：2026-06-02

## 目的

这些 schema 是 Data Analyst、Tool Selector、Planner、Executor、Result Arbiter、Report Agent 和 Prediction Rendering Agent 之间的结构化接口。它们先作为文档合同存在，后续再逐步实现为 Python dataclass / pydantic model / JSON schema。

核心原则：

- `data_fact`: 来自真实数据读取、probe code、文件检查、指标计算。
- `tool_result`: 来自真实工具执行和产物检查。
- `llm_inference`: 来自 LLM 分析、解释、推荐或报告归纳。
- `visual_expression`: 来自绘图或图像生成，用于表达已仲裁结果，不能生成科学结论。

任何 Agent 都不能把 `llm_inference` 或 `visual_expression` 伪装成 `data_fact`。

## 1. `data_profile.json`

Producer: Data Analyst Agent / DataScout extension

Consumer: Tool Selector Agent, Planner Agent, Plan Review Agent

Purpose: 描述输入数据是什么、有哪些可用证据、哪些任务可做或被阻断。

Required fields:

```json
{
  "schema_version": "data_profile.v1",
  "dataset_id": "string",
  "created_at": "ISO-8601 timestamp",
  "source": {
    "data_path": "string",
    "loader": "string",
    "cache_h5ad_path": "string|null"
  },
  "platform": {
    "name": "visium|merfish|starmap|slide_seq|stereo_seq|xenium|cosmx|unknown",
    "confidence": "definitive|high|medium|low",
    "evidence": ["data_fact strings"]
  },
  "input_level": {
    "primary": "spot|cell|molecule|image|multi_slice|unknown",
    "supports": ["spot", "cell", "molecule", "image", "multi_slice"]
  },
  "shape": {
    "n_obs": 0,
    "n_vars": 0,
    "zero_ratio": 0.0,
    "median_umi": 0.0,
    "matrix_format": "csr|csc|dense|unknown"
  },
  "schema": {
    "obs_columns": ["string"],
    "var_columns": ["string"],
    "obsm_keys": ["string"],
    "obsp_keys": ["string"],
    "uns_keys": ["string"],
    "layers": ["string"]
  },
  "spatial": {
    "has_spatial_coordinates": true,
    "coordinate_key": "spatial|null",
    "bbox_width": 0.0,
    "bbox_height": 0.0,
    "spot_density": 0.0
  },
  "evidence_availability": {
    "has_image": false,
    "has_he_image": false,
    "has_ground_truth": false,
    "ground_truth_col": "string|null",
    "ground_truth_n_classes": 0,
    "has_reference_scrna": false,
    "has_cell_type_labels": false,
    "cell_type_label_cols": ["string"],
    "has_batch_labels": false,
    "batch_label_cols": ["string"],
    "has_multi_slice": false,
    "slice_label_cols": ["string"],
    "has_velocity_layers": false,
    "velocity_layer_keys": ["spliced", "unspliced"],
    "has_prior_network": false,
    "prior_network_sources": ["string"],
    "has_genomic_positions": false,
    "genomic_position_columns": ["chromosome", "start", "end"],
    "has_histology_tiles": false,
    "histology_tile_source": "string|null",
    "has_cancer_context": false
  },
  "species": {
    "name": "human|mouse|unknown",
    "confidence": "high|medium|low"
  },
  "spatial_signal": {
    "morans_I_top20_mean": 0.0,
    "morans_I_top20_max": 0.0,
    "morans_computation_status": "ok|failed_import|failed_unknown"
  },
  "available_tasks": ["spatial_domain_detection"],
  "blocked_tasks": [
    {
      "task": "deconvolution",
      "reason": "requires_reference_scrna_missing",
      "evidence_type": "data_fact"
    }
  ],
  "data_risks": [
    {
      "risk": "targeted_low_gene_panel",
      "severity": "low|medium|high",
      "evidence": "string"
    }
  ],
  "probe_code_summary": {
    "executed": true,
    "artifacts": ["string"],
    "warnings": ["string"]
  }
}
```

Validation rules:

- `n_obs` and `n_vars` must be positive for expression-driven analysis.
- `has_spatial_coordinates=false` blocks spatial tools unless task is pure QC/literature.
- `ground_truth_col` must exist in `obs_columns` when `has_ground_truth=true`.
- `available_tasks` must not include tasks contradicted by `blocked_tasks`.
- `has_velocity_layers=true` is required for RNA-velocity tools such as `scvelo`.
- `has_prior_network=true` is required for regulatory/network tools such as `decoupler`, `pyscenic`, and `celloracle`.
- `has_genomic_positions=true` is required for CNV tools such as `infercnvpy` and `numbat`.
- `has_histology_tiles=true` or a tile-generation plan is required for WSI/foundation-model image tools.
- `has_cancer_context=true` is required before CNV tools can be selected automatically.

## 2. `tool_selection_report.json`

Producer: Tool Selector Agent

Consumer: Planner Agent, Plan Review Agent

Purpose: 给每个功能模块推荐候选工具，并记录 hard filters、排序理由和试跑计划。

Required fields:

```json
{
  "schema_version": "tool_selection_report.v1",
  "dataset_id": "string",
  "data_profile_ref": "path-or-id",
  "task_requests": ["spatial_domain_detection"],
  "generated_at": "ISO-8601 timestamp",
  "capability_matrix_version": "string",
  "function_reports": [
    {
      "function": "spatial_domain_detection",
      "status": "ready|blocked|needs_user_input",
      "hard_filtered_out": [
        {
          "tool_id": "string",
          "reason": "requires_image_missing",
          "evidence_type": "data_fact"
        }
      ],
      "candidate_tools": [
        {
          "tool_id": "banksy",
          "rank": 1,
          "selector_score": 0.0,
          "confidence": "high|medium|low",
          "selection_role": "primary_candidate|secondary_candidate|fallback|supporting",
          "rationale": ["data_fact or llm_inference strings"],
          "risks": ["string"],
          "expected_output_contract": "adata.obs['banksy_domains']"
        }
      ],
      "recommended_trial_plan": {
        "max_tools": 3,
        "parallel_ok": true,
        "trial_order": ["banksy", "graphst"],
        "stop_condition": "valid_primary_with_metric_or_contract_pass",
        "repair_budget_per_tool": 2
      },
      "llm_review": {
        "model": "configured_review_model",
        "summary": "string",
        "hard_filter_overrides_requested": [],
        "hard_filter_overrides_accepted": []
      }
    }
  ],
  "global_warnings": ["string"]
}
```

Validation rules:

- LLM cannot add a candidate that failed hard filters unless status is `needs_user_input` and execution is blocked.
- Every `candidate_tools[]` item must include an `expected_output_contract`.
- `supporting` tools must not be promoted to primary executable tools.

## 3. `workflow_proposal.json`

Producer: Planner Agent

Consumer: Plan Review / Moderator, Executor Agent

Purpose: 把数据报告和工具选择报告组织成可执行 workflow。

Required fields:

```json
{
  "schema_version": "workflow_proposal.v1",
  "workflow_id": "string",
  "dataset_id": "string",
  "goal": "string",
  "inputs": {
    "data_profile_ref": "string",
    "tool_selection_report_ref": "string"
  },
  "steps": [
    {
      "step_id": "step_001",
      "name": "Spatial Domain Detection",
      "function": "spatial_domain_detection",
      "goal": "string",
      "depends_on": [],
      "selected_tools": ["banksy", "graphst"],
      "fallback_tools": ["stagate"],
      "execution_mode": "verified_template|llm_generated_code|bridge_runner|api_call|report_only",
      "expected_outputs": [
        {
          "kind": "adata_obs_column",
          "name": "<tool>_domains",
          "required": true
        }
      ],
      "evaluation_metrics": ["ARI", "NMI", "PAS"],
      "repair_policy": {
        "max_code_fix_attempts": 3,
        "max_tool_retries": 2,
        "return_to_planner_on": ["missing_required_input", "tool_incompatible"]
      }
    }
  ],
  "stop_conditions": ["all_required_steps_contract_pass"],
  "resource_budget": {
    "runtime_class": "short|medium|long|overnight",
    "memory_class": "low|medium|high|very_high",
    "gpu_required": false
  },
  "planner_rationale": ["string"]
}
```

Validation rules:

- Every executable step must reference a candidate from `tool_selection_report`.
- Every step must define `expected_outputs`.
- Batch/integration steps require batch or slice labels unless explicitly marked identity/no-op.

## 4. `plan_review_report.json`

Producer: Plan Review Agent / Moderator Agent

Consumer: Orchestrator / Executor Agent

Purpose: 决定 workflow proposal 是否可以进入执行。

Required fields:

```json
{
  "schema_version": "plan_review_report.v1",
  "workflow_id": "string",
  "verdict": "approved|revise|required_user_decision|rejected",
  "scores": {
    "data_fit_score": 0,
    "tool_selection_score": 0,
    "step_ordering_score": 0,
    "output_verifiability_score": 0,
    "repair_strategy_score": 0,
    "scientific_rigor_score": 0,
    "resource_reasonableness_score": 0,
    "overall_mean": 0.0
  },
  "hard_blockers": [
    {
      "blocker": "selected_tool_requires_reference_scrna",
      "affected_step_id": "step_002",
      "reason": "string"
    }
  ],
  "required_revisions": ["string"],
  "reviewer_reasoning": "string"
}
```

Approval rule:

```text
approved iff:
  overall_mean >= 8
  data_fit_score >= 8
  tool_selection_score >= 8
  output_verifiability_score >= 8
  hard_blockers is empty
```

## 5. `execution_result.json`

Producer: Executor Agent / Orchestrator

Consumer: Result Checker, Result Arbiter

Purpose: 描述每步真实执行结果、日志、产物和修复记录。

Required fields:

```json
{
  "schema_version": "execution_result.v1",
  "workflow_id": "string",
  "run_id": "string",
  "steps": [
    {
      "step_id": "step_001",
      "status": "completed|failed|skipped|contract_failed",
      "tools_attempted": ["banksy"],
      "tools_succeeded": ["banksy"],
      "fix_attempts": [
        {
          "attempt": 1,
          "kind": "code_fix|parameter_fix|input_adapter_fix",
          "reason": "string",
          "result": "success|failure"
        }
      ],
      "artifacts": {
        "h5ad": "path|null",
        "notebook": "path|null",
        "csv": ["path"],
        "figures": ["path"],
        "logs": ["path"]
      },
      "stdout_summary": "string",
      "errors": ["string"]
    }
  ],
  "column_audit": {},
  "runtime_seconds": 0.0
}
```

## 6. `result_arbitration_report.json`

Producer: Result Arbiter Agent

Consumer: Report Agent, Prediction Rendering Agent, memory updater

Purpose: 在多个工具结果中选择 primary result，记录 secondary 和 rejected results。

Current implemented SDD post-hoc fields:

```json
{
  "schema_version": "result_arbitration_report.v1",
  "dataset_id": "string",
  "task": "spatial_domain_detection",
  "source_result_path": "outputs/.../result.json",
  "output_dir": "outputs/...",
  "ground_truth_available": true,
  "ground_truth_col": "string|null",
  "selected_primary": {
    "column": "adata.obs column name",
    "source": "adata_cache.h5ad",
    "n_domains": 0,
    "metrics": {
      "ari": 0.0,
      "nmi": 0.0,
      "pas": 0.0
    },
    "evidence": {
      "persisted": true,
      "pas_spatial_key": "spatial"
    },
    "status": "primary",
    "rank": 1,
    "arbitration_score": 0.0
  },
  "secondary_results": [],
  "rejected_results": [],
  "candidates": [],
  "decision_basis": {
    "strategy": "ground_truth_metrics|non_gt_evidence",
    "metric_priority": ["ari", "nmi", "pas"],
    "notes": ["string"]
  },
  "warnings": []
}
```

Future full-workflow extension fields:

```json
{
  "schema_version": "result_arbitration_report.v1",
  "workflow_id": "string",
  "run_id": "string",
  "task_results": [
    {
      "function": "spatial_domain_detection",
      "primary_result": {
        "tool_id": "banksy",
        "output_ref": "adata.obs['banksy_domains']",
        "confidence": "high|medium|low",
        "reasoning": ["string"]
      },
      "secondary_results": [
        {
          "tool_id": "graphst",
          "output_ref": "adata.obs['graphst_domains']",
          "reason": "near-primary metric or useful comparison"
        }
      ],
      "rejected_results": [
        {
          "tool_id": "novae",
          "reason": "contract_failed|low_metric|fallback_only|invalid_output"
        }
      ],
      "metric_summary": {
        "has_ground_truth": true,
        "metrics": [
          {
            "tool_id": "banksy",
            "ARI": 0.0,
            "NMI": 0.0,
            "PAS": 0.0
          }
        ]
      },
      "output_contract_checks": [
        {
          "tool_id": "banksy",
          "contract": "adata.obs['banksy_domains']",
          "status": "pass|fail|warning"
        }
      ],
      "visual_checks": [],
      "limitations": ["string"],
      "memory_update": {
        "should_update": true,
        "key": "platform/task/profile",
        "summary": "string"
      }
    }
  ]
}
```

Rules:

- If GT exists, metric ranking is primary but invalid/fallback outputs must be rejected first.
- If GT does not exist, use contract pass, stability, spatial continuity, marker logic, tool consensus, and visual QA.
- Arbiter can explain with LLM, but cannot override failed output contracts.

## 7. `prediction_render_plan.json`

Producer: Prediction Rendering Agent

Consumer: Rendering code / `gpt-image-2` / Visual QA Agent

Purpose: 把已仲裁结果绘制到原始图像或空间图上。

Required fields:

```json
{
  "schema_version": "prediction_render_plan.v1",
  "dataset_id": "string",
  "source_result_ref": "result_arbitration_report.json",
  "source_image": {
    "path": "string|null",
    "kind": "he_image|tissue_image|spatial_scatter|generated_base_map",
    "coordinate_alignment": "known|estimated|not_applicable"
  },
  "base_map": {
    "method": "matplotlib|scanpy|squidpy|napari|existing_image",
    "path": "string"
  },
  "annotations": [
    {
      "type": "domain_boundary|region_highlight|cell_type_region|hotspot|uncertainty",
      "source_output_ref": "adata.obs['banksy_domains']",
      "label": "string",
      "color": "#RRGGBB",
      "confidence": "high|medium|low"
    }
  ],
  "rendering_method": "deterministic_overlay|gpt_image_2_enhancement",
  "gpt_image_prompt": "string|null",
  "must_not_change": [
    "domain assignments",
    "reported confidence",
    "underlying tissue layout"
  ],
  "outputs": {
    "annotated_figure": "path",
    "metadata_json": "path",
    "prompt_record": "path|null"
  },
  "visual_qa_requirements": [
    "labels_match_arbitration_report",
    "no_hallucinated_regions",
    "legend_matches_colors"
  ]
}
```

Rules:

- Scientific base map should be deterministic whenever coordinates are available.
- `gpt-image-2` may enhance annotation clarity, not alter scientific assignments.
- Metadata must record source image, source result, prompt, model, and output hash.

## 8. `visual_qa_report.json`

Producer: Visual QA Agent / VLM Interpreter

Consumer: Report Agent, Result Arbiter if conflict

Purpose: 检查预测图是否忠实反映报告和结果。

Required fields:

```json
{
  "schema_version": "visual_qa_report.v1",
  "render_plan_ref": "prediction_render_plan.json",
  "figure_ref": "path",
  "verdict": "pass|warning|conflict|fail",
  "confidence": 0.0,
  "checks": [
    {
      "check": "labels_match_arbitration_report",
      "status": "pass|warning|fail",
      "evidence": "string"
    }
  ],
  "required_actions": ["rerender|return_to_arbiter|manual_review"]
}
```

Rules:

- `conflict` with high confidence should block final report packaging.
- QA may ask for rerendering but should not change the scientific result itself.

## Current Implementation Status

| Schema | Current equivalent | Gap |
|---|---|---|
| `data_profile.json` | `DataProfile`, `DataScoutReport.profile`, `PlatformContext` | missing full schema/report and blocked task list |
| `tool_selection_report.json` | `DataScoutReport.tool_recommendations` | currently SDD-focused, no full hard-filter report |
| `workflow_proposal.json` | planner step dicts / `AnalysisStep` | no explicit schema version or hard blocker record |
| `plan_review_report.json` | `AnalystAgent.review_plan`, `ModeratorAgent` | scoring exists, but approval gates are not fully schema-bound |
| `execution_result.json` | `AnalysisReport`, `StepResult`, `result.json` | close, but per-tool trial details need standardization |
| `result_arbitration_report.json` | accuracy scanner + validation audits | not yet an independent artifact |
| `prediction_render_plan.json` | not implemented | new feature |
| `visual_qa_report.json` | `VLMInterpreter` evidence | exists as auxiliary check, not final rendering QA |

## Adoption Plan

1. Generate `tool_capability_matrix.csv` with conservative defaults.
2. Build lightweight validators for row count, unique tool IDs, output contract coverage.
3. Use schema contracts in documentation and audits first.
4. Only then add runtime dataclasses and hard-filter code.
5. Protect current representative workflows during integration.
