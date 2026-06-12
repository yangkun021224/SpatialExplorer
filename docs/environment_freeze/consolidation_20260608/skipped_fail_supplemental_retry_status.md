# Smoke Tool Connectivity Status

Last verified: 2026-06-08 22:43
Total tools tested: 20

## Summary by install method

| Method | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| api | 0 | 2 | 0 |
| conda | 1 | 0 | 0 |
| github | 2 | 7 | 0 |
| source | 1 | 7 | 0 |

## Per-tool detail

| Tool | Method | Status | Notes |
|---|---|---|---|
| `api_tabula` | api | FAIL | err:TimeoutError:The read operation timed out |
| `api_tcia` | api | FAIL | err:URLError:<urlopen error _ssl.c:999: The handshake operation timed out> |
| `bass` | conda | PASS | BASS |
| `card` | github | FAIL | Execution halted |
| `cellchat` | github | FAIL | Execution halted |
| `giotto` | github | FAIL | Execution halted |
| `monocle3` | github | FAIL | Execution halted |
| `nichenetr` | github | FAIL | Execution halted |
| `numbat` | github | FAIL | Execution halted |
| `rctd` | github | PASS | spacexr |
| `scevan` | github | PASS | SCEVAN |
| `spacedeconv` | github | FAIL | R package spacedeconv not installed in candidate R libraries |
| `clusterprofiler` | source | FAIL | Execution halted |
| `dropletutils` | source | FAIL | Execution halted |
| `fm_lazyslide` | source | FAIL | missing: tools/LazySlide |
| `mistyr` | source | FAIL | Execution halted |
| `rliger` | source | FAIL | Execution halted |
| `scdblfinder` | source | FAIL | Execution halted |
| `singlecelltk` | source | FAIL | Execution halted |
| `stdeconvolve` | source | PASS | STdeconvolve |