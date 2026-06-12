# Tool Selection Report Dry-run Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a dry-run `tool_selection_report.json` generator that uses `data_profile` facts and the current tool capability matrix without changing Planner or runtime execution.

**Architecture:** Keep runtime behavior unchanged. Add a small report-generation layer that reads `tool_capability_matrix.csv`, applies hard filters, separates `input_eligible` from `auto_eligible`, and emits per-function candidate reports for low-risk tasks. The report can later feed Planner only after representative dry-run validation passes.

**Tech Stack:** Python 3.11, stdlib `csv/json/dataclasses`, pytest, existing `docs/tool_strategy/tool_capability_matrix.csv`, existing DataScout/DataProfile concepts.

---

## Scope

This plan implements a dry-run artifact only. It must not:

- modify `DataScoutAgent` default behavior
- modify `ToolSelector.match_by_data_features`
- modify `PlannerAgent`
- execute any tool
- call an LLM
- change representative workflow metrics

The first runtime-adjacent task set is limited to:

- `spatial_domain_detection`
- `svg_detection`
- `pathway_enrichment`
- `cell_communication` proxy readiness
- `quality_control`

High-risk modules remain visible but blocked from unattended execution:

- deep learning
- trajectory
- GRN/regulatory
- CNV
- WSI/foundation models

## File Responsibilities

- Create `scripts/generate_tool_selection_report_dry_run.py`: CLI and pure functions for producing dry-run reports.
- Create `tests/test_tool_selection_report_dry_run.py`: TDD coverage for hard filters, auto/manual split, and schema shape.
- Modify `docs/tool_strategy/SCHEMA_CONTRACTS_20260602.md`: record dry-run status values and required fields if gaps are found.
- Modify `docs/tool_strategy/HARD_FILTER_AND_SELECTION_STRATEGY_20260602.md`: link dry-run generator after implementation.
- Modify `docs/README.md` and `docs/CURRENT_PROJECT_STATUS.md`: add artifact references after tests pass.

## Data Model

The generator should accept a compact profile dict with these fields:

```json
{
  "dataset_id": "synthetic_visium",
  "has_spatial_coordinates": true,
  "has_expression_matrix": true,
  "has_image": false,
  "has_he_image": false,
  "has_reference_scrna": false,
  "has_cell_type_labels": false,
  "has_batch_labels": false,
  "has_multi_slice": false,
  "has_molecule_coordinates": false,
  "has_cancer_context": false,
  "has_velocity_layers": false,
  "has_prior_network": false,
  "has_genomic_positions": false,
  "has_histology_tiles": false
}
```

The report should emit:

```json
{
  "schema_version": "tool_selection_report.dry_run.v1",
  "dataset_id": "synthetic_visium",
  "capability_matrix_rows": 140,
  "function_reports": [
    {
      "function": "spatial_domain_detection",
      "status": "ready",
      "auto_eligible_count": 20,
      "manual_review_count": 0,
      "blocked_count": 1,
      "candidate_tools": [
        {
          "tool_id": "banksy",
          "rank": 1,
          "selection_role": "primary_candidate",
          "expected_output_contract": "canonical spatial domain labels",
          "rationale": ["input requirements satisfied", "auto eligible"]
        }
      ],
      "blocked_tools": [
        {
          "tool_id": "spagcn",
          "reasons": ["requires_image", "requires_he_image"]
        }
      ]
    }
  ],
  "global_warnings": []
}
```

## Task 1: Test Missing Generator

**Files:**
- Create: `tests/test_tool_selection_report_dry_run.py`

- [ ] **Step 1: Write failing import/schema test**

```python
from scripts.generate_tool_selection_report_dry_run import (
    CompactDataProfile,
    generate_tool_selection_report,
)


def test_synthetic_visium_report_keeps_sdd_and_blocks_image_tools():
    profile = CompactDataProfile(
        dataset_id="synthetic_visium",
        has_spatial_coordinates=True,
        has_expression_matrix=True,
    )

    report = generate_tool_selection_report(
        profile,
        task_requests=["spatial_domain_detection", "svg_detection"],
    )

    assert report["schema_version"] == "tool_selection_report.dry_run.v1"
    sdd = next(r for r in report["function_reports"] if r["function"] == "spatial_domain_detection")
    assert sdd["status"] == "ready"
    assert sdd["auto_eligible_count"] > 0
    assert any(t["tool_id"] == "spagcn" for t in sdd["blocked_tools"])
```

- [ ] **Step 2: Run test and verify RED**

Run:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest tests/test_tool_selection_report_dry_run.py -q
```

Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.generate_tool_selection_report_dry_run'`.

## Task 2: Implement Minimal Report Generator

**Files:**
- Create: `scripts/generate_tool_selection_report_dry_run.py`

- [ ] **Step 1: Implement dataclass and matrix reader**

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class CompactDataProfile:
    dataset_id: str
    has_spatial_coordinates: bool = True
    has_expression_matrix: bool = True
    has_image: bool = False
    has_he_image: bool = False
    has_reference_scrna: bool = False
    has_cell_type_labels: bool = False
    has_batch_labels: bool = False
    has_multi_slice: bool = False
    has_molecule_coordinates: bool = False
    has_cancer_context: bool = False
    has_velocity_layers: bool = False
    has_prior_network: bool = False
    has_genomic_positions: bool = False
    has_histology_tiles: bool = False
