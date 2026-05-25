# Smoke Tool Connectivity Status

Last verified: 2026-05-25 03:25
Total tools tested: 77

## Summary by install method

| Method | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| binary | 0 | 0 | 1 |
| github | 5 | 2 | 1 |
| local_weights | 9 | 0 | 0 |
| pip | 41 | 10 | 1 |
| rust_cargo | 0 | 0 | 1 |
| vendored | 6 | 0 | 0 |

## Per-tool detail

| Tool | Method | Status | Notes |
|---|---|---|---|
| `baysor` | binary | SKIP | none of ['baysor'] on PATH (deferred install) |
| `bayestme` | github | PASS |  |
| `cytospace` | github | SKIP | upstream drift: ortools.graph.pywrapgraph removed in modern ortools (orig: ModuleNotFoundError: No module named 'pkg_res |
| `instanseg` | github | PASS |  |
| `instant` | github | FAIL | ModuleNotFoundError: No module named 'pkg_resources' |
| `mender` | github | FAIL | interpreter not found: /opt/miniforge3/envs/mender_env/bin/python |
| `sedr` | github | PASS |  |
| `stalign` | github | PASS |  |
| `staligner` | github | PASS |  |
| `fm_conch_v1_5` | local_weights | PASS | tools/Conchv1_5 |
| `fm_h_optimus_0` | local_weights | PASS | tools/H-optimus-0 |
| `fm_hibou_l` | local_weights | PASS | tools/Hibou-L |
| `fm_lazyslide` | local_weights | PASS | tools/LazySlide |
| `fm_loki` | local_weights | PASS | tools/Loki |
| `fm_plip` | local_weights | PASS | tools/PLIP |
| `fm_titan` | local_weights | PASS | tools/TITAN |
| `fm_uni2h` | local_weights | PASS | tools/UNI2-h |
| `fm_virchow2` | local_weights | PASS | tools/Virchow2 |
| `anndata` | pip | PASS |  |
| `banksy` | pip | PASS |  |
| `bbknn` | pip | PASS |  |
| `bento` | pip | FAIL | ModuleNotFoundError: No module named 'pkg_resources' |
| `biopython` | pip | PASS |  |
| `cell2location` | pip | PASS |  |
| `cellbender` | pip | PASS |  |
| `cellcharter` | pip | FAIL | interpreter not found: /opt/miniforge3/envs/cellcharter_env/bin/python |
| `cellphonedb` | pip | PASS |  |
| `cellpose` | pip | PASS |  |
| `cellrank` | pip | PASS |  |
| `celltypist` | pip | PASS |  |
| `commot` | pip | SKIP | upstream drift: numpy 2.0 removed np.Inf; commot pinned to old API (orig: AttributeError: `np.Inf` was removed in the Nu |
| `decoupler` | pip | PASS |  |
| `dictys` | pip | PASS |  |
| `ficture` | pip | PASS |  |
| `graphst` | pip | PASS |  |
| `gseapy` | pip | PASS |  |
| `harmonypy` | pip | PASS |  |
| `hotspotsc` | pip | PASS |  |
| `infercnvpy` | pip | PASS |  |
| `liana` | pip | PASS |  |
| `muon` | pip | PASS |  |
| `mygene` | pip | PASS |  |
| `napari` | pip | PASS |  |
| `nicheformer` | pip | FAIL | interpreter not found: /opt/miniforge3/envs/nicheformer_env/bin/python |
| `nichepca` | pip | PASS |  |
| `novae` | pip | PASS |  |
| `omnipath` | pip | PASS |  |
| `paste_bio` | pip | PASS |  |
| `pyscenic` | pip | PASS |  |
| `scanorama` | pip | PASS |  |
| `scanpy` | pip | PASS |  |
| `scfates` | pip | FAIL | ModuleNotFoundError: No module named '_rinterface_cffi_abi' |
| `scrublet` | pip | PASS |  |
| `scvelo` | pip | PASS |  |
| `scvi_tools` | pip | PASS |  |
| `semanticscholar` | pip | PASS |  |
| `sepal` | pip | PASS |  |
| `somde` | pip | FAIL | ImportError: cannot import name 'derivative' from 'scipy.misc' (/opt/spatial-explorer/lib/python3.11/site-packages/scipy |
| `sopa` | pip | FAIL | ModuleNotFoundError: No module named 'pkg_resources' |
| `spaceflow` | pip | PASS |  |
| `spagcn` | pip | PASS |  |
| `spatialdata` | pip | FAIL | ModuleNotFoundError: No module named 'pkg_resources' |
| `spatialdata_plot` | pip | FAIL | ModuleNotFoundError: No module named 'pkg_resources' |
| `spatialde` | pip | FAIL | ImportError: cannot import name 'derivative' from 'scipy.misc' (/opt/spatial-explorer/lib/python3.11/site-packages/scipy |
| `spatialdm` | pip | PASS |  |
| `squidpy` | pip | FAIL | ModuleNotFoundError: No module named 'pkg_resources' |
| `stagate` | pip | PASS |  |
| `stardist` | pip | PASS |  |
| `stlearn` | pip | PASS |  |
| `tangram` | pip | PASS |  |
| `proseg` | rust_cargo | SKIP | none of ['proseg'] on PATH (deferred install) |
| `ccst` | vendored | PASS |  |
| `cellnest` | vendored | PASS |  |
| `const` | vendored | PASS |  |
| `deeplinc` | vendored | PASS |  |
| `deepst` | vendored | PASS |  |
| `spage` | vendored | PASS |  |