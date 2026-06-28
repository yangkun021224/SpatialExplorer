# Nature Methods Scope Workspace

Updated: 2026-06-02

## Goal

This workspace defines the evidence layer needed to move SpatialExplorer from an SDD-only validated loop toward a Nature Methods-level autonomous spatial transcriptomics screening and acceleration agent.

Target user-facing claim:

```text
Given a new spatial transcriptomics dataset, SpatialExplorer profiles the data,
selects suitable tools, executes feasible analyses, arbitrates outputs, and
returns screening-grade recommendations for six core analysis functions:
QC, SDD, SVG, pathway enrichment, deconvolution, and cell communication.
```

## Current Scope Decision

SDD is already the validated core function:

```text
DataProfile -> tool_selection_report -> ToolSelectionContract
-> direct-SDD execution -> metrics/ColumnAudit -> Result Arbiter
```

The immediate collection target is therefore the remaining five functions:

1. `SVG` spatially variable genes
2. `deconvolution`
3. `cell_communication`
4. `pathway_enrichment`
5. `QC`

## File Map

| file | purpose |
|---|---|
| `NATURE_METHODS_CORE5_COLLECTION_MASTER.md` | single upload-ready merged document for web GPT/research assistant collection |
| `FUNCTION_SCOPE_MATRIX.md` | main/not-main claim boundaries for the six core functions |
| `COLLECTION_INBOX.md` | where newly collected links/papers/datasets should be pasted before curation |
| `MISSING_TOOLS_AND_PRIORITIES.md` | consolidated missing tool priority list |
| `SVG_TOOL_DATASET_METRIC.md` | SVG tools, papers, datasets, metrics, agent contract |
| `DECONVOLUTION_TOOL_DATASET_METRIC.md` | deconvolution tools, papers, datasets, metrics, agent contract |
| `CELL_COMMUNICATION_TOOL_DATASET_METRIC.md` | CCI tools, papers, datasets, metrics, agent contract |
| `PATHWAY_ENRICHMENT_TOOL_DATASET_METRIC.md` | pathway tools, papers, gene sets, metrics, agent contract |
| `QC_TOOL_DATASET_METRIC.md` | QC tools, datasets, metrics, agent contract |
| `IMPLEMENTATION_ROADMAP.md` | order for turning collection into runtime agent support |

## Collection Rules

- Every added tool must have: task, input requirements, output contract, install/runtime route, and citation.
- Every dataset must specify: platform, required input files, labels/reference availability, and which function it validates.
- Every metric must specify: whether it is GT-based, simulation-based, proxy evidence, or biological validation.
- Do not mix tool selection evidence with final scientific proof. Tool ranking helps candidate choice; execution and result arbitration still decide outputs.

## Practical Workflow

1. Upload `NATURE_METHODS_CORE5_COLLECTION_MASTER.md` to the web GPT/research assistant if you want one-file context.
2. Paste raw links and notes into `COLLECTION_INBOX.md`.
3. Curate them into the function-specific files.
4. Update `MISSING_TOOLS_AND_PRIORITIES.md`.
5. For each function, implement the SDD-like chain:

```text
DataProfile feature requirements
-> hard filters
-> per-function tool_selection_report
-> ToolSelectionContract export
-> real representative execution
-> output contract check
-> Result Arbiter
```
