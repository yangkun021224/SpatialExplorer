#!/usr/bin/env python
"""GraphST under BenchmarkST's run_GraphST configuration, kept under its own matrix tool id.

graphst_runner's defaults were aligned to BenchmarkST's script on 2026-09-27 (every gene; the package's own PCA and
mclust seeds 42 / 2020; prereg sdd_v3_deploy_pool_20260925, correction 2). The O3c matrix already holds `graphst`
cells made with the earlier wrapper settings; this id keeps the aligned cells apart
(outputs/matrix/<slice>/graphst_bst) so both stay reproducible. Same runner, same outputs.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from graphst_runner import run  # noqa: E402,F401
from _common import runner_main  # noqa: E402

if __name__ == "__main__":
    runner_main("graphst_bst", run, tool_version="GraphST-1.1.1 (BenchmarkST run_GraphST configuration)")
