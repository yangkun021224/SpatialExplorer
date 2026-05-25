# Smoke Tool Connectivity Status

Last verified: 2026-05-25 03:25
Total tools tested: 3

## Summary by install method

| Method | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| github | 1 | 1 | 0 |
| vendored | 1 | 0 | 0 |

## Per-tool detail

| Tool | Method | Status | Notes |
|---|---|---|---|
| `sedr` | github | PASS |  |
| `staligner` | github | FAIL | ModuleNotFoundError: No module named 'annoy' |
| `deepst` | vendored | PASS |  |