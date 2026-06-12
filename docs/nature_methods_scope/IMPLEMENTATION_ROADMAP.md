# Implementation Roadmap for Five Remaining Core Functions

更新时间：2026-06-02

## Target End State

SpatialExplorer should support the following six-function screening loop:

```text
new dataset
  -> Data Analyst Agent: data_profile_report
  -> Tool Selector Agent: six-function candidate reports
  -> Planner Agent: feasible workflow
  -> Executor Agent: real tool execution
  -> Result Checker: output contract and artifact validation
  -> Result Arbiter: primary / secondary / rejected
  -> Report Agent: screening-grade recommendations
  -> optional Prediction Rendering Agent: annotated spatial/image output
```

SDD is already the prototype. The remaining functions should reuse that pattern instead of inventing separate logic.

## Phase 1: Evidence Collection

Order:

1. SVG
2. deconvolution
3. cell communication
4. QC
5. pathway enrichment

Deliverables:

- fill function-specific tool tables
- confirm missing tools with maintained code
- pick 2-4 representative datasets per function
- define GT/proxy metrics per function
- update `MISSING_TOOLS_AND_PRIORITIES.md`

## Phase 2: Registry Expansion

For each selected missing tool:

1. add or update `tools.json`
2. add capability matrix fields
3. add input hard filters
4. add output contract
5. add review status: `auto_eligible`, `review_only`, or `blocked_until_inputs_exist`

Do not mark tools auto-eligible just because they are installed.

## Phase 3: Per-function Dry-run Reports

Extend the current SDD dry-run approach to:

```text
svg_detection
deconvolution
cell_communication
pathway_enrichment
quality_control
```

Each report should include:

- function name
- ready/review/blocked status
- top candidates
- blocked reasons
- required upstream outputs
- expected output contract

## Phase 4: Representative Real Execution

Minimum smoke target:

| Function | Minimum real smokes |
|---|---:|
| QC | 2 datasets |
| SVG | 2 datasets |
| pathway enrichment | 2 datasets, downstream of SVG/DE |
| deconvolution | 2 datasets with reference |
| cell communication | 2 datasets with labels/domains |

## Phase 5: Result Arbitration

Add per-function arbitration schemas:

| Function | Primary arbitration evidence |
|---|---|
| QC | output contract + before/after audit + downstream stability |
| SVG | GT AUROC/AUPRC if available; otherwise marker overlap and statistical support |
| pathway | known pathway recovery, NES/FDR, resource provenance |
| deconvolution | RMSE/correlation if GT; otherwise marker/proportion plausibility |
| cell communication | LR recovery if GT; otherwise spatial neighborhood and literature-supported evidence |

## Phase 6: Final Agent Report

Final report should present screening-grade outputs:

```text
QC recommendation
SDD primary domains
SVG ranked genes
pathway interpretation
deconvolution cell composition
cell communication candidates
limitations and assumptions
```

Important wording:

- This is a screening and acceleration agent.
- It recommends and executes suitable analyses.
- It does not claim causal biological discovery without validation.
