#!/usr/bin/env python
"""SpaDo baseline runner.

SpaDo expects cell-type proportions or cell-type labels as input to its SPACE
domain pipeline. This runner uses real deconvolution/proportion matrices when
present in ``adata.obsm``. If none are present it fails by default; expression
cluster proxies are available only through an explicit diagnostic environment
override and must not be used for paper-aligned metric claims.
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

from _common import runner_main, ensure_log_normalized  # noqa: E402


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int, *, minimum: int = 1) -> int:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    value = int(raw)
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value}")
    return value


def _env_float(name: str, default: float, *, minimum: float = 0.0) -> float:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    value = float(raw)
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value}")
    return value


def _safe_slice_labels(values) -> tuple[list[str], dict[str, str]]:
    import pandas as pd

    raw = pd.Series(values).astype(str).fillna("slice")
    mapping: dict[str, str] = {}
    safe_values: list[str] = []
    for value in raw:
        if value not in mapping:
            mapping[value] = f"Slice{len(mapping) + 1}"
        safe_values.append(mapping[value])
    return safe_values, mapping


def _spatial_coordinates(adata):
    import numpy as np
    import pandas as pd

    if "spatial" in adata.obsm:
        coords = np.asarray(adata.obsm["spatial"], dtype=float)
        return pd.DataFrame(coords[:, :2], columns=["X", "Y"])
    for x_col, y_col in (("X", "Y"), ("x", "y"), ("array_row", "array_col")):
        if x_col in adata.obs.columns and y_col in adata.obs.columns:
            return pd.DataFrame(
                {
                    "X": pd.to_numeric(adata.obs[x_col], errors="coerce").fillna(0.0).to_numpy(),
                    "Y": pd.to_numeric(adata.obs[y_col], errors="coerce").fillna(0.0).to_numpy(),
                }
            )
    raise RuntimeError("SpaDo: no spatial coordinates found in obsm['spatial'] or obs X/Y columns")


def _normalize_proportions(frame):
    import numpy as np

    frame = frame.apply(lambda col: col.astype(float))
    frame[frame < 0] = 0.0
    row_sum = frame.sum(axis=1).replace(0.0, np.nan)
    frame = frame.div(row_sum, axis=0).fillna(0.0)
    nonzero_cols = frame.sum(axis=0) > 0
    return frame.loc[:, nonzero_cols]


def _proportions_from_obsm(adata):
    import numpy as np
    import pandas as pd

    candidate_keys = [
        "cell_type_proportions",
        "cell_type_proportion",
        "cell_type_abundance",
        "cell_abundance",
        "deconvolution",
        "deconv",
        "proportions",
        "spatialdwls",
        "rctd",
        "RCTD",
    ]
    for key in candidate_keys:
        if key not in adata.obsm:
            continue
        value = adata.obsm[key]
        if hasattr(value, "columns"):
            frame = value.copy()
        else:
            arr = np.asarray(value)
            if arr.ndim != 2 or arr.shape[0] != adata.n_obs or arr.shape[1] < 2:
                continue
            frame = pd.DataFrame(arr, index=adata.obs_names, columns=[f"{key}_{i+1}" for i in range(arr.shape[1])])
        frame = frame.apply(pd.to_numeric, errors="coerce").fillna(0.0)
        if frame.shape[1] < 2 or float(frame.to_numpy().sum()) <= 0.0:
            continue
        return _normalize_proportions(frame.reset_index(drop=True)), f"obsm:{key}"
    return None, ""


def _top_variable_matrix(adata, max_features: int):
    import numpy as np
    from scipy.sparse import issparse

    x = adata.X
    if issparse(x):
        mean = np.asarray(x.mean(axis=0)).ravel()
        mean_sq = np.asarray(x.multiply(x).mean(axis=0)).ravel()
        variance = mean_sq - mean * mean
    else:
        arr = np.asarray(x, dtype=float)
        variance = np.nanvar(arr, axis=0)
    n_features = min(max_features, adata.n_vars)
    if n_features <= 0:
        raise RuntimeError("SpaDo proxy feature selection found no features")
    top_idx = np.argsort(variance)[-n_features:]
    return adata.X[:, top_idx]


def _expression_proxy_proportions(adata, *, n_clusters: int, seed: int):
    import numpy as np
    import pandas as pd
    from scipy.sparse import issparse
    from sklearn.cluster import KMeans
    from sklearn.decomposition import PCA, TruncatedSVD

    allow_proxy = _env_bool("SE_SPADO_ALLOW_EXPRESSION_PROXY", False)
    if not allow_proxy:
        raise RuntimeError(
            "SpaDo requires deconvolution/cell-type proportions; no supported adata.obsm matrix was found"
        )

    work = adata.copy()
    ensure_log_normalized(work)
    max_features = _env_int("SE_SPADO_PROXY_MAX_FEATURES", min(2000, max(1, work.n_vars)))
    matrix = _top_variable_matrix(work, max_features=max_features)
    n_components = min(_env_int("SE_SPADO_PROXY_N_PCS", 20), max(1, work.n_obs - 1), max(1, matrix.shape[1] - 1))
    if issparse(matrix):
        embedding = TruncatedSVD(n_components=n_components, random_state=seed).fit_transform(matrix)
    else:
        embedding = PCA(n_components=n_components, random_state=seed).fit_transform(np.asarray(matrix, dtype=float))
    max_types_default = max(2, min(30, max(n_clusters * 2, 4), max(2, work.n_obs // 20)))
    n_types = min(_env_int("SE_SPADO_PROXY_N_TYPES", max_types_default), work.n_obs)
    labels = KMeans(n_clusters=n_types, random_state=seed, n_init=10).fit_predict(embedding)
    columns = [f"proxy_type_{i + 1}" for i in range(n_types)]
    one_hot = np.zeros((work.n_obs, n_types), dtype=float)
    one_hot[np.arange(work.n_obs), labels] = 1.0
    return pd.DataFrame(one_hot, columns=columns), "expression_cluster_proxy"


def _write_spado_inputs(adata, proportions, tmp_p: Path):
    import pandas as pd

    coords = _spatial_coordinates(adata)
    safe_cells = [f"C{i + 1}" for i in range(adata.n_obs)]
    if "slices" in adata.obs.columns:
        raw_slices = adata.obs["slices"]
    elif "slice_id" in adata.obs.columns:
        raw_slices = adata.obs["slice_id"]
    else:
        raw_slices = pd.Series(["slice1"] * adata.n_obs)
    safe_slices, slice_mapping = _safe_slice_labels(raw_slices)

    coord_df = pd.DataFrame(
        {
            "cell": safe_cells,
            "slice": safe_slices,
            "X": coords["X"].to_numpy(dtype=float),
            "Y": coords["Y"].to_numpy(dtype=float),
        }
    )
    decon_df = proportions.reset_index(drop=True).copy()
    decon_df.insert(0, "cell", safe_cells)

    coord_csv = tmp_p / "spado_coordinates.csv"
    decon_csv = tmp_p / "spado_proportions.csv"
    coord_df.to_csv(coord_csv, index=False)
    decon_df.to_csv(decon_csv, index=False)
    return coord_csv, decon_csv, {cell: idx for idx, cell in enumerate(safe_cells)}, slice_mapping


def _run_spado_r(
    *,
    coord_csv: Path,
    decon_csv: Path,
    out_csv: Path,
    n_domains: int,
) -> None:
    r_script = out_csv.with_suffix(".R")
    r_script.write_text(
        r'''
suppressPackageStartupMessages({
  library(SpaDo)
})
options(stringsAsFactors = FALSE)
args <- commandArgs(trailingOnly = TRUE)
coord_csv <- args[[1]]
decon_csv <- args[[2]]
out_csv <- args[[3]]
domain_num <- as.integer(args[[4]])
radius <- as.numeric(args[[5]])
distance <- args[[6]]
no_cores <- as.integer(args[[7]])

coord <- read.csv(coord_csv, check.names = FALSE)
decon <- read.csv(decon_csv, check.names = FALSE)
rownames(decon) <- decon$cell
decon$cell <- NULL
coord$slice <- as.character(coord$slice)

coord_list <- list()
decon_list <- list()
for (slice_name in unique(coord$slice)) {
  rows <- coord[coord$slice == slice_name, , drop = FALSE]
  ids <- as.character(rows$cell)
  coord_part <- rows[, c("X", "Y"), drop = FALSE]
  rownames(coord_part) <- ids
  decon_part <- decon[ids, , drop = FALSE]
  coord_list[[slice_name]] <- coord_part
  decon_list[[slice_name]] <- decon_part
}

space <- SpatialCellTypeDistribution_multiple(
  sample_information_coordinate_list = coord_list,
  sequence_resolution = "spot",
  sample_information_decon_list = decon_list,
  r = radius
)
dist_mat <- DistributionDistance(
  space$cell_type_distribution_combine,
  distance = distance,
  no_cores = no_cores
)
domain <- DomainHclust(
  dist_mat,
  autoselection = FALSE,
  domain_num = domain_num
)
labels <- domain$hclust_result_df[, domain_num]
combined_id <- names(labels)
out <- data.frame(
  combined_id = combined_id,
  cell = sub("^[^_]+_", "", combined_id),
  domain = as.character(labels),
  stringsAsFactors = FALSE
)
write.csv(out, out_csv, row.names = FALSE)
'''.lstrip(),
        encoding="utf-8",
    )
    cmd = [
        "Rscript",
        str(r_script),
        str(coord_csv),
        str(decon_csv),
        str(out_csv),
        str(int(n_domains)),
        str(_env_float("SE_SPADO_RADIUS", 150.0)),
        os.environ.get("SE_SPADO_DISTANCE", "JSD"),
        str(_env_int("SE_SPADO_NO_CORES", 1)),
    ]
    completed = subprocess.run(
        cmd,
        check=False,
        capture_output=True,
        text=True,
        timeout=_env_int("SE_SPADO_TIMEOUT_SEC", 1800),
    )
    sys.stdout.write(completed.stdout or "")
    sys.stderr.write(completed.stderr or "")
    if completed.returncode != 0:
        raise RuntimeError(f"SpaDo R subprocess failed with exit code {completed.returncode}")
    if not out_csv.exists():
        raise RuntimeError(f"SpaDo R subprocess did not write labels: {out_csv}")


def run(adata, n_clusters: int, seed: int):
    import pandas as pd

    proportions, source = _proportions_from_obsm(adata)
    proxy = False
    if proportions is None:
        proportions, source = _expression_proxy_proportions(adata, n_clusters=n_clusters, seed=seed)
        proxy = True

    n_domains = min(max(2, int(n_clusters)), int(adata.n_obs))
    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)
        coord_csv, decon_csv, cell_to_pos, slice_mapping = _write_spado_inputs(adata, proportions, tmp_p)
        label_csv = tmp_p / "spado_labels.csv"
        _run_spado_r(
            coord_csv=coord_csv,
            decon_csv=decon_csv,
            out_csv=label_csv,
            n_domains=n_domains,
        )
        labels = pd.read_csv(label_csv)

    label_map = labels.drop_duplicates("cell").set_index("cell")["domain"].astype(str).to_dict()
    ordered = [label_map.get(cell, "unassigned") for cell in cell_to_pos]
    col = "spado_domains"
    adata.obs[col] = pd.Series(ordered, index=adata.obs_names).astype("category")
    adata.uns["spado_runner"] = {
        "input_source": source,
        "proxy_input": proxy,
        "slice_mapping": slice_mapping,
        "n_domains": n_domains,
    }
    method = "SpaDo-proxy-expression-clusters" if proxy else f"SpaDo-{source}"
    return col, method


if __name__ == "__main__":
    runner_main("spado", run, tool_version="SpaDo-1.2.0")
