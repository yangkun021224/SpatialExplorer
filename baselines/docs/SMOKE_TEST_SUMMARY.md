# Baseline Tools Connectivity Status

**Last updated:** 2026-05-25  
**Test environment:** 10 Docker images (181 GB total)  
**Total tools in registry:** 135 tools

## Summary

| Metric | Count | Percentage |
|--------|------:|----------:|
| **PASS** | 64 | 57.1% |
| **FAIL** | 44 | 39.3% |
| **SKIP** | 4 | 3.6% |
| **Total tested** | 112 | 100% |

## By Docker Image

| Image | PASS | FAIL | SKIP | Total | Pass Rate |
|-------|-----:|-----:|-----:|------:|----------:|
| **main** | 55 | 18 | 4 | 77 | 71.4% |
| **cellcharter** | 1 | 0 | 0 | 1 | 100.0% |
| **modern_pyg** | 1 | 2 | 0 | 3 | 33.3% |
| **legacy_pyg** | 0 | 3 | 0 | 3 | 0.0% |
| **mender** | 0 | 0 | 0 | 0 | N/A |
| **nicheformer** | 0 | 1 | 0 | 1 | 0.0% |
| **r_spatial** | 7 | 17 | 0 | 24 | 29.2% |
| **celloracle** | 0 | 1 | 0 | 1 | 0.0% |
| **scenicplus** | 0 | 1 | 0 | 1 | 0.0% |
| **deepcell** | 0 | 1 | 0 | 1 | 0.0% |

## Known Issues

### 1. Main Image (55/77 PASS, 71.4%)

**PASS (55 tools):**
- All 9 foundation models (local_weights): conch_v1_5, h_optimus_0, hibou_l, loki, plip, titan, uni2h, virchow2, lazyslide
- 40 pip tools: anndata, banksy, bbknn, biopython, cell2location, cellbender, cellphonedb, cellpose, cellrank, celltypist, decoupler, dictys, ficture, graphst, gseapy, harmonypy, hotspotsc, infercnvpy, liana, mygene, napari, nichepca, novae, omnipath, paste_bio, pyscenic, scanorama, scanpy, scrublet, scvi_tools, semanticscholar, sepal, scvelo, spagcn, spatialdm, stagate, stalign, stardist, stlearn, tangram
- 3 github tools: bayestme, instanseg
- 3 vendored tools: cellnest, deeplinc, spage

**FAIL (18 tools):**
- 7 tools in isolated conda envs (expected - belong in other images): ccst, const, deepst, sedr, staligner, spaceflow (legacy_pyg), mender, cellcharter, nicheformer
- 6 tools missing pkg_resources: bento, instant, sopa, spatialdata, spatialdata_plot, squidpy
- 2 tools with scipy.misc.derivative removed: spatialde, somde
- 1 tool with R interface issue: scfates (missing _rinterface_cffi_abi)

**SKIP (4 tools):**
- 2 upstream API drift: commot (numpy 2.0), cytospace (ortools)
- 2 deferred binary installs: baysor, proseg

### 2. CellCharter Image (1/1 PASS, 100%)

**PASS:** cellcharter ✅

### 3. Modern PyG Image (1/3 PASS, 33.3%)

**PASS:** deepst (vendored) ✅

**FAIL:**
- sedr: ModuleNotFoundError (not installed in modern_pyg conda env)
- staligner: ModuleNotFoundError (not installed in modern_pyg conda env)

### 4. Legacy PyG Image (0/3 PASS, 0%)

**FAIL:**
- ccst: OSError: libtorch_cuda_cu.so missing (torch 1.11 cu102 lacks sm_86+ kernels for RTX 4090)
- const: OSError: shared object file missing
- spaceflow: ModuleNotFoundError (not installed in legacy_pyg conda env)

**Note:** These tools require PyTorch 1.x with CUDA 10.2, which doesn't support RTX 4090 (sm_89). Need CPU fallback via `CUDA_VISIBLE_DEVICES=""`.

### 5. Mender Image (0/0 tested)

**Issue:** Filter matched 0 tools. Mender install method is "github" but IMAGE_METHODS was set to "vendored". Fixed in commit eb820e9 but not yet retested.

### 6. Nicheformer Image (0/1 PASS, 0%)

**FAIL:**
- nicheformer: ImportError: libcudnn.so.9 missing (cuDNN 9 not installed in conda env)

### 7. R Spatial Image (7/24 PASS, 29.2%)

**PASS (7 tools):**
- R_github (5): copykat, precast, rctd, spark, spatialpca ✅
- R_bioconductor (1): bayesspace ✅
- R_cran (1): soupx ✅

**FAIL (17 tools):**
- R_github (8): card, cellchat, giotto, monocle3, nichenetr, numbat, scevan, spacedeconv
- R_bioconductor (8): clusterprofiler, dropletutils, mistyr, scdblfinder, singlecelltk, singler, slingshot, stdeconvolve
- R_cran (1): rliger

