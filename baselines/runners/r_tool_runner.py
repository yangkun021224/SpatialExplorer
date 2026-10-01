"""Generic Python wrapper for R-side baselines (BayesSpace/PRECAST/SpatialPCA).

Env: r_spatial (conda R 4.3 + Bioconductor)

Workflow:
  1. Load adata via _load_data
  2. Write adata to a tmp .h5ad (zellkonverter reads it on R side)
  3. subprocess-call Rscript <tool>.R <h5ad> <out_tsv> <n_clusters> <seed>
  4. Read back the TSV (obs, label) and assign to adata.obs["<tool>_domains"]

Each R tool runner is a thin shell — the heavy lifting is in the .R script.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import runner_main

# r_spatial conda env ships R 4.3 + Bioconductor libs. ~/.Renviron may set
# R_LIBS_USER=~/R/library (R 4.6 user lib), which gets prepended
# to .libPaths() and loads ABI-incompatible Rcpp/Biobase. Bypass it.
# The interpreter must come from the same env: the system Rscript (R 4.6)
# cannot load these R 4.3 builds ("undefined symbol: SETLENGTH / VECTOR_PTR").
_CONDA_ROOT = Path(os.environ.get("SPATIAL_EXPLORER_CONDA_ROOT", "").strip() or Path.home() / "miniforge3")
_R_SPATIAL_PREFIX = Path(os.environ.get("SPATIAL_EXPLORER_R_SPATIAL_PREFIX", "").strip() or _CONDA_ROOT / "envs" / "r_spatial")
_RSCRIPT = str(_R_SPATIAL_PREFIX / "bin" / "Rscript")
_R_ENV_OVERRIDE = {
    "R_ENVIRON_USER": "/dev/null",
    "R_LIBS_USER": str(_R_SPATIAL_PREFIX / "lib" / "R" / "library"),
    "R_LIBS_SITE": str(_R_SPATIAL_PREFIX / "lib" / "R" / "library"),
}

_TOOL_TO_RSCRIPT = {
    "bayesspace":  "bayesspace.R",
    "precast":     "precast.R",
    "spatialpca":  "spatialpca.R",
}


def _make_run(tool_id: str):
    rscript_name = _TOOL_TO_RSCRIPT[tool_id]
    rscript_path = Path(__file__).resolve().parent / rscript_name

    def run(adata, n_clusters: int, seed: int):
        import pandas as pd
        import numpy as np
        import scipy.io as sio
        import scipy.sparse as sps

        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            out_tsv = tmp_p / "labels.tsv"
            # Bypass zellkonverter (which would pull basilisk + miniconda).
            # Dump raw counts as Matrix Market + obs/var/spatial as TSV.
            counts_path = tmp_p / "counts.mtx"
            obs_path = tmp_p / "obs.tsv"
            var_path = tmp_p / "var.tsv"
            spatial_path = tmp_p / "spatial.tsv"

            X = adata.layers.get("counts", adata.X)
            if not sps.issparse(X):
                X = sps.csr_matrix(X)
            X = X.tocoo()
            # spots × genes — but BayesSpace expects genes × cells; let R transpose.
            sio.mmwrite(str(counts_path), X.astype(np.float32))

            obs_df = adata.obs.copy()
            obs_df.index.name = "obs"
            obs_df.to_csv(obs_path, sep="\t")

            var_df = adata.var.copy()
            var_df.index.name = "var"
            var_df.to_csv(var_path, sep="\t")

            coords = np.asarray(adata.obsm["spatial"])
            pd.DataFrame(coords, columns=["x", "y"],
                         index=adata.obs_names).to_csv(spatial_path, sep="\t",
                                                       index_label="obs")

            cmd = [_RSCRIPT, str(rscript_path),
                   str(tmp_p), str(out_tsv),
                   str(n_clusters), str(seed)]
            env = {**os.environ, **_R_ENV_OVERRIDE}
            print(f"[{tool_id}] subprocess: {' '.join(cmd)} "
                  f"(R_LIBS_USER={_R_ENV_OVERRIDE['R_LIBS_USER']})")
            r = subprocess.run(cmd, capture_output=True, text=True,
                                timeout=7200, env=env)
            sys.stderr.write(r.stderr)
            sys.stdout.write(r.stdout)
            if r.returncode != 0:
                raise RuntimeError(f"Rscript {rscript_name} failed: returncode {r.returncode}")

            labels = pd.read_csv(out_tsv, sep="\t")

        # Reindex to adata.obs_names (some R tools may filter cells)
        s = labels.set_index("obs")["label"].astype(str)
        col = f"{tool_id}_domains"
        adata.obs[col] = s.reindex(adata.obs_names).fillna("unassigned").astype("category")
        return col, f"{tool_id}(R,k={n_clusters})"

    return run


if __name__ == "__main__":
    import argparse
    # Sniff --tool from sys.argv WITHOUT consuming it (runner_main parses the rest)
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--tool", required=True, choices=list(_TOOL_TO_RSCRIPT))
    known, rest = p.parse_known_args()
    sys.argv = [sys.argv[0]] + rest  # leave the rest for runner_main
    runner_main(known.tool, _make_run(known.tool))
