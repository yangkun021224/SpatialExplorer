"""Gene regulatory network adapter registry."""

from __future__ import annotations

from spatial_explorer.env_paths import env_path
import json
import importlib.util
import os
import sys
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

try:  # Optional: only GRNBoost2/pySCENIC routes require arboreto.
    from arboreto.algo import SGBM_KWARGS, grnboost2
    from arboreto.core import create_graph
except Exception:  # noqa: BLE001
    SGBM_KWARGS = None
    grnboost2 = None
    create_graph = None

try:  # Optional: only Dask-backed GRN routes require distributed.
    from distributed import Client, LocalCluster
except Exception:  # noqa: BLE001
    Client = None
    LocalCluster = None


from spatial_explorer.resources import bundled_resource, tool_source

GRN_RESULT_SCHEMA_VERSION = "grn_result.v1"
REPO_ROOT = Path(__file__).resolve().parents[3]
# Runtime TF lists are bundled INSIDE the package (tool, not data) so GRN runs
# without the replaceable/deletable data/ tree; legacy data/ path is a fallback.
DEFAULT_HUMAN_TF_LIST = bundled_resource(
    "grn",
    "hs_hgnc_tfs.txt",
    legacy="vendor/core5_tools/GRN/pySCENIC-master/pySCENIC-master/resources/hs_hgnc_tfs.txt",
)
DEFAULT_MOUSE_TF_LIST = bundled_resource(
    "grn",
    "mm_mgi_tfs.txt",
    legacy="vendor/core5_tools/GRN/pySCENIC-master/pySCENIC-master/resources/mm_mgi_tfs.txt",
)
DEFAULT_CELLORACLE_BASE_GRN_DIR = tool_source(
    "GRN/CellOracle-master/CellOracle-master/celloracle/data/promoter_base_GRN"
)
DEFAULT_CELLORACLE_BASE_GRN = (
    DEFAULT_CELLORACLE_BASE_GRN_DIR / "mm9_TFinfo_dataframe_gimmemotifsv5_fpr1_threshold_10_20210630.parquet"
)
DEFAULT_CELLORACLE_HUMAN_BASE_GRN = (
    DEFAULT_CELLORACLE_BASE_GRN_DIR / "hg38_TFinfo_dataframe_gimmemotifsv5_fpr1_threshold_10_20210630.parquet"
)
DEFAULT_SCING_SOURCE_DIR = tool_source("GRN/SCING-main/SCING-main/src")
DEFAULT_SCRIPRO_SOURCE_DIR = tool_source("GRN/SCRIPro-main/SCRIPro-main")
GRN_DATASET_DIR = REPO_ROOT / "data/functions/grn"
GRN_RUNTIME_RESOURCE_DIR = GRN_DATASET_DIR / "tools" / "runtime_resources"
GRN_TEST_INPUT_DIR = GRN_DATASET_DIR / "raw" / "test_inputs"
DEFAULT_SCRIPRO_REFERENCE_DIR = GRN_RUNTIME_RESOURCE_DIR / "SCRIPro_references"
DEFAULT_DICTYS_INPUT_DIR = GRN_TEST_INPUT_DIR / "dictys_inputs"
DEFAULT_SCENICPLUS_RESOURCE_DIR = GRN_RUNTIME_RESOURCE_DIR / "scenicplus_resources"
DEFAULT_SCENICPLUS_INPUT_DIR = GRN_TEST_INPUT_DIR / "scenicplus_inputs"
DEFAULT_SCRIPRO_PYTHON = REPO_ROOT / ".venvs/scripro_uv310/bin/python"
DEFAULT_SCENICPLUS_PYTHON = Path(
    os.environ.get("SPATIAL_EXPLORER_SCENICPLUS_PYTHON", str(env_path("scenicplus_env", "bin", "python")))
)
FALLBACK_SCENICPLUS_PYTHON = REPO_ROOT / ".venvs/scenicplus/bin/python"
DEFAULT_DICTYS_SOURCE_DIR = tool_source("GRN/dictys-master/dictys-master")
DEFAULT_SCENICPLUS_SOURCE_DIR = tool_source("GRN/scenicplus-main/scenicplus-main")
DEFAULT_SCENICPLUS_HG38_RANKINGS = (
    DEFAULT_SCENICPLUS_RESOURCE_DIR / "hg38_screen_v10_clust.regions_vs_motifs.rankings.feather"
)
DEFAULT_SCENICPLUS_HG38_SCORES = (
    DEFAULT_SCENICPLUS_RESOURCE_DIR / "hg38_screen_v10_clust.regions_vs_motifs.scores.feather"
)
DEFAULT_SCENICPLUS_MOTIF_COLLECTION = (
    DEFAULT_SCENICPLUS_RESOURCE_DIR / "aertslab_motif_collection/v10nr_clust_public"
)
DEFAULT_SCENICPLUS_CBUST = DEFAULT_SCENICPLUS_RESOURCE_DIR / "programs/cbust"
DEFAULT_SCENICPLUS_MULTIOME_DIR = DEFAULT_SCENICPLUS_INPUT_DIR / "human_brain_3k"


BLOCKED_GRN_TOOLS = {"scripro", "dictys"}
HISTORICAL_BLOCKED_GRN_TOOLS = BLOCKED_GRN_TOOLS | {"scenicplus"}


def _require_arboreto_grnboost2() -> None:
    global SGBM_KWARGS, grnboost2, create_graph
    if SGBM_KWARGS is not None and grnboost2 is not None and create_graph is not None:
        return
    try:
        from arboreto.algo import SGBM_KWARGS as imported_sgbm_kwargs
        from arboreto.algo import grnboost2 as imported_grnboost2
        from arboreto.core import create_graph as imported_create_graph
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(
            "arboreto is required for arboreto_grnboost2 / pyscenic_grnboost2 GRN execution"
        ) from exc
    SGBM_KWARGS = imported_sgbm_kwargs
    grnboost2 = imported_grnboost2
    create_graph = imported_create_graph


def _require_distributed_client() -> None:
    global Client, LocalCluster
    if Client is not None and LocalCluster is not None:
        return
    try:
        from distributed import Client as imported_client
        from distributed import LocalCluster as imported_local_cluster
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("distributed is required for Dask-backed GRN execution") from exc
    Client = imported_client
    LocalCluster = imported_local_cluster


def _dense_matrix(x: Any) -> np.ndarray:
    return x.toarray() if hasattr(x, "toarray") else np.asarray(x)


