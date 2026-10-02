# Local cleanup and repository tidy-up, 2026-09-30

The user asked for this on 2026-09-30. It had four parts: merge to master, keep the repository private, remove old
versions that could mislead, and tidy the 587 GB working copy. `outputs/final_19_benchmark_20260928`, the
environments and anything needed for reproduction were kept. The user chose each deletion in the lists below;
only items that are provably safe were removed without asking.

## GitHub
- `trace-st-minimal-merge` was fast-forwarded into `master`, and `master` is now the default branch. The repository
  was already private and stays private.
- Deleted `fix/run1-round1`: it had no commits outside master.
- Deleted `trace-st-integration`: 87 commits outside master, superseded by the minimal merge. The user chose to
  archive it first. The complete history is in `archive/git/trace-st-integration_20260930.bundle` (18.7 MB,
  gitignored; a test clone restored head 358b013 with 580 commits). On 2026-10-02 the bundle was moved out of the
  working copy; see `local_cleanup_20261002.md`.
- Deleted 16 internal milestone tags whose messages quote metrics from earlier protocols. They are listed in
  `removed_tags_20260930.md` and can be restored; every commit is still in master. Kept `freeze-run19-20260929`
  (this release) and `freeze-run19-20260625` (the previous release, described in the README with its archives).
- Removed `交接文档_20260914.md` and `交接文档_20260916.md` from the working tree; they remain in git history.
  The 09-16 document carries the voided SDD 0.5786.

## Local deletions
| item | size | why it was safe |
|---|---:|---|
| `spatial_domains.h5ad` (top level, 2026-07-14) | 1.8 GB | stray file; no code or doc referenced it (already flagged in the 09-16 handoff) |
| `outputs/image2_test_20260929` | 7 MB | a one-off image API test |
| worktree `../SE_wt_ensemble` + branch `deconv-ensemble` | 35 MB | branch fully merged, no uncommitted or ignored files |
| `outputs/final_19_benchmark_20260928_attempts` | 48.0 GB | user decision; failed and superseded attempts, their "before" numbers are in RUN_NOTE |
| 4 unreferenced dev regression runs (`core8_e2e_regress_20260928_stream`, `_stream2`, `core8_e2e_regress_20260927_plancons`, `core8_e2e_20260928_full_visual`) | 9.4 GB | user decision; no doc or script references them |
| 105 tool temp dirs (`*_deconv_adapter_<8 chars>`) in 7 `full_20260923_deconv_*` runs | 76.7 GB | user decision, then verified. They were moved aside and `o1_deconv_ensemble.py --final` rerun: its three outputs and its stdout were byte-identical to the run before the move, which was itself identical to the 09-24 files (L2 PCC 0.8479, JSD 0.2888). Every `deconvolution_result.v1.csv` and `score.json` the script reads is kept. The list is in `deconv_temp_dirs_removed_20260930.json`. |
| 12 raw-data zips already unpacked beside themselves | 7.5 GB | user decision; each entry was checked on disk with the same size just before deletion. The 54 zip names referenced in code were all kept, even when unpacked. The list is in `data_zips_removed_20260930.txt`. |

## Kept on purpose
- `outputs/final_19_benchmark_20260928` (the verified baseline).
- The evidence directories that preregs, verifiers and headline scripts read, among them `full_20260923*`,
  `tool_matrix_20260923`, `repeat_20260925_celltype_r2/r3`, `sdd_deployed_path_20260927`,
  `core8_e2e_regress_20260927_gstbst`, `delivery_rule_heldout_20260929` and the result files of every deconvolution run.
- `outputs/runs/run20_trace_st_20260913` and `run21_rest7_20260916` (32 GB). The user chose to keep them because
  several September analysis scripts default to them.
- All unpacked data; every zip that code names; `.venvs`, `.venv`, `tools` model weights, `vendor`, `vendored`,
  `baselines`.

## A mistake caught on the way
The first version of the zip check matched code references with a malformed regex. `git grep` failed and returned
nothing, so no zip counted as "named in code", and 31 zips (28.7 GB) looked deletable. The failure was noticed before
anything was deleted. The check now asserts that the grep succeeded and found the known names, and after the fix 12
zips (7.5 GB) qualified.

## Size
- Before: 570.2 GB on disk. A per-directory scan reported 587.3 GB because 17.1 GB of SCRIPro reference files
  (`hg38_scripro.h5` and `mm10_scripro.h5`) are hard-linked into both `data/functions/grn/tools/runtime_resources/` and
  `.venvs/scripro_uv310/…/lisa/data/`, and that scan counted them twice. Windows Explorer's 586 GB counts them twice as well.
- After: 426.8 GB (one `du -s` over the whole directory, 2026-09-30). Freed: 143.4 GB, matching the per-item total.
  The hard-linked files are intact.

## Second round (2026-09-30 03:1x–03:30, user decision)
The user asked which of `outputs/` must stay. Every script on the path to a reported number was traced:
- `headline_table.py` reads `full_20260923/<function>/*/score.json` and the JSONs listed below it.
- `o1_deconv_ensemble.py` reads the five pooled deconvolution runs.
- `o2_svg_ensemble.py` reads `full_20260923_svg_*` and `full_20260923`.
- `o3_sdd_consensus_eval.py` reads `matrix`.
- `sdd_deployed_path.py` reads `tool_matrix_20260923/_sdd_run` and `core8_e2e_regress_20260927_gstbst`.
- `celltype_member_scores.py` reads the member predictions in `full_20260923` and `repeat_20260925_celltype_r2/r3`.
- `verify_run19.py` reads `sdd_deployed_path_20260927`.
- `adjudicate_nonvisium_delivery.py` reads `delivery_rule_heldout_20260929`.

