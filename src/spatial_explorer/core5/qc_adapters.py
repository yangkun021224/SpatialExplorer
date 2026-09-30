"""QC adapters for bounded Core5 contract trials."""

from __future__ import annotations

from spatial_explorer.env_paths import conda_env_path, conda_exe, env_path
import json
import os
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from spatial_explorer.unpacked_paths import resolve_unpacked_rel
from spatial_explorer.resources import tool_source


DEFAULT_DLPFC_H5AD = Path(resolve_unpacked_rel("data/derived/unpacked_benchmarks/SDMBench/001_SDMBench_10x_visium_datasets_43f813eb44/151673.h5ad"))

DEFAULT_CELLBENDER_SOURCE = tool_source("qc/CellBender-main/CellBender-main")
DEFAULT_R46_TOOLFIX_LIB = env_path("spatialexplorer_r46_toolfix_minlib")
DEFAULT_R46_RSCRIPT = Path("/usr/bin/Rscript")
DEFAULT_R_QC_BIOCONDA2_LIB = env_path("spatialexplorer_r_qc_bioconda2", "lib", "R", "library")
DEFAULT_R_QC_BIOCONDA2_RSCRIPT = env_path("spatialexplorer_r_qc_bioconda2", "bin", "Rscript")
DEFAULT_R_SPATIAL_LIB = conda_env_path("r_spatial", "lib", "R", "library")


@dataclass(frozen=True)
class QCTrialResult:
    schema_version: str
    tool: str
    dataset: str
    n_obs: int
    n_vars: int
    output_csv: str
    metrics: dict[str, Any]
    warnings: list[str]
    evidence_level: str = "bounded_bridge_smoke"
    benchmark_scope: str = "no_doublet_ground_truth_available"
    not_full_paper_leaderboard: bool = True
    canonical_target_table: str = "data/targets/quality_control/quality_control_target_to_beat.csv"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QCDownstreamStabilityResult:
    schema_version: str
    tool: str
    dataset: str
    qc_result_json: str
    n_obs_scored: int
    ground_truth_column: str
    output_csv: str
    metrics: dict[str, Any]
    warnings: list[str]
    evidence_level: str = "bounded_downstream_stability_contract"
    benchmark_scope: str = "qc_downstream_proxy_metric_no_doublet_ground_truth"
    not_full_paper_leaderboard: bool = True
    not_direct_sdd_tool_output: bool = True
    canonical_target_table: str = "data/targets/quality_control/quality_control_target_to_beat.csv"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QCSoupXResult:
    schema_version: str
    tool: str
    dataset: str
    n_obs: int
    n_vars: int
    output_csv: str
    output_h5ad: str
    metrics: dict[str, Any]
    warnings: list[str]
    evidence_level: str = "bounded_ambient_rna_bridge"
    benchmark_scope: str = "fixed_contamination_fraction_no_ambient_ground_truth"
    not_full_paper_leaderboard: bool = True
    canonical_target_table: str = "data/targets/quality_control/quality_control_target_to_beat.csv"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QCCellBenderResult:
    schema_version: str
    tool: str
    dataset: str
    output_h5: str
    filtered_h5: str
    metrics_csv: str
    metrics: dict[str, Any]
    warnings: list[str]
    evidence_level: str = "bounded_raw_10x_remove_background"
    benchmark_scope: str = "raw_10x_h5_route_no_ambient_ground_truth"
    not_full_paper_leaderboard: bool = True
    canonical_target_table: str = "data/targets/quality_control/quality_control_target_to_beat.csv"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QCDropletUtilsResult:
    schema_version: str
    tool: str
    dataset: str
    n_obs: int
    n_vars: int
    output_csv: str
    metrics: dict[str, Any]
    warnings: list[str]
    evidence_level: str = "bounded_emptydrops_bridge"
    benchmark_scope: str = "emptydrops_route_no_empty_droplet_ground_truth"
    not_full_paper_leaderboard: bool = True
    canonical_target_table: str = "data/targets/quality_control/quality_control_target_to_beat.csv"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QCScDblFinderResult:
    schema_version: str
    tool: str
    dataset: str
    n_obs: int
    n_vars: int
    output_csv: str
    metrics: dict[str, Any]
    warnings: list[str]
    evidence_level: str = "bounded_scdblfinder_bridge"
    benchmark_scope: str = "doublet_route_no_doublet_ground_truth"
    not_full_paper_leaderboard: bool = True
    canonical_target_table: str = "data/targets/quality_control/quality_control_target_to_beat.csv"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QCSingleCellTKResult:
    schema_version: str
    tool: str
    dataset: str
    n_obs: int
    n_vars: int
    output_csv: str
    metrics: dict[str, Any]
    warnings: list[str]
    evidence_level: str = "bounded_singlecelltk_per_cell_qc_bridge"
    benchmark_scope: str = "per_cell_qc_route_no_qc_ground_truth"
    not_full_paper_leaderboard: bool = True
    canonical_target_table: str = "data/targets/quality_control/quality_control_target_to_beat.csv"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _numeric_series(value: Any) -> pd.Series:
    if value is None:
        return pd.Series(dtype=float)
    return pd.to_numeric(value, errors="coerce")


def _qc_r46_toolfix_paths(env: dict[str, str] | None = None) -> tuple[Path, Path]:
    values = env if env is not None else os.environ
    lib = Path(values.get("SPATIAL_EXPLORER_R46_TOOLFIX_LIB", DEFAULT_R46_TOOLFIX_LIB.as_posix()))
    rscript = Path(values.get("SPATIAL_EXPLORER_R46_RSCRIPT", DEFAULT_R46_RSCRIPT.as_posix()))
    return lib, rscript


def _qc_r_bioconda2_paths(env: dict[str, str] | None = None) -> tuple[Path, Path]:
    values = env if env is not None else os.environ
    lib = Path(values.get("SPATIAL_EXPLORER_R_QC_BIOCONDA2_LIB", DEFAULT_R_QC_BIOCONDA2_LIB.as_posix()))
    rscript = Path(
        values.get("SPATIAL_EXPLORER_R_QC_BIOCONDA2_RSCRIPT", DEFAULT_R_QC_BIOCONDA2_RSCRIPT.as_posix())
    )
    return lib, rscript


def _qc_auto_r_runtime(
    env: dict[str, str] | None = None,
    *,
    r_package: str | None = None,
) -> tuple[Path, Path] | None:
    values = env if env is not None else os.environ
    if values.get("SPATIAL_EXPLORER_RSCRIPT"):
        return None
    if values.get("SPATIAL_EXPLORER_R_QC_LIB"):
        return None
    if values.get("SPATIAL_EXPLORER_QC_R_DOCKER_IMAGE"):
        return None
    for lib, rscript in (_qc_r46_toolfix_paths(values), _qc_r_bioconda2_paths(values)):
        if not (lib.exists() and rscript.exists()):
            continue
        if r_package and not (lib / r_package).exists():
            continue
        return lib, rscript
    return None