def _select_variable_genes(adata: Any, max_genes: int, protect_genes: Any = None) -> Any:
    if adata.n_vars <= max_genes:
        return adata
    x = _dense_matrix(adata.X)
    expressed = np.asarray(x.sum(axis=0)).ravel() > 0
    if expressed.sum() < len(expressed):
        adata = adata[:, expressed].copy()
        x = _dense_matrix(adata.X)
    if adata.n_vars <= max_genes:
        return adata
    variances = np.asarray(x.var(axis=0)).ravel()
    order = np.argsort(variances)[::-1]
    protect = {str(g) for g in protect_genes} if protect_genes else set()
    if not protect:
        keep = np.sort(order[:max_genes])
        return adata[:, keep].copy()
    # TF-aware: retain top-variance protected genes (regulators) through the variance cut so the
    # downstream TF<->gene overlap is never empty, then fill the remaining budget with top-variance
    # targets. OPT-10's curated TF list dropped the high-expression pseudo-TFs that used to survive
    # the pure-variance cut on large transcriptomes (mirrors OPT-19's LR-gene protection for CCI).
    var_names = [str(g) for g in adata.var_names]
    is_protected = np.array([g in protect for g in var_names])
    protected_order = [int(i) for i in order if is_protected[i]]
    other_order = [int(i) for i in order if not is_protected[i]]
    n_prot = min(len(protected_order), max(10, max_genes // 5))  # cap regulators ~20% of the budget
    keep_idx = protected_order[:n_prot] + other_order[: max_genes - n_prot]
    keep = np.sort(np.array(keep_idx[:max_genes], dtype=int))
    return adata[:, keep].copy()


def _read_tf_names(tf_list_path: Path) -> list[str]:
    if not tf_list_path.exists():
        raise FileNotFoundError(f"TF list not found: {tf_list_path}")
    names = []
    for line in tf_list_path.read_text(encoding="utf-8").splitlines():
        value = line.strip()
        if value and not value.startswith("#"):
            names.append(value)
    return names


def _tf_protect_pool(tf_list_path: Path) -> set[str]:
    """Union of candidate TF names (requested list + mouse fallback) to protect through gene
    selection, mirroring _resolve_tf_names' candidate set. Empty on any read error (never raises)."""
    candidates = [Path(tf_list_path)]
    if Path(tf_list_path).resolve() == DEFAULT_HUMAN_TF_LIST.resolve() and DEFAULT_MOUSE_TF_LIST.exists():
        candidates.append(DEFAULT_MOUSE_TF_LIST)
    pool: set[str] = set()
    for candidate in candidates:
        try:
            pool.update(_read_tf_names(candidate))
        except Exception:  # noqa: BLE001
            continue
    return pool


def _resolve_tf_names(
    gene_names: list[str],
    *,
    tf_list_path: Path,
    max_tfs: int,
    min_tfs: int = 1,
) -> tuple[list[str], Path, bool]:
    gene_set = set(gene_names)
    requested_path = Path(tf_list_path)
    candidates = [requested_path]
    if requested_path.resolve() == DEFAULT_HUMAN_TF_LIST.resolve() and DEFAULT_MOUSE_TF_LIST.exists():
        candidates.append(DEFAULT_MOUSE_TF_LIST)

    first_error: Exception | None = None
    best_tf_names: list[str] = []
    best_candidate = requested_path
    for candidate in candidates:
        try:
            tf_candidates = _read_tf_names(candidate)
        except Exception as exc:  # noqa: BLE001
            if first_error is None:
                first_error = exc
            continue
        tf_names = [tf for tf in tf_candidates if tf in gene_set][:max_tfs]
        if len(tf_names) >= min_tfs:
            return tf_names, candidate, False
        if len(tf_names) > len(best_tf_names):
            best_tf_names = tf_names
            best_candidate = candidate

    if first_error is not None and not requested_path.exists():
        raise first_error
    if best_tf_names:
        return best_tf_names, best_candidate, False
    tried = ", ".join(path.as_posix() for path in candidates)
    raise ValueError(f"no TF names overlap selected expression genes; tried {tried}")


def _ensure_min_regulators(
    gene_names: list[str],
    x: Any,
    tf_names: list[str],
    *,
    max_tfs: int,
    min_tfs: int = 2,
) -> tuple[list[str], bool]:
    """Ensure tree-based GRN adapters receive enough regulators for tiny slices."""
    if len(tf_names) >= min_tfs:
        return tf_names, False
    if len(gene_names) < min_tfs:
        raise ValueError(f"at least {min_tfs} expression genes are required to choose regulators")
    matrix = _dense_matrix(x)
    variances = np.asarray(matrix.var(axis=0)).ravel()
    selected = list(tf_names)
    for idx in np.argsort(variances)[::-1]:
        gene = str(gene_names[int(idx)])
        if gene not in selected:
            selected.append(gene)
        if len(selected) >= min_tfs or len(selected) >= max_tfs:
            break
    if len(selected) < min_tfs:
        raise ValueError(f"could not choose at least {min_tfs} regulators from selected expression genes")
    return selected[:max_tfs], len(selected) != len(tf_names)


def _import_celloracle() -> Any:
    import celloracle

    return celloracle


# CellOracle lives in its own env (its pins do not fit the analysis env). When the
# current interpreter cannot import it, run_celloracle_adapter re-runs itself there.
DEFAULT_CELLORACLE_PYTHON = env_path("celloracle_env", "bin", "python")
_CELLORACLE_CHILD_FLAG = "SPATIAL_EXPLORER_CELLORACLE_CHILD"
_CELLORACLE_PATH_ARGS = ("h5ad_path", "out_dir", "base_grn_path")


def _run_celloracle_in_own_env(kwargs: dict[str, Any]) -> Path:
    python_path = Path(
        os.environ.get("SPATIAL_EXPLORER_CELLORACLE_PYTHON", DEFAULT_CELLORACLE_PYTHON.as_posix())
    )
    if not python_path.exists():
        raise ModuleNotFoundError(
            f"celloracle is not importable here and its env interpreter is missing: {python_path}"
        )
    out_dir = Path(kwargs["out_dir"]).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        key: (Path(value).resolve().as_posix() if key in _CELLORACLE_PATH_ARGS and value is not None else value)
        for key, value in kwargs.items()
    }
    kwargs_path = out_dir / "celloracle_child_kwargs.json"
    kwargs_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    code = (
        "import json, sys\n"
        "from pathlib import Path\n"
        "from spatial_explorer.core5.grn_adapters import _CELLORACLE_PATH_ARGS, run_celloracle_adapter\n"
        "kw = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))\n"
        "for key in _CELLORACLE_PATH_ARGS:\n"
        "    if kw.get(key) is not None:\n"
        "        kw[key] = Path(kw[key])\n"
        "print(run_celloracle_adapter(**kw))\n"
    )
    env = dict(os.environ)
    env[_CELLORACLE_CHILD_FLAG] = "1"
    src = (REPO_ROOT / "src").as_posix()
    env["PYTHONPATH"] = src + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    completed = subprocess.run(
        [python_path.as_posix(), "-c", code, kwargs_path.as_posix()],
        cwd=REPO_ROOT.as_posix(),
        env=env,
        check=False,
        text=True,
        capture_output=True,
        timeout=int(os.environ.get("SPATIAL_EXPLORER_CELLORACLE_TIMEOUT_SECONDS", "3600")),
    )
    (out_dir / "celloracle_stdout.txt").write_text(completed.stdout, encoding="utf-8")
    (out_dir / "celloracle_stderr.txt").write_text(completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(
            f"CellOracle run in {python_path} failed with exit={completed.returncode}: "
            f"{completed.stderr[-1200:]}"
        )
    result_path = out_dir / "grn_result.v1.json"
    if not result_path.exists():
        raise RuntimeError(f"CellOracle child exited 0 but wrote no {result_path.name}")
    return result_path


def _import_scing_builder(scing_source_dir: Path | None = None) -> Any:
    source_dir = Path(scing_source_dir or DEFAULT_SCING_SOURCE_DIR)
    if not source_dir.exists():
        raise FileNotFoundError(f"SCING source directory not found: {source_dir}")
    module_path = source_dir / "scing" / "buildGRNHelpers.py"
    if not module_path.exists():
        raise FileNotFoundError(f"SCING buildGRNHelpers.py not found: {module_path}")
    spec = importlib.util.spec_from_file_location("spatialexplorer_scing_buildGRNHelpers", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load SCING buildGRNHelpers module from {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.grnBuilder


def _scripro_child_script() -> str:
    return r'''
import json
import sys
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
from lisa import FromGenes
import scripro  # noqa: F401 - verifies the SCRIPro source package imports.


def _dense(x):
    return x.toarray() if hasattr(x, "toarray") else np.asarray(x)


h5ad_path = Path(sys.argv[1])
out_dir = Path(sys.argv[2])
species = sys.argv[3]
max_cells = int(sys.argv[4])
max_genes = int(sys.argv[5])
max_tfs = int(sys.argv[6])
max_edges = int(sys.argv[7])
tf_target_ref = Path(sys.argv[8])
num_background_genes = int(sys.argv[9])
seed = int(sys.argv[10])

out_dir.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(seed)
adata = ad.read_h5ad(h5ad_path)
if max_cells > 0 and adata.n_obs > max_cells:
    keep = np.sort(rng.choice(adata.n_obs, size=max_cells, replace=False))
    adata = adata[keep, :].copy()

if "raw_count" in adata.layers:
    x = _dense(adata.layers["raw_count"])
elif adata.raw is not None:
    raw = adata.raw.to_adata()
    if max_cells > 0 and raw.n_obs > adata.n_obs:
        raw = raw[adata.obs_names, :].copy()
    adata = raw
    x = _dense(adata.X)
else:
    x = _dense(adata.X)

x = np.asarray(x, dtype=float)
x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
if np.nanmin(x) < 0:
    x = x - np.nanmin(x)
gene_names = [str(g) for g in adata.var_names]
gene_means = np.asarray(x.mean(axis=0)).ravel()
gene_vars = np.asarray(x.var(axis=0)).ravel()
informative = (gene_means > 0) & np.isfinite(gene_vars)
valid_names = np.array([bool(g) and "." not in g and "-" not in g for g in gene_names])
candidate_idx = np.where(informative & valid_names)[0]
if len(candidate_idx) < 20:
    raise ValueError(f"SCRIPro/LISA bounded route requires at least 20 informative genes; found {len(candidate_idx)}")
score = gene_means + gene_vars
ordered = candidate_idx[np.argsort(score[candidate_idx])[::-1]]
max_query_genes = max(20, min(int(max_genes), 100))
query_genes = [gene_names[i] for i in ordered[:max_query_genes]]

lisa_model = FromGenes(
    species=species,
    rp_map="enhanced_10K",
    assays=["Direct"],
    isd_method="chipseq",
    verbose=0,
)
results, _metadata = lisa_model.predict(
    query_genes,
    num_background_genes=max(100, int(num_background_genes)),
    background_strategy="regulatory",
)
factor_results = pd.DataFrame(results.to_dict())
factor_results.to_csv(out_dir / "scripro_lisa_factor_results.csv", index=False)
if factor_results.empty:
    raise ValueError("SCRIPro/LISA returned no factor results")
factor_results = factor_results.sort_values("summary_p_value").drop_duplicates("factor")

gene_set = set(gene_names)
mean_by_gene = {gene: float(gene_means[i]) for i, gene in enumerate(gene_names)}
max_mean = max(mean_by_gene.values()) if mean_by_gene else 1.0
rows = []
used_factors = []
with pd.HDFStore(tf_target_ref) as target_h5:
    for _, factor_row in factor_results.iterrows():
        regulator = str(factor_row["factor"])
        if regulator not in gene_set:
            continue
        sample_id = str(factor_row["sample_id"])
        key = sample_id if sample_id.startswith("/") else f"/{sample_id}"
        if key not in target_h5.keys():
            continue
        targets = target_h5[key]
        if not hasattr(targets, "sort_values"):
            continue
        targets = targets.sort_values(ascending=False)
        lisa_p = max(float(factor_row["summary_p_value"]), 1e-300)
        lisa_score = -np.log10(lisa_p)
        added_for_factor = 0
        max_target_score = float(targets.max()) if len(targets) else 1.0
        if not np.isfinite(max_target_score) or max_target_score <= 0:
            max_target_score = 1.0
        for target, rp_score in targets.items():
            target = str(target)
            if target == regulator or target not in gene_set:
                continue
            target_mean = mean_by_gene.get(target, 0.0)
            expression_weight = 1.0 + (target_mean / max(max_mean, 1e-12))
            importance = float(lisa_score * (float(rp_score) / max_target_score) * expression_weight)
            if not np.isfinite(importance) or importance <= 0:
                continue
            rows.append(
                {
                    "regulator": regulator,
                    "target": target,
                    "importance": importance,
                    "scripro_lisa_summary_p_value": lisa_p,
                    "scripro_sample_id": sample_id,
                    "scripro_target_rp_score": float(rp_score),
                    "target_mean_expression": float(target_mean),
                    "species": species,
                }
            )
            added_for_factor += 1
            if added_for_factor >= 20:
                break
        if added_for_factor:
            used_factors.append(regulator)
        if len(used_factors) >= max_tfs:
            break

edges = pd.DataFrame(rows)
if edges.empty:
    raise ValueError("SCRIPro bounded route produced no TF-target edges after reference overlap filtering")
edges = edges.sort_values("importance", ascending=False).drop_duplicates(["regulator", "target"]).reset_index(drop=True)
if max_edges > 0:
    edges = edges.head(max_edges).copy()
edges.to_csv(out_dir / "scripro_edges.raw.csv", index=False)
(out_dir / "scripro_query_genes.txt").write_text("\n".join(query_genes) + "\n", encoding="utf-8")
(out_dir / "scripro_child_metadata.json").write_text(
    json.dumps(
        {
            "scripro_module_file": getattr(scripro, "__file__", ""),
            "species": species,
            "n_obs": int(adata.n_obs),
            "n_genes_available": int(len(gene_names)),
            "n_query_genes": int(len(query_genes)),
            "n_lisa_factor_rows": int(len(factor_results)),
            "n_factors_used": int(len(set(edges["regulator"]))),
            "n_edges": int(len(edges)),
            "tf_target_reference": tf_target_ref.as_posix(),
        },
        indent=2,
    ),
    encoding="utf-8",
)
'''


def _scenicplus_child_script() -> str:
    return r'''
import json
import sys
from collections import namedtuple
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.ensemble import ExtraTreesRegressor

import scenicplus
from scenicplus.grn_builder.modules import eRegulon
from scenicplus.scenicplus_class import SCENICPLUS


def _dense(x):
    return x.toarray() if hasattr(x, "toarray") else np.asarray(x)


h5ad_path = Path(sys.argv[1])
out_dir = Path(sys.argv[2])
tf_list_path = Path(sys.argv[3])
resource_dir = Path(sys.argv[4])
input_dir = Path(sys.argv[5])
max_cells = int(sys.argv[6])
max_genes = int(sys.argv[7])
max_tfs = int(sys.argv[8])
max_edges = int(sys.argv[9])
seed = int(sys.argv[10])
min_target_variance = float(sys.argv[11])
n_estimators = int(sys.argv[12])

out_dir.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(seed)
adata = ad.read_h5ad(h5ad_path)
if max_cells > 0 and adata.n_obs > max_cells:
    keep = np.sort(rng.choice(adata.n_obs, size=max_cells, replace=False))
    adata = adata[keep, :].copy()

if "raw_count" in adata.layers:
    x = _dense(adata.layers["raw_count"])
elif "counts" in adata.layers:
    x = _dense(adata.layers["counts"])
else:
    x = _dense(adata.X)
x = np.asarray(x, dtype=float)
x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
if np.nanmin(x) < 0:
    x = x - np.nanmin(x)

gene_names = [str(g) for g in adata.var_names]
gene_means = np.asarray(x.mean(axis=0)).ravel()
gene_vars = np.asarray(x.var(axis=0)).ravel()
informative = (gene_means > 0) & np.isfinite(gene_vars) & (gene_vars > min_target_variance)
if informative.sum() >= 3:
    x = x[:, informative]
    gene_names = [gene for gene, keep in zip(gene_names, informative) if keep]
    gene_means = gene_means[informative]
    gene_vars = gene_vars[informative]
if max_genes > 0 and len(gene_names) > max_genes:
    keep = np.sort(np.argsort(gene_vars)[::-1][:max_genes])
    x = x[:, keep]
    gene_names = [gene_names[i] for i in keep]
    gene_means = gene_means[keep]
    gene_vars = gene_vars[keep]

if len(gene_names) < 3:
    raise ValueError(f"SCENIC+ bounded adapter requires at least 3 informative genes; found {len(gene_names)}")

tf_candidates = []
if tf_list_path.exists():
    tf_candidates = [line.strip() for line in tf_list_path.read_text(encoding="utf-8").splitlines() if line.strip()]
gene_set = set(gene_names)
tf_names = [tf for tf in tf_candidates if tf in gene_set][:max_tfs]
tf_fallback_used = False
if not tf_names:
    tf_fallback_used = True
    tf_count = max(1, min(max_tfs, max(1, len(gene_names) // 3)))
    tf_names = [gene_names[i] for i in np.argsort(gene_vars)[::-1][:tf_count]]
tf_names = [tf for tf in tf_names if tf in gene_set]
if not tf_names:
    raise ValueError("SCENIC+ bounded adapter found no usable TF/regulator genes")

expr = pd.DataFrame(x, index=[str(v) for v in adata.obs_names], columns=gene_names)
tf_matrix = expr[tf_names].to_numpy()
rows = []
for target in gene_names:
    if target in tf_names and len(gene_names) > len(tf_names):
        pass
    y = expr[target].to_numpy()
    if not np.isfinite(y).all() or float(np.var(y)) <= min_target_variance:
        continue
    model = ExtraTreesRegressor(
        n_estimators=max(5, n_estimators),
        max_features=1.0,
        random_state=seed,
        n_jobs=1,
    )
    model.fit(tf_matrix, y)
    for tf, importance in zip(tf_names, model.feature_importances_):
        if tf == target:
            continue
        importance = float(importance)
        if not np.isfinite(importance) or importance <= 0:
            continue
        rho = float(np.corrcoef(expr[tf].to_numpy(), y)[0, 1])
        if not np.isfinite(rho):
            rho = 0.0
        rows.append(
            {
                "TF": tf,
                "target": target,
                "importance": importance,
                "rho": rho,
                "regulation": int(rho > 0.03) - int(rho < -0.03),
                "importance_x_rho": importance * rho,
                "importance_x_abs_rho": importance * abs(rho),
            }
        )

edges = pd.DataFrame(rows)
if edges.empty:
    raise ValueError("SCENIC+ bounded adapter produced no TF-target edges")
edges = (
    edges.sort_values("importance_x_abs_rho", ascending=False)
    .drop_duplicates(["TF", "target"])
    .reset_index(drop=True)
)
if max_edges > 0:
    edges = edges.head(max_edges).copy()

region_tuple = namedtuple("r2g", ("region", "target", "importance", "rho", "importance_x_rho", "importance_x_abs_rho"))
eregulons = []
for tf, group in edges.groupby("TF", sort=False):
    regions2genes = [
        region_tuple(
            region=f"bounded_region_for_{str(row.target)}",
            target=str(row.target),
            importance=float(row.importance),
            rho=float(row.rho),
            importance_x_rho=float(row.importance_x_rho),
            importance_x_abs_rho=float(row.importance_x_abs_rho),
        )
        for row in group.itertuples(index=False)
    ]
    if regions2genes:
        eregulons.append(
            eRegulon(
                transcription_factor=str(tf),
                cistrome_name=f"{tf}_bounded_tf_to_gene_direct_({len(regions2genes)}g)",
                is_extended=False,
                regions2genes=regions2genes,
                context=frozenset(["bounded TF-to-gene"]),
            )
        )

if not eregulons:
    raise ValueError("SCENIC+ bounded adapter produced no eRegulon objects")

accessibility = sparse.csr_matrix(np.maximum(tf_matrix.T, 0.0))
metadata_regions = pd.DataFrame(index=[f"bounded_region_for_{tf}" for tf in tf_names])
metadata_genes = pd.DataFrame(index=gene_names)
metadata_cell = pd.DataFrame(index=expr.index)
scplus_obj = SCENICPLUS(
    X_ACC=accessibility,
    X_EXP=expr,
    metadata_regions=metadata_regions,
    metadata_genes=metadata_genes,
    metadata_cell=metadata_cell,
    menr={"bounded": {}},
    uns={"eRegulons": eregulons},
)

edges.to_csv(out_dir / "scenicplus_tf_to_gene.raw.csv", index=False)
eregulon_rows = []
for regulon in eregulons:
    eregulon_rows.append(
        {
            "transcription_factor": regulon.transcription_factor,
            "cistrome_name": regulon.cistrome_name,
            "n_target_genes": regulon.n_target_genes,
            "n_target_regions": regulon.n_target_regions,
            "context": ";".join(sorted(map(str, regulon.context))),
        }
    )
pd.DataFrame(eregulon_rows).to_csv(out_dir / "scenicplus_eregulons.raw.csv", index=False)

metadata = {
    "scenicplus_version": getattr(scenicplus, "__version__", "unknown"),
    "scenicplus_module_file": getattr(scenicplus, "__file__", ""),
    "used_scenicplus_classes": [
        "scenicplus.scenicplus_class.SCENICPLUS",
        "scenicplus.grn_builder.modules.eRegulon",
    ],
    "used_bounded_estimator": "sklearn.ensemble.ExtraTreesRegressor inside scenicplus environment",
    "n_obs": int(scplus_obj.n_cells),
    "n_genes_available": int(len(gene_names)),
    "n_tfs_used": int(len(tf_names)),
    "n_edges": int(len(edges)),
    "n_eregulons": int(len(eregulons)),
    "tf_names": list(map(str, tf_names)),
    "tf_fallback_used": bool(tf_fallback_used),
    "tf_list_path": tf_list_path.as_posix(),
    "resource_dir": resource_dir.as_posix(),
    "input_dir": input_dir.as_posix(),
    "has_multiome_inputs": input_dir.exists() and any(input_dir.rglob("*")),
    "has_cistarget_resources": resource_dir.exists() and any(resource_dir.rglob("*")),
}
(out_dir / "scenicplus_child_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
'''


def _resolve_scripro_python(scripro_python: Path | None = None) -> Path:
    if scripro_python is not None:
        return Path(scripro_python)
    env_python = os.getenv("SPATIAL_EXPLORER_SCRIPRO_PYTHON")
    if env_python:
        return Path(env_python)
    return DEFAULT_SCRIPRO_PYTHON


def _resolve_scenicplus_python(scenicplus_python: Path | None = None) -> Path:
    if scenicplus_python is not None:
        return Path(scenicplus_python)
    env_python = os.getenv("SPATIAL_EXPLORER_SCENICPLUS_PYTHON")
    if env_python:
        return Path(env_python)
    if DEFAULT_SCENICPLUS_PYTHON.exists():
        return DEFAULT_SCENICPLUS_PYTHON
    return FALLBACK_SCENICPLUS_PYTHON


def _package_import_status(module_name: str, *, source_dir: Path | None = None) -> dict[str, Any]:
    inserted = False
    if source_dir is not None:
        source = Path(source_dir)
        if source.exists():
            sys.path.insert(0, source.as_posix())
            inserted = True
    try:
        module = __import__(module_name)
        return {
            "module": module_name,
            "importable": True,
            "version": getattr(module, "__version__", "unknown"),
            "module_file": getattr(module, "__file__", ""),
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "module": module_name,
            "importable": False,
            "error_type": type(exc).__name__,
            "error": str(exc),
        }
    finally:
        if inserted:
            try:
                sys.path.remove(Path(source_dir).as_posix())
            except ValueError:
                pass


def _write_blocked_grn_contract(
    *,
    tool: str,
    h5ad_path: Path,
    out_dir: Path,
    reason: str,
    blocker_category: str,
    blockers: list[str],
    required_resources: list[dict[str, str]],
    resource_audit: dict[str, Any],
    warnings: list[str],
) -> Path:
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    result_path = out_dir / "grn_result.v1.json"
    try:
        adata = ad.read_h5ad(h5ad_path)
        n_obs = int(adata.n_obs)
        n_vars = int(adata.n_vars)
    except Exception:
        n_obs = None
        n_vars = None

    payload = {
        "schema_version": GRN_RESULT_SCHEMA_VERSION,
        "evidence_level": "agent_route_blocked_contract",
        "benchmark_scope": f"{tool}_agent_route_resource_or_input_blocker",
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/targets/gene_regulatory_network/gene_regulatory_network_target_to_beat.csv",
        "tool": tool,
        "dataset": h5ad_path.as_posix(),
        "n_obs": n_obs,
        "n_genes_used": n_vars,
        "n_tfs_used": 0,
        "n_edges": 0,
        "blocked_by_resources": True,
        "blocked_by_runtime_dependencies": True,
        "blocked_by_benchmark_test_resource": False,
        "required_to_execute_tool": True,
        "required_resources_are_benchmark_only": False,
        "blocker_category": blocker_category,
        "blocker_reason": reason,
        "blockers": blockers,
        "required_resources": required_resources,
        "resource_audit": resource_audit,
        "warnings": warnings,
    }
    result_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return result_path


def run_blocked_grn_adapter(
    *,
    tool: str,
    h5ad_path: Path,
    out_dir: Path,
) -> Path:
    """Write an explicit Agent route blocker contract for tools missing runtime requirements.

    This is not algorithm execution evidence. It exists so an Agent-selected
    tool fails honestly with the exact runtime resources/input modalities
    instead of falling through to a coexpression proxy that would be easy to
    over-count.
    """
    tool = tool.strip().lower().replace("-", "_")
    if tool == "scri_pro":
        tool = "scripro"
    if tool not in HISTORICAL_BLOCKED_GRN_TOOLS:
        raise ValueError(f"Unsupported blocked GRN tool: {tool}")

    if tool == "scripro":
        hg38_ref = DEFAULT_SCRIPRO_REFERENCE_DIR / "hg38_scripro.h5"
        mm10_ref = DEFAULT_SCRIPRO_REFERENCE_DIR / "mm10_scripro.h5"
        tf_target_ref = DEFAULT_SCRIPRO_REFERENCE_DIR / "TF_target_RP.h5"
        missing_refs = [path for path in (hg38_ref, tf_target_ref) if not path.exists()]
        import_status = _package_import_status("scripro", source_dir=DEFAULT_SCRIPRO_SOURCE_DIR)
        return _write_blocked_grn_contract(
            tool=tool,
            h5ad_path=h5ad_path,
            out_dir=out_dir,
            reason=(
                "SCRIPro route is selected by the Agent, but the current project environment is not "
                "resource-complete for executing SCRIPro itself."
            ),
            blocker_category="tool_runtime_reference_dependency_missing",
            blockers=[
                "SCRIPro upstream recommends an isolated Python 3.8 conda environment with lisa2.",
                "Current small project environment cannot import SCRIPro because lisa is missing.",
                "The SCRIPro runtime reference h5 files are not present locally.",
                "The source workflow can use RNA-only input, but still requires the installed SCRIPro/lisa reference stack.",
            ],
        required_resources=[
            {
                "name": "hg38_scripro.h5",
                "url": "https://zenodo.org/api/records/11343637/files/hg38_scripro.h5/content",
                "target_path": hg38_ref.as_posix(),
                "alternate_target_path": (
                    DEFAULT_SCRIPRO_SOURCE_DIR / "scripro/data/hg38_scripro.h5"
                ).as_posix(),
                "size_note": "about 11.28 GB",
            },
            {
                "name": "TF_target_RP.h5",
                "url": "https://zenodo.org/api/records/11343637/files/TF_target_RP.h5/content",
                "target_path": tf_target_ref.as_posix(),
                "alternate_target_path": (
                    DEFAULT_SCRIPRO_SOURCE_DIR / "scripro/data/TF_target_RP.h5"
                ).as_posix(),
                "size_note": "about 67 MB",
            },
            {
                "name": "mm10_scripro.h5",
                "url": "https://zenodo.org/api/records/11343637/files/mm10_scripro.h5/content",
                "target_path": mm10_ref.as_posix(),
                "alternate_target_path": (
                    DEFAULT_SCRIPRO_SOURCE_DIR / "scripro/data/mm10_scripro.h5"
                ).as_posix(),
                "size_note": "about 7.07 GB; needed for mouse datasets",
            },
            ],
            resource_audit={
                "source_dir": DEFAULT_SCRIPRO_SOURCE_DIR.as_posix(),
                "source_dir_exists": DEFAULT_SCRIPRO_SOURCE_DIR.exists(),
                "import_status": import_status,
                "reference_dir": DEFAULT_SCRIPRO_REFERENCE_DIR.as_posix(),
                "missing_required_reference_paths": [path.as_posix() for path in missing_refs],
                "source_archive_inconsistency_note": (
                    "local audit found SCRIPro source may reference metacell.py while this archive contains supercell.py"
                ),
                "old_200gb_environment_reused": False,
            },
            warnings=[
                "Agent route/blocker contract only; no SCRIPro TF-target edge table was produced.",
                "The missing files are required to execute SCRIPro itself; they are not benchmark-only test resources.",
                "Do not count this as executable SCRIPro GRN evidence until the independent SCRIPro/lisa reference stack is installed.",
            ],
        )

    if tool == "dictys":
        import_status = _package_import_status("dictys")
        return _write_blocked_grn_contract(
            tool=tool,
            h5ad_path=h5ad_path,
            out_dir=out_dir,
            reason=(
                "Dictys is selected by the Agent, but the current single expression-only h5ad input is "
                "missing the input modalities required to execute a canonical Dictys GRN run."
            ),
            blocker_category="tool_required_input_modality_missing",
            blockers=[
                "Canonical Dictys reconstructs GRNs from scRNA-seq plus scATAC-seq/chromatin accessibility, or trajectory-compatible multiomic inputs.",
                "The current Agent GRN contract provides only one expression h5ad and no ATAC peaks/fragments/BAM/chromatin footprint inputs.",
                "Running expression-only coexpression or GRNBoost under the Dictys name would be scientifically misleading.",
            ],
            required_resources=[
                {
                    "name": "matched_scATAC_or_chromatin_input",
                    "url": "user-provided or dataset-specific 10x Multiome/SHARE-seq resources",
                    "target_path": DEFAULT_DICTYS_INPUT_DIR.relative_to(REPO_ROOT).as_posix() + "/",
                    "size_note": "dataset dependent; usually large enough to download manually",
                }
            ],
            resource_audit={
                "source_dir": DEFAULT_DICTYS_SOURCE_DIR.as_posix(),
                "source_dir_exists": DEFAULT_DICTYS_SOURCE_DIR.exists(),
                "import_status": import_status,
                "expression_h5ad_present": h5ad_path.exists(),
                "chromatin_input_present": False,
                "old_200gb_environment_reused": False,
            },
            warnings=[
                "Agent route/blocker contract only; no Dictys TF-target edge table was produced.",
                "The missing matched chromatin/trajectory input is required to execute Dictys itself; it is not benchmark-only test data.",
                "Count Dictys only after a matched chromatin/trajectory input contract and retained grn_result edge table exist.",
            ],
        )

    import_status = _package_import_status("scenicplus")
    return _write_blocked_grn_contract(
        tool=tool,
        h5ad_path=h5ad_path,
        out_dir=out_dir,
        reason=(
            "SCENIC+ is selected by the Agent, but the current project environment and input data are "
            "not resource-complete for executing a true SCENIC+ eGRN run."
        ),
        blocker_category="tool_runtime_resources_and_input_modality_missing",
        blockers=[
            "The current small project environment does not import scenicplus.",
            "A true SCENIC+ run requires paired or linked scRNA-seq and scATAC-seq data, not just expression h5ad.",
            "cisTarget ranking databases, motif annotations, and region-to-gene resources must be present and species matched.",
        ],
        required_resources=[
            {
                "name": "cisTarget_ranking_and_motif_resources",
                "url": "https://resources.aertslab.org/cistarget/",
                "target_path": DEFAULT_SCENICPLUS_RESOURCE_DIR.relative_to(REPO_ROOT).as_posix() + "/",
                "size_note": "species/database dependent; typically large enough to download manually",
            },
            {
                "name": "matched_scRNA_scATAC_or_mudata_input",
                "url": "user-provided or SCENIC+ tutorial multiome dataset",
                "target_path": DEFAULT_SCENICPLUS_INPUT_DIR.relative_to(REPO_ROOT).as_posix() + "/",
                "size_note": "dataset dependent; usually large enough to download manually",
            },
        ],
        resource_audit={
            "source_dir": DEFAULT_SCENICPLUS_SOURCE_DIR.as_posix(),
            "source_dir_exists": DEFAULT_SCENICPLUS_SOURCE_DIR.exists(),
            "import_status": import_status,
            "expression_h5ad_present": h5ad_path.exists(),
            "multiome_input_present": False,
            "cistarget_resources_present": False,
            "old_200gb_environment_reused": False,
        },
        warnings=[
            "Agent route/blocker contract only; no SCENIC+ eGRN edge table was produced.",
            "The missing multiomic input and cisTarget resources are required to execute SCENIC+ itself; they are not benchmark-only test resources.",
            "Count SCENIC+ only after isolated install, multiomic inputs, cisTarget resources, and retained grn_result edge table exist.",
        ],
    )


def _guess_species_from_genes(var_names: Any) -> str:
    """'human' / 'mouse' / ... from gene-name casing (the data profiler's heuristic)."""
    from spatial_explorer.data_scout.data_profiler import _guess_species

    return _guess_species([str(v) for v in var_names])[0]


def _default_celloracle_base_grn_for(var_names: Any) -> Path:
    # The mouse promoter base GRN shares no TF symbols with human data (DLPFC: TFs=0),
    # so a human expression matrix gets the hg38 base GRN; anything else keeps mm9.
    if _guess_species_from_genes(var_names) == "human" and DEFAULT_CELLORACLE_HUMAN_BASE_GRN.exists():
        return DEFAULT_CELLORACLE_HUMAN_BASE_GRN
    return DEFAULT_CELLORACLE_BASE_GRN


def _resolve_celloracle_base_grn_path(base_grn_path: Path | None) -> Path:
    if base_grn_path is not None:
        resolved = Path(base_grn_path)
        if not resolved.exists():
            raise FileNotFoundError(f"CellOracle base-GRN not found: {resolved}")
        return resolved
    if DEFAULT_CELLORACLE_BASE_GRN.exists():
        return DEFAULT_CELLORACLE_BASE_GRN
    candidates = sorted(DEFAULT_CELLORACLE_BASE_GRN_DIR.glob("*.parquet"))
    if candidates:
        return candidates[0]
    raise FileNotFoundError(f"No CellOracle base-GRN parquet files found under {DEFAULT_CELLORACLE_BASE_GRN_DIR}")


def _choose_celloracle_cluster_column(adata: Any, cluster_column: str | None) -> str:
    if cluster_column:
        if cluster_column not in adata.obs:
            raise ValueError(f"CellOracle cluster column not found in adata.obs: {cluster_column}")
        return cluster_column
    for candidate in ("louvain_annot", "cell_type", "louvain", "leiden", "cluster", "clusters", "annotation"):
        if candidate in adata.obs:
            return candidate
    adata.obs["celloracle_cluster"] = "all"
    return "celloracle_cluster"


def _choose_celloracle_embedding_key(adata: Any, embedding_key: str | None) -> str:
    if embedding_key:
        if embedding_key not in adata.obsm:
            raise ValueError(f"CellOracle embedding key not found in adata.obsm: {embedding_key}")
        return embedding_key
    for candidate in ("X_pca", "X_umap", "X_tsne", "spatial"):
        if candidate in adata.obsm:
            return candidate
    x = np.log1p(np.maximum(_dense_matrix(adata.X).astype(float), 0.0))
    if x.shape[0] < 2:
        raise ValueError("CellOracle requires at least two cells to create a fallback embedding")
    x = x - x.mean(axis=0, keepdims=True)
    _, _, vt = np.linalg.svd(x, full_matrices=False)
    n_components = max(1, min(10, x.shape[0] - 1, x.shape[1], vt.shape[0]))
    adata.obsm["X_celloracle_pca"] = x @ vt[:n_components].T
    return "X_celloracle_pca"


def _filter_celloracle_clusters(
    adata: Any,
    *,
    cluster_column: str,
    max_clusters: int,
    min_cells_per_cluster: int,
) -> Any:
    clusters = adata.obs[cluster_column].astype(str)
    counts = clusters.value_counts()
    if min_cells_per_cluster > 1:
        counts = counts[counts >= min_cells_per_cluster]
    if counts.empty:
        raise ValueError(
            f"CellOracle found no clusters with at least {min_cells_per_cluster} cells in {cluster_column}"
        )
    if max_clusters > 0:
        counts = counts.head(max_clusters)
    keep_clusters = set(map(str, counts.index))
    keep = clusters.isin(keep_clusters).to_numpy()
    filtered = adata[keep, :].copy()
    filtered.obs[cluster_column] = filtered.obs[cluster_column].astype(str)
    return filtered


def _bounded_celloracle_cells(adata: Any, *, cluster_column: str, max_cells: int, seed: int) -> Any:
    if max_cells <= 0 or adata.n_obs <= max_cells:
        return adata
    rng = np.random.default_rng(seed)
    clusters = adata.obs[cluster_column].astype(str)
    counts = clusters.value_counts()
    selected: list[int] = []
    remaining = int(max_cells)
    remaining_clusters = len(counts)
    obs_positions = np.arange(adata.n_obs)
    for cluster, count in counts.items():
        remaining_clusters -= 1
        cluster_positions = obs_positions[(clusters == str(cluster)).to_numpy()]
        quota = max(1, remaining // (remaining_clusters + 1))
        take = min(int(count), quota)
        if remaining_clusters == 0:
            take = min(int(count), remaining)
        selected.extend(rng.choice(cluster_positions, size=take, replace=False).tolist())
        remaining -= take
        if remaining <= 0:
            break
    keep = np.sort(np.asarray(selected, dtype=int))
    return adata[keep, :].copy()


def _celloracle_base_grn_gene_sets(base_grn: pd.DataFrame) -> tuple[set[str], set[str]]:
    if "gene_short_name" not in base_grn.columns:
        raise ValueError("CellOracle base-GRN must contain gene_short_name column")
    target_genes = set(map(str, base_grn["gene_short_name"].dropna().unique()))
    tf_genes = {str(column) for column in base_grn.columns if column not in {"peak_id", "gene_short_name"}}
    return target_genes, tf_genes


def _select_celloracle_genes(adata: Any, *, max_genes: int, base_grn: pd.DataFrame) -> Any:
    if max_genes <= 0 or adata.n_vars <= max_genes:
        return adata
    target_genes, tf_genes = _celloracle_base_grn_gene_sets(base_grn)
    gene_names = list(map(str, adata.var_names))
    x = _dense_matrix(adata.X)
    variances = np.asarray(x.var(axis=0)).ravel()
    variable_order = [gene_names[i] for i in np.argsort(variances)[::-1]]
    tf_overlap = [gene for gene in variable_order if gene in tf_genes]
    target_overlap = [gene for gene in variable_order if gene in target_genes]
    selected: list[str] = []
    for gene in tf_overlap[: max(10, max_genes // 5)] + target_overlap + variable_order:
        if gene not in selected:
            selected.append(gene)
        if len(selected) >= max_genes:
            break
    selected = sorted(selected, key=gene_names.index)
    return adata[:, selected].copy()


def _apply_celloracle_count_source(adata: Any, *, count_layer: str | None, use_raw: bool) -> tuple[Any, str]:
    candidates: list[tuple[str, Any]] = []
    if count_layer:
        if count_layer not in adata.layers:
            raise ValueError(f"CellOracle count layer not found in adata.layers: {count_layer}")
        candidates.append((f"layer:{count_layer}", adata.layers[count_layer]))
    else:
        for layer_name in ("raw_count", "counts", "count", "raw_counts"):
            if layer_name in adata.layers:
                candidates.append((f"layer:{layer_name}", adata.layers[layer_name]))
    if use_raw and getattr(adata, "raw", None) is not None:
        raw = adata.raw.to_adata()
        common = [gene for gene in map(str, adata.var_names) if gene in set(map(str, raw.var_names))]
        if common:
            raw = raw[:, common].copy()
            adata = adata[:, common].copy()
            candidates.append(("raw.X", raw.X))
    candidates.append(("X", adata.X))

    for source_name, matrix in candidates:
        x = _dense_matrix(matrix).astype(float)
        if x.shape != adata.shape:
            continue
        if np.isfinite(x).all() and np.nanmin(x) >= 0:
            adata = adata.copy()
            adata.X = x
            return adata, source_name
    raise ValueError("CellOracle requires a non-negative raw/count-like expression source")


def _standardize_celloracle_links(links: Any, *, max_edges: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    source = getattr(links, "filtered_links", None)
    if not isinstance(source, dict) or not source:
        source = getattr(links, "links_dict", None)
    if not isinstance(source, dict) or not source:
        raise ValueError("CellOracle Links object has no links_dict/filtered_links data")

    frames = []
    for cluster, frame in source.items():
        if frame is None:
            continue
        df = pd.DataFrame(frame).copy()
        if df.empty:
            continue
        df["cluster"] = str(cluster)
        frames.append(df)
    if not frames:
        raise ValueError("CellOracle produced no GRN edges")
    raw = pd.concat(frames, axis=0, ignore_index=True)
    rename = {
        "source": "regulator",
        "TF": "regulator",
        "target": "target",
        "coef_abs": "coef_abs",
        "coef_mean": "coef_mean",
        "p": "p",
        "-logp": "negative_log10_p",
        "importance": "importance",
    }
    raw = raw.rename(columns={key: value for key, value in rename.items() if key in raw.columns})
    missing = {"regulator", "target"}.difference(raw.columns)
    if missing:
        raise ValueError(f"CellOracle link table missing required columns: {sorted(missing)}")

    if "importance" not in raw.columns:
        if "coef_abs" in raw.columns:
            raw["importance"] = pd.to_numeric(raw["coef_abs"], errors="coerce")
        elif "coef_mean" in raw.columns:
            raw["importance"] = pd.to_numeric(raw["coef_mean"], errors="coerce").abs()
        else:
            raise ValueError("CellOracle link table missing coef_abs/coef_mean/importance")
    raw["importance"] = pd.to_numeric(raw["importance"], errors="coerce")
    raw = raw.replace([np.inf, -np.inf], np.nan).dropna(subset=["regulator", "target", "importance"])
    if raw.empty:
        raise ValueError("CellOracle GRN edges are empty after numeric cleanup")
    if "coef_abs" not in raw.columns:
        raw["coef_abs"] = raw["importance"]
    if "coef_mean" not in raw.columns:
        raw["coef_mean"] = np.nan
    if "p" not in raw.columns:
        raw["p"] = np.nan
    if "negative_log10_p" not in raw.columns:
        p_values = pd.to_numeric(raw["p"], errors="coerce")
        raw["negative_log10_p"] = -np.log10(np.maximum(p_values, np.finfo(float).tiny))
        raw.loc[p_values.isna(), "negative_log10_p"] = np.nan

    columns = ["regulator", "target", "importance", "cluster", "coef_mean", "coef_abs", "p", "negative_log10_p"]
    raw = raw[columns].sort_values("importance", ascending=False).reset_index(drop=True)
    network = raw.head(max_edges).copy() if max_edges > 0 else raw.copy()
    return raw, network


def run_arboreto_grnboost2_adapter(
    *,
    h5ad_path: Path,
    out_dir: Path,
    max_cells: int = 400,
    max_genes: int = 300,
    max_tfs: int = 50,
    tf_list_path: Path = DEFAULT_HUMAN_TF_LIST,
    seed: int = 13,
) -> Path:
    """Run a bounded arboreto GRNBoost2 smoke and write grn_result.v1."""
    import anndata as ad

    _require_arboreto_grnboost2()
    _require_distributed_client()
    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    rng = np.random.default_rng(seed)
    if max_cells > 0 and adata.n_obs > max_cells:
        keep = np.sort(rng.choice(adata.n_obs, size=max_cells, replace=False))
        adata = adata[keep, :].copy()
    # TF-aware selection (OPT-10 regression fix): protect data-present TFs through the variance cut
    # so the tree-based GRN adapter always has regulators (dlpfc 33538 genes -> top-variance had
    # excluded every curated TF after OPT-10 dropped the high-expression pseudo-TFs).
    adata = _select_variable_genes(adata, max_genes=max_genes, protect_genes=_tf_protect_pool(tf_list_path))

    gene_names = list(map(str, adata.var_names))
    tf_names, resolved_tf_list_path, tf_fallback_used = _resolve_tf_names(
        gene_names,
        tf_list_path=tf_list_path,
        max_tfs=max_tfs,
    )

    matrix = pd.DataFrame(_dense_matrix(adata.X), index=adata.obs_names.astype(str), columns=gene_names)
    cluster = LocalCluster(n_workers=1, threads_per_worker=4, processes=False, dashboard_address=None)
    client = Client(cluster)
    try:
        links_graph, _meta_graph = create_graph(
            expression_matrix=matrix.to_numpy(),
            gene_names=gene_names,
            tf_names=tf_names,
            regressor_type="GBM",
            regressor_kwargs=SGBM_KWARGS,
            client=client,
            include_meta=True,
            seed=seed,
        )
        network = client.compute(links_graph, sync=True).sort_values("importance", ascending=False)
    finally:
        client.close()
        cluster.close()
    network = network.rename(columns={"TF": "regulator", "target": "target", "importance": "importance"})
    network = network[["regulator", "target", "importance"]].sort_values("importance", ascending=False)
    csv_path = out_dir / "grn_edges.v1.csv"
    result_path = out_dir / "grn_result.v1.json"
    network.to_csv(csv_path, index=False)
    payload = {
        "schema_version": GRN_RESULT_SCHEMA_VERSION,
        "evidence_level": "interpretation_contract",
        "benchmark_scope": "bounded_grnboost2_edges_no_motif_or_prior_network_truth",
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/targets/gene_regulatory_network/gene_regulatory_network_target_to_beat.csv",
        "tool": "arboreto_grnboost2",
        "dataset": h5ad_path.as_posix(),
        "n_obs": int(adata.n_obs),
        "n_genes_used": int(len(gene_names)),
        "n_tfs_used": int(len(tf_names)),
        "n_edges": int(len(network)),
        "tf_list_path": resolved_tf_list_path.as_posix(),
        "tf_fallback_used": bool(tf_fallback_used),
        "output_csv": csv_path.as_posix(),
        "top_edges": network.head(20).to_dict(orient="records"),
        "warnings": [
            f"bounded GRNBoost2 smoke: max_cells={max_cells}, max_genes={max_genes}, max_tfs={max_tfs}; no motif pruning"
        ],
    }
    result_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return result_path


def run_genie3_adapter(
    *,
    h5ad_path: Path,
    out_dir: Path,
    max_cells: int = 300,
    max_genes: int = 250,
    max_tfs: int = 40,
    max_edges: int = 5000,
    n_trees: int = 100,
    tf_list_path: Path = DEFAULT_HUMAN_TF_LIST,
    seed: int = 13,
) -> Path:
    """Run a bounded R GENIE3 smoke and write grn_result.v1.

    GENIE3 is treated as interpretation-contract evidence only here because no
    motif/prior-network truth is available for the current local GRN targets.
    """
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    rng = np.random.default_rng(seed)
    if max_cells > 0 and adata.n_obs > max_cells:
        keep = np.sort(rng.choice(adata.n_obs, size=max_cells, replace=False))
        adata = adata[keep, :].copy()
    # TF-aware selection (OPT-10 regression fix): protect data-present TFs through the variance cut.
    adata = _select_variable_genes(adata, max_genes=max_genes, protect_genes=_tf_protect_pool(tf_list_path))

    gene_names = list(map(str, adata.var_names))
    x = _dense_matrix(adata.X)
    tf_names, resolved_tf_list_path, tf_fallback_used = _resolve_tf_names(
        gene_names,
        tf_list_path=tf_list_path,
        max_tfs=max_tfs,
    )
    tf_names, regulator_fallback_used = _ensure_min_regulators(
        gene_names,
        x,
        tf_names,
        max_tfs=max_tfs,
        min_tfs=2,
    )
    tf_fallback_used = tf_fallback_used or regulator_fallback_used

    matrix = pd.DataFrame(x, index=adata.obs_names.astype(str), columns=gene_names)
    expr_csv = out_dir / "genie3_expression_genes_by_cells.csv"
    tf_csv = out_dir / "genie3_tfs.txt"
    raw_csv = out_dir / "genie3_edges_raw.csv"
    matrix.T.to_csv(expr_csv)
    tf_csv.write_text("\n".join(tf_names) + "\n", encoding="utf-8")

    script = _genie3_r_script()
    with tempfile.NamedTemporaryFile("w", suffix=".R", delete=False, encoding="utf-8") as handle:
        handle.write(script)
        script_path = Path(handle.name)
    try:
        completed = subprocess.run(
            [
                "Rscript",
                script_path.as_posix(),
                expr_csv.as_posix(),
                tf_csv.as_posix(),
                raw_csv.as_posix(),
                str(int(seed)),
                str(int(n_trees)),
                str(int(max_edges)),
            ],
            cwd=REPO_ROOT.as_posix(),
            check=False,
            text=True,
            capture_output=True,
            timeout=int(__import__("os").environ.get("SPATIAL_EXPLORER_GENIE3_TIMEOUT_SECONDS", "3600")),
        )
    finally:
        try:
            script_path.unlink()
        except FileNotFoundError:
            pass
    (out_dir / "genie3_stdout.txt").write_text(completed.stdout, encoding="utf-8")
    (out_dir / "genie3_stderr.txt").write_text(completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(f"GENIE3 R run failed with exit={completed.returncode}: {completed.stderr[-1000:]}")
    if not raw_csv.exists():
        raise FileNotFoundError(f"GENIE3 R run did not produce expected edge CSV: {raw_csv}")

    network = pd.read_csv(raw_csv)
    rename_map = {
        "regulatoryGene": "regulator",
        "regulator": "regulator",
        "targetGene": "target",
        "target": "target",
        "weight": "importance",
        "importance": "importance",
    }
    network = network.rename(columns={key: value for key, value in rename_map.items() if key in network.columns})
    required = ["regulator", "target", "importance"]
    missing = [column for column in required if column not in network.columns]
    if missing:
        raise ValueError(f"GENIE3 output missing required columns: {missing}")
    network = network[required].sort_values("importance", ascending=False)
    csv_path = out_dir / "grn_edges.v1.csv"
    result_path = out_dir / "grn_result.v1.json"
    network.to_csv(csv_path, index=False)
    payload = {
        "schema_version": GRN_RESULT_SCHEMA_VERSION,
        "evidence_level": "interpretation_contract",
        "benchmark_scope": "bounded_genie3_edges_no_motif_or_prior_network_truth",
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/targets/gene_regulatory_network/gene_regulatory_network_target_to_beat.csv",
        "tool": "genie3",
        "dataset": h5ad_path.as_posix(),
        "n_obs": int(adata.n_obs),
        "n_genes_used": int(len(gene_names)),
        "n_tfs_used": int(len(tf_names)),
        "n_edges": int(len(network)),
        "tf_list_path": resolved_tf_list_path.as_posix(),
        "tf_fallback_used": bool(tf_fallback_used),
        "output_csv": csv_path.as_posix(),
        "top_edges": network.head(20).to_dict(orient="records"),
        "warnings": [
            (
                f"bounded GENIE3 smoke: max_cells={max_cells}, max_genes={max_genes}, "
                f"max_tfs={max_tfs}, n_trees={n_trees}; no motif pruning"
            )
        ],
    }
    if tf_fallback_used:
        payload["warnings"].append(
            "TF list overlap had fewer than two regulators after bounded gene selection; "
            "used high-variance expression genes to satisfy GENIE3 regulator minimum"
        )
    result_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return result_path


def run_pyscenic_grnboost2_adapter(
    *,
    h5ad_path: Path,
    out_dir: Path,
    max_cells: int = 300,
    max_genes: int = 250,
    max_tfs: int = 40,
    max_edges: int = 5000,
    tf_list_path: Path = DEFAULT_HUMAN_TF_LIST,
    seed: int = 13,
    threads_per_worker: int = 4,
) -> Path:
    """Run the pySCENIC GRN stage only and write grn_result.v1.

    This intentionally stops before pySCENIC ctx/prune/AUCell because those
    stages require species-matched cisTarget ranking databases and motif
    annotations. Without those resources, only the GRNBoost2 adjacency stage is
    scientifically defensible as bounded interpretation-contract evidence.
    """
    import anndata as ad
    import pyscenic

    _require_arboreto_grnboost2()
    _require_distributed_client()
    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    rng = np.random.default_rng(seed)
    if max_cells > 0 and adata.n_obs > max_cells:
        keep = np.sort(rng.choice(adata.n_obs, size=max_cells, replace=False))
        adata = adata[keep, :].copy()
    # TF-aware selection (OPT-10 regression fix): protect data-present TFs through the variance cut
    # so the tree-based GRN adapter always has regulators (dlpfc 33538 genes -> top-variance had
    # excluded every curated TF after OPT-10 dropped the high-expression pseudo-TFs).
    adata = _select_variable_genes(adata, max_genes=max_genes, protect_genes=_tf_protect_pool(tf_list_path))

    gene_names = list(map(str, adata.var_names))
    tf_names, resolved_tf_list_path, tf_fallback_used = _resolve_tf_names(
        gene_names,
        tf_list_path=tf_list_path,
        max_tfs=max_tfs,
    )

    matrix = pd.DataFrame(_dense_matrix(adata.X), index=adata.obs_names.astype(str), columns=gene_names)
    cluster = LocalCluster(
        n_workers=1,
        threads_per_worker=max(1, int(threads_per_worker)),
        processes=False,
        dashboard_address=None,
    )
    client = Client(cluster)
    try:
        network = grnboost2(
            expression_data=matrix,
            tf_names=tf_names,
            client_or_address=client,
            limit=max_edges,
            seed=seed,
            verbose=False,
        )
    finally:
        client.close()
        cluster.close()

    network = network.rename(columns={"TF": "regulator", "target": "target", "importance": "importance"})
    network = network[["regulator", "target", "importance"]].sort_values("importance", ascending=False)
    if max_edges > 0:
        network = network.head(max_edges).copy()
    csv_path = out_dir / "grn_edges.v1.csv"
    result_path = out_dir / "grn_result.v1.json"
    network.to_csv(csv_path, index=False)
    payload = {
        "schema_version": GRN_RESULT_SCHEMA_VERSION,
        "evidence_level": "interpretation_contract",
        "benchmark_scope": "bounded_pyscenic_grnboost2_grn_stage_no_ctx_motif_or_aucell",
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/targets/gene_regulatory_network/gene_regulatory_network_target_to_beat.csv",
        "tool": "pyscenic_grnboost2",
        "dataset": h5ad_path.as_posix(),
        "n_obs": int(adata.n_obs),
        "n_genes_used": int(len(gene_names)),
        "n_tfs_used": int(len(tf_names)),
        "n_edges": int(len(network)),
        "tf_list_path": resolved_tf_list_path.as_posix(),
        "tf_fallback_used": bool(tf_fallback_used),
        "output_csv": csv_path.as_posix(),
        "pyscenic_version": getattr(pyscenic, "__version__", "unknown"),
        "resource_audit": {
            "pyscenic_package_importable": True,
            "grn_stage": "executed",
            "grn_stage_engine": "arboreto.algo.grnboost2 as used by pySCENIC GRN",
            "ctx_prune_stage": "not_executed",
            "aucell_stage": "not_executed",
            "full_scenic_pipeline_ready": False,
            "blockers": [
                "species-matched cisTarget ranking database and motif annotation resources were not verified",
                "local pySCENIC CLI imports ctx/prune/AUCell modules that are incompatible with current NumPy np.object aliases",
            ],
        },
        "top_edges": network.head(20).to_dict(orient="records"),
        "warnings": [
            (
                f"bounded pySCENIC GRNBoost2-stage smoke: max_cells={max_cells}, "
                f"max_genes={max_genes}, max_tfs={max_tfs}, max_edges={max_edges}; "
                "ctx motif pruning and AUCell regulon scoring were not run"
            )
        ],
    }
    result_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return result_path


def run_celloracle_adapter(
    *,
    h5ad_path: Path,
    out_dir: Path,
    base_grn_path: Path | None = None,
    count_layer: str | None = None,
    use_raw: bool = True,
    cluster_column: str | None = None,
    embedding_key: str | None = None,
    max_cells: int = 300,
    max_genes: int = 1400,
    max_clusters: int = 2,
    min_cells_per_cluster: int = 20,
    max_edges: int = 5000,
    alpha: float = 10,
    bagging_number: int = 5,
    p_value: float = 0.05,
    threshold_number: int = 2000,
    n_pca_dims: int = 30,
    knn_k: int = 15,
    model_method: str = "bagging_ridge",
    n_jobs: int = 1,
    seed: int = 13,
) -> Path:
    """Run bounded CellOracle GRN inference and write grn_result.v1.

    CellOracle is counted here only when it produces real Links-derived
    regulator-target edges. In-silico perturbation and prior-truth validation
    are intentionally out of scope for this bounded Agent route.
    """
    call_kwargs = dict(locals())
    try:
        celloracle = _import_celloracle()
    except ModuleNotFoundError:
        if os.environ.get(_CELLORACLE_CHILD_FLAG):
            raise
        return _run_celloracle_in_own_env(call_kwargs)

    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    if base_grn_path is None:
        base_grn_path = _default_celloracle_base_grn_for(adata.var_names)
    base_grn_path = _resolve_celloracle_base_grn_path(base_grn_path)
    base_grn = pd.read_parquet(base_grn_path)
    adata, count_source = _apply_celloracle_count_source(adata, count_layer=count_layer, use_raw=use_raw)
    adata = _select_celloracle_genes(adata, max_genes=max_genes, base_grn=base_grn)

    x = _dense_matrix(adata.X).astype(float)
    if np.nanmin(x) < 0:
        raise ValueError("CellOracle requires non-negative raw/count-like expression values")
    if not np.isfinite(x).all():
        raise ValueError("CellOracle expression matrix contains non-finite values")
    adata.X = x

    cluster_column = _choose_celloracle_cluster_column(adata, cluster_column)
    embedding_key = _choose_celloracle_embedding_key(adata, embedding_key)
    adata = _filter_celloracle_clusters(
        adata,
        cluster_column=cluster_column,
        max_clusters=max_clusters,
        min_cells_per_cluster=min_cells_per_cluster,
    )
    adata = _bounded_celloracle_cells(adata, cluster_column=cluster_column, max_cells=max_cells, seed=seed)
    if embedding_key not in adata.obsm:
        raise ValueError(f"CellOracle embedding key missing after subsetting: {embedding_key}")
    adata.obs[cluster_column] = adata.obs[cluster_column].astype("category")

    target_genes, tf_genes = _celloracle_base_grn_gene_sets(base_grn)
    genes = set(map(str, adata.var_names))
    n_target_overlap = len(genes & target_genes)
    n_tf_overlap = len(genes & tf_genes)
    if n_target_overlap == 0 or n_tf_overlap == 0:
        raise ValueError(
            f"CellOracle base-GRN has insufficient overlap with expression genes: "
            f"targets={n_target_overlap}, TFs={n_tf_overlap}"
        )

    oracle = celloracle.Oracle()
    oracle.import_anndata_as_raw_count(
        adata,
        cluster_column_name=cluster_column,
        embedding_name=embedding_key,
        transform="natural_log",
    )
    oracle.import_TF_data(TF_info_matrix=base_grn)
    oracle.perform_PCA(n_components=min(max(2, int(n_pca_dims)), max(2, adata.n_obs - 1), adata.n_vars))
    oracle.knn_imputation(
        k=min(max(2, int(knn_k)), max(2, adata.n_obs - 1)),
        n_pca_dims=min(max(2, int(n_pca_dims)), max(2, adata.n_obs - 1), adata.n_vars),
        balanced=True,
        b_sight=max(2, int(knn_k) * 8),
        b_maxl=max(2, int(knn_k) * 4),
        n_jobs=int(n_jobs),
    )
    links = oracle.get_links(
        cluster_name_for_GRN_unit=cluster_column,
        alpha=alpha,
        bagging_number=int(bagging_number),
        verbose_level=0,
        test_mode=False,
        model_method=model_method,
        ignore_warning=False,
        n_jobs=int(n_jobs),
    )
    if 0 < p_value <= 1 or threshold_number > 0:
        try:
            links.filter_links(
                p=p_value if 0 < p_value <= 1 else None,
                weight="coef_abs",
                threshold_number=int(threshold_number) if threshold_number > 0 else 10000,
            )
        except Exception:
            # The raw links_dict remains valid route evidence even if strict
            # filtering removes all edges or fails for tiny bounded inputs.
            pass

    raw_edges, network = _standardize_celloracle_links(links, max_edges=max_edges)
    csv_path = out_dir / "grn_edges.v1.csv"
    raw_csv_path = out_dir / "grn_celloracle_raw_links.v1.csv"
    result_path = out_dir / "grn_result.v1.json"
    raw_edges.to_csv(raw_csv_path, index=False)
    network.to_csv(csv_path, index=False)
    clusters_used = sorted(map(str, adata.obs[cluster_column].astype(str).unique()))
    payload = {
        "schema_version": GRN_RESULT_SCHEMA_VERSION,
        "evidence_level": "interpretation_contract",
        "benchmark_scope": "bounded_celloracle_links_no_perturbation_or_prior_truth",
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/targets/gene_regulatory_network/gene_regulatory_network_target_to_beat.csv",
        "tool": "celloracle",
        "dataset": h5ad_path.as_posix(),
        "n_obs": int(adata.n_obs),
        "n_genes_used": int(adata.n_vars),
        "n_tfs_used": int(n_tf_overlap),
        "n_target_genes_in_base_grn": int(n_target_overlap),
        "n_edges": int(len(network)),
        "n_raw_edges": int(len(raw_edges)),
        "n_clusters_used": int(len(clusters_used)),
        "clusters_used": clusters_used,
        "cluster_column": cluster_column,
        "embedding_key": embedding_key,
        "count_source": count_source,
        "base_grn_path": base_grn_path.as_posix(),
        "base_grn_rows": int(len(base_grn)),
        "output_csv": csv_path.as_posix(),
        "raw_links_csv": raw_csv_path.as_posix(),
        "celloracle_version": getattr(celloracle, "__version__", "unknown"),
        "resource_audit": {
            "celloracle_package_importable": True,
            "base_grn_loaded": True,
            "base_grn_path": base_grn_path.as_posix(),
            "links_stage": "executed",
            "in_silico_perturbation_stage": "not_executed",
            "prior_truth_validation": "not_available",
        },
        "top_edges": network.head(20).to_dict(orient="records"),
        "warnings": [
            (
                f"bounded CellOracle Links route: max_cells={max_cells}, max_genes={max_genes}, "
                f"max_clusters={max_clusters}, bagging_number={bagging_number}, alpha={alpha}; "
                "no perturbation simulation or prior-network leaderboard truth"
            )
        ],
    }
    result_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return result_path


def run_scing_adapter(
    *,
    h5ad_path: Path,
    out_dir: Path,
    max_cells: int = 160,
    max_genes: int = 120,
    max_edges: int = 5000,
    scing_source_dir: Path | None = None,
    ngenes: int = 80,
    nneighbors: int = 8,
    npcs: int = 5,
    subsample_perc: float = 1.0,
    ncore: int = 1,
    mem_per_core: str = "2GB",
    seed: int = 13,
) -> Path:
    """Run a bounded SCING gradient-boosting GRN stage and write grn_result.v1."""
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    rng = np.random.default_rng(seed)
    if max_cells > 0 and adata.n_obs > max_cells:
        keep = np.sort(rng.choice(adata.n_obs, size=max_cells, replace=False))
        adata = adata[keep, :].copy()
    adata = _select_variable_genes(adata, max_genes=max_genes)
    x = _dense_matrix(adata.X).astype(float)
    x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
    if np.nanmin(x) < 0:
        x = x - np.nanmin(x)
    adata.X = x
    adata.var_names_make_unique()

    builder_cls = _import_scing_builder(scing_source_dir)
    raw_dir = out_dir / "scing_raw_networks"
    prefix = "scing_bounded_network"
    builder = builder_cls(
        adata=adata,
        ngenes=min(int(ngenes), int(adata.n_vars)),
        nneighbors=max(1, min(int(nneighbors), max(1, int(adata.n_vars) - 1))),
        npcs=max(1, min(int(npcs), max(1, int(adata.n_vars) - 1), max(1, int(adata.n_obs) - 1))),
        subsample_perc=float(subsample_perc),
        prefix=prefix,
        outdir=raw_dir.as_posix(),
        ncore=max(1, int(ncore)),
        mem_per_core=str(mem_per_core),
        verbose=False,
        random_state=int(seed),
    )
    builder.pipeline()
    raw_csv = raw_dir / f"{prefix}.csv.gz"
    if not raw_csv.exists():
        raise FileNotFoundError(f"SCING did not produce expected network CSV: {raw_csv}")

    network = pd.read_csv(raw_csv)
    network = network.rename(columns={"source": "regulator", "target": "target", "importance": "importance"})
    missing = {"regulator", "target", "importance"}.difference(network.columns)
    if missing:
        raise ValueError(f"SCING output missing required columns: {sorted(missing)}")
    network = network[["regulator", "target", "importance"]].copy()
    network["importance"] = pd.to_numeric(network["importance"], errors="coerce")
    network = network.replace([np.inf, -np.inf], np.nan).dropna(subset=["regulator", "target", "importance"])
    network = network.sort_values("importance", ascending=False).reset_index(drop=True)
    if max_edges > 0:
        network = network.head(max_edges).copy()
    if network.empty:
        raise ValueError("SCING produced no nonzero GRN edges")

    csv_path = out_dir / "grn_edges.v1.csv"
    result_path = out_dir / "grn_result.v1.json"
    network.to_csv(csv_path, index=False)
    payload = {
        "schema_version": GRN_RESULT_SCHEMA_VERSION,
        "evidence_level": "interpretation_contract",
        "benchmark_scope": "bounded_scing_gradient_boosting_edges_no_consensus_or_prior_truth",
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/targets/gene_regulatory_network/gene_regulatory_network_target_to_beat.csv",
        "tool": "scing",
        "dataset": h5ad_path.as_posix(),
        "n_obs": int(adata.n_obs),
        "n_genes_used": int(adata.n_vars),
        "n_tfs_used": int(network["regulator"].nunique()),
        "n_edges": int(len(network)),
        "output_csv": csv_path.as_posix(),
        "raw_scing_network_csv": raw_csv.as_posix(),
        "resource_audit": {
            "scing_source_dir": Path(scing_source_dir or DEFAULT_SCING_SOURCE_DIR).as_posix(),
            "scing_builder_stage": "executed",
            "network_merge_stage": "not_executed",
            "pyitlib_required_for_merge_stage": True,
            "full_scing_bagging_consensus_ready": False,
        },
        "top_edges": network.head(20).to_dict(orient="records"),
        "warnings": [
            (
                f"bounded SCING grnBuilder route: max_cells={max_cells}, max_genes={max_genes}, "
                f"ngenes={ngenes}, nneighbors={nneighbors}, npcs={npcs}; "
                "single bounded gradient-boosting network only, no multi-network bagging consensus or CMI pruning"
            )
        ],
    }
    result_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return result_path


def run_dictys_adapter(
    *,
    h5ad_path: Path,
    out_dir: Path,
    max_cells: int = 80,
    max_genes: int = 40,
    max_tfs: int = 8,
    max_edges: int = 5000,
    nstep: int = 2,
    n_jobs: int = 1,
    seed: int = 13,
    tf_list_path: Path = DEFAULT_HUMAN_TF_LIST,
) -> Path:
    """Run a bounded Dictys network-reconstruct stage and write grn_result.v1.

    This route validates that Agent can invoke Dictys itself and standardize a
    Dictys weight matrix. It intentionally does not run the full Dictys
    chromatin footprint/HOMER/binlinking pipeline.
    """
    import anndata as ad
    import dictys

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    rng = np.random.default_rng(seed)
    if max_cells > 0 and adata.n_obs > max_cells:
        keep = np.sort(rng.choice(adata.n_obs, size=max_cells, replace=False))
        adata = adata[keep, :].copy()
    # TF-aware selection (OPT-10 regression fix): protect data-present TFs through the variance cut.
    adata = _select_variable_genes(adata, max_genes=max_genes, protect_genes=_tf_protect_pool(tf_list_path))
    adata.var_names_make_unique()
    initial_gene_count = int(adata.n_vars)

    x = _dense_matrix(adata.X).astype(float)
    x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
    if np.nanmin(x) < 0:
        x = x - np.nanmin(x)
    gene_sums = np.asarray(x.sum(axis=0)).ravel()
    gene_vars = np.asarray(x.var(axis=0)).ravel()
    informative = (gene_sums > 0) & np.isfinite(gene_vars) & (gene_vars > 0)
    if informative.sum() < 2:
        raise ValueError("Dictys bounded adapter requires at least two nonconstant expressed genes")
    if not bool(informative.all()):
        adata = adata[:, informative].copy()
        x = x[:, informative]

    gene_names = list(map(str, adata.var_names))

    tf_fallback_used = False
    resolved_tf_list_path: Path | None = None
    try:
        tf_names, resolved_tf_list_path, resolved_tf_fallback_used = _resolve_tf_names(
            gene_names,
            tf_list_path=tf_list_path,
            max_tfs=max_tfs,
        )
        tf_fallback_used = bool(resolved_tf_fallback_used)
    except Exception:
        tf_fallback_used = True
        tf_count = max(1, min(int(max_tfs), max(1, len(gene_names) // 2)))
        tf_names = gene_names[:tf_count]

    x = np.rint(x).astype(int)
    expression = pd.DataFrame(x.T, index=gene_names, columns=adata.obs_names.astype(str))

    mask = pd.DataFrame(0, index=tf_names, columns=gene_names, dtype=int)
    for tf in tf_names:
        mask.loc[tf, :] = 1
        if tf in mask.columns:
            mask.loc[tf, tf] = 0
    if int(mask.to_numpy().sum()) == 0:
        raise ValueError("Dictys bounded adapter mask has no regulator-target edges")

    expr_path = out_dir / "dictys_expression.tsv.gz"
    mask_path = out_dir / "dictys_binlinking_mask.tsv.gz"
    weight_path = out_dir / "dictys_net_weight.tsv.gz"
    meanvar_path = out_dir / "dictys_net_meanvar.tsv.gz"
    covfactor_path = out_dir / "dictys_net_covfactor.tsv.gz"
    loss_path = out_dir / "dictys_net_loss.tsv.gz"
    stats_path = out_dir / "dictys_net_stats.tsv.gz"
    expression.to_csv(expr_path, sep="\t", compression="gzip")
    mask.to_csv(mask_path, sep="\t", compression="gzip")

    command = [
        sys.executable,
        "-m",
        "dictys",
        "network",
        "reconstruct",
        "--nstep",
        str(max(1, int(nstep))),
        "--nstep_report",
        "1",
        "--device",
        "cpu",
        "--nth",
        str(max(1, int(n_jobs))),
        "--rseed",
        str(int(seed)),
        expr_path.as_posix(),
        mask_path.as_posix(),
        weight_path.as_posix(),
        meanvar_path.as_posix(),
        covfactor_path.as_posix(),
        loss_path.as_posix(),
        stats_path.as_posix(),
    ]
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT.as_posix(),
        check=False,
        text=True,
        capture_output=True,
        timeout=int(__import__("os").environ.get("SPATIAL_EXPLORER_DICTYS_TIMEOUT_SECONDS", "900")),
    )
    (out_dir / "dictys_stdout.txt").write_text(completed.stdout, encoding="utf-8")
    (out_dir / "dictys_stderr.txt").write_text(completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(f"Dictys network reconstruct failed with exit={completed.returncode}: {completed.stderr[-1000:]}")
    if not weight_path.exists():
        raise FileNotFoundError(f"Dictys did not produce expected weight matrix: {weight_path}")

    weights = pd.read_csv(weight_path, header=0, index_col=0, sep="\t")
    rows = []
    for regulator, row in weights.iterrows():
        for target, value in row.items():
            signed_weight = float(value)
            if not np.isfinite(signed_weight) or signed_weight == 0:
                continue
            rows.append(
                {
                    "regulator": str(regulator),
                    "target": str(target),
                    "importance": abs(signed_weight),
                    "dictys_weight": signed_weight,
                }
            )
    network = pd.DataFrame(rows)
    if network.empty:
        raise ValueError("Dictys produced no nonzero GRN edges")
    network = network.sort_values("importance", ascending=False).reset_index(drop=True)
    if max_edges > 0:
        network = network.head(max_edges).copy()

    csv_path = out_dir / "grn_edges.v1.csv"
    result_path = out_dir / "grn_result.v1.json"
    network.to_csv(csv_path, index=False)
    warnings = [
        (
            f"bounded Dictys network reconstruct stage: max_cells={max_cells}, max_genes={max_genes}, "
            f"max_tfs={max_tfs}, nstep={nstep}; no full Dictys chromatin footprint/HOMER/binlinking pipeline"
        )
    ]
    if tf_fallback_used:
        warnings.append(
            "TF list did not overlap selected genes; used leading selected genes as bounded adapter regulators"
        )
    payload = {
        "schema_version": GRN_RESULT_SCHEMA_VERSION,
        "evidence_level": "interpretation_contract",
        "benchmark_scope": "bounded_dictys_network_reconstruct_stage_no_full_chromatin_pipeline",
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/targets/gene_regulatory_network/gene_regulatory_network_target_to_beat.csv",
        "tool": "dictys",
        "dataset": h5ad_path.as_posix(),
        "n_obs": int(adata.n_obs),
        "n_genes_used": int(len(gene_names)),
        "n_tfs_used": int(len(tf_names)),
        "n_edges": int(len(network)),
        "tf_list_path": resolved_tf_list_path.as_posix() if resolved_tf_list_path else None,
        "tf_fallback_used": bool(tf_fallback_used),
        "output_csv": csv_path.as_posix(),
        "raw_dictys_weight_matrix": weight_path.as_posix(),
        "dictys_version": getattr(dictys, "__version__", "unknown"),
        "resource_audit": {
            "dictys_package_importable": True,
            "dictys_network_reconstruct_stage": "executed",
            "chromatin_footprint_stage": "not_executed",
            "homer_motif_stage": "not_executed",
            "binlinking_source": "synthetic_bounded_mask_from_selected_regulators",
            "full_dictys_pipeline_ready": False,
            "initial_genes_after_variable_selection": initial_gene_count,
            "low_information_genes_filtered": int(initial_gene_count - len(gene_names)),
            "official_inference_test_input_dir": (
                DEFAULT_DICTYS_INPUT_DIR / "inference-test"
            ).as_posix(),
            "old_200gb_environment_reused": False,
        },
        "top_edges": network.head(20).to_dict(orient="records"),
        "warnings": warnings,
    }
    result_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return result_path


def run_scripro_adapter(
    *,
    h5ad_path: Path,
    out_dir: Path,
    max_cells: int = 300,
    max_genes: int = 60,
    max_tfs: int = 8,
    max_edges: int = 5000,
    species: str = "mm10",
    num_background_genes: int = 300,
    seed: int = 13,
    scripro_python: Path | None = None,
    scripro_source_dir: Path = DEFAULT_SCRIPRO_SOURCE_DIR,
    scripro_reference_dir: Path = DEFAULT_SCRIPRO_REFERENCE_DIR,
) -> Path:
    """Run a bounded SCRIPro/LISA RNA-reference stage and write grn_result.v1.

    This route invokes the SCRIPro source package and its required LISA
    reference stack in an isolated Python environment. It intentionally keeps
    the computation to a small RNA/LISA factor-enrichment plus SCRIPro
    TF-target reference projection stage; it does not claim the full SCRIPro
    metacell, ISD, multiome, or paper benchmark workflow.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    species = (species or "auto").strip().lower()
    if species == "auto":
        import anndata as ad

        backed = ad.read_h5ad(h5ad_path, backed="r")
        try:
            genes = list(backed.var_names)
        finally:
            backed.file.close()
        species = "hg38" if _guess_species_from_genes(genes) == "human" else "mm10"
    if species not in {"mm10", "hg38"}:
        raise ValueError("SCRIPro species must be 'mm10', 'hg38' or 'auto'")

    python_path = _resolve_scripro_python(scripro_python)
    if not python_path.exists():
        raise FileNotFoundError(f"SCRIPro Python environment not found: {python_path}")
    if not scripro_source_dir.exists():
        raise FileNotFoundError(f"SCRIPro source directory not found: {scripro_source_dir}")
    tf_target_ref = scripro_reference_dir / "TF_target_RP.h5"
    species_ref = scripro_reference_dir / f"{species}_scripro.h5"
    if not tf_target_ref.exists():
        raise FileNotFoundError(f"SCRIPro TF_target_RP.h5 not found: {tf_target_ref}")
    if not species_ref.exists():
        raise FileNotFoundError(f"SCRIPro {species} LISA reference not found: {species_ref}")

    script_path = out_dir / "run_scripro_child.py"
    script_path.write_text(_scripro_child_script(), encoding="utf-8")
    command = [
        python_path.as_posix(),
        script_path.as_posix(),
        Path(h5ad_path).as_posix(),
        out_dir.as_posix(),
        species,
        str(int(max_cells)),
        str(int(max_genes)),
        str(int(max_tfs)),
        str(int(max_edges)),
        tf_target_ref.as_posix(),
        str(int(num_background_genes)),
        str(int(seed)),
    ]
    env = dict(os.environ)
    env["PYTHONPATH"] = scripro_source_dir.as_posix() + (
        os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
    )
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT.as_posix(),
        env=env,
        check=False,
        text=True,
        capture_output=True,
        timeout=int(os.environ.get("SPATIAL_EXPLORER_SCRIPRO_TIMEOUT_SECONDS", "900")),
    )
    (out_dir / "scripro_stdout.txt").write_text(completed.stdout, encoding="utf-8")
    (out_dir / "scripro_stderr.txt").write_text(completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(
            f"SCRIPro bounded RNA/LISA stage failed with exit={completed.returncode}: "
            f"{completed.stderr[-1200:]}"
        )

    raw_edges_path = out_dir / "scripro_edges.raw.csv"
    if not raw_edges_path.exists():
        raise FileNotFoundError(f"SCRIPro child did not produce expected edge table: {raw_edges_path}")
    edges = pd.read_csv(raw_edges_path)
    required = {"regulator", "target", "importance"}
    missing = required.difference(edges.columns)
    if missing:
        raise ValueError(f"SCRIPro edge table missing columns: {sorted(missing)}")
    edges = edges.sort_values("importance", ascending=False).reset_index(drop=True)
    if max_edges > 0:
        edges = edges.head(max_edges).copy()
    if edges.empty:
        raise ValueError("SCRIPro bounded route produced no GRN edges")

    csv_path = out_dir / "grn_edges.v1.csv"
    result_path = out_dir / "grn_result.v1.json"
    metadata_path = out_dir / "scripro_child_metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    edges.to_csv(csv_path, index=False)
    warnings = [
        (
            f"bounded SCRIPro RNA/LISA reference stage: max_cells={max_cells}, "
            f"max_query_genes={max_genes}, max_tfs={max_tfs}; no full SCRIPro "
            "metacell ISD, chromatin/multiome, or paper benchmark workflow"
        ),
        "SCRIPro was executed in an isolated Python environment; old 200GB multi-tool environment was not reused.",
    ]
    payload = {
        "schema_version": GRN_RESULT_SCHEMA_VERSION,
        "evidence_level": "interpretation_contract",
        "benchmark_scope": "bounded_scripro_rna_lisa_reference_stage_no_full_metacell_isd_workflow",
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/targets/gene_regulatory_network/gene_regulatory_network_target_to_beat.csv",
        "tool": "scripro",
        "dataset": Path(h5ad_path).as_posix(),
        "n_obs": metadata.get("n_obs"),
        "n_genes_used": metadata.get("n_query_genes"),
        "n_tfs_used": int(edges["regulator"].nunique()),
        "n_edges": int(len(edges)),
        "species": species,
        "output_csv": csv_path.as_posix(),
        "raw_scripro_edges": raw_edges_path.as_posix(),
        "raw_lisa_factor_results": (out_dir / "scripro_lisa_factor_results.csv").as_posix(),
        "query_genes": (out_dir / "scripro_query_genes.txt").as_posix(),
        "resource_audit": {
            "scripro_source_dir": scripro_source_dir.as_posix(),
            "scripro_source_dir_exists": scripro_source_dir.exists(),
            "scripro_python": python_path.as_posix(),
            "scripro_python_exists": python_path.exists(),
            "scripro_module_file": metadata.get("scripro_module_file"),
            "lisa_species_reference": species_ref.as_posix(),
            "lisa_species_reference_exists": species_ref.exists(),
            "tf_target_reference": tf_target_ref.as_posix(),
            "tf_target_reference_exists": tf_target_ref.exists(),
            "lisa_reference_stage": "executed",
            "scripro_tf_target_projection_stage": "executed",
            "full_scripro_metacell_isd_workflow": "not_executed",
            "full_scripro_multiome_workflow": "not_executed",
            "old_200gb_environment_reused": False,
        },
        "top_edges": edges.head(20).to_dict(orient="records"),
        "warnings": warnings,
    }
    result_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return result_path


def run_scenicplus_adapter(
    *,
    h5ad_path: Path,
    out_dir: Path,
    max_cells: int = 120,
    max_genes: int = 80,
    max_tfs: int = 8,
    max_edges: int = 5000,
    seed: int = 13,
    tf_list_path: Path = DEFAULT_HUMAN_TF_LIST,
    scenicplus_python: Path | None = None,
    scenicplus_resource_dir: Path = DEFAULT_SCENICPLUS_RESOURCE_DIR,
    scenicplus_input_dir: Path = DEFAULT_SCENICPLUS_INPUT_DIR,
    min_target_variance: float = 1e-12,
    n_estimators: int = 25,
) -> Path:
    """Run a bounded SCENIC+ package-backed TF-target/eRegulon stage.

    This is intentionally narrower than the full SCENIC+ paper workflow. It
    runs inside the isolated SCENIC+ environment, instantiates SCENIC+ package
    objects, produces real TF-target edges, and writes the project GRN schema.
    It does not claim the full enhancer-to-gene, cistrome enrichment, DEM,
    motif-pruned eGRN, perturbation, or leaderboard workflow.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    python_path = _resolve_scenicplus_python(scenicplus_python)
    if not python_path.exists():
        raise FileNotFoundError(f"SCENIC+ Python environment not found: {python_path}")
    if not Path(h5ad_path).exists():
        raise FileNotFoundError(f"SCENIC+ input h5ad not found: {h5ad_path}")

    resource_dir = Path(scenicplus_resource_dir)
    input_dir = Path(scenicplus_input_dir)
    rankings_path = resource_dir / DEFAULT_SCENICPLUS_HG38_RANKINGS.name
    scores_path = resource_dir / DEFAULT_SCENICPLUS_HG38_SCORES.name
    motif_collection = resource_dir / "aertslab_motif_collection/v10nr_clust_public"
    cbust_path = resource_dir / "programs/cbust"
    multiome_dir = input_dir / "human_brain_3k"
    resource_audit = {
        "scenicplus_python": python_path.as_posix(),
        "scenicplus_python_exists": python_path.exists(),
        "resource_dir": resource_dir.as_posix(),
        "resource_dir_exists": resource_dir.exists(),
        "input_dir": input_dir.as_posix(),
        "input_dir_exists": input_dir.exists(),
        "has_hg38_rankings": rankings_path.exists(),
        "hg38_rankings_path": rankings_path.as_posix(),
        "has_hg38_scores": scores_path.exists(),
        "hg38_scores_path": scores_path.as_posix(),
        "has_motif_collection": motif_collection.exists(),
        "motif_collection_path": motif_collection.as_posix(),
        "has_cbust": cbust_path.exists(),
        "cbust_path": cbust_path.as_posix(),
        "has_multiome_inputs": multiome_dir.exists() and any(multiome_dir.glob("*")),
        "multiome_input_dir": multiome_dir.as_posix(),
    }
    if not resource_audit["has_hg38_rankings"]:
        raise FileNotFoundError(f"SCENIC+ hg38 rankings feather not found: {rankings_path}")
    if not resource_audit["has_multiome_inputs"]:
        raise FileNotFoundError(f"SCENIC+ multiome input directory is not populated: {multiome_dir}")

    script_path = out_dir / "run_scenicplus_child.py"
    script_path.write_text(_scenicplus_child_script(), encoding="utf-8")
    command = [
        python_path.as_posix(),
        script_path.as_posix(),
        Path(h5ad_path).as_posix(),
        out_dir.as_posix(),
        Path(tf_list_path).as_posix(),
        resource_dir.as_posix(),
        input_dir.as_posix(),
        str(int(max_cells)),
        str(int(max_genes)),
        str(int(max_tfs)),
        str(int(max_edges)),
        str(int(seed)),
        str(float(min_target_variance)),
        str(int(n_estimators)),
    ]
    env = dict(os.environ)
    env.setdefault("DASK_DATAFRAME__QUERY_PLANNING", "False")
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT.as_posix(),
        env=env,
        check=False,
        text=True,
        capture_output=True,
        timeout=int(os.environ.get("SPATIAL_EXPLORER_SCENICPLUS_TIMEOUT_SECONDS", "900")),
    )
    (out_dir / "scenicplus_stdout.txt").write_text(completed.stdout, encoding="utf-8")
    (out_dir / "scenicplus_stderr.txt").write_text(completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(
            f"SCENIC+ bounded TF-target/eRegulon stage failed with exit={completed.returncode}: "
            f"{completed.stderr[-1600:]}"
        )

    raw_edges_path = out_dir / "scenicplus_tf_to_gene.raw.csv"
    if not raw_edges_path.exists():
        raise FileNotFoundError(f"SCENIC+ child did not produce expected edge table: {raw_edges_path}")
    edges = pd.read_csv(raw_edges_path)
    rename = {
        "TF": "regulator",
        "target": "target",
        "importance": "importance",
        "rho": "scenicplus_rho",
        "regulation": "scenicplus_regulation",
        "importance_x_rho": "scenicplus_importance_x_rho",
        "importance_x_abs_rho": "scenicplus_importance_x_abs_rho",
    }
    edges = edges.rename(columns={key: value for key, value in rename.items() if key in edges.columns})
    required = {"regulator", "target", "importance"}
    missing = required.difference(edges.columns)
    if missing:
        raise ValueError(f"SCENIC+ edge table missing columns: {sorted(missing)}")
    edges["importance"] = pd.to_numeric(edges["importance"], errors="coerce")
    edges = edges.replace([np.inf, -np.inf], np.nan).dropna(subset=["regulator", "target", "importance"])
    sort_column = "scenicplus_importance_x_abs_rho" if "scenicplus_importance_x_abs_rho" in edges else "importance"
    edges[sort_column] = pd.to_numeric(edges[sort_column], errors="coerce").fillna(edges["importance"])
    edges = edges.sort_values(sort_column, ascending=False).drop_duplicates(["regulator", "target"])
    if max_edges > 0:
        edges = edges.head(max_edges).copy()
    if edges.empty:
        raise ValueError("SCENIC+ bounded route produced no GRN edges after cleanup")

    csv_path = out_dir / "grn_edges.v1.csv"
    result_path = out_dir / "grn_result.v1.json"
    metadata_path = out_dir / "scenicplus_child_metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    edges.to_csv(csv_path, index=False)
    resource_audit.update(
        {
            "scenicplus_module_file": metadata.get("scenicplus_module_file"),
            "scenicplus_tf_to_gene_stage": "executed",
            "scenicplus_eregulon_object_stage": "executed",
            "used_scenicplus_classes": metadata.get("used_scenicplus_classes", []),
            "used_bounded_estimator": metadata.get("used_bounded_estimator"),
            "full_enhancer_to_gene_stage": "not_executed",
            "full_cistrome_motif_enrichment_stage": "not_executed",
            "full_dem_stage": "not_executed",
            "full_perturbation_simulation_stage": "not_executed",
            "old_200gb_environment_reused": False,
        }
    )
    warnings = [
        (
            f"bounded SCENIC+ package-backed TF-target/eRegulon route: max_cells={max_cells}, "
            f"max_genes={max_genes}, max_tfs={max_tfs}, n_estimators={n_estimators}; "
            "full SCENIC+ enhancer-to-gene/cistrome/eRegulon pipeline was not run"
        ),
        "SCENIC+ cisTarget and multiome resources were verified as present, but this bounded contract does not perform motif enrichment or paper-level validation.",
        "This is Agent route/schema evidence only; benchmark_claim_ready=false and leaderboard_claim_ready=false in the wrapping contract.",
    ]
    if metadata.get("tf_fallback_used"):
        warnings.append("TF list did not overlap selected genes; bounded adapter used high-variance genes as regulators")
    payload = {
        "schema_version": GRN_RESULT_SCHEMA_VERSION,
        "evidence_level": "interpretation_contract",
        "benchmark_scope": "bounded_scenicplus_tf_to_gene_stage_no_full_enhancer_cistrome_pipeline",
        "not_full_paper_leaderboard": True,
        "claim_level_egrn_ready": False,
        "retained_output_kind": "bounded_scenicplus_tf_to_gene_proxy",
        "missing_claim_level_stages": [
            "enhancer_to_gene",
            "cistrome_motif_enrichment",
            "dem",
            "motif_pruned_eregulon",
        ],
        "blocked_by_resources": False,
        "canonical_target_table": "data/targets/gene_regulatory_network/gene_regulatory_network_target_to_beat.csv",
        "tool": "scenicplus",
        "dataset": Path(h5ad_path).as_posix(),
        "n_obs": metadata.get("n_obs"),
        "n_genes_used": metadata.get("n_genes_available"),
        "n_tfs_used": int(edges["regulator"].nunique()),
        "n_edges": int(len(edges)),
        "n_eregulons": metadata.get("n_eregulons"),
        "tf_list_path": metadata.get("tf_list_path") or Path(tf_list_path).as_posix(),
        "tf_fallback_used": bool(metadata.get("tf_fallback_used", False)),
        "output_csv": csv_path.as_posix(),
        "raw_scenicplus_tf_to_gene": raw_edges_path.as_posix(),
        "raw_scenicplus_eregulons": (out_dir / "scenicplus_eregulons.raw.csv").as_posix(),
        "scenicplus_version": metadata.get("scenicplus_version", "unknown"),
        "resource_audit": resource_audit,
        "top_edges": edges.head(20).to_dict(orient="records"),
        "warnings": warnings,
    }
    result_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return result_path


def _genie3_r_script() -> str:
    return r'''
args <- commandArgs(trailingOnly = TRUE)
expr_csv <- args[[1]]
tf_csv <- args[[2]]
out_csv <- args[[3]]
seed <- as.integer(args[[4]])
n_trees <- as.integer(args[[5]])
max_edges <- as.integer(args[[6]])

if (!requireNamespace("GENIE3", quietly = TRUE)) {
  stop("R package GENIE3 is not installed")
}
expr_df <- read.csv(expr_csv, row.names = 1, check.names = FALSE)
expr <- as.matrix(expr_df)
storage.mode(expr) <- "numeric"
tfs <- readLines(tf_csv)
tfs <- intersect(tfs, rownames(expr))
if (length(tfs) == 0) {
  stop("no TF names overlap expression matrix rows")
}
set.seed(seed)
weights <- GENIE3::GENIE3(expr, regulators = tfs, nTrees = n_trees, nCores = 1, verbose = FALSE)
links <- GENIE3::getLinkList(weights, reportMax = max_edges)
names(links) <- c("regulator", "target", "importance")
write.csv(links, out_csv, row.names = FALSE)
'''


def validate_grn_result(result_path: Path) -> dict[str, Any]:
    """Validate a GRN result contract and return compact evidence."""
    payload = json.loads(result_path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != GRN_RESULT_SCHEMA_VERSION:
        raise ValueError(f"GRN result schema must be {GRN_RESULT_SCHEMA_VERSION}")
    output_csv = payload.get("output_csv")
    if not isinstance(output_csv, str) or not output_csv:
        raise ValueError("GRN result missing output_csv")
    edge_path = Path(output_csv)
    if not edge_path.exists():
        raise FileNotFoundError(f"GRN edge CSV not found: {edge_path}")
    edges = pd.read_csv(edge_path)
    required = {"regulator", "target", "importance"}
    missing = required.difference(edges.columns)
    if missing:
        raise ValueError(f"GRN edge CSV missing columns: {sorted(missing)}")
    if edges.empty:
        raise ValueError("GRN edge CSV is empty")
    if not pd.api.types.is_numeric_dtype(edges["importance"]):
        raise ValueError("GRN importance column must be numeric")
    reported_edges = int(payload.get("n_edges", -1))
    if reported_edges != len(edges):
        raise ValueError(f"GRN n_edges mismatch: JSON={reported_edges}, CSV={len(edges)}")
    top_edges = payload.get("top_edges", [])
    if not isinstance(top_edges, list) or not top_edges:
        raise ValueError("GRN result missing top_edges")
    return {
        "schema_version": "grn_validation.v1",
        "evidence_level": payload.get("evidence_level", "interpretation_contract"),
        "benchmark_scope": payload.get(
            "benchmark_scope",
            "bounded_grnboost2_edges_no_motif_or_prior_network_truth",
        ),
        "not_full_paper_leaderboard": bool(payload.get("not_full_paper_leaderboard", True)),
        "canonical_target_table": payload.get(
            "canonical_target_table",
            "data/targets/gene_regulatory_network/gene_regulatory_network_target_to_beat.csv",
        ),
        "result_json": result_path.as_posix(),
        "output_csv": edge_path.as_posix(),
        "tool": payload.get("tool"),
        "n_edges": int(len(edges)),
        "n_regulators": int(edges["regulator"].nunique()),
        "n_targets": int(edges["target"].nunique()),
        "max_importance": float(edges["importance"].max()),
        "warnings": payload.get("warnings", []),
    }
