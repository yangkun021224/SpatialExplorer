# Overnight Progress Report 20260609

Generated: 2026-06-09 01:38 CST

## Executive Status

- Full all-tool connectivity smoke: **136 PASS / 0 FAIL / 4 SKIP** across 140 tools.
- Final 10 previously problematic tools: **9 PASS / 0 FAIL / 1 SKIP**.
- Forced TCIA network recheck: **FAIL** with SSL handshake timeout; this is a remote/network/API reachability blocker, not a local package/environment failure.
- Latest retained real-data Agent evidence: **49/49 passed** across all 8 functions.
- Fresh R fixes completed for `spacedeconv`, `monocle3`, `nichenetr`, `numbat`, `rliger`, `DropletUtils`, `scDblFinder`, and `singleCellTK` in an isolated R 4.6 layer.

## Tool Connectivity Evidence

Latest full smoke:

```text
docs/environment_freeze/consolidation_20260608/full_tool_smoke_after_all_rfixes_20260609.json
docs/environment_freeze/consolidation_20260608/full_tool_smoke_after_all_rfixes_20260609.md
```

Summary by install method:

| Method | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| api | 27 | 0 | 4 |
| conda | 4 | 0 | 0 |
| github | 21 | 0 | 0 |
| isolated_uv_venv | 2 | 0 | 0 |
| pip | 52 | 0 | 0 |
| source | 24 | 0 | 0 |
| vendored | 6 | 0 | 0 |

The 4 SKIP rows are API endpoints treated as known network/geoblock-sensitive from this network:

| Tool | Reason |
|---|---|
| `api_cellxgene_census` | geo-blocked / network-sensitive endpoint |
| `api_reactome` | geo-blocked / network-sensitive endpoint |
| `api_tabula` | geo-blocked / network-sensitive endpoint |
| `api_tcia` | geo-blocked by default; forced check times out during SSL handshake |

## Final 10 Fix Status

Latest final10:

```text
docs/environment_freeze/consolidation_20260608/final10_recheck_status_after_all_rfixes.json
docs/environment_freeze/consolidation_20260608/final10_recheck_status_after_all_rfixes.md
```

| Tool | Status | Notes |
|---|---|---|
| `monocle3` | PASS | Rebuilt `monocle3 1.4.27` in isolated R 4.6 minlib after installing true `BPCells 0.3.1`. |
| `nichenetr` | PASS | Loads from isolated R 4.6 minlib. |
| `numbat` | PASS | Loads from isolated R 4.6 minlib. |
| `spacedeconv` | PASS | Loads from isolated R 4.6 minlib with `RETICULATE_MINICONDA_PATH=/home/indulge/miniforge3` and minimal `spacedeconv-env`. |
| `rliger` | PASS | Loads from isolated R 4.6 minlib. |
| `dropletutils` | PASS | Loads from isolated R 4.6 minlib. |
| `scdblfinder` | PASS | Loads from isolated R 4.6 minlib. |
| `singlecelltk` | PASS | Loads from isolated R 4.6 minlib. |
| `fm_lazyslide` | PASS | Python import smoke passes. |
| `api_tcia` | SKIP by default | Forced check failed with SSL handshake timeout. |

## Real-Data Agent Evidence

Latest retained real-data Agent status:

```text
docs/environment_freeze/consolidation_20260608/overnight_agent_realdata_status_20260609.json
docs/environment_freeze/consolidation_20260608/overnight_agent_realdata_status_20260609.md
```

| Function | Passed Tool Rows | Failed/Other |
|---|---:|---:|
| cell_communication | 6 | 0 |
| cell_type_annotation | 8 | 0 |
| deconvolution | 12 | 0 |
| gene_regulatory_network | 2 | 0 |
| pathway_enrichment | 6 | 0 |
| quality_control | 3 | 0 |
| spatial_domain_detection | 4 | 0 |
| spatial_variable_genes | 8 | 0 |

Important interpretation: these are retained real-data Agent outputs/contracts. They prove the Agent routes run and emit outputs on bounded real inputs. They are not all paper-leaderboard metrics.

