# Smoke Tool Connectivity Status

Last verified: 2026-06-09 02:51
Total tools tested: 4

## Summary by install method

| Method | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| api | 3 | 1 | 0 |

## Per-tool detail

| Tool | Method | Status | Notes |
|---|---|---|---|
| `api_cellxgene_census` | api | PASS | 200 |
| `api_reactome` | api | PASS | 405 |
| `api_tabula` | api | PASS | 200 |
| `api_tcia` | api | FAIL | err:URLError:<urlopen error _ssl.c:999: The handshake operation timed out> |