# Process files moved out of the working copy, 2026-10-02

The user asked for this on 2026-10-02, after the release freeze and upload: move the process files that are not part
of the published code out of the repository, to the maintainer's local folder `F:\Resource\SpatialExplorer_过程归档`
(not distributed). Nothing was deleted. Every moved file was checksummed before the move and matched afterwards
(58 of 58); the emptied `.docs_backup/` and `archive/` directories were removed.

| item | was at | in git | what it is |
|---|---|---|---|
| `交接文档_20260924.md`, `交接文档_20261002.md` | repository root | tracked until this commit | session handoff notes (Chinese); their earlier versions stay in git history |
| `task_plan.md` | repository root | tracked until this commit | the June–July plan; its numbers predate the final protocol, and the reported values are in `docs/tier2/headline_table.md` |
| `.planning/` (16 plans, 53 files) | repository root | gitignored | scratch plans. The pre-registrations drafted there are in `docs/tier2/prereg/`; the tracked SDD seed pre-registration also carries its 2026-09-12 correction, which the draft lacks |
| `docs_before_cleanup_20260922.tar.gz` | `.docs_backup/` | gitignored | the backup taken before the 2026-09-22 docs cleanup; 61 of its 179 files are not in git |
| `trace-st-integration_20260930.bundle` | `archive/git/` | gitignored | the only copy of the deleted `trace-st-integration` branch (head 358b013, 580 commits) |

References that pointed at these files were updated:
- `README.md` and `docs/RELEASE_NOTES_draft.md` cite `outputs/final_19_benchmark_20260928/RUN_NOTE.md` (shipped in
  `SE_repo_results_final19.tar.zst`) instead of the handoff sections 〇·零·一 and 〇·零·三. The run note holds the same
  record: the run, its verification, every fix made while it ran, and the prediction panels.
- `docs/README.md` and `local_cleanup_20260930.md` give the new location of the docs backup and of the bundle.
- The docstrings of `scripts/sdd_consensus_verify.py` and `scripts/svg_consensus_probe_pool.py` cite the tracked
  pre-registrations instead of `.planning/`.

Kept: `README.md`, `REPRODUCE.md`, `THIRD_PARTY_NOTICES.md` and `LICENSE`, which are part of the release.

## Second part (2026-10-02, user decision)

After an inventory of the working copy, the user chose the following.

Moved out of the repository, to `retired_from_repo/` in the same folder with their paths kept (22 files, checksums
matched after the move):
- `setup.sh`, the April setup script. It calls `scripts/run_spatial_analysis.py`, which no longer exists, and neither
  README nor REPRODUCE uses it.
- 21 process notes from `docs/tier2/`, written 2026-09-20 to 09-24, that no code or other document cites:
  `NEXT_STEPS_20260921.md`, `data_collection_status_20260922.md`, `data_integrity_20260922.md`,
  `data_reorg_20260921/` (7 files), `data_restructure_20260922/` (2), `data_unpack_20260922/` (4),
  `benchmark_survey_20260920.md`, `benchmark_paper_links_20260920.md`, `cci_baseline_collection.md`,
  `pipeline_walkthrough_cn.md` and `baseline_landscape_19.md`.

`docs/README.md`, which still described the state of 2026-09-22, was rewritten as an index of the release, and
`docs/env/README.md` now says which of the unused environments code still names.

Deleted (none of it in git):

| item | size | why nothing depends on it |
|---|---:|---|
| `.venv` | 1.31 GB, 30,950 files | no code, `.env.local` entry or scheduler file names it, and no release archive contains it |
| `.venvs/istbench_scib_py311`, `paperbest_graphst_py311`, `paperbest_py311` | 2.45 GB, 39,292 files | the same; `quick_env_check.py` and `make_release_archives.sh` list other environments only |
| `logs/` | 92 KB, 292 files | header-only stubs written by the vendored cellvoyager logger, which recreates the directory |
| `.env.local.bak_20260912`, `.env.local.bak_qualityfix_20260912` | 6 KB | identical old copies of the key file; code loads `.env.local` by name only |
| `.benchmarks/`, `.worktrees/`, `downloads/` | 0 | empty directories (`downloads/` held only an empty `tf215_cuda_wheels/`) |

