# Smoke Tool Connectivity Status

Last verified: 2026-06-09 00:11
Total tools tested: 10

## Summary by install method

| Method | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| api | 0 | 0 | 1 |
| github | 0 | 4 | 0 |
| source | 3 | 2 | 0 |

## Per-tool detail

| Tool | Method | Status | Notes |
|---|---|---|---|
| `api_tcia` | api | SKIP | geo-blocked from CN (re-test on unblocked network) |
| `monocle3` | github | FAIL | Error: package ‘Biobase’ could not be loaded | In addition: Warning messages: | 1: package ‘Biobase’ was built under R v |
| `nichenetr` | github | FAIL | Error: package or namespace load failed for ‘nichenetr’ in dyn.load(file, DLLpath = DLLpath, ...): | unable to load shar |
| `numbat` | github | FAIL | Error: package or namespace load failed for ‘numbat’ in dyn.load(file, DLLpath = DLLpath, ...): | unable to load shared  |
| `spacedeconv` | github | FAIL | R package spacedeconv not installed in candidate R libraries |
| `dropletutils` | source | PASS | DropletUtils |
| `fm_lazyslide` | source | PASS |  |
| `rliger` | source | FAIL | Error: package or namespace load failed for ‘rliger’ in dyn.load(file, DLLpath = DLLpath, ...): | unable to load shared  |
| `scdblfinder` | source | PASS | scDblFinder |
| `singlecelltk` | source | FAIL | 4: package ‘BiocGenerics’ was built under R version 4.6.0 | 5: package ‘S4Vectors’ was built under R version 4.6.0 | 6:  |