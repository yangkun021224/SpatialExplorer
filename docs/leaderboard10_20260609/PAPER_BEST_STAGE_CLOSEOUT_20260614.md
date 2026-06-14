# Paper-Best Stage Result - 2026-06-14

This is the only retained result summary for the stopped paper-best
reproduction stage. Detailed live logs, debug outputs, smoke outputs,
intermediate runlogs, unfinished scripts, and temporary tests are not retained.

## Scope

- Target: active9 paper-best metric rows, using the first-place paper tool for
  each metric.
- Not retained as active work: Representative5 all-feasible sweep, full tool
  sweep, top3 paper-tool expansion, interrupted CCST/GraphSTwithPASTE/GPcounts
  reruns.
- Publishable metrics must use real benchmark data. Smoke/debug/synthetic
  outputs are not paper metrics.

## Tool Counts At Closeout

```text
registry_tools=150
core8_agent_matrix_rows=94
active9_unique_paper_best_tools=19
active9_registry_coverage=19/19
active9_runner_or_adapter_available=19/19
```

## Results That Beat Matching Paper Targets

| leaderboard | tool | metric | Agent result | paper target | conclusion |
|---|---|---:|---:|---:|---|
| `svg_02_10x_visium_human_heart_mi` | SPARK-X | auPRC | `0.9981982010919942` | `0.996346197132054` | beat paper target |
| `sdd_istbench_dlpfc_block_f` | STAligner | NMI | `0.6305333333333333` | `0.605433` | beat paper target |
| `sdd_istbench_dlpfc_block_f` | STAligner | GC | `0.9899409334919961` | `0.984333` | beat paper target |

Do not count cross-tool wins as paper-best reproductions. For example, a high
GraphST NMI on DLPFC does not count for the GraphST ARI paper-best lane.

## Other Completed Or Partially Completed Lanes

| leaderboard | paper-best lane | result | conclusion |
|---|---|---:|---|
| `svg_01_10x_visium_mouse_brain` | SpatialDE2 auPRC | `0.9963784899447077` vs `0.99923722349399` | below target |
| `svg_01_10x_visium_mouse_brain` | GPcounts Kendall | sparse-kmeans full1050 Kendall `0.5881346996327429` vs `0.957543084667129` | below target; route caveat, not paper-default |
| `svg_02_10x_visium_human_heart_mi` | Spanve Kendall | `0.6956964126135587` vs `0.956380952380952` | below target |
| `celltype_merfish_retina` | STAMapper median Accuracy | `0.8379341050756901` vs `0.9` | below target; generic claim gate caveat |
| `celltype_merfish_hypothalamic` | STAMapper Accuracy | `0.6779705777266867` vs `0.863` | below target; generic claim gate caveat |
| `cci_dlpfc_s36b` | CellPhoneDB_v3 Avg_F1 | `0.35294117647058826` vs `0.494` | below target; claim-ready |
| `cci_mosta_s37b_detail` | SpaCCI F1 | no score, native run killed before pathway predictions | failed |
| `cci_mosta_s37b_detail` | CellPhoneDB_v3 Precision | `0.0` vs `0.418` | below target; generic p-value caveat |
| `cci_mosta_s37b_detail` | SpaTalk Recall | no score after long real run | failed/incomplete |
| `deconv_seqfish_figure3a` | RCTD JSD | `0.36165` vs `0.01` | below target; derived-truth caveat |
| `sdd_dlpfc_12_slices_crossbenchmark` | GraphST ARI | `0.5360916666666667` vs `0.545` / `0.557217` | below target |
| `sdd_dlpfc_12_slices_crossbenchmark` | DeepST NMI | `0.6052416666666666` vs `0.613` | below target |
| `sdd_dlpfc_12_slices_crossbenchmark` | BASS NMI | `0.6012000000000001` vs `0.6425` | below target; claim-ready |
| `sdd_dlpfc_12_slices_crossbenchmark` | CCST PAS/CHAOS | stopped at `2/12` subjobs | no aggregate; not claim-ready |
| `sdd_istbench_dlpfc_block_f` | BANKSY ARI | `0.28996666666666665` vs `0.5184` | below target; claim-ready |
| `sdd_istbench_dlpfc_block_f` | MENDER PAS | `0.07824033333333334` vs `0.011233` | below target; `leiden_proxy` caveat |
| `sdd_istbench_dlpfc_block_f` | GraphSTwithPASTE bASW/iLISI | interrupted after failed/stale runs | unresolved |

## Final Cleanup Decision

- The stage is stopped. Do not resume unfinished paper-best jobs unless a new
  task explicitly asks to do so.
- `outputs/` artifacts from this stage were deleted during the 2026-06-14 clean
  handoff; the metrics above are the retained result.
- Temporary scripts/tests for unfinished paper-best or all-feasible work are
  not retained. The remaining `scripts/` and `tests/` trees were left untouched
  because they are executable development and verification assets.
- Historical docs, generated JSON/CSV audits, and stale preflight/runlog files
  were removed from the current docs tree.
- Core code remained untouched during this cleanup.