Freed: about 3.76 GB.

## Third part (2026-10-02)

The user asked that archiving take only process files and leave alone anything the environments or the reproduction
depend on, and left the choices to me.

- Moved out, to `retired_from_repo/docs/`: `docs/DATASETS.md` and `docs/ENVIRONMENT_AND_REPRODUCING.md`, two notes
  from the 2026-06-14 handoff. The first describes the `data/datasets/` layout that the 2026-09-21 reorganisation
  replaced. The second gives the baseline machine's paths and is superseded by `REPRODUCE.md`, `docs/env/` and
  `scripts/release/activate.sh`. No code reads either; two scripts name a different file, `data/datasets/DATASETS.md`.
  README's data line now points to the archive table in `REPRODUCE.md`. The comment in `scripts/smoke_in_docker.sh`
  that sent readers to the environment note for building images (the note says nothing about Docker) now names the
  two compose files.
- `docs/RELEASE_NOTES_draft.md` is now `docs/release/RELEASE_NOTES_20260930.md`. It is no longer marked as a draft,
  the two items it listed as still open (the environment archives and the merge into `master`) are marked done, the
  `-p1` patch is described, and the test count is the release's (2589 passed, 35 skipped).
- Kept: the Docker files. The user had first chosen to retire `docker/core5/` and `.dockerignore`; it then emerged
  that `docker/core5/vendor/` is part of the released `SE_repo_toolsrc.tar.zst` (and `make_release_archives.sh` packs
  it), and that `scripts/smoke_in_docker.sh` uses the images of both `docker/core5/` and `baselines/docker/`. Moving
  half of that development route would break it, so all of it stays.
- Kept: the four top-level JSON files under `docs/` that only June audit scripts and their tests read. Moving them
  would change the test suite.

Checks after this part, with the release's own commands (`REPRODUCE.md`, level 1): `verify_run19.py` reports
VERIFIED, and `headline_table.py` regenerates `docs/tier2/headline_table.md` byte-identically.

## Fourth part: audit of the working copy (2026-10-02)

The user asked whether the repository meets the requirements for publishing the baseline, and whether anything
unrelated was left in it.

- Code: since `freeze-release-20260930-p1` only two docstrings and one shell comment changed, and `setup.sh` left, so
  the published code archive matches the code functionally.
- Secrets: no current key value and no common key format in any tracked file, or anywhere in the git history of all
  refs (what the public history bundle holds). The four format hits were task identifiers (`task-41-…`) in a design
  note deleted in May.
- Links: README, REPRODUCE, the release documents and `docs/env/README.md` name no missing path.
- Moved out, to `retired_from_repo/src/spatial_explorer/tool_registry/`: four registry snapshots from April and May
  (`tools.json.bak_pre_add_missing`, `tools.json.bak_pre_prune_191`, `verified_tools.json`,
  `verified_tools_linux_2026-04-23.json`). No code reads them, and the package-data rules do not include them.
- Left as they are:
  - `.DS_Store`, `.ipynb_checkpoints`, `*.orig` and similar files inside upstream raw data
    (`data/functions/deconv/raw/SpatialBenchmarking`) and third-party sources (`baselines/tools_src`, `vendor/`,
    `tools/baysor`). They are part of the released archives, and upstream data is not edited.
  - Every `outputs/` entry: all are in the released evidence archive, except `release_lists`, which
    `verify_release_archives.sh` reads.
  - The empty `data/tools`, which `make_release_archives.sh` packs.
- Tests: the full suite on this tree gives 2589 passed and 35 skipped, the same as at `-p1`.
- Not changed here, for the owner to decide: `THIRD_PARTY_NOTICES.md` covers only the two vendored packages in git,
  not the third-party sources that `SE_repo_toolsrc.tar.zst` redistributes; and the headline documents and 34 of the
  35 pre-registrations are written in Chinese.
