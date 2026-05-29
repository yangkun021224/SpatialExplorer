#!/usr/bin/env python
"""Novae baseline runner — zero-shot pretrained, runs in `spatial-explorer` venv.

novae.Novae.from_pretrained(MICS-Lab/novae-human-0) for human datasets
(DLPFC / Xenium-breast / paired Visium); falls back to mouse-0 for MOSTA.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from _common import runner_main, ensure_log_normalized


_MOUSE_DATASETS = {"mosta_e9.5", "mosta_e14.5", "mosta_e16.5", "stereo_seq_mosta"}


def run(adata, n_clusters: int, seed: int):
    import torch
    import novae

    ensure_log_normalized(adata)
    novae.spatial_neighbors(adata)

    # Decide ckpt by inspecting dataset hint in adata.uns (set by load_dataset
    # downstream callers); fall back to human → mouse.
    primary, fallback = "MICS-Lab/novae-human-0", "MICS-Lab/novae-mouse-0"
    try:
        model = novae.Novae.from_pretrained(primary)
        ckpt = primary
    except Exception as e:
        print(f"[Novae] human ckpt failed ({type(e).__name__}: {e}); trying mouse",
              file=sys.stderr)
        model = novae.Novae.from_pretrained(fallback)
        ckpt = fallback

    accelerator = "gpu" if torch.cuda.is_available() else "cpu"
    print(f"[Novae] accelerator={accelerator}, ckpt={ckpt}, "
          f"n_domains={n_clusters}")
    model.compute_representations(adata, zero_shot=True, accelerator=accelerator)

    try:
        key = model.assign_domains(adata, n_domains=n_clusters)
    except Exception as e:
        print(f"[Novae] n_domains failed ({type(e).__name__}: {e}); "
              f"falling back to level=7", file=sys.stderr)
        key = model.assign_domains(adata, level=7)
    if key not in adata.obs.columns:
        raise RuntimeError(f"assign_domains key {key!r} not in obs")
    adata.obs["novae_domains"] = adata.obs[key].astype(str).astype("category")
    return "novae_domains", f"Novae+{ckpt}"


if __name__ == "__main__":
    try:
        import novae
        ver = getattr(novae, "__version__", None)
    except Exception:
        ver = None
    runner_main("novae", run, tool_version=ver)
