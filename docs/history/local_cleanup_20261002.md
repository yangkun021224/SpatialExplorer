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
