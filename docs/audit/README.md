# Audit Docs

Updated: 2026-06-02

This directory retains only audit history and reproducibility evidence; it is not the sole authority for the current benchmark workflow. The current execution order is governed by:

- `docs/README.md`
- `docs/CURRENT_PROJECT_STATUS.md`
- `docs/tool_strategy/AGENT_WORKFLOW_AND_ROADMAP_20260602.md`
- `docs/validation_audits/REPRESENTATIVE_EXECUTION_TABLE_20260602.md`
- `docs/tool_strategy/PLANNER_CONTRACT_SMOKE_AUDIT_20260602.md`

as the authoritative reference.

## File Status

| File | Current Status | Usage |
|---|---|---|
| `data_identity_audit.md` | Superseded by the SDMBench Data ID 1-34 mainline | Use only for tracing DLPFC and early Xenium/MOSTA data-identity decisions |
| `fidelity_audit_smoke.md` | Historical reproducibility evidence for the DLPFC baseline runner | Useful for showing that the GraphST/STAGATE runner once passed a DLPFC fidelity check, but cannot replace the current SDMBench target matrix |
| `literature_baselines.csv` | Old baseline excerpt table | For historical reference only; the current master table must use the values in the target matrix that carry `value_type`, `source_file`, and `source_row` |

## Mandatory Rules

- Do not extract master result-table values directly from this directory anymore.
- Do not write rank-only, figure-only, or aggregate-only results as strict per-slice paper baselines.
- New benchmark / contract evidence should go into `docs/validation_audits/` or `docs/tool_strategy/`, recording the dataset, tool, metric, output path, and evidence level.