def _qc_should_use_r46_toolfix(env: dict[str, str] | None = None) -> bool:
    runtime = _qc_auto_r_runtime(env)
    if runtime is None:
        return False
    lib, _ = runtime
    return lib == _qc_r46_toolfix_paths(env)[0]


def _prepend_env_path(env: dict[str, str], key: str, value: Path) -> None:
    value_text = value.as_posix()
    existing = [part for part in env.get(key, "").split(os.pathsep) if part]
    env[key] = os.pathsep.join(dict.fromkeys([value_text, *existing]))


def _qc_r_env(*, r_package: str | None = None) -> dict[str, str]:
    env = os.environ.copy()
    auto_runtime = _qc_auto_r_runtime(env, r_package=r_package)
    if auto_runtime is not None:
        user_lib, _ = auto_runtime
    else:
        user_lib = Path(env.get("SPATIAL_EXPLORER_R_QC_LIB", Path.cwd() / ".venvs" / "r_qc_bioc318"))
    user_lib.mkdir(parents=True, exist_ok=True)
    env["R_LIBS_USER"] = user_lib.as_posix()
    if auto_runtime is not None:
        env.setdefault("R_ENVIRON_USER", "/dev/null")
        env["R_LIBS_SITE"] = user_lib.as_posix()
    elif env.get("SPATIAL_EXPLORER_RSCRIPT") and not env.get("SPATIAL_EXPLORER_R_SPATIAL_LIB"):
        env.pop("R_LIBS_SITE", None)
    else:
        site_lib = Path(
            env.get(
                "SPATIAL_EXPLORER_R_SPATIAL_LIB",
                DEFAULT_R_SPATIAL_LIB.as_posix(),
            )
        )
        env["R_LIBS_SITE"] = site_lib.as_posix()
    return env


def _qc_rscript_command(script_path: Path, *, r_package: str | None = None) -> list[str]:
    docker_image = os.environ.get("SPATIAL_EXPLORER_QC_R_DOCKER_IMAGE")
    if docker_image and not os.environ.get("SPATIAL_EXPLORER_RSCRIPT"):
        workdir = Path.cwd()
        script_parent = script_path.resolve().parent
        mounts = [
            f"{workdir}:{workdir}",
            f"{script_parent}:{script_parent}",
        ]
        cmd = ["docker", "run", "--rm"]
        for mount in dict.fromkeys(mounts):
            cmd.extend(["-v", mount])
        cmd.extend(["-w", workdir.as_posix(), docker_image, "Rscript", "--vanilla", script_path.as_posix()])
        return cmd
    conda = os.environ.get("SPATIAL_EXPLORER_R_SPATIAL_CONDA", str(conda_exe()))
    env_name = os.environ.get("SPATIAL_EXPLORER_R_SPATIAL_CONDA_ENV", "r_spatial")
    rscript = os.environ.get("SPATIAL_EXPLORER_RSCRIPT")
    if rscript:
        return [rscript, "--vanilla", script_path.as_posix()]
    auto_runtime = _qc_auto_r_runtime(r_package=r_package)
    if auto_runtime is not None:
        _, auto_rscript = auto_runtime
        return [auto_rscript.as_posix(), "--vanilla", script_path.as_posix()]
    return [
        conda,
        "run",
        "-n",
        env_name,
        "--no-capture-output",
        "Rscript",
        "--vanilla",
        script_path.as_posix(),
    ]


def _bounded_qc_subset(
    h5ad_path: Path,
    *,
    max_cells: int,
    max_genes: int,
    random_state: int,
    preserve_gene_prefixes: tuple[str, ...] = (),
) -> tuple[Any, np.ndarray]:
    import anndata as ad

    adata = ad.read_h5ad(h5ad_path)
    rng = np.random.default_rng(random_state)
    if max_cells > 0 and adata.n_obs > max_cells:
        obs_idx = np.sort(rng.choice(adata.n_obs, size=max_cells, replace=False))
    else:
        obs_idx = np.arange(adata.n_obs)
    counts_per_gene = np.asarray(adata.X.sum(axis=0)).ravel()
    gene_idx = np.argsort(counts_per_gene)[::-1][: min(max_genes, adata.n_vars)]
    if preserve_gene_prefixes:
        var_names = np.asarray([str(value) for value in adata.var_names])
        preserved = []
        for prefix in preserve_gene_prefixes:
            prefix_upper = prefix.upper()
            preserved.extend(np.flatnonzero(np.char.startswith(np.char.upper(var_names), prefix_upper)).tolist())
        if preserved:
            gene_idx = np.unique(np.concatenate([gene_idx, np.asarray(preserved, dtype=int)]))
    subset = adata[obs_idx, np.sort(gene_idx)].copy()
    matrix = subset.X.toarray() if hasattr(subset.X, "toarray") else np.asarray(subset.X)
    matrix = np.asarray(matrix, dtype=float)
    matrix[matrix < 0] = 0.0
    return subset, matrix


def _write_qc_counts_cells_by_genes(path: Path, subset: Any, matrix: np.ndarray) -> None:
    genes = [str(value) for value in subset.var_names]
    cells = [str(value) for value in subset.obs_names]
    pd.DataFrame(matrix, index=cells, columns=genes).to_csv(path)


