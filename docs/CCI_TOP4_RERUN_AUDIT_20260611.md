# CCI Top4 Rerun Audit 2026-06-11

## Scope

This audit records the repaired paper-aligned CCI top4 rerun for
`cci_mosta_s37b_detail` on the MOSTA S37B detail benchmark.

Run package:

`outputs/agent_runtime_representative_top4_20260611/cci_only_paper_aligned_fix2_20260611/`

Inputs:

- expression CSV: `data/datasets/Cell_Communication/data/E10.5_E2S1.MOSTA_exprsn_df.csv`
- prepared H5AD: `data/derived/agent_runtime_prepared_inputs/cci/E10.5_E2S1.MOSTA_exprsn_df.h5ad`
- paper truth JSON: `data/derived/cell_communication_trials/table_s3_pathway_truth.v1.json`
- method config: `data/derived/cell_communication_trials/cci_mosta_s37b_paper_aligned_top4_method_config_20260611.v1.json`

## Execution Summary

The executor ran the planned top4 candidates with `--max-workers 4`.
The first raw execution completed all four planned commands, then a second
executor pass refreshed post-run validation and arbitration after fixing the CCI
metric-key mapping.

Postrun files:

- `outputs/agent_runtime_representative_top4_20260611/cci_only_paper_aligned_fix2_20260611/postrun/agent_runtime_postrun_execution.v1.json`
- `outputs/agent_runtime_representative_top4_20260611/cci_only_paper_aligned_fix2_20260611/postrun/agent_runtime_postrun_claim_gate.v1.json`
- `outputs/agent_runtime_representative_top4_20260611/cci_only_paper_aligned_fix2_20260611/postrun/cci_mosta_s37b_detail/arbitration.v1.json`
- `outputs/agent_runtime_representative_top4_20260611/cci_only_paper_aligned_fix2_20260611/postrun/REPRESENTATIVE_TOPN_STATUS_REPORT.md`
- `outputs/agent_runtime_representative_top4_20260611/cci_only_paper_aligned_fix2_20260611/postrun/REPRESENTATIVE_TOP4_PAPER_TARGET_GAP_REPORT.md`

Final postrun status:

- task claim-ready: `1/1`
- ranked candidates: `2/4`
- blocked candidates: `2/4`
- selected candidate: `spatialdm`
- selected metrics: `f1=0.2978723404255319`, `precision=0.5`, `recall=0.21212121212121213`

## Candidate Outcomes

| rank | tool | runtime status | artifact validation | claim status | metrics |
|---:|---|---|---|---|---|
| 1 | `spacci` | R subprocess timed out after 3600 seconds, then fallback retained spatial-contact proxy | failed | blocked | no paper metric JSON |
| 2 | `commot` | completed native COMMOT score run | passed | ranked but not claim-ready | f1 `0.2692307692307693`, precision `0.3684210526315789`, recall `0.21212121212121213` |
| 3 | `cellphonedb` | completed but fallback retained spatial-contact proxy | failed | blocked | no paper metric JSON |
| 4 | `spatialdm` | completed native SpatialDM paper-aligned run | passed | claim-ready and selected | f1 `0.2978723404255319`, precision `0.5`, recall `0.21212121212121213` |

## Paper Target Gap

| metric | paper best method | paper best | selected tool | selected value | gap | beat |
|---|---|---:|---|---:|---:|---|
| F1 | SpaCCI | 0.523 | SpatialDM | 0.2978723404255319 | -0.225127659574 | no |
| Precision | CellPhoneDB_v3 | 0.418 | SpatialDM | 0.5 | 0.082 | yes |
| Recall | SpaTalk | 0.886 | SpatialDM | 0.21212121212121213 | -0.673878787879 | no |

The selected Agent result beats the collected paper best on Precision only.
It does not beat paper best F1 or Recall.

## Parser-Fix Bounded SpaCCI Follow-Up

Follow-up package:

`outputs/agent_runtime_representative_top4_20260611/cci_only_spacci_parserfix_bounded_20260611/`

This follow-up reused the completed top4 evidence where possible and reran the
SpaCCI candidate with a bounded diagnostic configuration:

