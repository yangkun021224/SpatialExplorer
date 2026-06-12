# Compression Commands

Primary deliverable is rebuild specs plus manifests. Raw env archives are fallback rollback artifacts, not the preferred public reproduction method.

Use gzip or zstd archives only for selected isolated environments that cannot be rebuilt reliably from specs.
Do not archive `data/`, `outputs/`, model weights, benchmark inputs, or heavyweight runtime resources into the environment package.

## Recommended policy for this consolidation

- Keep `/mnt/f/Resource/SpatialExplorer_Core8_Minimal_Repro_20260608` as the clean 94-row reproduction seed.
- Keep `/mnt/f/Resource/SpatialExplorer_Core8_Runtime_Freeze_20260608` as the full rollback archive until the user explicitly approves deletion or replacement.
- Keep final consolidated package small and manifest-based unless a tool's side environment cannot be rebuilt.
- If fallback archives are required later, create them only for selected isolated envs listed in `dedup_decisions.tsv`.

## Optional fallback archive template

```bash
mkdir -p /mnt/f/Resource/SpatialExplorer_Core8_Consolidated_Runtime_20260608/03_runtime_manifests/fallback_env_archives

tar --xattrs --acls --numeric-owner -I 'zstd -T0 -19' \
  -cf /mnt/f/Resource/SpatialExplorer_Core8_Consolidated_Runtime_20260608/03_runtime_manifests/fallback_env_archives/ENV_ID.tar.zst \
  ENV_PATH

find /mnt/f/Resource/SpatialExplorer_Core8_Consolidated_Runtime_20260608/03_runtime_manifests/fallback_env_archives \
  -type f -name '*.tar.zst' -print0 \
  | xargs -0 -r sha256sum \
  > /mnt/f/Resource/SpatialExplorer_Core8_Consolidated_Runtime_20260608/03_runtime_manifests/fallback_env_archives.sha256
```

No fallback raw-env archives were created during the initial consolidation pass.