```

- [ ] **Step 2: Implement hard filtering from matrix requirement fields**

Use the same requirement mapping as `scripts/validate_tool_hard_filters.py`:

```python
profile_field = "has_" + requirement_field.removeprefix("requires_")
```

Rows with unsatisfied requirements go to `blocked_tools`.

- [ ] **Step 3: Implement auto/manual split**

Auto candidates require:

```python
needs_manual_review == "false"
supporting_tool == "false"
selection_role not in {"supporting", "infrastructure"}
```

- [ ] **Step 4: Run GREEN test**

Run:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest tests/test_tool_selection_report_dry_run.py -q
```

Expected: PASS.

## Task 3: Add Function-level Status Tests

**Files:**
- Modify: `tests/test_tool_selection_report_dry_run.py`

- [ ] **Step 1: Add no-spatial block test**

```python
def test_no_spatial_coordinates_blocks_spatial_structure_functions():
    profile = CompactDataProfile(
        dataset_id="no_spatial",
        has_spatial_coordinates=False,
        has_expression_matrix=True,
    )

    report = generate_tool_selection_report(
        profile,
        task_requests=["spatial_domain_detection", "svg_detection"],
    )

    for function_report in report["function_reports"]:
        assert function_report["status"] == "blocked"
        assert function_report["auto_eligible_count"] == 0
```

- [ ] **Step 2: Add manual-review not auto test**

```python
def test_manual_review_categories_are_not_auto_candidates():
    profile = CompactDataProfile(
        dataset_id="plain_expression",
        has_spatial_coordinates=True,
        has_expression_matrix=True,
    )

    report = generate_tool_selection_report(
        profile,
        task_requests=["trajectory_analysis", "gene_network"],
    )

    for function_report in report["function_reports"]:
        assert function_report["auto_eligible_count"] == 0
        assert function_report["manual_review_count"] > 0
        assert function_report["status"] == "needs_review"
```

- [ ] **Step 3: Verify tests**

Run:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest tests/test_tool_selection_report_dry_run.py tests/test_tool_hard_filter_strategy.py -q
```

Expected: PASS.

## Task 4: Add CLI and Example Artifact

**Files:**
- Modify: `scripts/generate_tool_selection_report_dry_run.py`
- Create: `docs/tool_strategy/tool_selection_report_dry_run_synthetic_visium.json`

- [ ] **Step 1: Add CLI**

The CLI should support:

```bash
/home/indulge/envs/spatial-explorer/bin/python scripts/generate_tool_selection_report_dry_run.py \
  --profile synthetic_visium \
  --tasks spatial_domain_detection,svg_detection,pathway_enrichment \
  --out docs/tool_strategy/tool_selection_report_dry_run_synthetic_visium.json
```

- [ ] **Step 2: Generate artifact**

Expected:

- JSON file exists
- `capability_matrix_rows == current registry tool count`
- `spatial_domain_detection.status == "ready"`
- WSI/FM/image tools are blocked or manual-review, not auto candidates

## Task 5: Documentation and Verification

**Files:**
- Modify: `docs/tool_strategy/HARD_FILTER_AND_SELECTION_STRATEGY_20260602.md`
- Modify: `docs/tool_strategy/SCHEMA_CONTRACTS_20260602.md`
- Modify: `docs/README.md`
- Modify: `docs/CURRENT_PROJECT_STATUS.md`

- [ ] **Step 1: Link new dry-run artifact**

Add references to:

- `scripts/generate_tool_selection_report_dry_run.py`
- `docs/tool_strategy/tool_selection_report_dry_run_synthetic_visium.json`

- [ ] **Step 2: Run final verification**

Run:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/integration/test_tools_json_schema.py \
  tests/test_tool_hard_filter_strategy.py \
  tests/test_tool_selection_report_dry_run.py -q

/home/indulge/envs/spatial-explorer/bin/python -m json.tool \
  src/spatial_explorer/tool_registry/tools.json >/dev/null

/home/indulge/envs/spatial-explorer/bin/python -m py_compile \
  scripts/build_tool_capability_matrix.py \
  scripts/validate_tool_hard_filters.py \
  scripts/generate_tool_selection_report_dry_run.py
```

Expected:

- all tests pass
- JSON validation exits 0
- py_compile exits 0

## Self-review

- Spec coverage: covers report generation, hard filters, auto/manual split, no-spatial blocking, manual-review gating, CLI artifact, docs, verification.
- Placeholder scan: no `TBD` or open implementation holes remain in this plan.
- Type consistency: `CompactDataProfile`, `generate_tool_selection_report`, `function_reports`, `auto_eligible_count`, `manual_review_count`, and `blocked_tools` are consistently named.

## Implementation Status

Implemented on 2026-06-02:

- `scripts/generate_tool_selection_report_dry_run.py`
- `tests/test_tool_selection_report_dry_run.py`
- `docs/tool_strategy/tool_selection_report_dry_run_synthetic_visium.json`
- deterministic score fields in `candidate_tools[].selector_score`
- rationale entries explaining each deterministic score component

The dry-run score is not a scientific metric. It only orders candidate trials before real execution and result arbitration.

## 回头检查

This plan is scientifically conservative because it still does not execute tools, does not call LLM, and does not alter Planner. It gives the project a concrete bridge from documentation-only hard filters to an auditable `tool_selection_report` artifact. Runtime integration should wait until this dry-run report passes representative dataset checks.
