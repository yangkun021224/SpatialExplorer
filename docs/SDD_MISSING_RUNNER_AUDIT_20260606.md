# SDD Remaining Runner Audit - 2026-06-06

This audit closes the corrected 21-tool SDD registry pass. The current policy is:
Agent route coverage is prioritized over full leaderboard reproduction, and tools
that cannot be connected as native SDD tools must keep a concrete blocker.

## Current SDD Result

After the latest bounded Agent-contract pass:

- SDD catalog scope: 21 tools
- Agent-connected with retained bounded metric evidence: 19 tools
- Remaining native SDD route gap: 0
- Blocked semantic mismatch: 1 tool, `bayestme`
- Runtime-resource blocked native route: 1 tool, `nicheformer`

## Newly Connected Tools

| tool | retained contract | bounded metrics | evidence boundary |
|---|---|---|---|
| `spagcn` | `outputs/sdd_agent_contract_batch_20260606/spagcn_mvc_tiny/agent_function_result_contract.v1.json` | ARI `0.0957`, NMI `0.2065`, PAS `0.791667` | SpaGCN xy-adjacency route with `histology=False`; not a histology-aware paper benchmark. |
| `stlearn` | `outputs/sdd_agent_contract_batch_20260606/stlearn_mvc_tiny/agent_function_result_contract.v1.json` | ARI `0.1314`, NMI `0.2799`, PAS `0.708333` | stLearn preprocessing/PCA/KMeans no-image route; not full morphology-weighted stSME. |
| `spatialpca` | `outputs/sdd_agent_contract_batch_20260606/spatialpca_mvc_tiny/agent_function_result_contract.v1.json` | ARI `0.0993`, NMI `0.2598`, PAS `0.875000` | SpatialPCA kernel/loading/SpatialPCs/walktrap route; tiny data used documented HVG fallback after SPARK selected too few spatial genes. |

## BayesTME Decision

`bayestme` remains registered under `spatial_domain_detection`, but the installed
BayesTME 1.0.0 package is not a native spatial domain clustering API. The local
package exposes reference-free deconvolution and spatial transcriptional program
workflows, and writes deconvolution matrices such as
`bayestme_cell_type_probabilities`, not categorical domain labels.

Do not count a forced `cell_type_probabilities.argmax()` output as canonical SDD
Agent evidence. If a future stage explicitly accepts proxy evidence, it must be
labeled as `BayesTME_deconvolution_argmax_proxy` and excluded from native SDD
claim counts.

Detailed evidence is retained at:

- `outputs/agent_audit_bayestme_20260606.md`
- `outputs/agent_audit_spagcn_20260606.md`
- `outputs/agent_audit_stlearn_20260606.md`
- `outputs/agent_audit_spatialpca_20260606.md`

## Nicheformer Decision

`nicheformer` must not be counted from the old retained
`outputs/sdd_agent_contract_batch_20260606/nicheformer_mvc_tiny/` artifact
because its `nicheformer_result.json` method is
`Nicheformer-fallback(PCA+KMeans,k=7)`. That output is proxy/fallback evidence
only.

The fresh `20260607` rerun exercised the Agent dispatcher and
`nicheformer_env` route, then stopped correctly because the required pretrained
checkpoint is absent:

- blocked contract:
  `outputs/sdd_agent_contract_batch_20260607/nicheformer_mvc_blocked_checkpoint/agent_function_result_contract.v1.json`
- required file:
  `baselines/tools_src/nicheformer-main/data/pretrained_models/nicheformer.ckpt`
- optional env override:
  `SE_NICHEFORMER_CHECKPOINT`
- source:
  `https://data.mendeley.com/preview/87gm9hrgm8?a=d95a6dde-e054-4245-a7eb-0522d6ea7dff`

Count Nicheformer only after the checkpoint is supplied and a real
`Nicheformer(load_from_checkpoint)+KMeans(...)` contract writes retained
`nicheformer_domains`.

## Environment Notes

No new large environment was created. `spagcn` and `stlearn` use the main
`spatial-explorer` venv. `spatialpca` continues to use `r_spatial`. Later
cleanup removed stale historical 139-taxonomy documentation and optional build
caches; current environment boundaries are recorded in
`docs/ENVIRONMENT_CLEANUP_20260612.md`.
