# Environment Freeze And Reproduction

Updated: 2026-06-12 cleanup addendum

Read order:

1. `consolidation_20260608/reproduction_boundary.md`
2. `consolidation_20260608/full_tool_smoke_after_all_rfixes_20260609.md`
3. `core8_minimal_repro_20260608/README.md`
4. `core8_20260608/README.md`
5. `../ENVIRONMENT_CLEANUP_20260612.md`

## Boundary

The portable environment is represented by Dockerfiles, package specs, runtime
config examples, and manifests. It does not include local benchmark data,
retained outputs, live virtual environments, model weights, or large external
resources.

Local `data/` and `outputs/` are evidence and test resources, not required
environment payloads. A reproducing user can run the environment on their own
compatible datasets, then add tool-specific external resources only for the
routes they intend to execute.

## Current Smoke

Latest connectivity smoke:

```text
tools_tested=140
pass=136
fail=0
skip=4
```

The skipped rows are network/geoblock checks.

## Cleanup Addendum

The old `docs/tool_strategy/TOOL_TAXONOMY_139.md` document was removed after a
fresh 140-tool smoke passed with `136 PASS / 0 FAIL / 4 SKIP`. Optional build
caches under `baselines/envs/gh_tarball_cache/` and
`baselines/envs/bioc_data_cache/` were also removed because they are external
rebuild aids, not environment payload. See
`../ENVIRONMENT_CLEANUP_20260612.md`.
