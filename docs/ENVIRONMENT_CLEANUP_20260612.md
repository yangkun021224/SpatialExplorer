# Environment Cleanup 2026-06-12

更新时间：2026-06-12

## Summary

Current registry status:

```text
tools_json_tools=140
unique_tool_ids=140
unique_tool_names=140
fresh_smoke_pass=136
fresh_smoke_fail=0
fresh_smoke_skip=4
```

The skipped rows are network/geoblock-sensitive API probes. They are not local
installation failures.

## Removed

- Deleted stale historical taxonomy document:
  `docs/tool_strategy/TOOL_TAXONOMY_139.md`.
- Removed ignored build caches:
  `baselines/envs/gh_tarball_cache/` and
  `baselines/envs/bioc_data_cache/`.
- Removed old Docker snapshot tags/images:
  `spatialexplorer/baselines-r-tools-full:snapshot-20260526-1230`,
  `spatialexplorer/baselines-r-tools-full:snapshot-20260526-final`, and
  `spatialexplorer/baselines-r-tools-full:snapshot-20260526-final-v2`.

The build caches were external optional offline rebuild aids and are already
documented in
`docs/environment_freeze/core8_minimal_repro_20260608/BUILD_TIME_EXTERNAL_ASSETS.md`.
After cleanup, `baselines/envs/` is approximately `280K`.

## Preserved

The following were intentionally preserved because they are current runtime,
reproduction, or retained-evidence assets:

- `src/spatial_explorer/tool_registry/tools.json`, current 140-tool registry.
- `.venv/`, about `1.4G`, the project-local Python environment.
- `.venvs/scenicplus`, `.venvs/scripro_uv310`, `.venvs/stamapper`, and
  `.venvs/r_qc_bioconda`, current side environments used by bounded tool
  routes.
- current Docker `latest` images, including
  `spatialexplorer/baselines-main:latest`,
  `spatialexplorer/baselines-r_spatial:latest`,
  `spatialexplorer/baselines-r-tools-full:latest`,
  `spatialexplorer/baselines-legacy_pyg:latest`,
  `spatialexplorer/baselines-modern_pyg:latest`,
  `spatialexplorer/baselines-cellcharter:latest`,
  `spatialexplorer/baselines-nicheformer:latest`,
  `spatialexplorer/baselines-celloracle:latest`,
  `spatialexplorer/baselines-scenicplus:latest`, and
  `spatialexplorer/baselines-deepcell:latest`.
- `data/` and `outputs/`, which are local benchmark data and retained evidence,
  not portable environment payload.

## Verification

Fresh command run after the registry/environment check:

```bash
PYTHONPATH=src .venv/bin/python scripts/smoke_test_all_tools.py \
  --workers 12 \
  --out /tmp/spatialexplorer_smoke_140.json \
  --md /tmp/spatialexplorer_smoke_140.md
```

Observed result:

```text
PASS: 136
FAIL: 0
SKIP: 4
```

Regenerated documents:

- `baselines/docs/TOOL_ENV_MATRIX.md`
- `baselines/docs/TOOL_ENV_MATRIX.json`
- `docs/tool_strategy/tool_capability_matrix.csv`
- `docs/tool_strategy/TOOL_CAPABILITY_MATRIX_AUDIT_20260602.md`

The regenerated capability audit reports `140` registry tools, `140` matrix
rows, `140` unique tool IDs, and `0` missing output contracts.
