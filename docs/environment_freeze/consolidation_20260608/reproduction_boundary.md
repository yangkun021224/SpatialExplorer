# Reproduction Boundary

Generated: 2026-06-08
Updated: 2026-06-09

This document separates environment reproduction from optional tool resources and from local benchmark/user data.

## Required To Reproduce The Environment

Required package:

```text
/mnt/f/Resource/SpatialExplorer_Core8_Consolidated_Runtime_20260608
```

This package contains Dockerfiles, conda/pip/R specs, runtime configuration examples, manifests, and smoke-test evidence.

The environment reproduction package does not require the local `data/` directory and does not require retained `outputs/`.

The current handoff is spec/manifests based. It does not bundle raw live virtual
environments from `/home/indulge/envs`, project `.venvs`, or conda prefixes.
Those live environments can be used as local validation layers, but portable
reproduction should start from the Dockerfiles and environment specs in
`01_environment_reproduction/`.

## Not Required For Environment Reproduction

These local directories are not required for another user to rebuild the runtime or run the system on their own compatible data:

```text
data/       local benchmark datasets, downloaded test inputs, unpacked benchmark data, and local runtime references
outputs/    retained evidence, prior experiment outputs, Agent contracts, logs, and result CSV/JSON files
```

A new user can provide their own compatible input datasets instead of downloading this workspace's `data/` tree.

## Optional Per-Tool Runtime Resources

Some tools require external references, model weights, helper binaries, or source tarballs. These are not part of the environment itself, but they may be required to run a specific tool route.

Examples:

- SCENIC+ cisTarget ranking/scores feather databases.
- SCRIPro hg38/mm10 `.h5` reference files.
- Dictys tutorial/input resources for bounded validation routes.
- Nicheformer checkpoint if running native Nicheformer routes.
- Foundation model weights under `tools/` if running image/foundation-model routes.
- Baysor binary/runtime tree if not rebuilt from upstream.
- GitHub/R/Bioconductor source caches when doing offline or pinned rebuilds.
- The isolated R 4.6 tool-fix library and the minimal `spacedeconv-env` conda
  environment if reproducing the latest host-side smoke status outside Docker.

If the user does not run a tool that needs one of these resources, they do not need to download that resource.

## Local Size Classes In This Workspace

Current local storage classes:

```text
required environment reproduction package:  about 1.4 MB
minimal reproduction seed:                  about 380 KB
live local environments:                    about 51-61 GB, depending on optional fix layers
latest isolated R 4.6 tool-fix library:     about 6.3 GB
latest minimal spacedeconv conda env:       about 555 MB
optional local benchmark/data/resources:    data/ about 214 GB
optional local model/tool resources:        tools/ about 28 GB
optional retained evidence/results:         outputs/ about 17 GB
optional build caches:                      about 2.7 GB
```

These large local directories are intentionally not packaged into the reproducible environment handoff.
