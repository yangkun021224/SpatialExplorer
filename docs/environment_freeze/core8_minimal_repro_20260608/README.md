# SpatialExplorer Core8 Minimal Repro Package

Generated: 2026-06-08

This package is the clean reproducibility handoff for the Core8 / 94-row tool matrix.

It intentionally contains two core folders plus this top-level README:

```text
01_environment_reproduction/
02_external_resources/
```

It does not contain virtual environments, benchmark data, retained outputs, Docker image tarballs, or large runtime resources.

The large 104 GB freeze at `F:\Resource\SpatialExplorer_Core8_Runtime_Freeze_20260608` is an archival rollback snapshot. This minimal package is the preferred public-style reproduction handoff.

## What To Use

- Use `01_environment_reproduction/` to rebuild the Docker/conda/Python/R runtime.
- Use `02_external_resources/` to download or restore tool-specific external resources and user/benchmark input data.

## Boundary

- Environment config belongs in `01_environment_reproduction/`.
- Runtime resources and user data stay outside the environment and are documented in `02_external_resources/`.
- Any single file or input package `>=300 MB` must be external.
- Any item `>=500 MB` must be explicitly documented with source URL/path and restore instructions.