Everything not on those paths was deleted, as the user chose:

| item | size |
|---|---:|
| process runs: `core8_e2e_20260923`, `core8_e2e_regress_20260924`, `_20260925`, `_20260925b`, `full_20260923_cci_cp10k`, `dataset_matrix_20260923`, `dataset_matrix_20260923_cci_native` | 26.3 GB |
| early deconvolution attempts outside the pooled five (`full_20260923_deconv_{stride,stride_sb,stride_default,rctd,rctd_full,cell2location}`) | 0.9 GB |
| small process dirs (`consensus`, `simple_flow_test_20260923`, `deploy_check_20260924`, `probes`, `blind_k`, `logs`, `tool_matrix_20260923_factor_naming`) | 0.6 GB |
| `outputs/runs` (run20, run21). Scripts that still default to them: `build_core8_table.py`, `benchmark_validity_check.py`, `adjudicate_member_agreement.py`, `coldstart_effect_probe.py`. They no longer run without an explicit `--run-dir` / `RUN19_OUT`. | 32.3 GB |
| 32 SpatialDWLS temp input dirs (`spatialdwls_sb_<8 chars>`: sc.mtx, st.mtx, …), removed with the same check as before: moved aside, `o1_deconv_ensemble.py --final` rerun, three outputs and stdout byte-identical | 9.3 GB |

Checks after this round:
- `headline_table.py` was rerun from what remains, with the adopted inputs (L2 deconvolution, SVG ensemble, SDD v1–v4b and deployed path). The regenerated table is byte-identical to `docs/tier2/headline_table.md`.
- `verify_run19.py outputs/final_19_benchmark_20260928` reports VERIFIED: 19/19, DLPFC 12 slices equal to the replay (mean 0.5544), 18 SDD rows.

Sizes: `outputs/` went from 155.1 GB to 87.0 GB, and the whole working copy is about 359 GB.

## Third round: data/ (2026-09-30 03:4x, user decision)
The pipeline registry (`run_agent.DATASETS`, 229 entries) and the code paths were traced against `data/`. The user
chose to delete these unused items:

| item | size | why nothing depends on it |
|---|---:|---|
| `data/functions/grn/tools/runtime_resources/scenicplus_resources` (cisTarget region-vs-motif rankings and scores, `.feather`) | 46.2 GB | Used only by the SCENIC+ adapter. The registry marks SCENIC+ `deployment_in_progress_requires_multiome_and_cistarget_resources`, none of the datasets has ATAC, and it never ran in any result. The files are public on aertslab. |
| `data/functions/grn/raw/test_inputs/dictys_inputs`, `scenicplus_inputs` | 8.4 GB | Test inputs for Dictys and SCENIC+, which both need multiome input and are not deployable. |
| `data/benchmarks/nar2025/data` | 23.7 GB | No registered dataset points into it; the one NAR entry uses `nar2025/code`, which is kept. Only data-inventory and manifest scripts name it. Public benchmark data. |
| 6 zips already unpacked beside themselves (checked entry by entry just before deletion) and the SPACEL `scripts.zip` (the paper's code bundle, which the pipeline does not use) | 16.1 GB | `unpacked_paths.py` uses zip names only to find the unpacked directory and never opens a zip. |

Kept by the user's choice: the pathology foundation-model weights in `tools/` (27 GB). No pipeline step calls
them (only `smoke_test_all_tools.py` loads them), and several are gated on HuggingFace.
Kept because deleting would free nothing: `SCRIPro_references` (17.2 GB), hard-linked with the scripro environment.

Checks after this round:
- `verify_run19.py` reports VERIFIED.
- `headline_table.py` regenerates the table byte-identical to the committed one.
- `registry_availability.py` reports 160 of 161 available, the same as before. The missing one, MENDER frontal cortex,
  was missing before the cleanup.
- The full test suite result is recorded below.
- The full test suite gave 2579 passed, 35 skipped and 1 failed:
  `test_heavy_grn_probe_distinguishes_partial_scenicplus_resources`.
  - The test runs the probe against the real `data/`. Until this round the resources were present, so it always
    took the "ready" branch. Its "missing" branch allowed two statuses but expected only one stage text, and it
    had never run.
  - The probe was right: with the whole directory gone it reports `missing_runtime_requirements` /
    `blocked_until_scenicplus_runtime_requirements_exist` / `do_not_auto_select…`. The test now expects the stage
    text that belongs to each status.
  - Deleting the resources does not change the 19 final runs. Their GRN candidate list was
    {arboreto_grnboost2, genie3, celloracle, scripro} every time and never included SCENIC+. All 19 used
    arboreto_grnboost2. No selection code reads the SCENIC+ resource files.
- Final size: 264.3 GB (one `du -s`, hard links counted once). Windows Explorer shows about 281 GB because it counts
  the 17 GB of SCRIPro hard links twice.