def run_scrublet_qc_trial(
    out_dir: Path,
    h5ad_path: Path = DEFAULT_DLPFC_H5AD,
    *,
    max_cells: int = 2500,
    max_genes: int = 4000,
    random_state: int = 13,
) -> QCTrialResult:
    """Run a bounded scrublet doublet-detection trial on a real h5ad dataset."""
    import anndata as ad
    import scrublet as scr

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    rng = np.random.default_rng(random_state)

    if adata.n_obs > max_cells:
        obs_idx = np.sort(rng.choice(adata.n_obs, size=max_cells, replace=False))
    else:
        obs_idx = np.arange(adata.n_obs)

    counts_per_gene = np.asarray(adata.X.sum(axis=0)).ravel()
    gene_idx = np.argsort(counts_per_gene)[::-1][: min(max_genes, adata.n_vars)]
    subset = adata[obs_idx, np.sort(gene_idx)].copy()
    matrix = subset.X.toarray() if hasattr(subset.X, "toarray") else np.asarray(subset.X)

    # Low-gene guard: scrublet's PCA / gene-variability step degenerates on very-low-gene panels
    # (e.g. 160-gene MERFISH -> numpy "nonzero on 0d arrays"), failing through every candidate PC
    # and emitting a scary traceback. Skip cleanly with a clear reason instead of grinding; PCA-based
    # doublet detection isn't meaningful on a small targeted panel anyway. QC otherwise unaffected.
    min_genes_for_scrublet = int(
        __import__("os").environ.get("SPATIAL_EXPLORER_QC_SCRUBLET_MIN_GENES", "200"))
    if matrix.shape[1] < min_genes_for_scrublet:
        raise RuntimeError(
            f"scrublet doublet detection skipped: {matrix.shape[1]} genes < "
            f"SPATIAL_EXPLORER_QC_SCRUBLET_MIN_GENES={min_genes_for_scrublet} — too "
            f"low-dimensional for PCA-based doublet scoring on this panel (QC otherwise unaffected)")

    scrub = scr.Scrublet(matrix, random_state=random_state)
    candidate_pcs = [max(2, min(30, matrix.shape[0] - 2, matrix.shape[1] - 2)), 15, 8, 5, 2]
    min_counts = int(__import__("os").environ.get("SPATIAL_EXPLORER_QC_SCRUBLET_MIN_COUNTS", "1"))
    min_cells = int(__import__("os").environ.get("SPATIAL_EXPLORER_QC_SCRUBLET_MIN_CELLS", "1"))
    min_gene_variability_pctl = int(
        __import__("os").environ.get("SPATIAL_EXPLORER_QC_SCRUBLET_MIN_GENE_VARIABILITY_PCTL", "0")
    )
    last_error: Exception | None = None
    n_prin_comps = candidate_pcs[-1]
    for candidate in dict.fromkeys(pc for pc in candidate_pcs if pc >= 2):
        try:
            n_prin_comps = candidate
            scores, predicted = scrub.scrub_doublets(
                n_prin_comps=n_prin_comps,
                min_counts=min_counts,
                min_cells=min_cells,
                min_gene_variability_pctl=min_gene_variability_pctl,
                verbose=False,
            )
            break
        except ValueError as exc:
            if "n_components" not in str(exc) and "nonzero on 0d arrays" not in str(exc):
                raise
            last_error = exc
    else:
        raise RuntimeError(f"scrublet PCA failed for all bounded n_prin_comps: {last_error}") from last_error
    table = pd.DataFrame(
        {
            "cell_id": subset.obs_names.astype(str),
            "doublet_score": scores,
            "predicted_doublet": predicted.astype(bool),
        }
    )
    csv_path = out_dir / "qc_scrublet_doublets.v1.csv"
    json_path = out_dir / "qc_scrublet_doublets.v1.json"
    table.to_csv(csv_path, index=False)

    metrics = {
        "n_scored_cells": int(len(table)),
        "n_predicted_doublets": int(table["predicted_doublet"].sum()),
        "predicted_doublet_rate": float(table["predicted_doublet"].mean()),
        "median_doublet_score": float(table["doublet_score"].median()),
        "max_doublet_score": float(table["doublet_score"].max()),
        "n_prin_comps": int(n_prin_comps),
        "min_counts": int(min_counts),
        "min_cells": int(min_cells),
        "min_gene_variability_pctl": int(min_gene_variability_pctl),
    }
    warnings = ["bounded scrublet trial; no doublet ground truth available for this dataset"]
    result = QCTrialResult(
        schema_version="qc_doublet_result.v1",
        tool="scrublet",
        dataset=h5ad_path.as_posix(),
        n_obs=int(subset.n_obs),
        n_vars=int(subset.n_vars),
        output_csv=csv_path.as_posix(),
        metrics=metrics,
        warnings=warnings,
    )
    _write_json(json_path, result.to_dict())
    return result