- `max_cells=96`
- `percentage=10.0`
- `database=Cellinker`
- `species=Mouse`
- `timeout_seconds=900`

The rerun produced retained native SpaCCI p-value output and passed artifact
validation. It is real Agent execution evidence, but it is explicitly bounded
and is therefore not a paper leaderboard claim.

Current bounded follow-up status:

- task claim-ready: `0/1`
- ranked candidates: `3/4`
- blocked candidates: `1/4`
- metric-best selected candidate: `spacci`
- best claim-ready candidate: `spatialdm`
- blocked candidate: `cellphonedb`

| candidate role | tool | claim-ready | F1 | Precision | Recall |
|---|---|---:|---:|---:|---:|
| metric-best bounded diagnostic | `spacci` | no | 0.4375 | 0.45161290322580644 | 0.42424242424242425 |
| best formal claim-ready candidate | `spatialdm` | yes | 0.2978723404255319 | 0.5 | 0.21212121212121213 |
| ranked but not claim-ready | `commot` | no | 0.2692307692307693 | 0.3684210526315789 | 0.21212121212121213 |

The bounded SpaCCI result improves the metric-best F1/Recall relative to
SpatialDM, and beats the collected paper-best precision target when considered
as a diagnostic output. It must remain non-claim-ready because the method config
records bounded execution (`max_cells_for_bounded_parserfix_rerun=96`) and the
metric claim gate marks `not_benchmark_method_output=true`.

The regenerated reports make this distinction explicit:

- `postrun/REPRESENTATIVE_TOPN_STATUS_REPORT.md` shows
  selected tool `spacci` and best claim-ready tool `spatialdm`.
- `postrun/REPRESENTATIVE_TOP4_PAPER_TARGET_GAP_REPORT.md` reports selected,
  metric-best, and best-claim-ready values separately for each paper target.

### Parser-Fix Scale Sweep

Additional diagnostic sweep package:

`outputs/cci_spacci_parserfix_scale_sweep_20260611/`

The sweep ran SpaCCI with the same parser-fix path at `max_cells=192` and
`max_cells=384`, using the same MOSTA S37B representative dataset and paper
truth. Both runs produced retained native p-value output and real paper-truth
metrics, but both remain bounded and non-claim-ready.

| run | claim-ready | raw p-value rows | selected LR rows | F1 | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|
| `max_cells_96_representative_bounded` | no | 6132 | 626 | 0.4375 | 0.45161290322580644 | 0.42424242424242425 |
| `max_cells_192_scale_sweep` | no | 9926 | 785 | 0.41935483870967744 | 0.4482758620689655 | 0.3939393939393939 |
| `max_cells_384_scale_sweep` | no | 13763 | 1179 | 0.4126984126984127 | 0.43333333333333335 | 0.3939393939393939 |
| `spatialdm_claim_ready_baseline` | yes | n/a | 461 | 0.2978723404255319 | 0.5 | 0.21212121212121213 |

The scale sweep shows the parser-fix SpaCCI path is stable beyond 96 cells, but
larger bounded subsets did not improve F1 or Recall. The current best bounded
SpaCCI diagnostic point remains `max_cells=96`, and SpatialDM remains the best
formal claim-ready CCI candidate.

## Root-Cause Findings

### CCI Metric-Key Mapping

The core CCI scorer emits lowercase runtime metric keys:

- `f1`
- `precision`
- `recall`

The post-run scorer/arbitration layer previously looked for paper-style keys:

- `F1`
- `Precision`
- `Recall`

That mismatch incorrectly blocked otherwise valid SpatialDM and COMMOT metrics.
The mapping is now corrected so paper metric names map to runtime scorer keys.
Regression coverage was added for CCI arbitration with lowercase core scorer
metrics.

### SpaCCI Timeout

SpaCCI did not produce `spacci_raw_pvalue_df.csv` within the configured
`timeout_seconds=3600`. The adapter then retained the spatial-contact proxy
fallback. That fallback is route evidence only and must not be counted as a CCI
paper leaderboard claim.

