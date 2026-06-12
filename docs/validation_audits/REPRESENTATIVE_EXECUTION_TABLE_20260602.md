# Representative Execution Table - 2026-06-02

Scope: guarded downstream `max_steps=6 --no-scout` representative runs. Metrics are read from each run `result.json`; completion/log hygiene is checked against `run_log.txt`; evidence tokens are checked across run logs and notebooks.

## Summary

| Dataset | Benchmark | Platform | CrossBenchmark role | Status | Primary column | ARI | NMI | PAS | Output |
|---|---|---|---|---:|---|---:|---:|---:|---|
| `sdmbench_09_151673` | SDMBench | Visium | DLPFC single-slice anchor; aligned mainly to DLPFC NMI/PAS blocks | 6/6, debate=0, ColumnAudit=OK | `graphst_domains` | 0.6465 | 0.7445 | 0.019511 | `outputs/verify_guarded_downstream_sdmbench_09_151673_max6_comm_svg_novlm_noscout_20260602` |
| `benchmarkst_mvc` | BenchmarkST | STARmap | Block E STARmap platform trend only | 6/6, debate=0, ColumnAudit=OK | `banksy_domains` | 0.5587 | 0.6769 | 0.01657 | `outputs/verify_guarded_downstream_benchmarkst_mvc_max6_noscout_20260602` |
| `istbench_starmap` | iSTBench | STARmap | iSTBench multi-slice axis; not cell-exact with single-slice STARmap | 6/6, debate=0, ColumnAudit=OK | `banksy_domains` | 0.6361 | 0.6065 | 0.030359 | `outputs/verify_guarded_downstream_istbench_starmap_max6_nclassfix_nonormhijack_noscout_20260602` |
| `benchmarkst_mhypo_0_04` | BenchmarkST | MERFISH | MERFISH targeted-panel adapter/tool-fit stress test; no frozen target block | 6/6, debate=0, ColumnAudit=OK | `banksy_domains` | 0.4304 | 0.5644 | 0.046101 | `outputs/verify_guarded_downstream_benchmarkst_mhypo_0_04_max6_final_noscout_20260602` |

## Evidence Checks

| Dataset | Domain columns | Evidence tokens | Failover/bot-detect | VLM call | Notes |
|---|---|---|---:|---:|---|
| `sdmbench_09_151673` | `graphst_domains;stagate_domains` | `CELLTYPE_EVIDENCE;DE_EVIDENCE;COMMUNICATION_EVIDENCE;SVG_EVIDENCE;PATHWAY_EVIDENCE` | False | False |  |
| `benchmarkst_mvc` | `banksy_domains;graphst_domains` | `CELLTYPE_EVIDENCE;DE_EVIDENCE;COMMUNICATION_EVIDENCE;SVG_EVIDENCE;PATHWAY_EVIDENCE` | False | False |  |
| `istbench_starmap` | `banksy_domains;graphst_domains` | `CELLTYPE_EVIDENCE;DE_EVIDENCE;COMMUNICATION_EVIDENCE;SVG_EVIDENCE;PATHWAY_EVIDENCE` | False | False |  |
| `benchmarkst_mhypo_0_04` | `banksy_domains;novae_domains` | `CELLTYPE_EVIDENCE;DE_EVIDENCE;COMMUNICATION_EVIDENCE;SVG_EVIDENCE;PATHWAY_EVIDENCE` | False | False | Novae produced a low-scoring parallel column; downstream groupby uses banksy_domains. |

## Interpretation Boundaries

- `celltype_proxy_labels` is a domain-derived proxy, not biological cell-type annotation accuracy.
- `COMMUNICATION_EVIDENCE` is inter-domain spatial contact evidence, not ligand-receptor inference.
- `PATHWAY_EVIDENCE` currently uses marker-enrichment fallback evidence unless a trusted enrichment backend is explicitly available.
- `BenchmarkST`, `SDMBench`, and `iSTBench` should not be mixed into one undifferentiated leaderboard; use `docs/validation_audits/CROSSBENCHMARK_REPRESENTATIVE_ALIGNMENT_20260602.md` for block boundaries.

CSV companion: `docs/validation_audits/representative_execution_table_20260602.csv`