def run_cellbender_qc_trial(
    out_dir: Path,
    raw_h5_path: Path,
    *,
    cellbender_source: Path = DEFAULT_CELLBENDER_SOURCE,
    expected_cells: int = 1200,
    total_droplets_included: int = 1800,
    model: str = "ambient",
    epochs: int = 2,
    z_dim: int = 8,
    z_layers: int = 16,
    training_fraction: float = 0.8,
    fpr: float = 0.01,
    estimator: str = "mean",
    posterior_batch_size: int = 128,
    cpu_threads: int = 8,
    checkpoint_mins: float = 0.05,
    timeout_seconds: int = 1500,
) -> QCCellBenderResult:
    """Run a bounded CellBender remove-background route on a real raw 10x h5 file."""
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_h5_path = Path(raw_h5_path)
    if not raw_h5_path.exists():
        raise FileNotFoundError(f"CellBender raw 10x h5 input does not exist: {raw_h5_path}")
    raw_h5_path = raw_h5_path.resolve()
    source_path = Path(cellbender_source)
    if not source_path.exists():
        raise FileNotFoundError(f"CellBender source path does not exist: {source_path}")
    source_path = source_path.resolve()

    output_h5 = out_dir / "cellbender_output.h5"
    filtered_h5 = out_dir / "cellbender_output_filtered.h5"
    metrics_csv = out_dir / "cellbender_output_metrics.csv"
    log_path = out_dir / "cellbender_output.log"

    cmd = [
        sys.executable,
        "-m",
        "cellbender.base_cli",
        "remove-background",
        "--input",
        raw_h5_path.as_posix(),
        "--output",
        output_h5.name,
        "--expected-cells",
        str(int(expected_cells)),
        "--total-droplets-included",
        str(int(total_droplets_included)),
        "--model",
        model,
        "--epochs",
        str(int(epochs)),
        "--z-dim",
        str(int(z_dim)),
        "--z-layers",
        str(int(z_layers)),
        "--training-fraction",
        str(float(training_fraction)),
        "--fpr",
        str(float(fpr)),
        "--estimator",
        estimator,
        "--posterior-batch-size",
        str(int(posterior_batch_size)),
        "--cpu-threads",
        str(int(cpu_threads)),
        "--checkpoint-mins",
        str(float(checkpoint_mins)),
    ]
    env = os.environ.copy()
    env["PYTHONPATH"] = (
        source_path.as_posix()
        if not env.get("PYTHONPATH")
        else source_path.as_posix() + os.pathsep + env["PYTHONPATH"]
    )
    completed = subprocess.run(
        cmd,
        cwd=out_dir,
        env=env,
        check=False,
        text=True,
        capture_output=True,
        timeout=timeout_seconds,
    )
    log_path.write_text((completed.stdout or "") + (completed.stderr or ""), encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(f"CellBender remove-background failed with exit={completed.returncode}: {log_path}")
    missing = [path.as_posix() for path in (output_h5, filtered_h5, metrics_csv) if not path.exists()]
    if missing:
        raise FileNotFoundError(f"CellBender did not produce expected retained outputs: {missing}")

    metrics = _read_cellbender_metrics_csv(metrics_csv)
    warnings = [
        "bounded CellBender route using a raw 10x h5 input; no ambient/background ground truth is available",
        "uses retained local CellBender source via PYTHONPATH so checkpoint saving uses the local dill-enabled implementation",
        "HTML report generation may fail independently of retained h5/metrics outputs",
    ]
    result = QCCellBenderResult(
        schema_version="qc_cellbender_result.v1",
        tool="cellbender",
        dataset=raw_h5_path.as_posix(),
        output_h5=output_h5.as_posix(),
        filtered_h5=filtered_h5.as_posix(),
        metrics_csv=metrics_csv.as_posix(),
        metrics=metrics,
        warnings=warnings,
    )
    _write_json(out_dir / "qc_cellbender_result.v1.json", result.to_dict())
    return result


def run_scrublet_downstream_stability_trial(
    out_dir: Path,
    h5ad_path: Path = DEFAULT_DLPFC_H5AD,
    *,
    max_cells: int = 2500,
    max_genes: int = 4000,
    ground_truth_column: str | None = None,
    n_clusters: int | None = None,
    random_state: int = 13,
) -> QCDownstreamStabilityResult:
    """Run Scrublet and score before/after clustering stability against available GT.

    This is a bounded QC contract metric. It does not validate doublet calls
    directly, because no doublet ground truth is available for the default
    DLPFC slice. Instead, it checks whether filtering Scrublet-predicted
    doublets preserves or improves a simple downstream expression-clustering
    proxy against the slice labels.
    """
    import anndata as ad

    out_dir.mkdir(parents=True, exist_ok=True)
    qc_result = run_scrublet_qc_trial(
        out_dir=out_dir / "scrublet",
        h5ad_path=h5ad_path,
        max_cells=max_cells,
        max_genes=max_genes,
        random_state=random_state,
    )
    qc_json = out_dir / "scrublet" / "qc_scrublet_doublets.v1.json"
    qc_table = pd.read_csv(qc_result.output_csv)
    adata = ad.read_h5ad(h5ad_path)
    gt_col = ground_truth_column or _infer_ground_truth_column(adata)
    if gt_col is None:
        raise ValueError(f"could not infer ground-truth column for QC downstream stability: {h5ad_path}")
    if gt_col not in adata.obs:
        raise ValueError(f"ground-truth column {gt_col!r} is not present in {h5ad_path}")

    scored_ids = qc_table["cell_id"].astype(str).tolist()
    id_to_pos = {str(cell_id): pos for pos, cell_id in enumerate(adata.obs_names.astype(str))}
    missing_ids = [cell_id for cell_id in scored_ids if cell_id not in id_to_pos]
    if missing_ids:
        raise ValueError(f"QC output cell IDs are not present in h5ad obs_names; first missing={missing_ids[0]!r}")
    subset = adata[[id_to_pos[cell_id] for cell_id in scored_ids], :].copy()
    selected = _select_hvg(subset, max_genes=max_genes)

    table_by_id = qc_table.set_index(qc_table["cell_id"].astype(str))
    predicted_doublet = table_by_id.loc[selected.obs_names.astype(str), "predicted_doublet"].astype(bool).to_numpy()
    truth = selected.obs[gt_col].astype("string")
    valid_truth = _valid_truth_mask(truth)
    inferred_clusters = n_clusters or int(truth[valid_truth].nunique(dropna=True))
    if inferred_clusters < 2:
        raise ValueError(f"ground-truth column {gt_col!r} has fewer than 2 valid labels")

    before = _cluster_and_score_against_truth(
        selected,
        truth_column=gt_col,
        mask=valid_truth.to_numpy(),
        n_clusters=inferred_clusters,
        random_state=random_state,
    )
    after_mask = valid_truth.to_numpy() & ~predicted_doublet
    after = _cluster_and_score_against_truth(
        selected,
        truth_column=gt_col,
        mask=after_mask,
        n_clusters=inferred_clusters,
        random_state=random_state,
    )

    metrics = {
        "clustering_method": "pca_kmeans_proxy",
        "n_clusters": int(inferred_clusters),
        "n_scored_cells": int(len(qc_table)),
        "n_valid_truth_cells_before": int(before["n_cells"]),
        "n_valid_truth_cells_after": int(after["n_cells"]),
        "n_predicted_doublets": int(predicted_doublet.sum()),
        "predicted_doublet_rate": float(predicted_doublet.mean()) if len(predicted_doublet) else 0.0,
        "retention_rate_after_filter": float(after_mask.sum() / valid_truth.sum()) if int(valid_truth.sum()) else 0.0,
        "before_ari": before["ari"],
        "after_ari": after["ari"],
        "ari_shift": _metric_shift(before["ari"], after["ari"]),
        "before_nmi": before["nmi"],
        "after_nmi": after["nmi"],
        "nmi_shift": _metric_shift(before["nmi"], after["nmi"]),
        "stable_or_improved_ari": _stable_or_improved(before["ari"], after["ari"], tolerance=0.02),
    }
    audit_csv = out_dir / "qc_downstream_stability.v1.csv"
    pd.DataFrame(
        [
            {"phase": "before_filter", **before},
            {"phase": "after_scrublet_filter", **after},
        ]
    ).to_csv(audit_csv, index=False)
    warnings = [
        "bounded downstream stability contract; no doublet ground truth is available",
        "PCA+KMeans is a conservative downstream proxy and is not a direct SDD tool leaderboard output",
    ]
    result = QCDownstreamStabilityResult(
        schema_version="qc_downstream_stability_result.v1",
        tool="scrublet",
        dataset=h5ad_path.as_posix(),
        qc_result_json=qc_json.as_posix(),
        n_obs_scored=int(len(qc_table)),
        ground_truth_column=gt_col,
        output_csv=audit_csv.as_posix(),
        metrics=metrics,
        warnings=warnings,
    )
    _write_json(out_dir / "qc_downstream_stability.v1.json", result.to_dict())
    return result


def run_soupx_qc_trial(
    out_dir: Path,
    h5ad_path: Path = DEFAULT_DLPFC_H5AD,
    *,
    max_cells: int = 2500,
    max_genes: int = 4000,
    contamination_fraction: float = 0.05,
    random_state: int = 13,
) -> QCSoupXResult:
    """Run a bounded SoupX ambient-RNA adjustment route on a real h5ad dataset.

    The retained local data do not provide a validated empty-droplet ambient
    profile for SoupX. This route therefore uses SoupX with a fixed
    contamination fraction and the observed count matrix as both raw and
    filtered inputs. It is useful Agent route/schema evidence, not an ambient
    RNA benchmark claim.
    """
    import anndata as ad

    if not (0 <= contamination_fraction < 1):
        raise ValueError("contamination_fraction must be in [0, 1)")

    out_dir.mkdir(parents=True, exist_ok=True)
    adata = ad.read_h5ad(h5ad_path)
    rng = np.random.default_rng(random_state)
    if adata.n_obs > max_cells:
        obs_idx = np.sort(rng.choice(adata.n_obs, size=max_cells, replace=False))
    else:
        obs_idx = np.arange(adata.n_obs)

    # SoupX's subtraction allocator can become unstable on tiny bounded
    # subsets containing only very high-count genes. Preserve the source gene
    # order instead of selecting HVGs/high-count genes for this route.
    gene_idx = np.arange(min(max_genes, adata.n_vars))
    subset = adata[obs_idx, gene_idx].copy()
    matrix = subset.X.toarray() if hasattr(subset.X, "toarray") else np.asarray(subset.X)
    matrix = np.asarray(matrix, dtype=float)
    matrix[matrix < 0] = 0.0

    genes = [str(value) for value in subset.var_names]
    cells = [str(value) for value in subset.obs_names]
    input_csv = out_dir / "soupx_counts_cells_by_genes.csv"
    adjusted_csv_raw = out_dir / "soupx_adjusted_raw.csv"
    pd.DataFrame(matrix, index=cells, columns=genes).to_csv(input_csv)

    script = r'''
args <- commandArgs(trailingOnly = TRUE)
input_csv <- args[[1]]
output_csv <- args[[2]]
rho <- as.numeric(args[[3]])
if (!requireNamespace("SoupX", quietly = TRUE)) {
  stop("SoupX R package is not installed")
}
counts_cells <- read.csv(input_csv, row.names = 1, check.names = FALSE)
counts <- t(as.matrix(counts_cells))
storage.mode(counts) <- "numeric"
sc <- SoupX::SoupChannel(tod = counts, toc = counts, calcSoupProfile = TRUE)
sc <- SoupX::setContaminationFraction(sc, rho)
adjusted <- SoupX::adjustCounts(sc, roundToInt = FALSE, verbose = 0)
write.csv(t(as.matrix(adjusted)), output_csv)
'''
    import subprocess
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".R", delete=False, encoding="utf-8") as handle:
        handle.write(script)
        script_path = Path(handle.name)
    try:
        completed = subprocess.run(
            [
                "Rscript",
                script_path.as_posix(),
                input_csv.as_posix(),
                adjusted_csv_raw.as_posix(),
                str(float(contamination_fraction)),
            ],
            check=False,
            text=True,
            capture_output=True,
            timeout=int(__import__("os").environ.get("SPATIAL_EXPLORER_SOUPX_TIMEOUT_SECONDS", "1200")),
        )
    finally:
        try:
            script_path.unlink()
        except FileNotFoundError:
            pass
    (out_dir / "soupx_stdout.txt").write_text(completed.stdout, encoding="utf-8")
    (out_dir / "soupx_stderr.txt").write_text(completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(f"SoupX R run failed with exit={completed.returncode}: {completed.stderr[-1000:]}")
    if not adjusted_csv_raw.exists():
        raise FileNotFoundError(f"SoupX did not produce adjusted count CSV: {adjusted_csv_raw}")

    adjusted = pd.read_csv(adjusted_csv_raw, index_col=0)
    adjusted = adjusted.reindex(index=cells, columns=genes).fillna(0.0)
    adjusted_values = adjusted.to_numpy(dtype=float)
    adjusted_values[adjusted_values < 0] = 0.0

    before_totals = matrix.sum(axis=1)
    after_totals = adjusted_values.sum(axis=1)
    table = pd.DataFrame(
        {
            "cell_id": cells,
            "total_counts_before": before_totals,
            "total_counts_after": after_totals,
            "count_reduction": before_totals - after_totals,
        }
    )
    csv_path = out_dir / "qc_soupx_adjusted_counts.v1.csv"
    json_path = out_dir / "qc_soupx_adjusted_counts.v1.json"
    h5ad_out = out_dir / "soupx_adjusted.h5ad"
    table.to_csv(csv_path, index=False)

    adjusted_adata = subset.copy()
    adjusted_adata.layers["counts_before_soupx"] = subset.X.copy()
    adjusted_adata.X = adjusted_values
    adjusted_adata.layers["soupx_adjusted_counts"] = adjusted_values
    adjusted_adata.obs["soupx_total_counts_before"] = before_totals
    adjusted_adata.obs["soupx_total_counts_after"] = after_totals
    adjusted_adata.write_h5ad(h5ad_out)

    total_before = float(before_totals.sum())
    total_after = float(after_totals.sum())
    metrics = {
        "n_scored_cells": int(subset.n_obs),
        "contamination_fraction": float(contamination_fraction),
        "total_counts_before": total_before,
        "total_counts_after": total_after,
        "total_count_reduction_fraction": float((total_before - total_after) / total_before)
        if total_before > 0
        else 0.0,
        "median_total_count_reduction": float(np.median(before_totals - after_totals)),
    }
    warnings = [
        "bounded SoupX route with fixed contamination fraction; no validated ambient empty-droplet profile or ambient RNA ground truth is available",
        "uses the retained expression matrix as both tod and toc for route/schema evidence only",
    ]
    result = QCSoupXResult(
        schema_version="qc_soupx_result.v1",
        tool="soupx",
        dataset=h5ad_path.as_posix(),
        n_obs=int(subset.n_obs),
        n_vars=int(subset.n_vars),
        output_csv=csv_path.as_posix(),
        output_h5ad=h5ad_out.as_posix(),
        metrics=metrics,
        warnings=warnings,
    )
    _write_json(json_path, result.to_dict())
    return result


def run_dropletutils_qc_trial(
    out_dir: Path,
    h5ad_path: Path = DEFAULT_DLPFC_H5AD,
    *,
    max_cells: int = 2500,
    max_genes: int = 4000,
    fdr_threshold: float = 0.01,
    lower_umi: int = 100,
    random_state: int = 13,
    timeout_seconds: int = 1200,
) -> QCDropletUtilsResult:
    """Run a bounded DropletUtils emptyDrops route on a real h5ad dataset."""
    out_dir.mkdir(parents=True, exist_ok=True)
    subset, matrix = _bounded_qc_subset(
        h5ad_path,
        max_cells=max_cells,
        max_genes=max_genes,
        random_state=random_state,
        preserve_gene_prefixes=("MT-",),
    )
    input_csv = out_dir / "dropletutils_counts_cells_by_genes.csv"
    output_raw = out_dir / "dropletutils_emptydrops_raw.csv"
    _write_qc_counts_cells_by_genes(input_csv, subset, matrix)

    script = r'''
args <- commandArgs(trailingOnly = TRUE)
input_csv <- args[[1]]
output_csv <- args[[2]]
fdr_threshold <- as.numeric(args[[3]])
lower_umi <- as.numeric(args[[4]])
if (!requireNamespace("DropletUtils", quietly = TRUE)) {
  stop("DropletUtils R package is not installed")
}
counts_cells <- read.csv(input_csv, row.names = 1, check.names = FALSE)
counts <- t(as.matrix(counts_cells))
storage.mode(counts) <- "numeric"
set.seed(13)
mode <- "emptyDrops"
emptydrops_error <- NA_character_
res <- tryCatch(
  DropletUtils::emptyDrops(counts, lower = lower_umi),
  error = function(e) {
    emptydrops_error <<- conditionMessage(e)
    NULL
  }
)
if (is.null(res)) {
  mode <- "barcodeRanks_fallback"
  ranks <- DropletUtils::barcodeRanks(counts)
  rank_df <- as.data.frame(ranks)
  meta <- S4Vectors::metadata(ranks)
  barcode_fitted <- if ("fitted" %in% colnames(rank_df)) rank_df$fitted else rep(NA_real_, nrow(rank_df))
  out <- data.frame(
    cell_id = rownames(rank_df),
    total_counts = rank_df$total,
    barcode_rank = rank_df$rank,
    barcode_fitted = barcode_fitted,
    emptydrops_pvalue = NA_real_,
    emptydrops_limited = NA,
    emptydrops_fdr = NA_real_,
    emptydrops_is_cell = FALSE,
    dropletutils_mode = mode,
    barcode_knee = if (!is.null(meta$knee)) as.numeric(meta$knee) else NA_real_,
    barcode_inflection = if (!is.null(meta$inflection)) as.numeric(meta$inflection) else NA_real_,
    emptydrops_error = emptydrops_error,
    check.names = FALSE
  )
  write.csv(out, output_csv, row.names = FALSE)
  quit(status = 0)
}
out <- data.frame(
  cell_id = colnames(counts),
  total_counts = colSums(counts),
  barcode_rank = NA_real_,
  barcode_fitted = NA_real_,
  emptydrops_pvalue = res$PValue,
  emptydrops_limited = res$Limited,
  emptydrops_fdr = res$FDR,
  emptydrops_is_cell = !is.na(res$FDR) & res$FDR <= fdr_threshold,
  dropletutils_mode = mode,
  barcode_knee = NA_real_,
  barcode_inflection = NA_real_,
  emptydrops_error = NA_character_,
  check.names = FALSE
)
write.csv(out, output_csv, row.names = FALSE)
'''
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".R", delete=False, encoding="utf-8") as handle:
        handle.write(script)
        script_path = Path(handle.name)
    try:
        cmd = _qc_rscript_command(script_path, r_package="DropletUtils") + [
            input_csv.as_posix(),
            output_raw.as_posix(),
            str(float(fdr_threshold)),
            str(int(lower_umi)),
        ]
        completed = subprocess.run(
            cmd,
            env=_qc_r_env(r_package="DropletUtils"),
            check=False,
            text=True,
            capture_output=True,
            timeout=timeout_seconds,
        )
    finally:
        try:
            script_path.unlink()
        except FileNotFoundError:
            pass
    (out_dir / "dropletutils_stdout.txt").write_text(completed.stdout, encoding="utf-8")
    (out_dir / "dropletutils_stderr.txt").write_text(completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(f"DropletUtils emptyDrops run failed with exit={completed.returncode}: {completed.stderr[-1000:]}")
    if not output_raw.exists():
        raise FileNotFoundError(f"DropletUtils did not produce emptyDrops CSV: {output_raw}")

    table = pd.read_csv(output_raw)
    table["emptydrops_is_cell"] = table["emptydrops_is_cell"].astype(bool)
    csv_path = out_dir / "qc_dropletutils_emptydrops.v1.csv"
    json_path = out_dir / "qc_dropletutils_emptydrops.v1.json"
    table.to_csv(csv_path, index=False)

    fdr = pd.to_numeric(table.get("emptydrops_fdr"), errors="coerce")
    total_counts = pd.to_numeric(table.get("total_counts"), errors="coerce")
    mode = str(table.get("dropletutils_mode", pd.Series(["emptyDrops"])).dropna().iloc[0])
    barcode_knee = _numeric_series(table.get("barcode_knee"))
    barcode_inflection = _numeric_series(table.get("barcode_inflection"))
    metrics = {
        "mode": mode,
        "n_scored_barcodes": int(len(table)),
        "n_called_cells": int(table["emptydrops_is_cell"].sum()),
        "called_cell_rate": float(table["emptydrops_is_cell"].mean()) if len(table) else 0.0,
        "median_total_counts": float(total_counts.median()) if len(total_counts) else 0.0,
        "median_emptydrops_fdr": float(fdr.dropna().median()) if int(fdr.notna().sum()) else None,
        "fdr_threshold": float(fdr_threshold),
        "lower_umi": int(lower_umi),
        "barcode_knee": float(barcode_knee.dropna().iloc[0]) if int(barcode_knee.notna().sum()) else None,
        "barcode_inflection": float(barcode_inflection.dropna().iloc[0])
        if int(barcode_inflection.notna().sum())
        else None,
    }
    warnings = [
        "bounded DropletUtils emptyDrops route; no empty-droplet ground truth is available",
        "input h5ad contains called spots/cells, so this is route/schema evidence rather than a droplet-calling leaderboard claim",
    ]
    if mode == "barcodeRanks_fallback":
        warnings.append(
            "DropletUtils emptyDrops could not estimate an ambient profile on this filtered called-spot h5ad; "
            "retained evidence uses DropletUtils::barcodeRanks fallback with no called-cell FDR labels"
        )
    result = QCDropletUtilsResult(
        schema_version="qc_dropletutils_result.v1",
        tool="dropletutils",
        dataset=h5ad_path.as_posix(),
        n_obs=int(subset.n_obs),
        n_vars=int(subset.n_vars),
        output_csv=csv_path.as_posix(),
        metrics=metrics,
        warnings=warnings,
    )
    _write_json(json_path, result.to_dict())
    return result


def run_scdblfinder_qc_trial(
    out_dir: Path,
    h5ad_path: Path = DEFAULT_DLPFC_H5AD,
    *,
    max_cells: int = 2500,
    max_genes: int = 4000,
    random_state: int = 13,
    timeout_seconds: int = 1200,
) -> QCScDblFinderResult:
    """Run a bounded scDblFinder doublet-detection route on a real h5ad dataset."""
    out_dir.mkdir(parents=True, exist_ok=True)
    subset, matrix = _bounded_qc_subset(
        h5ad_path,
        max_cells=max_cells,
        max_genes=max_genes,
        random_state=random_state,
    )
    input_csv = out_dir / "scdblfinder_counts_cells_by_genes.csv"
    output_raw = out_dir / "scdblfinder_doublets_raw.csv"
    _write_qc_counts_cells_by_genes(input_csv, subset, matrix)

    script = r'''
args <- commandArgs(trailingOnly = TRUE)
input_csv <- args[[1]]
output_csv <- args[[2]]
seed <- as.integer(args[[3]])
if (!requireNamespace("SingleCellExperiment", quietly = TRUE)) {
  stop("SingleCellExperiment R package is not installed")
}
if (!requireNamespace("scDblFinder", quietly = TRUE)) {
  stop("scDblFinder R package is not installed")
}
counts_cells <- read.csv(input_csv, row.names = 1, check.names = FALSE)
counts <- t(as.matrix(counts_cells))
storage.mode(counts) <- "numeric"
set.seed(seed)
sce <- SingleCellExperiment::SingleCellExperiment(list(counts = counts))
sce <- scDblFinder::scDblFinder(sce, clusters = FALSE, verbose = FALSE)
cd <- as.data.frame(SummarizedExperiment::colData(sce))
out <- data.frame(
  cell_id = colnames(counts),
  doublet_score = cd$scDblFinder.score,
  predicted_doublet = as.character(cd$scDblFinder.class) == "doublet",
  scdblfinder_class = as.character(cd$scDblFinder.class),
  check.names = FALSE
)
write.csv(out, output_csv, row.names = FALSE)
'''
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".R", delete=False, encoding="utf-8") as handle:
        handle.write(script)
        script_path = Path(handle.name)
    try:
        cmd = _qc_rscript_command(script_path, r_package="scDblFinder") + [
            input_csv.as_posix(),
            output_raw.as_posix(),
            str(int(random_state)),
        ]
        completed = subprocess.run(
            cmd,
            env=_qc_r_env(r_package="scDblFinder"),
            check=False,
            text=True,
            capture_output=True,
            timeout=timeout_seconds,
        )
    finally:
        try:
            script_path.unlink()
        except FileNotFoundError:
            pass
    (out_dir / "scdblfinder_stdout.txt").write_text(completed.stdout, encoding="utf-8")
    (out_dir / "scdblfinder_stderr.txt").write_text(completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(f"scDblFinder run failed with exit={completed.returncode}: {completed.stderr[-1000:]}")
    if not output_raw.exists():
        raise FileNotFoundError(f"scDblFinder did not produce doublet CSV: {output_raw}")

    table = pd.read_csv(output_raw)
    table["doublet_score"] = pd.to_numeric(table["doublet_score"], errors="coerce")
    table["predicted_doublet"] = table["predicted_doublet"].astype(bool)
    csv_path = out_dir / "qc_scdblfinder_doublets.v1.csv"
    json_path = out_dir / "qc_scdblfinder_doublets.v1.json"
    table.to_csv(csv_path, index=False)

    metrics = {
        "n_scored_cells": int(len(table)),
        "n_predicted_doublets": int(table["predicted_doublet"].sum()),
        "predicted_doublet_rate": float(table["predicted_doublet"].mean()) if len(table) else 0.0,
        "median_doublet_score": float(table["doublet_score"].median()) if len(table) else None,
        "max_doublet_score": float(table["doublet_score"].max()) if len(table) else None,
    }
    warnings = ["bounded scDblFinder route; no doublet ground truth is available for this dataset"]
    result = QCScDblFinderResult(
        schema_version="qc_scdblfinder_result.v1",
        tool="scdblfinder",
        dataset=h5ad_path.as_posix(),
        n_obs=int(subset.n_obs),
        n_vars=int(subset.n_vars),
        output_csv=csv_path.as_posix(),
        metrics=metrics,
        warnings=warnings,
    )
    _write_json(json_path, result.to_dict())
    return result


def run_singlecelltk_qc_trial(
    out_dir: Path,
    h5ad_path: Path = DEFAULT_DLPFC_H5AD,
    *,
    max_cells: int = 2500,
    max_genes: int = 4000,
    random_state: int = 13,
    timeout_seconds: int = 1200,
) -> QCSingleCellTKResult:
    """Run a bounded singleCellTK per-cell QC route on a real h5ad dataset."""
    out_dir.mkdir(parents=True, exist_ok=True)
    subset, matrix = _bounded_qc_subset(
        h5ad_path,
        max_cells=max_cells,
        max_genes=max_genes,
        random_state=random_state,
    )
    input_csv = out_dir / "singlecelltk_counts_cells_by_genes.csv"
    output_raw = out_dir / "singlecelltk_per_cell_qc_raw.csv"
    _write_qc_counts_cells_by_genes(input_csv, subset, matrix)

    script = r'''
args <- commandArgs(trailingOnly = TRUE)
input_csv <- args[[1]]
output_csv <- args[[2]]
if (!requireNamespace("singleCellTK", quietly = TRUE)) {
  stop("singleCellTK R package is not installed")
}
if (!requireNamespace("SingleCellExperiment", quietly = TRUE)) {
  stop("SingleCellExperiment R package is not installed")
}
if (!requireNamespace("SummarizedExperiment", quietly = TRUE)) {
  stop("SummarizedExperiment R package is not installed")
}
counts_cells <- read.csv(input_csv, row.names = 1, check.names = FALSE)
counts <- t(as.matrix(counts_cells))
storage.mode(counts) <- "numeric"
sce <- SingleCellExperiment::SingleCellExperiment(list(counts = counts))
mito_id <- grep("^MT-", rownames(sce), value = TRUE, ignore.case = TRUE)
if (length(mito_id) > 0) {
  sce <- singleCellTK::runPerCellQC(sce, mitoID = mito_id)
} else {
  sce <- singleCellTK::runPerCellQC(sce, mitoRef = NULL, mitoIDType = NULL, mitoPrefix = "__NO_MITO_PREFIX_MATCH__")
}
cd <- as.data.frame(SummarizedExperiment::colData(sce))
out <- data.frame(cell_id = colnames(counts), cd, check.names = FALSE)
write.csv(out, output_csv, row.names = FALSE)
'''
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".R", delete=False, encoding="utf-8") as handle:
        handle.write(script)
        script_path = Path(handle.name)
    try:
        cmd = _qc_rscript_command(script_path, r_package="singleCellTK") + [
            input_csv.as_posix(),
            output_raw.as_posix(),
        ]
        completed = subprocess.run(
            cmd,
            env=_qc_r_env(r_package="singleCellTK"),
            check=False,
            text=True,
            capture_output=True,
            timeout=timeout_seconds,
        )
    finally:
        try:
            script_path.unlink()
        except FileNotFoundError:
            pass
    (out_dir / "singlecelltk_stdout.txt").write_text(completed.stdout, encoding="utf-8")
    (out_dir / "singlecelltk_stderr.txt").write_text(completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(f"singleCellTK runPerCellQC failed with exit={completed.returncode}: {completed.stderr[-1000:]}")
    if not output_raw.exists():
        raise FileNotFoundError(f"singleCellTK did not produce per-cell QC CSV: {output_raw}")

    table = pd.read_csv(output_raw)
    if "cell_id" not in table.columns:
        table.insert(0, "cell_id", subset.obs_names.astype(str))
    total_counts = _first_numeric_column(table, ("sum", "total", "total_counts", "total_counts_endogenous"))
    detected_genes = _first_numeric_column(table, ("detected", "detected_genes", "subsets_feature_control_detected"))
    if total_counts is None:
        total_counts = pd.Series(np.asarray(matrix.sum(axis=1)).ravel(), index=table.index, dtype=float)
    if detected_genes is None:
        detected_genes = pd.Series(np.asarray((matrix > 0).sum(axis=1)).ravel(), index=table.index, dtype=float)
    table["singlecelltk_total_counts"] = pd.to_numeric(total_counts, errors="coerce")
    table["singlecelltk_detected_genes"] = pd.to_numeric(detected_genes, errors="coerce")

    csv_path = out_dir / "qc_singlecelltk_per_cell_qc.v1.csv"
    json_path = out_dir / "qc_singlecelltk_per_cell_qc.v1.json"
    table.to_csv(csv_path, index=False)

    metrics = {
        "n_scored_cells": int(len(table)),
        "median_total_counts": float(table["singlecelltk_total_counts"].median()) if len(table) else 0.0,
        "median_detected_genes": float(table["singlecelltk_detected_genes"].median()) if len(table) else 0.0,
        "min_total_counts": float(table["singlecelltk_total_counts"].min()) if len(table) else 0.0,
        "max_total_counts": float(table["singlecelltk_total_counts"].max()) if len(table) else 0.0,
    }
    warnings = [
        "bounded singleCellTK runPerCellQC route; no QC ground truth is available for this dataset",
        "per-cell QC metrics are route/schema evidence rather than a paper leaderboard claim",
    ]
    result = QCSingleCellTKResult(
        schema_version="qc_singlecelltk_result.v1",
        tool="singlecelltk",
        dataset=h5ad_path.as_posix(),
        n_obs=int(subset.n_obs),
        n_vars=int(subset.n_vars),
        output_csv=csv_path.as_posix(),
        metrics=metrics,
        warnings=warnings,
    )
    _write_json(json_path, result.to_dict())
    return result


def _first_numeric_column(table: pd.DataFrame, candidates: tuple[str, ...]) -> pd.Series | None:
    normalized = {str(column).lower(): column for column in table.columns}
    for candidate in candidates:
        column = normalized.get(candidate.lower())
        if column is not None:
            return pd.to_numeric(table[column], errors="coerce")
    return None


def _read_cellbender_metrics_csv(path: Path) -> dict[str, Any]:
    metrics: dict[str, Any] = {}
    table = pd.read_csv(path, header=None, names=["metric", "value"])
    for row in table.itertuples(index=False):
        key = str(row.metric)
        raw_value = row.value
        try:
            if pd.isna(raw_value):
                value: Any = None
            else:
                numeric = float(raw_value)
                value = int(numeric) if numeric.is_integer() else numeric
        except (TypeError, ValueError):
            value = str(raw_value)
        metrics[key] = value
    return metrics


def _infer_ground_truth_column(adata: Any) -> str | None:
    candidates = (
        "ground_truth_layer",
        "ground_truth_region",
        "ground_truth_cell_type",
        "Region",
        "region",
        "annotation",
        "label",
        "celltype",
        "original_clusters",
    )
    for column in candidates:
        if column in adata.obs and int(_valid_truth_mask(adata.obs[column].astype("string")).sum()) >= 2:
            return column
    return None


def _select_hvg(adata: Any, max_genes: int) -> Any:
    selected = adata.copy()
    x = selected.X.toarray() if hasattr(selected.X, "toarray") else np.asarray(selected.X)
    expressed = np.asarray(x.sum(axis=0)).ravel() > 0
    if expressed.sum() < len(expressed):
        selected = selected[:, expressed].copy()
        x = selected.X.toarray() if hasattr(selected.X, "toarray") else np.asarray(selected.X)
    if selected.n_vars <= max_genes:
        return selected
    variances = np.asarray(x.var(axis=0)).ravel()
    keep = np.sort(np.argsort(variances)[::-1][:max_genes])
    return selected[:, keep].copy()


def _valid_truth_mask(series: pd.Series) -> pd.Series:
    normalized = series.astype("string").str.strip().str.lower()
    invalid = {"", "nan", "na", "n/a", "none", "null", "unlabeled", "unassigned", "unknown"}
    return series.notna() & ~normalized.isin(invalid)


def _cluster_and_score_against_truth(
    adata: Any,
    *,
    truth_column: str,
    mask: np.ndarray,
    n_clusters: int,
    random_state: int,
) -> dict[str, Any]:
    from sklearn.cluster import KMeans
    from sklearn.decomposition import PCA
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score
    from sklearn.preprocessing import StandardScaler

    indices = np.flatnonzero(mask)
    if len(indices) < max(4, n_clusters):
        return {"n_cells": int(len(indices)), "ari": None, "nmi": None, "warning": "too_few_cells_after_filter"}
    subset = adata[indices, :].copy()
    x = subset.X.toarray() if hasattr(subset.X, "toarray") else np.asarray(subset.X)
    x = np.asarray(x, dtype=float)
    if x.ndim != 2 or x.shape[0] < 2 or x.shape[1] < 2:
        return {"n_cells": int(x.shape[0] if x.ndim else 0), "ari": None, "nmi": None, "warning": "invalid_matrix"}
    totals = x.sum(axis=1, keepdims=True)
    totals[totals <= 0] = 1.0
    x = np.log1p((x / totals) * 1e4)
    x = StandardScaler(with_mean=True, with_std=True).fit_transform(x)
    n_components = max(2, min(30, x.shape[0] - 1, x.shape[1] - 1))
    embedding = PCA(n_components=n_components, random_state=random_state).fit_transform(x)
    labels = KMeans(n_clusters=n_clusters, n_init=20, random_state=random_state).fit_predict(embedding)
    truth = subset.obs[truth_column].astype(str).to_numpy()
    return {
        "n_cells": int(len(indices)),
        "ari": float(adjusted_rand_score(truth, labels)),
        "nmi": float(normalized_mutual_info_score(truth, labels)),
        "warning": "",
    }


def _metric_shift(before: float | None, after: float | None) -> float | None:
    if before is None or after is None:
        return None
    return float(after - before)


def _stable_or_improved(before: float | None, after: float | None, *, tolerance: float) -> bool | None:
    if before is None or after is None:
        return None
    return bool(after >= before - tolerance)
