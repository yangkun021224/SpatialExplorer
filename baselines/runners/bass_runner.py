#!/usr/bin/env python
"""BASS baseline runner — orchestrates BASS (R) via subprocess in r_spatial env.

BASS (Li & Zhou 2022 Genome Biol). Bayesian joint cell-type clustering +
spatial-domain detection. Runs in r_spatial conda env (R 4.3 + SPARK + GIGrvg).

This runner itself runs in ANY python env (it shells out to Rscript). For the
unified dispatcher it is routed to r_spatial so `conda run -n r_spatial python`
provides the R toolchain in PATH (needed if R compilation is triggered).

Invoke:
    conda run -n r_spatial python baselines/runners/bass_runner.py \
        --dataset dlpfc_151673 --seed 42 --out outputs/baselines/dlpfc_151673/bass
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from _common import runner_main, ensure_raw_counts, _R_ENV_OVERRIDE, _CONDA_BASE

# Default cell-type count per platform (R domains comes from GT/n_clusters).
# BASS needs BOTH C (cell types, finer) and R (domains, coarser).
_DEFAULT_C = 20


def _positive_int_env(name: str, default: int | None, *, minimum: int = 1) -> int | None:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from exc
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value}")
    return value


def _bass_runtime_options() -> dict[str, int | None]:
    # min_cells 1 drops only all-zero genes: BenchmarkST's run_BASS passes every gene, and an all-zero gene
    # changes no library size and cannot enter SPARK-X's top 3000, so the result is the same with half the I/O.
    return {
        "min_cells": _positive_int_env("SE_BASS_MIN_CELLS", 1),
        "timeout_sec": _positive_int_env("SE_BASS_TIMEOUT_SEC", 7200),
        "c_celltypes": _positive_int_env("SE_BASS_C_CELLTYPES", None),
    }


def _bass_coords(adata) -> tuple:
    """Coordinates for BASS's spatial neighbour graph.

    BenchmarkST's run_BASS feeds Visium's array coordinates (row, col), so those are used when the data carries
    them (obsm['spatial_array'], or obs array_row / array_col); otherwise the spatial coordinates.
    SE_BASS_COORDS=spatial forces the spatial coordinates (the behaviour before 2026-09-25).
    """
    import numpy as np

    if os.environ.get("SE_BASS_COORDS", "auto").strip().lower() != "spatial":
        if "spatial_array" in adata.obsm:
            return np.asarray(adata.obsm["spatial_array"], dtype=float), "spatial_array"
        if "array_row" in adata.obs and "array_col" in adata.obs:
            return adata.obs[["array_row", "array_col"]].to_numpy(dtype=float), "array_row/array_col"
    if "spatial" in adata.obsm:
        return np.asarray(adata.obsm["spatial"], dtype=float), "spatial"
    for cx, cy in [("x_centroid", "y_centroid"), ("array_row", "array_col")]:
        if cx in adata.obs and cy in adata.obs:
            return adata.obs[[cx, cy]].to_numpy(dtype=float), f"{cx}/{cy}"
    raise RuntimeError("BASS: no spatial coords found")


def run(adata, n_clusters: int, seed: int):
    import numpy as np
    import pandas as pd
    import scanpy as sc
    from scipy.sparse import issparse

    options = _bass_runtime_options()
    adata_b = ensure_raw_counts(adata)
    sc.pp.filter_genes(adata_b, min_cells=int(options["min_cells"]))

    xy, coord_source = _bass_coords(adata_b)

    rscript = _HERE / "bass.R"
    R_domains = n_clusters
    C_celltypes = int(options["c_celltypes"] or max(_DEFAULT_C, n_clusters + 5))

    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)
        count_tsv = tmp_p / "counts.tsv"
        coord_tsv = tmp_p / "coords.tsv"
        out_tsv = tmp_p / "labels.tsv"

        X = adata_b.X
        X = X.toarray() if issparse(X) else np.asarray(X)
        # genes x cells
        genes = [str(g) for g in adata_b.var_names]
        cells = [str(c) for c in adata_b.obs_names]
        pd.DataFrame(X.T, index=genes, columns=cells).to_csv(count_tsv, sep="\t")
        pd.DataFrame(xy, index=cells, columns=["x", "y"]).to_csv(coord_tsv, sep="\t")

        cmd = [
            f"{_CONDA_BASE}/bin/conda", "run", "-n", "r_spatial",
            "--no-capture-output", "Rscript", str(rscript),
            str(count_tsv), str(coord_tsv),
            str(C_celltypes), str(R_domains), str(seed), str(out_tsv),
        ]
        env = {**os.environ, **_R_ENV_OVERRIDE}
        print(f"[BASS] subprocess: C={C_celltypes} R={R_domains} "
              f"genes={len(genes)} cells={len(cells)} coords={coord_source} "
              f"min_cells={options['min_cells']} timeout={options['timeout_sec']}")
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=int(options["timeout_sec"]), env=env)
        sys.stdout.write(r.stdout)
        sys.stderr.write(r.stderr)
        if r.returncode != 0:
            raise RuntimeError(f"BASS R subprocess failed (rc={r.returncode})")

        labels = pd.read_csv(out_tsv, sep="\t")
        labels["cell"] = labels["cell"].astype(str)

    s = labels.set_index("cell")["domain"].astype(str)
    col = "bass_domains"
    adata.obs[col] = (
        s.reindex(adata.obs_names.astype(str)).fillna("unassigned").astype("category").values
    )
    return col, "BASS"


if __name__ == "__main__":
    runner_main("bass", run, tool_version="BASS-1.1.0")
