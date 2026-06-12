# Smoke Tool Connectivity Status

Last verified: 2026-06-08 22:46
Total tools tested: 12

## Summary by install method

| Method | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| github | 3 | 3 | 0 |
| source | 2 | 4 | 0 |

## Per-tool detail

| Tool | Method | Status | Notes |
|---|---|---|---|
| `card` | github | PASS | CARD |
| `cellchat` | github | PASS | CellChat |
| `giotto` | github | PASS | Giotto |
| `monocle3` | github | FAIL | Error: package ‘Biobase’ could not be loaded | In addition: Warning messages: | 1: package ‘Biobase’ was built under R v |
| `nichenetr` | github | FAIL | Error: package or namespace load failed for ‘nichenetr’ in dyn.load(file, DLLpath = DLLpath, ...): | unable to load shar |
| `numbat` | github | FAIL | Error: package or namespace load failed for ‘numbat’ in dyn.load(file, DLLpath = DLLpath, ...): | unable to load shared  |
| `clusterprofiler` | source | PASS | clusterProfiler |
| `dropletutils` | source | FAIL | 5: package ‘BiocGenerics’ was built under R version 4.6.0 | 6: package ‘S4Vectors’ was built under R version 4.6.0 | 7:  |
| `mistyr` | source | PASS | mistyR |
| `rliger` | source | FAIL | Error: package or namespace load failed for ‘rliger’ in dyn.load(file, DLLpath = DLLpath, ...): | unable to load shared  |
| `scdblfinder` | source | FAIL | 5: package ‘BiocGenerics’ was built under R version 4.6.0 | 6: package ‘S4Vectors’ was built under R version 4.6.0 | 7:  |
| `singlecelltk` | source | FAIL | 4: package ‘BiocGenerics’ was built under R version 4.6.0 | 5: package ‘S4Vectors’ was built under R version 4.6.0 | 6:  |