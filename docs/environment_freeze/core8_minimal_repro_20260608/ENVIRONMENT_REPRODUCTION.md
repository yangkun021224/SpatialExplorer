# Core8 Environment Reproduction

This folder contains small configuration files needed to rebuild the Core8 runtime. It does not contain prebuilt virtual environments or large source/resource caches.

## Contents

```text
dockerfiles/      Dockerfiles and docker-compose.yml copied from baselines/docker/
env_specs/        conda yaml files, pip requirement snapshots, explicit lock text files
pyproject.toml    project package metadata snapshot
runtime.yaml      runtime configuration snapshot; no secrets
```

## Expected Repo Layout

These files are designed to be restored into a full SpatialExplorer source checkout with this layout:

```text
baselines/docker/
baselines/envs/
config/runtime.yaml
pyproject.toml
src/
scripts/
baselines/runners/
```

Copy `dockerfiles/*` to `baselines/docker/`, copy `env_specs/*` to `baselines/envs/`, and keep `pyproject.toml` and `runtime.yaml` at the project/config paths.

## Build Commands

From the project root:

```bash
docker compose -f baselines/docker/docker-compose.yml build base
docker compose -f baselines/docker/docker-compose.yml build main
docker compose -f baselines/docker/docker-compose.yml build cellcharter modern_pyg legacy_pyg mender nicheformer r_spatial
docker compose -f baselines/docker/docker-compose.yml build r_tools_full celloracle scenicplus scripro dictys deepcell
```

Then run lightweight import/smoke checks, for example:

```bash
docker compose -f baselines/docker/docker-compose.yml run --rm main \
  python scripts/smoke_test_all_tools.py --methods pip,github,vendored
```

## Build-Time External Files

Some Dockerfiles reference source tarballs or local source trees that are not included here because they are external rebuild resources. See:

```text
../02_external_resources/BUILD_TIME_EXTERNAL_ASSETS.md
../02_external_resources/EXTERNAL_RUNTIME_RESOURCES.md
```

If a Docker build fails with `COPY ... not found`, restore or download the listed external asset to that exact path before rebuilding.

## Lock File Caveat

Files under `env_specs/locks/` are audit snapshots from the working machine. Some pip lock files contain absolute `file:///mnt/f/...` or editable `-e ...` paths for local source trees. Treat those lines as evidence of the original build inputs, not as portable install commands.

For portable rebuilds:

- Prefer the Dockerfiles and conda/yml files first.
- Restore source trees listed in `../02_external_resources/BUILD_TIME_EXTERNAL_ASSETS.md` before building images that need them.
- Replace absolute local `file://` paths with restored project-relative paths if manually rebuilding outside Docker.

## Not Included

This folder intentionally excludes:

- `/home/indulge/envs/*`
- project `.venvs/*`
- `data/*`
- `outputs/*`
- `baselines/envs/gh_tarball_cache/*`
- `baselines/envs/bioc_data_cache/*`
- `baselines/tools_src/*`
- `tools/*` model weights
