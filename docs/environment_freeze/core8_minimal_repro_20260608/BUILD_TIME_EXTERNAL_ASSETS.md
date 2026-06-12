# Build-Time External Assets

This file lists non-environment assets that some Dockerfiles expect during image build. They are not included in the minimal reproduction package.

Rule:

- `>=300 MB`: external by default.
- `>=500 MB`: must be explicitly documented.
- Smaller companion files may also remain external when they belong to a larger resource set or source-cache workflow.

## Dockerfile References

| Dockerfile | Expected path | Asset type | Action |
|---|---|---|---|
| `baselines/docker/Dockerfile.main` | `baselines/tools_src/uv-x86_64-unknown-linux-gnu.tar.gz` | uv binary tarball, about 24 MB | Download from the matching uv release or provide this tarball at the path before build. |
| `baselines/docker/Dockerfile.main` | `vendored/` | vendored Python source tree | Restore from the project source checkout. Not a data directory. |
| `baselines/docker/Dockerfile.scenicplus` | `baselines/envs/gh_tarball_cache/pycisTopic-1.0.2.tar.gz` | source tarball, about 27 MB | Download or stage at the exact path. |
| `baselines/docker/Dockerfile.scenicplus` | `baselines/envs/gh_tarball_cache/scenicplus-1.0.0.tar.gz` | source tarball, about 60 MB | Download or stage at the exact path. |
| `baselines/docker/Dockerfile.scenicplus` | `baselines/envs/gh_tarball_cache/pycistarget-1.1.tar.gz` | source tarball, small companion | Download or stage at the exact path. |
| `baselines/docker/Dockerfile.scripro` | `data/derived/core5_tools/GRN/SCRIPro-main/SCRIPro-main` | SCRIPro source tree | Restore source tree or patch Dockerfile to pip-install from a downloaded source archive. Keep it out of envs. |
| `baselines/docker/Dockerfile.deepcell` | `baselines/envs/gh_tarball_cache/deepcell-toolbox-0.12.1.tar.gz` | source tarball, small companion | Download or stage at the exact path. |
| `baselines/docker/Dockerfile.deepcell` | `baselines/envs/gh_tarball_cache/deepcell-tf-0.12.10.tar.gz` | source tarball, about 36 MB | Download or stage at the exact path. |
| `baselines/docker/Dockerfile.r_spatial` | `baselines/envs/bioc_data_cache/` | R/Bioconductor/GitHub package cache | Optional speed/reliability cache. If absent, install from upstream where possible. Large items in this cache remain external. |
| `baselines/docker/Dockerfile.r_spatial` | `baselines/envs/gh_tarball_cache/` | GitHub source tarball cache | Optional speed/reliability cache. Restore only required tarballs. |
| `baselines/docker/Dockerfile.nicheformer` | `baselines/tools_src/nicheformer-main` | Nicheformer source tree | Restore source tree from upstream/project source. The pretrained checkpoint is a runtime external resource, not an environment file. |
| `docker/core5/Dockerfile.r-giotto` | `docker/core5/vendor/giotto-suite/` | pinned Giotto source tarballs | Restore the four Giotto suite tarballs before building this image, or replace the Dockerfile with pinned upstream downloads. Keep the expanded/vendor cache out of git. |

## Large Cache Items Seen Locally

The following local cache files exceed or approach the external-resource threshold and should not be bundled in the minimal environment package:

| Local cache path | Size note | Classification |
|---|---:|---|
| `baselines/envs/gh_tarball_cache/spacexr-HEAD.tar.gz` | about 424 MB | external build cache |
| `baselines/envs/gh_tarball_cache/spacedeconv-HEAD.tar.gz` | about 170 MB | external build cache |
| `baselines/envs/bioc_data_cache/baysor-x86_x64-linux-v0.7.1_build.zip` | about 1.3 GB | external build cache, must be documented if used |
| `baselines/envs/bioc_data_cache/Orthology.eg.db_3.18.0.tar.gz` | about 326 MB | external build cache |
| `docker/core5/vendor/giotto-suite/*.tar.gz` | small companion source tarballs | external build cache for the Giotto Docker route; ignored by git |

These are caches for reproducible/offline builds, not the runtime environment itself.

## Recommendation

For a clean external release, prefer Dockerfiles that download these source assets from pinned upstream URLs or accept build arguments for a local cache directory. Do not copy large caches into the environment handoff.
