# Smoke Tool Connectivity Status

Last verified: 2026-06-08 22:41
Total tools tested: 47

## Summary by install method

| Method | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| api | 3 | 2 | 0 |
| conda | 3 | 0 | 1 |
| github | 4 | 9 | 0 |
| isolated_uv_venv | 1 | 0 | 0 |
| source | 16 | 8 | 0 |

## Per-tool detail

| Tool | Method | Status | Notes |
|---|---|---|---|
| `api_cellxgene_census` | api | PASS | 200 |
| `api_pubchem` | api | PASS | 200 |
| `api_reactome` | api | PASS | 405 |
| `api_tabula` | api | FAIL | err:TimeoutError:The read operation timed out |
| `api_tcia` | api | FAIL | err:URLError:<urlopen error _ssl.c:999: The handshake operation timed out> |
| `adept` | conda | PASS |  |
| `bass` | conda | SKIP | no R package mapping for bass |
| `spacel` | conda | PASS |  |
| `spatialmgcn` | conda | PASS |  |
| `card` | github | FAIL | R package CARD not installed in candidate R libraries |
| `cellchat` | github | FAIL | R package CellChat not installed in candidate R libraries |
| `copykat` | github | PASS | copykat |
| `giotto` | github | FAIL | R package Giotto not installed in candidate R libraries |
| `monocle3` | github | FAIL | R package monocle3 not installed in candidate R libraries |
| `nichenetr` | github | FAIL | R package nichenetr not installed in candidate R libraries |
| `numbat` | github | FAIL | R package numbat not installed in candidate R libraries |
| `precast` | github | PASS | PRECAST |
| `rctd` | github | FAIL | R package spacexr not installed in candidate R libraries |
| `scevan` | github | FAIL | R package SCEVAN not installed in candidate R libraries |
| `spacedeconv` | github | FAIL | R package spacedeconv not installed in candidate R libraries |
| `spark` | github | PASS | SPARK |
| `spatialpca` | github | PASS | SpatialPCA |
| `scripro` | isolated_uv_venv | PASS |  |
| `bayesspace` | source | PASS | BayesSpace |
| `baysor` | source | PASS |  |
| `celloracle` | source | PASS |  |
| `clusterprofiler` | source | FAIL | R package clusterProfiler not installed in candidate R libraries |
| `dropletutils` | source | FAIL | Execution halted |
| `fm_conch_v1_5` | source | PASS | tools/Conchv1_5 |
| `fm_h_optimus_0` | source | PASS | tools/H-optimus-0 |
| `fm_hibou_l` | source | PASS | tools/Hibou-L |
| `fm_lazyslide` | source | FAIL | missing: tools/LazySlide |
| `fm_loki` | source | PASS | tools/Loki |
| `fm_plip` | source | PASS | tools/PLIP |
| `fm_titan` | source | PASS | tools/TITAN |
| `fm_uni2h` | source | PASS | tools/UNI2-h |
| `fm_virchow2` | source | PASS | tools/Virchow2 |
| `mesmer` | source | PASS |  |
| `mistyr` | source | FAIL | R package mistyR not installed in candidate R libraries |
| `proseg` | source | PASS |  |
| `rliger` | source | FAIL | R package rliger not installed in candidate R libraries |
| `scdblfinder` | source | FAIL | Execution halted |
| `singlecelltk` | source | FAIL | Execution halted |
| `singler` | source | PASS | SingleR |
| `slingshot` | source | PASS | slingshot |
| `soupx` | source | PASS | SoupX |
| `stdeconvolve` | source | FAIL | R package STdeconvolve not installed in candidate R libraries |