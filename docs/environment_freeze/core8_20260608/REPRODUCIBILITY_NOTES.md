# Core8 Runtime Reproducibility Notes

## Scope

This freeze records the Core8 runtime stack that supported the 94-row matrix and 82 feasible Agent-tested tools on 2026-06-08.

The freeze has three separate asset classes:

1. Environment payload: Python/R virtual environments, local source/build assets, package manifests, and Docker image inventory.
2. Runtime resources: reference databases, motif/ranking files, model/resource bundles, and helper binaries needed by some tools at execution time.
3. External data: user or benchmark input datasets under `data/`.

Only the first two classes belong in the runtime freeze bundle. `data/` is deliberately external.

## Data Independence

`data/` is not an environment directory. It is not copied as a whole into the freeze bundle and must not be baked into runtime Docker images.

The files under `data/datasets/*` and `data/derived/*` were used as local inputs, extracted source shelves, or retained benchmark materials during testing. A new user can run the environment with their own `.h5ad`, 10x `.h5`, matrix, image, metadata, GMT, TF-list, or other contract-compatible inputs.

Do not copy `data/` wholesale into the freeze bundle. If a narrow source shelf is needed for rebuilding a locally adapted tool, record that specific shelf as a source rebuild asset under `runtime_resources/source_rebuild_assets/`, not as general data.

There are two different reproducibility targets:

- Environment reproduction: the runtime can import packages, load registries/matrices, and run lightweight validation without the original benchmark `data/`.
- Exact retained-result reproduction: the same benchmark inputs and retained resources are required to reproduce the same output files or metrics.

`data_references.tsv` is a reference inventory only. It is not an installation list and not an environment payload list.

## Runtime Resources

Some tools require runtime resources beyond Python/R packages. Missing runtime resources should be classified as `blocked_resource` or equivalent, not as proof that the package environment failed.

Heavy GRN examples currently treated as runtime resources:

| Tool | Resource class | Notes |
|---|---|---|
| SCENIC+ | cisTarget motif/ranking/scores databases and helper binaries | Large `.feather` databases are mounted or copied as runtime resources, not baked into Docker images. |
| SCRIPro | LISA/SCRIPro `.h5` reference files | Human and mouse references are tool runtime resources, not benchmark data. |
| Dictys | official/tutorial multiome inputs when validating bounded routes | Inputs are external validation data; not required for generic environment import checks. |

Other functions may have similar resource requirements, such as model checkpoints, Azimuth references, marker/gene-set resources, or local source trees. These should be listed in manifests when they are required for tool execution.

GRN `test_inputs`, broad `data/datasets/*` benchmark buckets, and `data/datasets/targets` remain external data/reference inputs. They should be documented by path/provenance and supplied by the user when needed.

Tool-specific resource downloads, target paths, and environment variables are listed in `EXTERNAL_RUNTIME_RESOURCES.md`. The important operational rule is:

- Restore or download large runtime resources into an external resource/data path.
- Mount or point tools to that path at run time.
- Do not extract these resources into `envs/`.
- Do not bake these resources into Docker images unless a separate image-size/legal review explicitly approves it.
- Treat any single runtime resource or input package `>=300 MB` as external by default; any item `>=500 MB` must be explicitly documented with source URL/path and restore instructions.

## Expected Bundle Layout

The frozen copy under `F:\Resource` should use this shape:

```text
SpatialExplorer_Core8_Runtime_Freeze_20260608/
  envs/
    home_indulge_envs/
    project_venvs/
  runtime_resources/
  project_code_snapshot/
  manifests/
  logs/
  docker_images/
```

Benchmark `data/` is not part of this tree.

## Portability Caveats

The copied virtual environments are a filesystem snapshot from WSL. They may contain absolute paths in shebangs, editable installs, compiled extension metadata, and local `file://` wheel references.

Do not treat `spatial-explorer.pip-freeze.txt` as a fully portable lockfile. It is a package inventory for the frozen runtime. For a new machine, rebuild or remap the environment using the project environment files, source shelves, package manifests, and runtime-resource manifest.

## Minimal Validation Without Benchmark Data

These checks validate the environment metadata and retained evidence files without requiring the 214GB local benchmark `data/` tree:

```bash
/home/indulge/envs/spatial-explorer/bin/python - <<'PY'
import json
from pathlib import Path
for item in [
    "docs/agent_tool_gap_matrix_20260606.v1.json",
    "docs/core7_real_data_full_rerun_summary_20260608.v1.json",
]:
    payload = json.loads(Path(item).read_text())
    print(item, payload.get("schema_version"), len(payload))
PY
```

Useful lightweight tests, when dependencies are available:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_agent_tool_gap_matrix.py \
  tests/test_core8_function_status_matrix.py \
  tests/test_core7_real_data_smoke_summary.py
```

These checks are metadata/environment smoke tests. They are not a full real-data rerun.

## Delta Rule

`core8-runtime-freeze-20260608` is a baseline snapshot. Do not silently modify it.

If later 8-function chaining requires additional packages, system libraries, model weights, references, or path changes, record those changes as a new delta using `runtime_delta_template.md`, then rerun the relevant Agent evidence.
