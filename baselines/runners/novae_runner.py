#!/usr/bin/env python
"""Novae baseline runner — zero-shot pretrained, runs in `spatial-explorer` venv.

Uses the human checkpoint for human datasets and the mouse checkpoint for
mouse Xenium / MOSTA. Falls back to the other checkpoint if loading fails.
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


def run(adata, n_clusters: int, seed: int):
    import torch
    import novae

    ensure_log_normalized(adata)
    novae.spatial_neighbors(adata)

    primary, fallback = _checkpoint_pair(adata)
    try:
        model = novae.Novae.from_pretrained(primary)
        ckpt = primary
    except Exception as e:
        print(f"[Novae] primary ckpt failed ({type(e).__name__}: {e}); "
              f"trying {fallback}",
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


def _checkpoint_pair(adata) -> tuple[str, str]:
    uns = getattr(adata, "uns", {}) or {}
    dataset = str(uns.get("_spatial_explorer_dataset", "")).lower()
    platform = str(uns.get("_spatial_explorer_platform", "")).lower()
    text = f"{dataset} {platform}"
    mouse_tokens = (
        "mouse",
        "mosta",
        "stereo_seq",
        "benchmarkst_mhypo",
        "benchmarkst_mpfc",
        "benchmarkst_mvc",
    )
    if any(tok in text for tok in mouse_tokens):
        return "MICS-Lab/novae-mouse-0", "MICS-Lab/novae-human-0"
    return "MICS-Lab/novae-human-0", "MICS-Lab/novae-mouse-0"


if __name__ == "__main__":
    try:
        import novae
        ver = getattr(novae, "__version__", None)
    except Exception:
        ver = None
    runner_main("novae", run, tool_version=ver)
