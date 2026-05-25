# Smoke Tool Connectivity Status

Last verified: 2026-05-25 03:25
Total tools tested: 3

## Summary by install method

| Method | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| pip | 1 | 0 | 0 |
| vendored | 0 | 2 | 0 |

## Per-tool detail

| Tool | Method | Status | Notes |
|---|---|---|---|
| `spaceflow` | pip | PASS |  |
| `ccst` | vendored | FAIL | OSError: libtorch_cuda_cu.so: cannot open shared object file: No such file or directory |
| `const` | vendored | FAIL | OSError: Could not find/load shared object file |