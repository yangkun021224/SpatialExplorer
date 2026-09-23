"""BayesSpace baseline runner — thin entry over `r_tool_runner` (env: r_spatial, R 4.3 + Bioconductor).

`scripts/matrix_cell.py` imports `<tool>_runner` and calls `run(adata, n_clusters, seed)`;
the R-side work is `bayesspace.R`, shared with `r_tool_runner.py --tool bayesspace`.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import runner_main  # noqa: E402
from r_tool_runner import _make_run  # noqa: E402

run = _make_run("bayesspace")

if __name__ == "__main__":
    runner_main("bayesspace", run)
