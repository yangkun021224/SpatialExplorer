# Smoke Tool Connectivity Status

Last verified: 2026-06-14 23:19
Total tools tested: 150

## Summary by install method

| Method | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| api | 27 | 0 | 4 |
| conda | 4 | 0 | 0 |
| github | 21 | 0 | 0 |
| isolated_uv_venv | 2 | 0 | 0 |
| pip | 53 | 0 | 0 |
| source | 27 | 0 | 6 |
| vendored | 6 | 0 | 0 |

## Per-tool detail

| Tool | Method | Status | Notes |
|---|---|---|---|
| `api_10x_datasets` | api | PASS | 200 |
| `api_allen` | api | PASS | 200 |
| `api_biorxiv` | api | PASS | 200 |
| `api_cellmarker_v2` | api | PASS | 200 |
| `api_cellxgene_census` | api | SKIP | geo-blocked from CN (re-test on unblocked network) |
| `api_ensembl` | api | PASS | 200 |
| `api_europepmc` | api | PASS | 200 |
| `api_gtex` | api | PASS | 405 |
| `api_hca` | api | PASS | 200 |
| `api_hpa` | api | PASS | 400 |
| `api_kegg` | api | PASS | 200 |
| `api_ols` | api | PASS | 200 |
| `api_omim` | api | PASS | 403 |
| `api_open_targets` | api | PASS | 400 |
| `api_openalex` | api | PASS | 200 |
| `api_panglaodb` | api | PASS | 200 |
| `api_pdb` | api | PASS | 200 |
| `api_pubchem` | api | PASS | 200 |
| `api_reactome` | api | SKIP | geo-blocked from CN (re-test on unblocked network) |
| `api_scatlas` | api | PASS | 200 |
| `api_scea` | api | PASS | 200 |
| `api_sctype` | api | PASS | 200 |
| `api_single_cell_portal` | api | PASS | 406 |
| `api_spatialdb` | api | PASS | SSL cert issue, host reachable |
| `api_stellaris` | api | PASS | SSL cert issue, host reachable |
| `api_string` | api | PASS | 400 |
| `api_tabula` | api | SKIP | geo-blocked from CN (re-test on unblocked network) |
| `api_tcga` | api | PASS | 200 |
| `api_tcia` | api | SKIP | geo-blocked from CN (re-test on unblocked network) |
| `api_uniprot` | api | PASS | 400 |
| `api_wikipathways` | api | PASS | 404 |
| `adept` | conda | PASS |  |
| `bass` | conda | PASS | BASS |
| `spacel` | conda | PASS |  |
| `spatialmgcn` | conda | PASS |  |
| `bayestme` | github | PASS |  |
| `card` | github | PASS | CARD |
| `cellchat` | github | PASS | CellChat |
| `copykat` | github | PASS | copykat |
| `cytospace` | github | PASS |  |
| `giotto` | github | PASS | Giotto |
| `instanseg` | github | PASS |  |
| `instant` | github | PASS |  |
| `mender` | github | PASS |  |
| `monocle3` | github | PASS | monocle3 |
| `nichenetr` | github | PASS | nichenetr |
| `numbat` | github | PASS | numbat |
| `precast` | github | PASS | PRECAST |
| `rctd` | github | PASS | spacexr |
| `scevan` | github | PASS | SCEVAN |
| `sedr` | github | PASS |  |
| `spacedeconv` | github | PASS | spacedeconv |
| `spark` | github | PASS | SPARK |
| `spatialpca` | github | PASS | SpatialPCA |
| `stalign` | github | PASS |  |
| `staligner` | github | PASS |  |
| `scenicplus` | isolated_uv_venv | PASS |  |
| `scripro` | isolated_uv_venv | PASS |  |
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
| `commot` | pip | PASS |  |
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
| `spanve` | pip | PASS |  |
| `spatialdata` | pip | PASS |  |
| `spatialdata_plot` | pip | PASS |  |
| `spatialde` | pip | PASS |  |
| `spatialdm` | pip | PASS |  |
| `squidpy` | pip | PASS |  |
| `stagate` | pip | PASS |  |
| `stardist` | pip | PASS |  |
| `stlearn` | pip | PASS |  |
| `tangram` | pip | PASS |  |
| `bayesspace` | source | PASS | BayesSpace |
| `baysor` | source | PASS |  |
| `celloracle` | source | PASS |  |
| `clusterprofiler` | source | PASS | clusterProfiler |
| `dropletutils` | source | PASS | DropletUtils |
| `fm_conch_v1_5` | source | PASS | tools/Conchv1_5 |
| `fm_h_optimus_0` | source | PASS | tools/H-optimus-0 |
| `fm_hibou_l` | source | PASS | tools/Hibou-L |
| `fm_lazyslide` | source | PASS |  |
| `fm_loki` | source | PASS | tools/Loki |
| `fm_plip` | source | PASS | tools/PLIP |
| `fm_titan` | source | PASS | tools/TITAN |
| `fm_uni2h` | source | PASS | tools/UNI2-h |
| `fm_virchow2` | source | PASS | tools/Virchow2 |
| `gpcounts` | source | PASS |  |
| `graphst_with_paste` | source | SKIP | no source probe mapping for graphst_with_paste |
| `mesmer` | source | PASS |  |
| `mistyr` | source | PASS | mistyR |
| `proseg` | source | PASS |  |
| `rliger` | source | PASS | rliger |
| `scdblfinder` | source | PASS | scDblFinder |
| `singlecelltk` | source | PASS | singleCellTK |
| `singler` | source | PASS | SingleR |
| `slingshot` | source | PASS | slingshot |
| `soupx` | source | PASS | SoupX |
| `spacci` | source | SKIP | no source probe mapping for spacci |
| `spado` | source | SKIP | no source probe mapping for spado |
| `sparkx` | source | SKIP | no source probe mapping for sparkx |
| `spatalk` | source | PASS |  |
| `spatialde2` | source | PASS |  |
| `spicemix` | source | SKIP | no source probe mapping for spicemix |
| `stamapper` | source | SKIP | no source probe mapping for stamapper |
| `stdeconvolve` | source | PASS | STdeconvolve |
| `ccst` | vendored | PASS |  |
| `cellnest` | vendored | PASS |  |
| `const` | vendored | PASS |  |
| `deeplinc` | vendored | PASS |  |
| `deepst` | vendored | PASS |  |
| `spage` | vendored | PASS |  |