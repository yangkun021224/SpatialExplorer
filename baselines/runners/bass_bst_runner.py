#!/usr/bin/env python
"""BASS under BenchmarkST's run_BASS configuration, kept under its own matrix tool id.

bass_runner's defaults were aligned to BenchmarkST's script on 2026-09-25 (init mclust, scaleFeature FALSE,
nsample 1000, Visium array coordinates, every non-empty gene; prereg sdd_v3_deploy_pool_20260925, correction).
The O3c matrix already holds `bass` cells made with the earlier package defaults; this id keeps the aligned
cells apart (outputs/matrix/<slice>/bass_bst) so both stay reproducible. Same runner, same outputs.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bass_runner import run  # noqa: E402,F401
from _common import runner_main  # noqa: E402

if __name__ == "__main__":
    runner_main("bass_bst", run, tool_version="BASS-1.1.0 (BenchmarkST run_BASS configuration)")
