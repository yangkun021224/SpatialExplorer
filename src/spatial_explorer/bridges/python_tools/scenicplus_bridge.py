"""SCENIC+ bridge — runs in scenicplus_env (Python 3.11).

SCENIC+ performs regulon inference across scATAC+scRNA.
Isolated due to strict loompy/pyscistarget version pinning.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from spatial_explorer.bridges.python_bridge import ENV_REGISTRY, run_in_env

ENV_NAME = "scenicplus_env"
REPO_ROOT = Path(__file__).resolve().parents[4]
SCENICPLUS_PYTHON = Path(
    os.environ.get("SPATIAL_EXPLORER_SCENICPLUS_PYTHON", REPO_ROOT / ".venvs/scenicplus/bin/python")
)

ENV_REGISTRY.setdefault(ENV_NAME, {"python_path": SCENICPLUS_PYTHON.as_posix()})


def smoke_test() -> dict[str, Any]:
    return run_in_env(
        ENV_NAME,
        """
import json, os
try:
    import scenicplus
    out = {'status': 'ok', 'version': getattr(scenicplus, '__version__', 'unknown')}
except Exception as e:
    out = {'status': 'fail', 'error': f'{type(e).__name__}: {str(e)[:200]}'}
with open(os.environ['SE_OUTPUT_JSON'], 'w') as f:
    json.dump(out, f)
""",
        timeout_sec=60,
    )


def run(adata_h5ad_path: str, **kwargs) -> dict[str, Any]:
    """Run SCENIC+ regulon inference (placeholder — full pipeline is multi-step)."""
    return run_in_env(
        ENV_NAME,
        f"""
import json, os
try:
    import scenicplus
    out = {{'status': 'ok', 'note': 'scenicplus loaded; full pipeline requires multi-step setup (see upstream docs)'}}
except Exception as e:
    out = {{'status': 'fail', 'error': f'{{type(e).__name__}}: {{str(e)[:200]}}'}}
with open(os.environ['SE_OUTPUT_JSON'], 'w') as f:
    json.dump(out, f)
""",
        timeout_sec=600,
    )
