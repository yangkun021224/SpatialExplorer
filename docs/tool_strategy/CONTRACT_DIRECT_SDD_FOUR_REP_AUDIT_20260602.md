# Contract Direct-SDD Four Representative Audit

更新时间：2026-06-02

## Scope

This audit verifies the current contract-driven direct SDD path on four representative datasets.

Command shape:

```bash
/home/indulge/envs/spatial-explorer/bin/python -u run_agent.py run \
  --dataset <dataset> \
  --user-goal "Only spatial domain detection. Do not perform downstream analysis." \
  --tool-selection-report docs/tool_strategy/tool_selection_report_dry_run_real_<dataset>.json \
  --max-steps 1 \
  --max-iterations 1 \
  --max-debate-rounds 1 \
  --fast-mode \
  --direct-mode \
  --no-scout
```

This path uses:

```text
ToolSelectionContract > DataScout > platform defaults
```

Because `--no-scout` was used, these runs specifically test `ToolSelectionContract` as the direct-SDD candidate source.

## Results

| dataset | planned step | best column | ARI | NMI | PAS | ColumnAudit | output |
|---|---|---|---:|---:|---:|---|---|
| `sdmbench_09_151673` | GraphST + BANKSY | `graphst_domains` | 0.6465 | 0.7445 | 0.019511 | OK | `outputs/contract_direct_sdd_smoke_sdmbench_09_151673_20260602` |
| `benchmarkst_mvc` | BANKSY + BASS | `banksy_domains` | 0.5587 | 0.6769 | 0.01657 | OK | `outputs/contract_direct_sdd_smoke_benchmarkst_mvc_rerun_20260602` |
| `istbench_starmap` | BANKSY + BASS | `banksy_domains` | 0.6361 | 0.6065 | 0.030359 | OK | `outputs/contract_direct_sdd_smoke_istbench_starmap_20260602` |
| `benchmarkst_mhypo_0_04` | BANKSY + ADEPT | `banksy_domains` | 0.4304 | 0.5644 | 0.046101 | OK | `outputs/contract_direct_sdd_smoke_benchmarkst_mhypo_0_04_20260602` |

CSV companion:

```text
docs/tool_strategy/contract_direct_sdd_four_rep_audit_20260602.csv
```

## Interpretation

- Four representative contract-driven direct-SDD runs completed successfully.
- All four runs used `--no-scout`, so contract reports were the active candidate evidence.
- All four runs completed `1/1` step with `0` Planner debate rounds.
- All four runs produced metric-bearing domain columns and passed ColumnAudit.
- The best columns and metrics match the guarded representative SDD evidence already recorded for these datasets.

## Limit

This audit proves the SDD contract execution bridge. It does not prove full multi-step autonomous planning, result arbitration, or prediction rendering.
