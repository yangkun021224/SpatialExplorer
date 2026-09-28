#!/usr/bin/env python
"""BANKSY under its paper's DLPFC configuration, kept under its own matrix tool id.

The O3c matrix holds `banksy` cells made with the earlier wrapper (lambda 0.8, all genes, log-normalised, 15
neighbours). This id runs banksy_runner.run_paper -- lambda 0.2, k_geom 18, 2,000 HVGs, median-library normalisation
(prereg sdd_v3_deploy_pool_20260925, correction 3) -- into outputs/matrix/<slice>/banksy_paper, so both stay
reproducible.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from banksy_runner import run_paper as run  # noqa: E402
from _common import runner_main  # noqa: E402

if __name__ == "__main__":
    try:
        from importlib.metadata import version
        ver = f"pybanksy-{version('pybanksy')} (paper DLPFC configuration)"
    except Exception:
        ver = "pybanksy (paper DLPFC configuration)"
    runner_main("banksy_paper", run, tool_version=ver)
