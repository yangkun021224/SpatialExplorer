# Git Status Cleanup Plan 2026-06-12

This note records the safe interpretation of the current `git status` after
the representative5 closeout and documentation cleanup. It is a guardrail
against cleaning the workspace by accidentally deleting current project work.

## Current Status

Before the closeout commits, the concise status still contained hundreds of
entries across modified tracked files, deleted historical files, and new
source/docs/tests. After removing nonessential local logs and ignoring vendor
cache payloads, those entries should be treated as stage work to review and
commit by group, not as files to blanket-delete.

This is expected for the current stage. The worktree contains a large,
uncommitted project evolution: Agent runtime modules, Core5 adapters/scorers,
runner scripts, tests, Docker manifests, current documentation, and cleanup of
obsolete historical files.

## Safe Cleanup Already Applied

- `docker/core5/vendor/` is now ignored by git.
- `docker/core5/vendor/giotto-suite/*.tar.gz` is documented as an external
  build-time Giotto resource in
  `docs/environment_freeze/core8_minimal_repro_20260608/BUILD_TIME_EXTERNAL_ASSETS.md`.
- Existing ignores for `data/datasets/`, `data/derived/`, `outputs/`,
  `.venvs/`, logs, and Python caches remain in force.

## Keep As Project Work

Do not delete these just to make `git status` shorter:

- `src/spatial_explorer/agent_runtime/`
- `src/spatial_explorer/core5/`
- new `scripts/build_agent_runtime_*.py`,
  `scripts/run_agent_function_*_contract.py`, and scorer/audit scripts
- new and modified `tests/test_agent_runtime_*.py`, `tests/test_core5_*.py`,
  and function bridge tests
- `docs/leaderboard10_20260609/`
- `docs/STAGE_CLOSEOUT_20260611.md`
- `docs/STAGE_REPORT_20260612_REPRESENTATIVE5_CLOSEOUT.md`
- `docs/NEXT_STAGE_AGENT_SELECTION_OPTIMIZATION_PLAN_20260612.md`
- `docs/NEXT_API_DETAILED_HANDOFF_CURRENT.md`
- `docker/core5/` Dockerfiles and install scripts, except ignored local vendor
  payloads

These are current-stage source, evidence, or reproducibility files. They should
be reviewed and committed together or split into logical commits, not removed.

## Deleted Tracked Files

The deleted tracked files are mostly old root-level handoff/status documents,
old `docs/history/` files, toy/background data, and superseded benchmark
supplement files. Treat these deletions as cleanup intent unless a specific
file is proven to be required by code or current documentation.

Important deleted groups:

- root historical docs such as `HANDOFF.md`, `PROJECT_STATUS.md`,
  `ENVIRONMENT_REPORT.md`, and old root `README.md`
- old `data/spatialbench/` paper text/ground-truth toy files
- old `data/spatial/` background placeholders
- superseded `docs/history/`
- old benchmark supplementary CSVs that should not be part of the portable
  environment boundary

## Do Not Use Destructive Git Cleanup

Do not run:

```text
git reset --hard
git checkout -- .
git clean -fd
git clean -fdx
```

Those commands would remove or revert current project work, tests, docs,
Docker specs, and possibly retained evidence.

## Recommended Path To A Clean Status

1. Finish the current-stage review.
2. Run focused tests and report generation checks.
3. Stage the intentional groups explicitly:
   - source and tests
   - scripts
   - current docs and generated JSON/CSV reports that are meant to be tracked
   - `.gitignore`
   - intentional deletions of obsolete tracked files
4. Commit as one closeout commit or split into logical commits:
   - Agent runtime/Core5 framework
   - representative5 report/docs
   - environment and reproducibility docs
   - old-file deletion cleanup
5. Re-run `git status --short --untracked-files=all`.

Only after those steps should the repository be expected to be clean.

## Current Scientific Checkpoint

Git cleanup must preserve the current scientific checkpoint:

```text
representative_claim_ready=5/5
paper_targets_beaten=5/16
top1_metric_best_hit=1/5
topN_metric_best_coverage=5/5
full_active9_run_started=false
```

The next technical stage is Agent tool-selection/config optimization, not
full active9 execution.
