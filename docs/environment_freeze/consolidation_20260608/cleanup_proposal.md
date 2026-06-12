# Cleanup Proposal

No broad deletion has been performed by this consolidation pass.

Important path identity finding:

- `/mnt/f/resource/spatialexplorer_standalone` and `/mnt/f/Resource/SpatialExplorer_Standalone` are the same directory on this filesystem mount. They are aliases with the same device and inode, not two independent 271G copies.
- Do not delete either path as a duplicate of the other.

Safe or low-risk candidates for later cleanup after explicit approval:

- Empty/stub candidates:
  - `/home/indulge/envs/spatialexplorer_r_qc_userlib` about 4K, empty directory.
  - `.venvs/r_qc_bioc318` about 0, empty directory.
  - `/home/indulge/envs/spatialexplorer_r_qc_bioconda` about 14M, no Python/Rscript found; appears incomplete compared with working R QC envs.
- Invalid/redundant side env candidate:
  - `/home/indulge/envs/cellbender-qc` about 708M; direct `import cellbender` failed, while `/home/indulge/envs/spatial-explorer` imports `cellbender` successfully.
- External build caches, already documented and excluded from the consolidated environment package:
  - `baselines/envs/gh_tarball_cache` about 912M.
  - `baselines/envs/bioc_data_cache` about 1.8G.

Candidates requiring more testing before cleanup:

- SCENIC+ duplicate candidates:
  - `.venvs/scenicplus` about 1.5G, imports `scenicplus` and is used by the heavy GRN probe.
  - `/home/indulge/envs/scenicplus_env` about 2.0G, also imports `scenicplus` but has no pip module.
- R QC duplicate candidates:
  - `.venvs/r_qc_bioconda` about 2.9G, Rscript works.
  - `/home/indulge/envs/spatialexplorer_r_qc_bioconda2` about 4.4G, Rscript works.
- `.venvs/stamapper` about 1.5G must be kept unless replaced; direct package import requires the STAMapper source tree on `sys.path`.

Never delete without a separate approval and a successful restore/smoke plan:

- `/mnt/f/Resource/SpatialExplorer_Core8_Minimal_Repro_20260608`
- `/mnt/f/Resource/SpatialExplorer_Core8_Runtime_Freeze_20260608`
- `data/` benchmark/user/resource payloads
- `outputs/` retained evidence payloads
- Any path not present in `dedup_decisions.tsv`