The timeout occurred in the R layer:

`run_SpaCCI(..., analysis_scale = "global")`

Current full-protocol settings used for this rerun:

- species: `Mouse`
- database: `Cellinker`
- percentage: `0.0`
- max cells: uncapped through CLI `--max-cells 0`
- max interactions: uncapped through CLI `--max-interactions 0`
- timeout: `3600` seconds

The next SpaCCI work should be a bounded parameter sweep on the same data to
find a real p-value-producing configuration before rerunning the full top4.

### SpaCCI Parser Fix

The bounded follow-up showed that SpaCCI can produce native p-value rows on this
dataset. The earlier failure was not only runtime scale: the parser also did not
accept Cellinker raw columns `Ligand_symbol` and `Receptor_symbol`, and it did
not split underscore-delimited interaction names such as `Sema3c_Plxnd1`.

The parser now:

- reads `Ligand_symbol` and `Receptor_symbol`
- falls back to splitting `interaction_name` on `-` or `_`
- persists timeout stdout/stderr logs when the SpaCCI subprocess times out

Regression tests cover Cellinker symbol-column parsing, CellPhoneDB-style
interaction-name parsing, generic p-value exposure, and timeout log persistence.

### COMMOT Claim Gate

COMMOT completed and produced real score rows, but the adapter intentionally
marks the output as score-only:

`not_benchmark_method_output=true`

The current COMMOT path does not produce a verified p-value or q-value layer.
It can be used as native execution evidence and ranked as a secondary scored
candidate, but it must remain non-claim-ready for paper-aligned leaderboard
claims until a statistical decision rule is implemented and validated.

### CellPhoneDB Fallback

CellPhoneDB completed with fallback/proxy output rather than a retained
paper-aligned CCI result. For this mouse MOSTA dataset, this is consistent with
the current CellPhoneDB path being less compatible with mouse symbols/database
scope. It must not be counted as a valid paper-aligned claim.

## Current Scientific Interpretation

The CCI top4 flow is now executable and claim-gated rather than proxy-gated.
It found one valid claim-ready candidate, SpatialDM. The result is scientifically
usable as a real Agent-selected CCI run on the selected representative dataset,
but it is not yet strong enough for the intended paper claim because it beats
only one of three collected paper-best targets.

The parser-fix bounded SpaCCI follow-up is a useful optimization signal: the
Agent can now retain and score real SpaCCI p-value output on the representative
dataset. However, the current bounded SpaCCI run must be described as diagnostic
evidence, not as a formal paper-aligned claim.

## Recommended Next Steps

1. Do not immediately run a long full-protocol SpaCCI job solely based on the
   current scale sweep: 192/384 cells are stable but did not improve F1/Recall.
2. If CCI remains the active optimization target, test method settings that are
   more likely to change biology rather than only input size, such as
   `percentage`/p-value threshold/database variants, while keeping bounded
   diagnostics non-claim-ready.
3. Attempt one full-protocol SpaCCI rerun only after a bounded diagnostic setting
   improves the metric profile enough to justify the runtime. A full claim
   requires no bounded max-cell or max-interaction limits and a passing method
   claim gate.
4. Keep SpatialDM as the current best formal claim-ready CCI result unless a
   full-protocol SpaCCI or another candidate passes the paper claim gate.
5. Treat COMMOT as ranked but non-claim-ready until its adapter emits a verified
   p-value/q-value decision layer rather than score-only evidence.
6. Preserve the selected/metric-best versus best-claim-ready distinction in all
   representative leaderboard summaries.

## Verification

Targeted verification after fixes:

`/home/indulge/envs/spatial-explorer/bin/python -m pytest tests/test_agent_runtime_scored_candidate_arbitration.py tests/test_agent_runtime_scorer_preflight.py tests/test_agent_runtime_artifact_validators.py::test_validate_cci_metrics_accepts_core_pathway_f1_schema tests/test_agent_runtime_scorer_dispatch.py tests/test_agent_runtime_executor.py tests/test_agent_runtime_postrun_claim_gate.py -q`

Result: `62 passed`.