## Metric Evidence

Current metric queue:

```text
outputs/tonight_metric_queue_20260609/
```

Completed metric outputs:

| Output | Classification | Key result |
|---|---|---|
| `cci_spacci_151507_pathway_f1.v1.json` | paper-aligned SpaCCI pathway-F1 metric | F1 0.4, precision 1.0, recall 0.25 |
| `seqfish10000_spatialdwls_gt_metrics.v1.json` | real seqFISH+ ground-truth deconvolution metric | 16/16 methods scored; best SpatialDWLS JSD median 0.06369, total RMSE 0.11166 |
| `pathway_gseapy_recovery.v1.json` | biological recovery sanity metric, not full paper leaderboard | recovery fraction 0.0 |

Remaining metric gap: most functions still have Agent output evidence rather than full paper-table parity. This is now an evaluation-depth task, not a core environment/connectivity blocker.

## Environment And Resource Boundary

Portable handoff:

```text
/mnt/f/Resource/SpatialExplorer_Core8_Consolidated_Runtime_20260608  about 1.4 MB
/mnt/f/Resource/SpatialExplorer_Core8_Minimal_Repro_20260608         about 380 KB
```

Latest host-side validation layers:

```text
/home/indulge/envs/spatialexplorer_r46_toolfix_minlib       about 6.3 GB
/home/indulge/miniforge3/envs/spacedeconv-env               about 555 MB
```

Non-environment local resources:

```text
data/                         about 214 GB, user/benchmark data and local resources
outputs/                      about 17 GB, retained results/evidence/logs
tools/                        about 28 GB, optional model/tool runtime resources
baselines/envs/gh_tarball_cache about 912 MB, optional build cache
baselines/envs/bioc_data_cache  about 1.8 GB, optional build cache
```

`data/` and `outputs/` are not required to reproduce the environment. A new user can supply compatible input datasets instead of this workspace's `data/` tree.

## Updated Reproduction Docs

Updated files:

```text
docs/environment_freeze/consolidation_20260608/reproduction_boundary.md
/mnt/f/Resource/SpatialExplorer_Core8_Consolidated_Runtime_20260608/03_runtime_manifests/reproduction_boundary.md
/mnt/f/Resource/SpatialExplorer_Core8_Consolidated_Runtime_20260608/02_external_resources/EXTERNAL_RUNTIME_RESOURCES.md
/mnt/f/Resource/SpatialExplorer_Core8_Consolidated_Runtime_20260608/02_external_resources/BUILD_TIME_EXTERNAL_ASSETS.md
```

Latest smoke/Agent evidence has also been copied into:

```text
/mnt/f/Resource/SpatialExplorer_Core8_Consolidated_Runtime_20260608/04_smoke_test_evidence/
```

## Remaining Work

1. Retest the 4 API SKIPs from a deployment network without current geoblock/SSL timeout behavior.
2. Continue paper-style metric expansion for functions that currently have bounded Agent output only.
3. For SCENIC+, import smoke passes, but claim-level GRN completion still requires restored cisTarget resources and a retained real eGRN `grn_result.v1.json` from a true SCENIC+ route.
4. If distributing host-side validation layers, decide whether to archive the isolated R 4.6 minlib and `spacedeconv-env` separately; they are not in the current minimal spec handoff.

## Verification Commands

Fresh checks run after the fixes:

```text
/home/indulge/envs/spatial-explorer/bin/python -m py_compile scripts/smoke_test_all_tools.py scripts/run_agent_function_qc_contract.py scripts/run_agent_function_grn_contract.py
/home/indulge/envs/spatial-explorer/bin/python -m py_compile tests/conftest.py scripts/__init__.py scripts/smoke_test_all_tools.py
/home/indulge/envs/spatial-explorer/bin/pytest tests/test_qc_adapters.py tests/test_run_agent_function_qc_contract.py tests/test_qc_agent_bridge.py tests/test_grn_agent_bridge.py tests/test_scenicplus_bridge.py -q
```

Result: 41 pytest tests passed, with deprecation/future warnings only.
