# CrossBenchmark Representative Alignment 2026-06-02

## Scope

Files checked:

- `data/datasets/CrossBenchmark_comparison_map.xlsx`
- `data/derived/crossbenchmark/comparison_block_summary.csv`
- `data/derived/crossbenchmark/target_to_beat_summary.csv`
- `docs/validation_audits/representative_execution_table_20260602.csv`

Purpose: verify that the four guarded representative runs are interpreted under the correct cross-benchmark comparison boundaries.

## CrossBenchmark Blocks

The frozen CrossBenchmark map defines these comparable blocks:

| Block | Scope | Status for representative interpretation |
|---|---|---|
| A. DLPFC ARI | NAR2025 + BenchmarkST, 12 single-slice DLPFC slices | Relevant to DLPFC-style ARI, but SDMBench main table has no ARI target. |
| B. DLPFC NMI | SDMBench + BenchmarkST, 12 single-slice DLPFC slices | Relevant to `sdmbench_09_151673` NMI/PAS-style validation. |
| C. DLPFC PAS/CHAOS | SDMBench + BenchmarkST, 12 single-slice DLPFC slices | PAS/CHAOS definitions still need compatibility checks before final claims. |
| D. CORE-5 ARI+NMI | DLPFC, shared subset across NAR2025/SDMBench/BenchmarkST | Candidate for strict cross-paper DLPFC target after GT consistency check. |
| E. STARmap platform trend | STARmap family, non-identical slices across papers | Platform-level trend only; do not do cell-exact joins. |
| F. Multi-slice DLPFC | iSTBench DLPFC sample1/2/3 | Separate multi-slice integration axis. |

## Representative Row Alignment

| Representative dataset | Current run role | CrossBenchmark interpretation |
|---|---|---|
| `sdmbench_09_151673` | DLPFC / Visium guarded full-flow anchor | DLPFC single-slice representative. Use for DLPFC validation; only NMI/PAS/CHAOS-style SDMBench comparisons are directly aligned unless ARI target source is separately justified. |
| `benchmarkst_mvc` | BenchmarkST STARmap adapter/platform representative | Aligns to Block E only as STARmap platform trend. It is not a cell-exact cross-paper target. |
| `istbench_starmap` | iSTBench STARmap multi-slice representative | Not one of the frozen CrossBenchmark apples-to-apples blocks except as a separate iSTBench multi-slice axis. Do not merge with single-slice STARmap rows. |
| `benchmarkst_mhypo_0_04` | BenchmarkST MERFISH hypothalamus adapter/platform representative | Useful for MERFISH targeted-panel coverage and tool-fit checks. It is not a frozen direct target-to-beat block in `target_to_beat_summary.csv`. |

## Checks

- `comparison_block_summary.csv` contains no direct MERFISH hypothalamus target block; MHypo must stay a platform/adapter representative unless a new block is explicitly created.
- STARmap block E is marked `platform_trend_only`; therefore `benchmarkst_mvc` and `istbench_starmap` must not be compared by cell-level joins.
- iSTBench is explicitly a multi-slice integration benchmark, separate from single-slice SDMBench / BenchmarkST / NAR2025.
- Existing representative execution metrics remain valid as per-run metrics; the boundary is about cross-paper interpretation, not run correctness.

## Decision

Keep the four representative runs. They cover the current pipeline better than a DLPFC-only set, but only DLPFC and STARmap trend rows should be used for CrossBenchmark claims. MHypo is a platform/adapter stress test and Novae/BANKSY tool-fit check, not a cross-paper leaderboard target.
