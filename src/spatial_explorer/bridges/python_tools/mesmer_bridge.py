"""Mesmer (DeepCell) bridge — runs in deepcell_env (tensorflow-gpu).

Mesmer performs cell segmentation on multiplexed imaging / H&E.
Isolated because tensorflow-gpu conflicts with main env torch CUDA.
"""
from __future__ import annotations

from typing import Any

from spatial_explorer.bridges.python_bridge import run_in_env

ENV_NAME = "deepcell_env"


def smoke_test() -> dict[str, Any]:
    return run_in_env(
        ENV_NAME,
        """
import json, os
try:
    from deepcell.applications import Mesmer
    out = {'status': 'ok', 'note': 'Mesmer imported from deepcell.applications'}
except Exception as e:
    out = {'status': 'fail', 'error': f'{type(e).__name__}: {str(e)[:200]}'}
with open(os.environ['SE_OUTPUT_JSON'], 'w') as f:
    json.dump(out, f)
""",
        timeout_sec=90,
    )


def segment(image_path: str, compartment: str = "whole-cell") -> dict[str, Any]:
    """Run Mesmer whole-cell / nuclear segmentation.

    Args:
        image_path: TIFF / PNG / NPY with shape (H, W, 2) — (nuclear, membrane)
        compartment: 'whole-cell' | 'nuclear' | 'both'
    """
    return run_in_env(
        ENV_NAME,
        f"""
import json, os, numpy as np
try:
    from deepcell.applications import Mesmer
    from skimage.io import imread
    img = imread({image_path!r})
    if img.ndim == 2:
        img = np.stack([img, img], axis=-1)
    app = Mesmer()
    seg = app.predict(img[np.newaxis, ...], compartment={compartment!r})
    np.save('/tmp/se_mesmer_seg.npy', seg)
    out = {{'status': 'ok', 'result': {{'output_npy': '/tmp/se_mesmer_seg.npy',
                                         'shape': list(seg.shape)}}}}
except Exception as e:
    out = {{'status': 'fail', 'error': f'{{type(e).__name__}}: {{str(e)[:200]}}'}}
with open(os.environ['SE_OUTPUT_JSON'], 'w') as f:
    json.dump(out, f)
""",
        timeout_sec=1800,
    )


run = segment
