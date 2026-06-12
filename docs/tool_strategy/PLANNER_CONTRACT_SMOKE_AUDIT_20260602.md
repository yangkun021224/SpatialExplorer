# Planner Contract Smoke Audit

更新时间：2026-06-02

## Scope

This audit checks the first controlled runtime bridge from `ToolSelectionContract` into Planner/Orchestrator/run_agent.

The bridge remains opt-in:

```bash
run_agent.py run --tool-selection-report <tool_selection_report.json>
```

It does not directly execute dry-run rankings. Planner still receives the contract as bounded candidate evidence, then review/gating/execution remain responsible for final behavior.

## Earlier Ordinary Planner Smoke Attempt

This non-result output directory has been deleted during output cleanup because it had no `result.json`. The attempted command was:

```bash
/home/indulge/envs/spatial-explorer/bin/python -u run_agent.py run \
  --dataset benchmarkst_mvc \
  --user-goal "Detect spatial domains using the validated tool selection contract" \
  --tool-selection-report docs/tool_strategy/tool_selection_report_dry_run_real_benchmarkst_mvc.json \
  --output-dir <deleted_non_result_smoke_dir> \
  --max-steps 1 \
  --max-iterations 1 \
  --max-debate-rounds 1 \
  --fast-mode \
  --direct-mode \
  --no-scout
```

Observed:

- Data loading succeeded: `1207 cells x 1020 genes`.
- DataAnalyst validation passed.
- `ToolSelectionContract` loaded: `dataset=benchmarkst_mvc`.
- Planner saw the contract context and generated an SDD step containing `BANKSY + GraphST`.
- The run then stalled during the downstream Planner/Analyst review LLM path and produced no notebook/tool execution artifacts before manual interruption.

Interpretation:

- This did not complete a real end-to-end tool execution.
- The stall is an external LLM/API wait symptom, not a local contract parser failure.
- The generated SDD step included the contract top1 `BANKSY`, but also included `GraphST` because explicit Planner tool choices are currently not overwritten by contract candidates.
- The output directory is intentionally not retained; current `outputs/` keeps completed direct-SDD contract evidence only.

## Offline Contract Smoke

Automated test added:

```text
tests/test_planner_contract_real_reports.py
```

It uses the real report:

```text
docs/tool_strategy/tool_selection_report_dry_run_real_benchmarkst_mvc.json
```

Assertions:

- Planner prompt context includes `TOOL SELECTION REPORT`.
- Planner sees `dataset=benchmarkst_mvc`.
- With no explicit tools in a spatial-domain step, Planner candidate pool starts with:

```text
banksy, bass, graphst
```

This validates the local contract bridge without invoking LLM or executing tools.

## Current Gate

Runtime contract bridge is ready for controlled tests, but a real execution smoke should use either:

- a mocked/stubbed Planner review path, or
- a shorter deterministic direct-SDD path that bypasses external LLM review waits.

Do not treat the interrupted smoke as an algorithmic failure or metric regression.

## Direct-SDD Contract Smoke

After adding contract support to the existing direct SDD fast path, the controlled runtime smoke was rerun with:

```bash
/home/indulge/envs/spatial-explorer/bin/python -u run_agent.py run \
  --dataset benchmarkst_mvc \
  --user-goal "Only spatial domain detection. Do not perform downstream analysis." \
  --tool-selection-report docs/tool_strategy/tool_selection_report_dry_run_real_benchmarkst_mvc.json \
  --output-dir outputs/contract_direct_sdd_smoke_benchmarkst_mvc_rerun_20260602 \
  --max-steps 1 \
  --max-iterations 1 \
  --max-debate-rounds 1 \
  --fast-mode \
  --direct-mode \
  --no-scout
```

Observed:

- Direct SDD fast path selected `BANKSY + BASS` from the contract.
- Planner debate rounds: `0`.
- Step completion: `1/1`.
- Real tool evidence: `REAL_TOOL_IMPORTED: banksy`.
- Produced domain column: `banksy_domains`.
- Accuracy against `label` ground truth:
  - ARI: `0.5587`
  - NMI: `0.6769`
  - PAS: `0.01657`
- Output:
  - `outputs/contract_direct_sdd_smoke_benchmarkst_mvc_rerun_20260602/result.json`
  - `outputs/contract_direct_sdd_smoke_benchmarkst_mvc_rerun_20260602/main_notebook.ipynb`
  - `outputs/contract_direct_sdd_smoke_benchmarkst_mvc_rerun_20260602/sub_notebooks/step1_spatial_domain_detection_with_banksy_bass.ipynb`

Interpretation:

- The contract runtime bridge is now proven in a real one-step SDD execution.
- The metric matches the guarded representative BANKSY result for `benchmarkst_mvc`.
- The smoke does not prove full multi-step planning/reporting behavior; it proves the contract can drive a real direct SDD execution without relying on DataScout or Planner debate.
