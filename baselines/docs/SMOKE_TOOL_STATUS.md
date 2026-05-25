# Smoke Tool Connectivity Status

Last verified: 2026-05-24 12:32
Total tools tested: 135

## Summary by install method

| Method | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| R_bioconductor | 3 | 6 | 0 |
| R_cran | 1 | 1 | 0 |
| R_github | 4 | 9 | 0 |
| api | 26 | 1 | 4 |
| binary | 0 | 0 | 1 |
| github | 7 | 0 | 1 |
| isolated_uv_venv | 0 | 0 | 3 |
| local_weights | 9 | 0 | 0 |
| pip | 51 | 0 | 1 |
| rust_cargo | 1 | 0 | 0 |
| vendored | 6 | 0 | 0 |

## Per-tool detail

| Tool | Method | Status | Notes |
|---|---|---|---|
| `bayesspace` | R_bioconductor | PASS | BayesSpace |
| `clusterprofiler` | R_bioconductor | FAIL | R package clusterProfiler not installed yet in r_spatial env |
| `dropletutils` | R_bioconductor | FAIL | R package DropletUtils not installed yet in r_spatial env |
| `mistyr` | R_bioconductor | FAIL | R package mistyR not installed yet in r_spatial env |
| `scdblfinder` | R_bioconductor | FAIL | R package scDblFinder not installed yet in r_spatial env |
| `singlecelltk` | R_bioconductor | FAIL | R package singleCellTK not installed yet in r_spatial env |
| `singler` | R_bioconductor | PASS | SingleR |
| `slingshot` | R_bioconductor | PASS | slingshot |
| `stdeconvolve` | R_bioconductor | FAIL | R package STdeconvolve not installed yet in r_spatial env |
| `rliger` | R_cran | FAIL | R package rliger not installed yet in r_spatial env |
| `soupx` | R_cran | PASS | SoupX |
| `card` | R_github | FAIL | R package CARD not installed yet in r_spatial env |
| `cellchat` | R_github | FAIL | R package CellChat not installed yet in r_spatial env |
| `copykat` | R_github | PASS | copykat |
| `giotto` | R_github | FAIL | R package Giotto not installed yet in r_spatial env |
| `monocle3` | R_github | FAIL | R package monocle3 not installed yet in r_spatial env |
| `nichenetr` | R_github | FAIL | R package nichenetr not installed yet in r_spatial env |
| `numbat` | R_github | FAIL | R package numbat not installed yet in r_spatial env |
| `precast` | R_github | PASS | PRECAST |
| `rctd` | R_github | FAIL | R package spacexr not installed yet in r_spatial env |
| `scevan` | R_github | FAIL | R package SCEVAN not installed yet in r_spatial env |
| `spacedeconv` | R_github | FAIL | R package spacedeconv not installed yet in r_spatial env |
| `spark` | R_github | PASS | SPARK |
| `spatialpca` | R_github | PASS | SpatialPCA |
| `api_10x_datasets` | api | PASS | 200 |
| `api_allen` | api | PASS | 200 |
| `api_biorxiv` | api | PASS | 200 |
| `api_cellmarker_v2` | api | PASS | 200 |
| `api_cellxgene_census` | api | SKIP | geo-blocked from CN (re-test on unblocked network) |
| `api_ensembl` | api | PASS | 200 |
| `api_europepmc` | api | PASS | 200 |
| `api_gtex` | api | PASS | 405 |
| `api_hca` | api | PASS | 403 |
| `api_hpa` | api | PASS | 400 |
| `api_kegg` | api | PASS | 200 |
| `api_ols` | api | PASS | 204 |
| `api_omim` | api | PASS | 403 |
| `api_open_targets` | api | PASS | 404 |
| `api_openalex` | api | PASS | 200 |
| `api_panglaodb` | api | PASS | 200 |
| `api_pdb` | api | PASS | 404 |
| `api_pubchem` | api | FAIL | err:URLError:<urlopen error _ssl.c:999: The handshake operation timed out> |
| `api_reactome` | api | SKIP | geo-blocked from CN (re-test on unblocked network) |
| `api_scatlas` | api | PASS | 200 |
| `api_scea` | api | PASS | 404 |
| `api_sctype` | api | PASS | 404 |
| `api_single_cell_portal` | api | PASS | 200 |
| `api_spatialdb` | api | PASS | SSL cert issue, host reachable |
| `api_stellaris` | api | PASS | SSL cert issue, host reachable |
| `api_string` | api | PASS | 502 |
| `api_tabula` | api | SKIP | geo-blocked from CN (re-test on unblocked network) |
| `api_tcga` | api | PASS | 404 |
| `api_tcia` | api | SKIP | geo-blocked from CN (re-test on unblocked network) |
| `api_uniprot` | api | PASS | 400 |
| `api_wikipathways` | api | PASS | 404 |
| `baysor` | binary | SKIP | none of ['baysor'] on PATH (deferred install) |
| `bayestme` | github | PASS |  |
| `cytospace` | github | SKIP | upstream drift: ortools.graph.pywrapgraph removed in modern ortools (orig: ImportError: cannot import name 'pywrapgraph' |
| `instanseg` | github | PASS |  |
| `instant` | github | PASS |  |
| `mender` | github | PASS |  |
| `sedr` | github | PASS |  |
| `stalign` | github | PASS |  |
| `staligner` | github | PASS |  |
| `celloracle` | isolated_uv_venv | SKIP | conda env not provisioned: celloracle_env (deferred) |
| `mesmer` | isolated_uv_venv | SKIP | conda env not provisioned: deepcell_env (deferred) |
| `scenicplus` | isolated_uv_venv | SKIP | conda env not provisioned: scenicplus_env (deferred) |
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
| `bento` | pip | PASS |  |
| `biopython` | pip | PASS |  |
| `cell2location` | pip | PASS |  |
| `cellbender` | pip | PASS |  |
| `cellcharter` | pip | PASS |  |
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
| `nicheformer` | pip | PASS |  |
| `nichepca` | pip | PASS |  |
| `novae` | pip | PASS |  |
| `omnipath` | pip | PASS |  |
| `paste_bio` | pip | PASS |  |
| `pyscenic` | pip | PASS |  |
| `scanorama` | pip | PASS |  |
| `scanpy` | pip | PASS |  |
| `scfates` | pip | PASS |  |
| `scrublet` | pip | PASS |  |
| `scvelo` | pip | PASS |  |
| `scvi_tools` | pip | PASS |  |
| `semanticscholar` | pip | PASS |  |
| `sepal` | pip | PASS |  |
| `somde` | pip | PASS |  |
| `sopa` | pip | PASS |  |
| `spaceflow` | pip | PASS |  |
| `spagcn` | pip | PASS |  |
| `spatialdata` | pip | PASS |  |
| `spatialdata_plot` | pip | PASS |  |
| `spatialde` | pip | PASS |  |
| `spatialdm` | pip | PASS |  |
| `squidpy` | pip | PASS |  |
| `stagate` | pip | PASS |  |
| `stardist` | pip | PASS |  |
| `stlearn` | pip | PASS |  |
| `tangram` | pip | PASS |  |
| `proseg` | rust_cargo | PASS |  |
| `ccst` | vendored | PASS |  |
| `cellnest` | vendored | PASS |  |
| `const` | vendored | PASS |  |
| `deeplinc` | vendored | PASS |  |
| `deepst` | vendored | PASS |  |
| `spage` | vendored | PASS |  |