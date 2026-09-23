# Full Benchmark Archive Extraction

All archive packages from the current four benchmark roots were extracted into this derived workspace.
Original files under `data/datasets/` were not modified.

## Files

- `archive_extraction_manifest.csv`: one row per top-level source archive.
- `nested_archive_manifest.csv`: recursively extracted nested archives created inside this derived tree.
- `tree_summary.csv`: extracted-file counts by benchmark plus an `__ALL__` row.
- `validation_report.md`: self-check summary.

## Rules

- This directory is derived data and can be rebuilt from `scripts/extract_benchmark_archives.py`.
- Nested archives in the derived tree are extracted recursively and then removed from the derived copy.
- Do not edit original benchmark packages to clean this workspace.

## Self-Checks

- Top-level archive extraction rows passed: 32.
- All top-level archives extracted successfully.
- Nested archives extracted successfully: 9.
- No archive files remain inside the unpacked derived tree.
- Unpacked tree contains 2142 files and 610 directories.