All failures show "R package not installed yet in r_spatial env" - these packages need to be added to the r_spatial conda environment.

### 8. CellOracle Image (0/1 PASS, 0%)

**FAIL:**
- celloracle: ModuleNotFoundError: No module named 'spatial_explorer'

**Issue:** The isolated_uv_venv bridge module needs PYTHONPATH=/workspace/src. Fixed in smoke_test_all_tools.py but the bridge import test may need adjustment.

### 9. SCENIC+ Image (0/1 PASS, 0%)

**FAIL:**
- scenicplus: ModuleNotFoundError: No module named 'spatial_explorer'

**Issue:** Same as celloracle - bridge module PYTHONPATH issue.

### 10. DeepCell Image (0/1 PASS, 0%)

**FAIL:**
- mesmer: ModuleNotFoundError: No module named 'spatial_explorer'

**Issue:** Same as celloracle - bridge module PYTHONPATH issue.

## Action Items

### High Priority (blocking baseline runs)

1. **Fix isolated_uv_venv bridge imports** (celloracle, scenicplus, deepcell)
   - Issue: Bridge modules can't import spatial_explorer
   - Solution: Ensure PYTHONPATH includes /workspace/src when testing bridge imports
   - Files: `scripts/smoke_test_all_tools.py::_test_isolated_uv_venv`

2. **Install missing PyG tools** (sedr, staligner in modern_pyg; spaceflow in legacy_pyg)
   - Add to respective conda environment YAML files
   - Rebuild Docker images

3. **Fix legacy_pyg CUDA compatibility** (ccst, const)
   - Issue: torch 1.11 cu102 lacks kernels for RTX 4090 (sm_89)
   - Solution: Set `CUDA_VISIBLE_DEVICES=""` in baseline runners for these tools
   - Files: `baselines/runners/legacy_pyg_runner.py`

4. **Install missing R packages** (17 tools in r_spatial)
   - Add to `baselines/envs/r_spatial.yml` or `r_spatial_postinstall.R`
   - Rebuild r_spatial Docker image

### Medium Priority

5. **Fix pkg_resources missing** (6 tools in main)
   - Issue: setuptools not installed or wrong version
   - Tools: bento, instant, sopa, spatialdata, spatialdata_plot, squidpy
   - Solution: Add setuptools to main_requirements.txt

6. **Fix scipy.misc.derivative** (spatialde, somde)
   - Issue: scipy removed derivative from misc module
   - Solution: Pin scipy<1.14 or patch tool code

7. **Install cuDNN 9** (nicheformer)
   - Add libcudnn9 to nicheformer Dockerfile

8. **Retest mender image** after method fix

### Low Priority (deferred or upstream issues)

9. **Upstream API drift** (commot, cytospace) - SKIP is acceptable
10. **Binary tools** (baysor, proseg) - deferred install is expected
11. **scfates R interface** - complex rpy2 issue, low priority

## Test Infrastructure

### Docker Images Built

All 10 images successfully built (total 181 GB):

```
spatialexplorer/baselines-base:latest          1.85 GB
spatialexplorer/baselines-main:latest          68.2 GB
spatialexplorer/baselines-cellcharter:latest   19.8 GB
spatialexplorer/baselines-modern_pyg:latest    20.1 GB
spatialexplorer/baselines-legacy_pyg:latest    19.9 GB
spatialexplorer/baselines-mender:latest        19.7 GB
spatialexplorer/baselines-nicheformer:latest   19.8 GB
spatialexplorer/baselines-r_spatial:latest     3.89 GB
spatialexplorer/baselines-celloracle:latest    3.12 GB
spatialexplorer/baselines-scenicplus:latest    2.44 GB
spatialexplorer/baselines-deepcell:latest      2.43 GB
```

### Smoke Test Harness

- **Script:** `scripts/smoke_test_all_tools.py`
- **Orchestrator:** `scripts/smoke_in_docker.sh`
- **Method:** Parallel testing (8 workers) with 3× retry + linear backoff
- **Coverage:** Import connectivity only (not functional end-to-end)
- **Output:** Per-image JSON + Markdown reports in `baselines/docs/SMOKE_<image>.{json,md}`

### Recent Fixes (2026-05-25)

- Commit 14fb91f: Use `sys.executable` in Docker (trust activated env)
- Commit fbdde9b: Add `/workspace/src` to PYTHONPATH for spatial_explorer module
- Commit 3655aa6: Support regex filters (e.g., `deepst|sedr|staligner`)
- Commit eb820e9: Fix mender install method (github not vendored)

## Next Steps

1. Fix isolated_uv_venv bridge imports → retest celloracle/scenicplus/deepcell
2. Install missing tools in conda envs → retest modern_pyg/legacy_pyg/r_spatial
3. Add CPU fallback for legacy_pyg tools → retest ccst/const
4. Generate final connectivity report with 80%+ pass rate
5. Update REPRODUCING.md with build instructions and known issues
