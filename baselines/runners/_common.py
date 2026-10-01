"""Shared helpers for per-tool baseline runners.

Each runner is invoked as a STANDALONE script inside its own conda env
(legacy_pyg / modern_pyg / cellcharter_env / mender_env / nicheformer_env /
r_spatial). They must NOT depend on the spatial-explorer venv at runtime;
they pull a small subset of utilities via local imports only.

The orchestrator (Python on the main spatial-explorer venv) calls each
runner via:

    conda run -n <env> python baselines/runners/<tool>_runner.py \
        --dataset <key> --seed 42 --out outputs/baselines/<dataset>/<tool>/

Inputs/outputs (canonical contract, identical to scripts/run_baseline.py):

- result.json — { dataset, tool, ari, nmi, pas, n_clusters_target, n_clusters_actual,
                  elapsed_sec, seed, gated_out, gating_reason, error,
                  tool_version, n_obs, n_vars, platform, ground_truth_col,
                  method }
- labels.h5ad — adata with `<tool>_domains` column populated

Convention: each runner exposes a `run(adata, n_clusters, seed) -> (col, method)`
function and a `__main__` block calling `runner_main(run, tool_id)` below.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import random
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Callable

# Force non-interactive matplotlib BEFORE any other import.
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# rpy2 finds R through `R RHOME` on PATH. Under `conda run -n <env>` that is the env's
# own R, the one rpy2 was built against; run as <env>/bin/python directly, PATH still
# holds the system R 4.6, the embedded R 4.3 loads 4.6 packages ("undefined symbol
# R_ParentEnv") and the mclust call hangs. Point R_HOME at the env's R when it has one.
_ENV_R_HOME = Path(sys.prefix) / "lib" / "R"
if (_ENV_R_HOME / "bin" / "R").exists():
    os.environ.setdefault("R_HOME", str(_ENV_R_HOME))


_REPO = Path(__file__).resolve().parent.parent.parent  # SpatialExplorer_Standalone root
sys.path.insert(0, str(_REPO))
sys.path.insert(0, str(_REPO / "src"))


# ── GT / n_clusters helpers (mirrors scripts/run_baseline.py) ────────
_DLPFC_5LAYER_SLICES = {"151669", "151670", "151671", "151672"}
_INVALID_GT_LABELS = {
    "", "nan", "na", "n/a", "none", "null",
    "unlabeled", "unassigned", "unknown",
}


def _valid_gt_mask(series):
    s = series.astype("string").str.strip().str.lower()
    return series.notna() & ~s.isin(_INVALID_GT_LABELS)


def _gt_n_classes(series) -> int:
    mask = _valid_gt_mask(series)
    if int(mask.sum()) == 0:
        return 0
    return int(series[mask].astype("string").str.strip().nunique(dropna=True))


def resolve_n_clusters(
    dataset: str,
    adata,
    ground_truth_col: str | None = None,
) -> int:
    if ground_truth_col and ground_truth_col in adata.obs.columns:
        n = _gt_n_classes(adata.obs[ground_truth_col])
        if n >= 2:
            return n

    gt_col = None
    for cand in (
        "ground_truth_layer", "ground_truth_region",
        "ground_truth_cell_type", "annotation", "Region", "original_clusters",
        "label", "tissue",
    ):
        if cand in adata.obs.columns:
            gt_col = cand
            break
    if gt_col is not None:
        n = _gt_n_classes(adata.obs[gt_col])
        if n >= 2:
            return n
    if dataset.startswith("dlpfc_"):
        sid = dataset.split("_", 1)[1]
        return 5 if sid in _DLPFC_5LAYER_SLICES else 7
    if dataset == "dlpfc":
        return 7
    if dataset == "mosta_e9.5":
        return 12
    if dataset == "mosta_e11.5":
        return 19
    if dataset == "mosta_e12.5":
        return 23
    if dataset == "mosta_e14.5":
        return 26
    if dataset in ("mosta_e16.5", "stereo_seq_mosta"):
        return 25
    if dataset.startswith("xenium_janesick_breast_rep"):
        return 20
    if dataset == "xenium_janesick_visium_paired":
        return 11
    return 7


def set_seed(seed: int) -> None:
    random.seed(seed)
    import numpy as np
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    try:
        import torch
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
        # Seeding the generators is not enough on GPU. GraphST's inline template
        # pins these per restart and reproduces exactly (ARI 1.0000 across runs);
        # the runners went through here, which did not, and stagate came back at
        # 0.898. Called once per restart, so a library that flips benchmark on
        # while searching for a fast kernel cannot leave later restarts exposed.
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    except ImportError:
        pass


# Environment locations follow src/spatial_explorer/env_paths.py: the same variables, the same defaults under $HOME.
# This module runs inside the tools' own conda envs, so it cannot import that package.
_CONDA_BASE = os.environ.get("SPATIAL_EXPLORER_CONDA_ROOT", "").strip() or os.path.join(os.path.expanduser("~"), "miniforge3")
_R_SPATIAL_LIB = os.path.join(_CONDA_BASE, "envs", "r_spatial", "lib", "R", "library")
# r_spatial conda env override (mirrors r_tool_runner.py)
_R_ENV_OVERRIDE = {
    "R_ENVIRON_USER": "/dev/null",
    "R_LIBS_USER": _R_SPATIAL_LIB,
    "R_LIBS_SITE": _R_SPATIAL_LIB,
}


def mclust_via_subprocess(
    embedding,
    obs_names,
    n_clusters: int,
    seed: int,
    model_name: str = "EEE",
):
    """Run mclust in r_spatial conda env via subprocess.

    Replaces rpy2-based STAGATE_pyG.mclust_R / GraphST.utils.mclust_R, which
    fail in the spatial-explorer venv (rpy2 cannot find R). Matches the same
    contract as STAGATE/GraphST papers: Mclust(emb, G=n_clusters, modelNames="EEE").

    Args
    ----
    embedding : (n_obs, n_dim) numpy array of latent representation
    obs_names : list of barcode strings, length n_obs
    n_clusters : int, target K
    seed : int
    model_name : "EEE" (paper default) or "VVV" / etc.

    Returns
    -------
    pandas.Series of integer labels (1..n_clusters), indexed by obs_names.
    """
    import subprocess
    import tempfile
    import numpy as np
    import pandas as pd

    rscript_path = Path(__file__).resolve().parent / "mclust.R"
    if not rscript_path.exists():
        raise FileNotFoundError(f"mclust.R not found at {rscript_path}")

    emb = np.asarray(embedding, dtype=np.float64)
    if emb.shape[0] != len(obs_names):
        raise ValueError(f"emb rows ({emb.shape[0]}) != obs_names ({len(obs_names)})")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)
        emb_tsv = tmp_p / "embedding.tsv"
        out_tsv = tmp_p / "labels.tsv"

        original_obs_names = [str(x) for x in obs_names]
        # R read.table(row.names=1) rejects duplicate row names. Multi-slice
        # combined datasets can legitimately have repeated barcodes, so use
        # temporary unique row IDs for R and restore the original index on
        # return. Mclust preserves input row order in its output.
        if len(set(original_obs_names)) != len(original_obs_names):
            r_obs_names = [f"obs_{i}" for i in range(len(original_obs_names))]
        else:
            r_obs_names = original_obs_names

        df = pd.DataFrame(
            emb,
            index=r_obs_names,
            columns=[f"dim{i+1}" for i in range(emb.shape[1])],
        )
        df.index.name = "obs"
        df.to_csv(emb_tsv, sep="\t")

        cmd = [
            f"{_CONDA_BASE}/bin/conda", "run", "-n", "r_spatial",
            "--no-capture-output",
            "Rscript", str(rscript_path),
            str(emb_tsv), str(out_tsv),
            str(n_clusters), str(seed), model_name,
        ]
        # Strip R vars leaked from the *caller's* process before handing off to
        # r_spatial's R. When the caller runs inside an env that imports rpy2
        # (e.g. ADEPT/GAAE in legacy_pyg, which ships r-base 4.2), rpy2 sets
        # R_HOME on import to that env's R. Passing a stale R_HOME to r_spatial's
        # Rscript (R 4.6) makes it load the wrong R home → "package 'methods' not
        # found / compareNumericVersion / JIT" fatal. Removing the leaked vars lets
        # `conda run -n r_spatial` set the correct R_HOME; _R_ENV_OVERRIDE then
        # re-points R_LIBS at r_spatial. graphst/stagate (no rpy2) are unaffected.
        _LEAKY_R_VARS = (
            "R_HOME", "R_LIBS", "R_LIBS_USER", "R_LIBS_SITE",
            "R_PROFILE", "R_PROFILE_USER", "R_ENVIRON",
        )
        env = {k: v for k, v in os.environ.items() if k not in _LEAKY_R_VARS}
        env.update(_R_ENV_OVERRIDE)
        print(f"[mclust] subprocess Rscript mclust.R (n_obs={emb.shape[0]} dim={emb.shape[1]} K={n_clusters} model={model_name})")
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800, env=env)
        sys.stderr.write(r.stderr)
        sys.stdout.write(r.stdout)
        if r.returncode != 0:
            raise RuntimeError(f"mclust subprocess failed: returncode {r.returncode}")

        labels = pd.read_csv(out_tsv, sep="\t")
        labels["obs"] = labels["obs"].astype(str)

    s = labels.set_index("obs")["label"].astype(int).reindex(r_obs_names)
    return pd.Series(s.to_numpy(), index=original_obs_names, dtype=int)



def load_dataset(dataset: str):
    """Standalone loader — does NOT import run_agent (which pulls openai/dotenv).

    See baselines/runners/_dataset_loader.py for the dataset spec table.
    """
    from _dataset_loader import load_dataset as _ld
    return _ld(dataset)


def ensure_log_normalized(adata) -> None:
    import scanpy as sc
    from scipy.sparse import issparse

    x = adata.X
    if issparse(x):
        mx = float(x.data.max() if x.nnz else 0)
    else:
        mx = float(x.max())
    if mx > 30:
        if adata.raw is None:
            adata.raw = adata.copy()
        sc.pp.normalize_total(adata, target_sum=1e4)
        sc.pp.log1p(adata)


def _looks_like_raw_counts(x) -> bool:
    """Heuristic: integer-valued non-negative array → likely raw counts."""
    import numpy as np
    from scipy.sparse import issparse
    if issparse(x):
        if x.nnz == 0:
            return True
        sample = x.data[: min(10000, x.nnz)]
    else:
        flat = np.asarray(x).ravel()
        if flat.size == 0:
            return True
        sample = flat[: min(10000, flat.size)]
    sample = np.asarray(sample)
    if (sample < 0).any():
        return False
    # all values within tiny epsilon of nearest int → raw counts
    return bool(np.all(np.abs(sample - np.round(sample)) < 1e-6))


def _nonnegative_high_range(x) -> bool:
    """Return True for non-negative matrices that are unlikely to be log1p data."""
    import numpy as np
    from scipy.sparse import issparse

    if issparse(x):
        data = x.data
        if data.size == 0:
            return True
        mn = float(data.min())
        mx = float(data.max())
    else:
        arr = np.asarray(x)
        if arr.size == 0:
            return True
        mn = float(np.nanmin(arr))
        mx = float(np.nanmax(arr))
    return bool(mn >= 0 and mx > 30)


def ensure_raw_counts(adata):
    """Return a NEW adata with raw counts in .X (does not mutate caller)."""
    import numpy as np
    from scipy.sparse import issparse

    if adata.raw is not None:
        out = adata.raw.to_adata()
        out.obsm = adata.obsm.copy()
        out.uns = adata.uns.copy()
        return out
    for layer_name in (
        "counts", "count", "raw_counts", "raw_count", "umi", "umis",
        "UMI", "UMIs", "Count", "Counts",
    ):
        if layer_name in adata.layers:
            candidate = adata.layers[layer_name]
            if _looks_like_raw_counts(candidate):
                out = adata.copy()
                out.X = candidate.copy()
                return out
    # If X already looks integer (raw counts), use as-is.
    if _looks_like_raw_counts(adata.X):
        return adata.copy()
    if _nonnegative_high_range(adata.X):
        print(
            "[runner] WARNING: no integer raw count layer; using non-negative "
            "high-range X as pseudo-counts",
            file=sys.stderr,
        )
        return adata.copy()
    out = adata.copy()
    if issparse(out.X):
        out.X.data = np.expm1(out.X.data)
    else:
        out.X = np.expm1(out.X)
    print("[runner] WARNING: no raw counts available; using expm1 approximation", file=sys.stderr)
    return out


def compute_metrics(adata, gt_col: str, pred_col: str) -> dict[str, Any]:
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score
    gt = adata.obs[gt_col]
    pred = adata.obs[pred_col]
    pred_text = pred.astype("string").str.strip().str.lower()
    mask = _valid_gt_mask(gt) & pred.notna() & ~pred_text.isin({"", "nan"})
    if mask.sum() == 0:
        return {"ari": None, "nmi": None, "n_gt_evaluated": 0}
    return {
        "ari": round(float(adjusted_rand_score(
            gt[mask].astype(str), pred[mask].astype(str)
        )), 4),
        "nmi": round(float(normalized_mutual_info_score(
            gt[mask].astype(str), pred[mask].astype(str)
        )), 4),
        "n_gt_evaluated": int(mask.sum()),
    }


def _spatial_key(adata) -> str | None:
    for key in ("spatial", "X_spatial", "spatial_coords", "X_spatial_coords"):
        if key in adata.obsm:
            return key
    return None


def _batch_col(adata) -> str | None:
    for col in (
        "slices",
        "slice_id",
        "source_experiment",
        "Slice",
        "slice",
        "_batch",
        "batch",
    ):
        if col in adata.obs.columns and adata.obs[col].nunique(dropna=False) > 1:
            return col
    return None


def _pas_score(coords, labels, k: int = 10) -> tuple[float | None, int, int]:
    import numpy as np
    import pandas as pd
    from sklearn.neighbors import NearestNeighbors

    coords = np.asarray(coords)
    labels = pd.Series(labels).astype("string").fillna("").astype(str).to_numpy()
    n = int(coords.shape[0])
    if n <= 1:
        return None, 0, n

    n_neighbors = min(k + 1, max(1, n - 1))
    indices = NearestNeighbors(n_neighbors=n_neighbors).fit(coords).kneighbors(
        return_distance=False
    )
    abnormal = 0
    evaluated = 0
    for i, row in enumerate(indices):
        neigh = row[row != i][:k]
        if len(neigh) == 0:
            continue
        evaluated += 1
        if int(np.sum(labels[neigh] != labels[i])) > (len(neigh) / 2):
            abnormal += 1
    if evaluated == 0:
        return None, 0, n
    return round(float(abnormal / evaluated), 6), abnormal, evaluated


def compute_pas_metrics(adata, pred_col: str, *, k: int = 10) -> dict[str, Any]:
    spatial_key = _spatial_key(adata)
    if spatial_key is None or pred_col not in adata.obs.columns:
        return {}

    batch_col = _batch_col(adata)
    coords_all = adata.obsm[spatial_key]
    labels_all = adata.obs[pred_col]

    if batch_col is None:
        pas, abnormal, evaluated = _pas_score(coords_all, labels_all, k=k)
        return {
            "pas": pas,
            "pas_k": k,
            "pas_spatial_key": spatial_key,
            "pas_n_abnormal": abnormal,
            "pas_n_evaluated": evaluated,
        }

    by_slice: dict[str, float | None] = {}
    total_abnormal = 0
    total_evaluated = 0
    batch_values = adata.obs[batch_col].astype("string")
    for slice_id in batch_values.dropna().unique().tolist():
        mask = batch_values == slice_id
        pas, abnormal, evaluated = _pas_score(
            coords_all[mask.to_numpy()],
            labels_all[mask],
            k=k,
        )
        by_slice[str(slice_id)] = pas
        total_abnormal += abnormal
        total_evaluated += evaluated

    numeric = [value for value in by_slice.values() if value is not None]
    return {
        "pas": round(float(total_abnormal / total_evaluated), 6) if total_evaluated else None,
        "pas_k": k,
        "pas_spatial_key": spatial_key,
        "pas_batch_col": batch_col,
        "pas_n_slices": len(by_slice),
        "pas_macro_by_slice": round(float(sum(numeric) / len(numeric)), 6) if numeric else None,
        "pas_by_slice": by_slice,
        "pas_n_abnormal": total_abnormal,
        "pas_n_evaluated": total_evaluated,
    }


def _load_istbench_metrics_module():
    metrics_path = _REPO / "src" / "spatial_explorer" / "istbench_metrics.py"
    spec = importlib.util.spec_from_file_location("_spatial_explorer_istbench_metrics", metrics_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"could not load iSTBench metrics from {metrics_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_result(out_dir: Path, result: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "result.json", "w") as f:
        json.dump(result, f, indent=2, default=str)


def runner_main(
    tool_id: str,
    run_fn: Callable[[Any, int, int], tuple[str, str]],
    tool_version: str | None = None,
) -> None:
    """Entry point for any per-tool runner.

    run_fn signature: (adata, n_clusters, seed) -> (pred_col, method_str)
    The runner is expected to write `<tool>_domains` (or pred_col) into
    adata.obs and return the column name.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", required=True, help="Output directory")
    ap.add_argument("--no-h5ad", action="store_true",
                    help="Skip writing labels.h5ad (saves disk on big datasets)")
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    result: dict[str, Any] = {
        "dataset": args.dataset,
        "tool": tool_id,
        "seed": args.seed,
        "tool_version": tool_version,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "gated_out": False,
        "gating_reason": None,
        "error": None,
    }

    set_seed(args.seed)

    # Load dataset
    try:
        adata, gt_col, platform = load_dataset(args.dataset)
    except Exception as e:
        result["error"] = f"load_dataset failed: {type(e).__name__}: {e}"
        result["traceback"] = traceback.format_exc()
        result["elapsed_sec"] = 0.0
        write_result(out_dir, result)
        print(json.dumps({k: v for k, v in result.items() if k != "traceback"}, indent=2))
        sys.exit(2)

    result["platform"] = platform
    result["n_obs"] = int(adata.n_obs)
    result["n_vars"] = int(adata.n_vars)
    result["ground_truth_col"] = gt_col
    adata.uns["_spatial_explorer_dataset"] = args.dataset
    adata.uns["_spatial_explorer_platform"] = platform

    n_clusters = resolve_n_clusters(args.dataset, adata, gt_col)
    result["n_clusters_target"] = n_clusters

    t0 = time.time()
    try:
        pred_col, method = run_fn(adata, n_clusters, args.seed)
        result["method"] = method
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"
        result["traceback"] = traceback.format_exc()
        result["elapsed_sec"] = round(time.time() - t0, 2)
        write_result(out_dir, result)
        print(f"[runner] FAIL {args.dataset}/{tool_id}: {result['error']}",
              file=sys.stderr)
        sys.exit(1)

    result["elapsed_sec"] = round(time.time() - t0, 2)
    result["n_clusters_actual"] = int(adata.obs[pred_col].nunique())

    spatial_meta = adata.uns.get("spatial_metadata", {}) or {}
    if str(spatial_meta.get("benchmark", "")).lower() == "istbench":
        metrics_mod = _load_istbench_metrics_module()
        result.update(
            metrics_mod.compute_istbench_metrics(
                adata,
                pred_col,
                gt_col=gt_col or "original_domain",
                slice_col=str(spatial_meta.get("slice_col", "slices")),
                spatial_key=str(spatial_meta.get("spatial_key", "spatial")),
            )
        )
    else:
        if gt_col and gt_col in adata.obs.columns:
            result.update(compute_metrics(adata, gt_col, pred_col))
        else:
            result["ari"] = result["nmi"] = None
        result.update(compute_pas_metrics(adata, pred_col))

    if not args.no_h5ad:
        try:
            out_h5ad = out_dir / "labels.h5ad"
            adata.write_h5ad(str(out_h5ad))
            result["labels_h5ad"] = str(out_h5ad)
        except Exception as e:
            result["h5ad_write_error"] = str(e)

    write_result(out_dir, result)
    print(f"[runner] DONE {args.dataset}/{tool_id}: ari={result.get('ari')}, "
          f"nmi={result.get('nmi')}, elapsed={result['elapsed_sec']}s")
    print(json.dumps({k: v for k, v in result.items() if k != "traceback"}, indent=2))
