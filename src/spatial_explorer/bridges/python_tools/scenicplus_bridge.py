"""SCENIC+ bridge — runs in scenicplus_env (Python 3.11).

SCENIC+ performs regulon inference across scATAC+scRNA.
Isolated due to strict loompy/pyscistarget version pinning.
"""
from __future__ import annotations

from typing import Any

from spatial_explorer.bridges.python_bridge import run_in_env

ENV_NAME = "scenicplus_env"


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
