# Core8 Environment Freeze - 2026-06-08

This directory records the verified 94-row Core8 / 82 feasible Agent-tested runtime state before the later 2026-06-12 environment cleanup.

Freeze identity:
- `core8-runtime-freeze-20260608`
- "94" means 94 rows in the Core8 tool/resource matrix, not 94 independent virtual environments.
- The countable executable state is 82 feasible Agent-connected tools with retained real-data Agent outputs; blocked/resource/proxy rows are not counted as failed executable tools.

Protected runtime:
- `/home/indulge/envs/spatial-explorer`
- Project `.venvs` used by Core8/GRN/QC/SDD auxiliary routes.
- Isolated side environments used by selected tools, such as CellOracle, SCENIC+, DeepCell/Mesmer, CellBender, and R/QC routes.
- Runtime-resource shelves copied separately from benchmark data.

Protected evidence:
- Retained Core8/Core7/GRN outputs under `outputs/`

External data:
- `data/` is not part of the environment freeze.
- `data/` is referenced by manifests only and must not be bundled into runtime Docker images.
- Users can run the environment with their own data, provided their inputs satisfy the relevant Agent/function contracts.
- Reproducing the exact retained benchmark outputs requires the same benchmark inputs; environment reproduction itself does not.

Runtime resources:
- Some tools need reference files, motif/ranking databases, model checkpoints, local source trees, or system helper binaries in addition to Python/R packages.
- These resources are kept under `runtime_resources/` in the freeze bundle, not mixed into benchmark `data/`.
- Heavy examples include SCENIC+ cisTarget feather databases and SCRIPro/LISA `.h5` references.
- If a resource is missing on a new machine, download it separately and place it at the documented external resource path before running that tool.
- See `EXTERNAL_RUNTIME_RESOURCES.md` for tool-specific download links, target paths, and environment variables.

Portability:
- The copied virtual environments are an exact WSL filesystem freeze, not a universal lockfile.
- Some shebangs, editable installs, and file URLs may reference `/home/indulge`, `/mnt/f/resource`, or temporary build paths.
- For a clean machine, use the manifests and environment files to rebuild or remap paths rather than assuming `pip install -r spatial-explorer.pip-freeze.txt` is sufficient.

No deletion, compression-in-place, Docker prune, or package cleanup is allowed until this freeze is reviewed.

See also:
- `REPRODUCIBILITY_NOTES.md`
- `EXTERNAL_RUNTIME_RESOURCES.md`
- `runtime_resource_manifest.tsv`
