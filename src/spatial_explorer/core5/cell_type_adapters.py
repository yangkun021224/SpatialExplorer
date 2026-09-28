"""Cell type annotation adapter registry."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from spatial_explorer.resources import tool_source


CELL_TYPE_RESULT_SCHEMA_VERSION = "cell_type_annotation_result.v1"
CellTypeAdapter = Callable[[Path, Path, Path, str, int, int], dict[str, Any]]
REPO_ROOT = Path(__file__).resolve().parents[3]


def _write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _select_hvg(adata: Any, max_genes: int) -> Any:
    import numpy as np

    selected = adata.copy()
    x = selected.X.toarray() if hasattr(selected.X, "toarray") else np.asarray(selected.X)
    expressed = x.sum(axis=0) > 0
    if expressed.sum() < len(expressed):
        selected = selected[:, expressed].copy()
        x = selected.X.toarray() if hasattr(selected.X, "toarray") else np.asarray(selected.X)
    if selected.n_vars <= max_genes:
        return selected
    variances = np.asarray(x.var(axis=0)).ravel()
    keep = np.sort(np.argsort(variances)[::-1][:max_genes])
    return selected[:, keep].copy()


def _looks_like_raw_counts(adata: Any) -> bool:
    import numpy as np

    x = adata.X
    sample = x.data if hasattr(x, "data") else np.asarray(x).ravel()
    sample = np.asarray(sample)
    if sample.size == 0:
        return True
    sample = sample[: min(10000, sample.size)]
    if not np.isfinite(sample).all() or (sample < 0).any():
        return False
    return bool(np.all(np.abs(sample - np.round(sample)) < 1e-6))


def _needs_log1p_normalization(adata: Any) -> bool:
    import numpy as np

    if "log1p" in getattr(adata, "uns", {}):
        return False
    x = adata.X
    sample = x.data if hasattr(x, "data") else np.asarray(x).ravel()
    sample = np.asarray(sample)
    if sample.size == 0:
        return False
    sample = sample[: min(10000, sample.size)]
    if not np.isfinite(sample).all():
        return True
    return bool(float(sample.max()) > 50 or _looks_like_raw_counts(adata))


def _normalize_for_celltypist(adata: Any) -> Any:
    import scanpy as sc

    normalized = adata.copy()
    if _needs_log1p_normalization(normalized):
        sc.pp.normalize_total(normalized, target_sum=1e4)
        sc.pp.log1p(normalized)
    return normalized


def _normalize_for_singler(adata: Any) -> Any:
    import scanpy as sc

    normalized = adata.copy()
    if _needs_log1p_normalization(normalized):
        sc.pp.normalize_total(normalized, target_sum=1e4)
        sc.pp.log1p(normalized)
    return normalized


def _normalize_for_scanpy_ingest(adata: Any) -> Any:
    import scanpy as sc

    normalized = adata.copy()
    if _needs_log1p_normalization(normalized):
        sc.pp.normalize_total(normalized, target_sum=1e4)
        sc.pp.log1p(normalized)
    return normalized


def _adata_to_expression_csv(adata: Any, path: Path) -> Path:
    import numpy as np

    x = adata.X.toarray() if hasattr(adata.X, "toarray") else np.asarray(adata.X)
    frame = pd.DataFrame(x.T, index=adata.var_names.astype(str), columns=adata.obs_names.astype(str))
    frame.index.name = "gene"
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path)
    return path


def _write_spatial_coords_csv(adata: Any, path: Path) -> Path:
    import numpy as np

    if "spatial" in adata.obsm and adata.obsm["spatial"].shape[1] >= 2:
        coords = np.asarray(adata.obsm["spatial"])[:, :2]
    elif {"center_x", "center_y"}.issubset(set(adata.obs.columns)):
        coords = adata.obs[["center_x", "center_y"]].to_numpy()
    else:
        coords = np.column_stack([np.arange(adata.n_obs), np.zeros(adata.n_obs)])
    frame = pd.DataFrame(
        {
            "cell_id": adata.obs_names.astype(str),
            "x": coords[:, 0],
            "y": coords[:, 1],
        }
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    return path


def _stamapper_python() -> Path:
    return Path(os.environ.get("SPATIAL_EXPLORER_STAMAPPER_PYTHON", REPO_ROOT / ".venvs/stamapper/bin/python"))


def _stamapper_source_root() -> Path:
    return Path(
        os.environ.get(
            "SPATIAL_EXPLORER_STAMAPPER_SOURCE",
            tool_source("Cell_Type_Annotation/STAMapper-main/STAMapper-main"),
        )
    )


def _sctype_source_root() -> Path:
    return Path(
        os.environ.get(
            "SPATIAL_EXPLORER_SCTYPE_SOURCE",
            tool_source("Cell_Type_Annotation/sc-type-master/sc-type-master"),
        )
    )


def _sctype_tissue_type() -> str:
    return os.environ.get("SPATIAL_EXPLORER_SCTYPE_TISSUE_TYPE", "Brain").strip() or "Brain"


def _spatialanno_source_root() -> Path:
    return Path(
        os.environ.get(
            "SPATIAL_EXPLORER_SPATIALANNO_SOURCE",
            tool_source("Cell_Type_Annotation/SpatialAnno-main/SpatialAnno-main"),
        )
    )


def _derive_reference_marker_dict(
    reference: Any,
    label_column: str,
    *,
    max_markers_per_type: int,
    min_cells_per_type: int,
) -> dict[str, list[str]]:
    import numpy as np

    labels = reference.obs[label_column].astype(str)
    x = reference.X.toarray() if hasattr(reference.X, "toarray") else np.asarray(reference.X)
    x = np.asarray(x, dtype=float)
    x[~np.isfinite(x)] = 0
    markers: dict[str, list[str]] = {}
    for label in sorted(labels.unique()):
        in_type = labels.to_numpy() == label
        if int(in_type.sum()) < min_cells_per_type:
            continue
        type_mean = np.asarray(x[in_type].mean(axis=0)).ravel()
        if int((~in_type).sum()) > 0:
            other_mean = np.asarray(x[~in_type].mean(axis=0)).ravel()
        else:
            other_mean = np.zeros_like(type_mean)
        score = type_mean - other_mean
        positive = np.flatnonzero(score > 0)
        ranked = positive[np.argsort(score[positive])[::-1]] if positive.size else np.argsort(score)[::-1]
        genes = [str(reference.var_names[int(idx)]) for idx in ranked[:max_markers_per_type]]
        if genes:
            markers[str(label)] = genes
    return markers


def _write_adjacency_csv(adata: Any, path: Path, *, k: int) -> Path:
    import numpy as np

    if "spatial" in adata.obsm and adata.obsm["spatial"].shape[1] >= 2:
        coords = np.asarray(adata.obsm["spatial"])[:, :2]
    elif {"center_x", "center_y"}.issubset(set(adata.obs.columns)):
        coords = adata.obs[["center_x", "center_y"]].to_numpy()
    else:
        coords = np.column_stack([np.arange(adata.n_obs), np.zeros(adata.n_obs)])
    coords = np.asarray(coords, dtype=float)
    coords[~np.isfinite(coords)] = 0
    n_obs = int(adata.n_obs)
    adj = np.zeros((n_obs, n_obs), dtype=int)
    if n_obs > 1:
        k_eff = max(1, min(int(k), n_obs - 1))
        diff = coords[:, None, :] - coords[None, :, :]
        dist = np.sqrt(np.sum(diff * diff, axis=2))
        np.fill_diagonal(dist, np.inf)
        for idx in range(n_obs):
            nbrs = np.argsort(dist[idx])[:k_eff]
            adj[idx, nbrs] = 1
        adj = np.maximum(adj, adj.T)
        np.fill_diagonal(adj, 0)
    frame = pd.DataFrame(adj, index=adata.obs_names.astype(str), columns=adata.obs_names.astype(str))
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path)
    return path


def _filter_spatialanno_expression_genes(
    spatial: Any,
    markers: dict[str, list[str]],
    *,
    min_non_marker_variance: float,
) -> Any:
    """Keep marker genes and non-degenerate non-marker genes for SpatialAnno."""
    import numpy as np

    marker_genes = {
        str(gene)
        for genes in markers.values()
        for gene in genes
    }
    x = spatial.X.toarray() if hasattr(spatial.X, "toarray") else np.asarray(spatial.X)
    x = np.asarray(x, dtype=float)
    sums = np.asarray(x.sum(axis=0)).ravel()
    variances = np.asarray(x.var(axis=0)).ravel()
    keep_indices = []
    for idx, gene in enumerate(spatial.var_names.astype(str)):
        if gene in marker_genes and float(sums[idx]) > 0:
            keep_indices.append(idx)
        elif gene not in marker_genes and float(variances[idx]) > float(min_non_marker_variance):
            keep_indices.append(idx)
    if not keep_indices:
        raise ValueError("SpatialAnno expression filtering removed all genes")
    return spatial[:, keep_indices].copy()


def _filter_marker_dict_to_genes(
    markers: dict[str, list[str]],
    genes: Any,
) -> dict[str, list[str]]:
    gene_set = {str(gene) for gene in genes}
    filtered = {
        label: [gene for gene in genes_for_label if str(gene) in gene_set]
        for label, genes_for_label in markers.items()
    }
    return {label: genes_for_label for label, genes_for_label in filtered.items() if genes_for_label}


# Runs inside the STAMapper venv (anndata 0.11.4). The analysis env's anndata 0.12 writes a None in .uns as
# encoding 'null', which 0.11 has no reader for, so one None anywhere in .uns failed the whole read: on the
# 2026-09-28 seqfish_plus_deconv run, uns['pca']['params']['mask_var'] (written by a PCA fallback) failed all
# five members. STAMapper uses X, obs and var only; a file that reads normally is unaffected.
_STAMAPPER_READ_SPATIAL = r'''
def read_spatial_h5ad(path):
    try:
        return sc.read_h5ad(path)
    except Exception as exc:
        import anndata as ad
        import h5py
        try:
            from anndata.io import read_elem
        except ImportError:
            from anndata.experimental import read_elem
        with h5py.File(path, "r") as f:
            x, obs, var = (read_elem(f[k]) for k in ("X", "obs", "var"))
            obsm = {k: read_elem(f["obsm"][k]) for k in f["obsm"]} if "obsm" in f else {}
        print(f"[stamapper] read {path} without .uns ({type(exc).__name__}: {str(exc)[:300]})", file=sys.stderr)
        return ad.AnnData(X=x, obs=obs, var=var, obsm=obsm)
'''


def _build_stamapper_runner() -> str:
    return r'''
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import scanpy as sc


def dense_matrix(x):
    return x.toarray() if hasattr(x, "toarray") else np.asarray(x)

''' + _STAMAPPER_READ_SPATIAL + r'''

def select_reference_variable_genes(reference, max_genes):
    if reference.n_vars <= max_genes:
        return reference
    x = dense_matrix(reference.X)
    expressed = np.asarray(x.sum(axis=0)).ravel() > 0
    if expressed.sum() < len(expressed):
        reference = reference[:, expressed].copy()
        x = dense_matrix(reference.X)
    if reference.n_vars <= max_genes:
        return reference
    variances = np.asarray(x.var(axis=0)).ravel()
    keep = np.sort(np.argsort(variances)[::-1][:max_genes])
    return reference[:, keep].copy()


payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
source_root = Path(payload["source_root"]).resolve()
sys.path.insert(0, str(source_root))
from STAMapper import pipeline  # noqa: E402

reference = sc.read_h5ad(payload["reference_h5ad"])
spatial = read_spatial_h5ad(payload["spatial_h5ad"])
label_column = payload["label_column"]
if label_column not in reference.obs:
    raise ValueError(f"reference h5ad missing label column: {label_column}")
reference = reference[reference.obs[label_column].notna()].copy()
if reference.n_obs == 0:
    raise ValueError("reference h5ad has no labeled cells after filtering")

common_genes = reference.var_names.intersection(spatial.var_names)
if len(common_genes) == 0:
    raise ValueError("reference and spatial h5ad have no overlapping genes")
reference = reference[:, common_genes].copy()
spatial = spatial[:, common_genes].copy()
reference = select_reference_variable_genes(reference, int(payload["max_genes"]))
spatial = spatial[:, reference.var_names].copy()

rng = np.random.default_rng(int(payload.get("subsample_seed", 13)))
max_reference_cells = int(payload["max_reference_cells"])
if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
    keep = np.sort(rng.choice(reference.n_obs, size=max_reference_cells, replace=False))
    reference = reference[keep, :].copy()
max_spatial_cells = int(payload["max_spatial_cells"])
if max_spatial_cells > 0 and spatial.n_obs > max_spatial_cells:
    keep = np.sort(rng.choice(spatial.n_obs, size=max_spatial_cells, replace=False))
    spatial = spatial[keep, :].copy()

reference.obs[label_column] = reference.obs[label_column].astype(str)
work_dir = Path(payload["work_dir"]).resolve()
if work_dir.exists():
    shutil.rmtree(work_dir)
work_dir.mkdir(parents=True, exist_ok=True)
os.chdir(work_dir)

dsnames = ("reference", "spatial")
pipeline.training(
    adatas=[reference, spatial],
    dsnames=dsnames,
    key_classes=[label_column, None],
    num=1,
    n_epochs=int(payload["epochs"]),
    n_pass=int(payload["n_pass"]),
    batch_size=int(payload["batch_size"]),
)
obs_csv = Path("_temp") / f"{dsnames}" / "0" / "obs.csv"
obs = pd.read_csv(obs_csv, index_col=0)
pred = obs[obs["dataset"].astype(str).eq("spatial")].copy()
if pred.empty:
    raise ValueError("STAMapper obs.csv did not contain spatial predictions")
if "original_name" in pred.columns:
    cell_ids = pred["original_name"].astype(str).to_numpy()
else:
    cell_ids = pred.index.astype(str).to_numpy()
table = pd.DataFrame(
    {
        "cell_id": cell_ids,
        "predicted_celltype": pred["predicted"].astype(str).to_numpy(),
    }
)
output_csv = Path(payload["output_csv"]).resolve()
output_csv.parent.mkdir(parents=True, exist_ok=True)
table.to_csv(output_csv, index=False)
result = {
    "schema_version": "cell_type_annotation_result.v1",
    "tool": "stamapper",
    "reference_h5ad": payload["reference_h5ad"],
    "spatial_h5ad": payload["spatial_h5ad"],
    "label_column": label_column,
    "n_cells_predicted": int(len(table)),
    "n_genes_used": int(reference.n_vars),
    "output_csv": output_csv.as_posix(),
    "warnings": payload["warnings"],
}
Path(payload["result_json"]).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
'''


def consensus_vote(members: list[pd.DataFrame]) -> pd.DataFrame:
    """Per-cell_id majority-vote consensus across STAMapper member predictions (ct_consensus).

    Each member is a DataFrame with columns ``cell_id`` and ``predicted_celltype``. Returns a DataFrame
    with ``cell_id``, ``predicted_celltype`` (the consensus label), ``agreement`` (fraction of present
    voters choosing the consensus label) and ``n_votes`` (number of present voters). This is a CONSENSUS,
    not best-of-N: the winner is the per-cell modal label, never a member chosen for its accuracy, and GT
    is never involved. Tie-break is deterministic: highest count -> globally most frequent label ->
    lexically smallest label.
    """
    from collections import Counter

    global_freq: Counter[str] = Counter()
    votes_by_cell: dict[str, list[str]] = {}
    order: list[str] = []  # first-seen cell order -> stable output
    for member in members:
        cids = member["cell_id"].astype(str).tolist()
        labels = member["predicted_celltype"].astype(str).tolist()
        for cid, lbl in zip(cids, labels):
            global_freq[lbl] += 1
            if cid not in votes_by_cell:
                votes_by_cell[cid] = []
                order.append(cid)
            votes_by_cell[cid].append(lbl)

    rows = []
    for cid in order:
        votes = votes_by_cell[cid]
        counts = Counter(votes)
        max_count = max(counts.values())
        candidates = [lbl for lbl, c in counts.items() if c == max_count]
        winner = min(candidates, key=lambda lbl: (-global_freq[lbl], lbl))
        n_votes = len(votes)
        rows.append(
            {
                "cell_id": cid,
                "predicted_celltype": winner,
                "agreement": max_count / n_votes,
                "n_votes": n_votes,
            }
        )
    return pd.DataFrame(rows, columns=["cell_id", "predicted_celltype", "agreement", "n_votes"])


def _run_one_stamapper_member(
    member_dir: Path,
    *,
    reference_h5ad: Path,
    spatial_h5ad: Path,
    label_column: str,
    python_bin: Path,
    source_root: Path,
    max_genes: int,
    max_reference_cells: int,
    max_spatial_cells: int,
    epochs: int,
    n_pass: int,
    batch_size: int,
    subsample_seed: int,
    warnings: list[str],
) -> dict[str, Any]:
    """Run a single STAMapper subprocess into ``member_dir`` and return its normalized result dict."""
    member_dir.mkdir(parents=True, exist_ok=True)
    runner_path = member_dir / "stamapper_runner.py"
    input_json = member_dir / "stamapper_input.json"
    result_json = member_dir / "stamapper_subprocess_result.json"
    output_csv = member_dir / "stamapper_predictions.csv"
    work_dir = member_dir / "stamapper_work"
    runner_path.write_text(_build_stamapper_runner(), encoding="utf-8")
    input_json.write_text(
        json.dumps(
            {
                "reference_h5ad": reference_h5ad.resolve().as_posix(),
                "spatial_h5ad": spatial_h5ad.resolve().as_posix(),
                "label_column": label_column,
                "max_genes": max_genes,
                "max_reference_cells": max_reference_cells,
                "max_spatial_cells": max_spatial_cells,
                "epochs": epochs,
                "n_pass": n_pass,
                "batch_size": batch_size,
                "subsample_seed": subsample_seed,
                "source_root": source_root.resolve().as_posix(),
                "work_dir": work_dir.resolve().as_posix(),
                "output_csv": output_csv.resolve().as_posix(),
                "result_json": result_json.resolve().as_posix(),
                "warnings": warnings,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    completed = subprocess.run(
        [python_bin.as_posix(), runner_path.as_posix(), input_json.as_posix()],
        cwd=REPO_ROOT.as_posix(),
        text=True,
        capture_output=True,
        timeout=int(os.environ.get("SPATIAL_EXPLORER_STAMAPPER_TIMEOUT_SECONDS", "3600")),
        check=False,
    )
    (member_dir / "stamapper_stdout.txt").write_text(completed.stdout, encoding="utf-8")
    (member_dir / "stamapper_stderr.txt").write_text(completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(f"STAMapper subprocess failed: {completed.stderr[-1000:]}")
    result = json.loads(result_json.read_text(encoding="utf-8"))
    if result.get("schema_version") != CELL_TYPE_RESULT_SCHEMA_VERSION:
        raise ValueError("STAMapper adapter returned invalid schema_version")
    if result.get("tool") != "stamapper":
        raise ValueError("STAMapper adapter returned mismatched tool id")
    if not Path(result["output_csv"]).exists():
        raise ValueError("STAMapper adapter output_csv does not exist")
    return result


def run_stamapper_adapter(
    reference_h5ad: Path,
    spatial_h5ad: Path,
    out_dir: Path,
    label_column: str = "celltype",
    max_genes: int = 500,
    max_reference_cells: int = 5000,
) -> dict[str, Any]:
    """Run STAMapper through its isolated Python environment and normalize predictions.

    STAMapper training is unseeded -> high run-to-run variance. By default
    (``SPATIAL_EXPLORER_STAMAPPER_N_SEEDS``=5) this runs N independent members and deploys their per-cell
    majority-vote CONSENSUS (ct_consensus optimization): variance reduction that is uniform across
    datasets, GT-free, and never best-of-N. ``N=1`` reproduces the single-run behavior exactly.
    """
    python_bin = _stamapper_python()
    source_root = _stamapper_source_root()
    if not python_bin.exists():
        raise FileNotFoundError(f"STAMapper Python environment not found: {python_bin}")
    if not source_root.exists():
        raise FileNotFoundError(f"STAMapper source root not found: {source_root}")

    out_dir.mkdir(parents=True, exist_ok=True)
    max_spatial_cells = int(os.environ.get("SPATIAL_EXPLORER_STAMAPPER_MAX_SPATIAL_CELLS", "2000"))
    epochs = int(os.environ.get("SPATIAL_EXPLORER_STAMAPPER_EPOCHS", "20"))
    n_pass = int(os.environ.get("SPATIAL_EXPLORER_STAMAPPER_N_PASS", str(max(1, min(5, epochs - 1)))))
    batch_size = int(os.environ.get("SPATIAL_EXPLORER_STAMAPPER_BATCH_SIZE", "8192"))
    # Phase 21: the reference subsample (5000) + gene cap (500) defaults UNDER-represent minority
    # classes on many-class panels, making STAMapper mode-collapse to the majority (hypothalamic
    # 12-class: Excitatory -> all predicted Inhibitory, acc 0.48). Make both env-overridable so a
    # full-reference run can learn the minority classes.
    max_reference_cells = int(os.environ.get("SPATIAL_EXPLORER_STAMAPPER_MAX_REFERENCE_CELLS", str(max_reference_cells)))
    max_genes = int(os.environ.get("SPATIAL_EXPLORER_STAMAPPER_MAX_GENES", str(max_genes)))
    n_seeds = max(1, int(os.environ.get("SPATIAL_EXPLORER_STAMAPPER_N_SEEDS", "5")))
    base_seed = 13
    warnings = [
        f"bounded STAMapper adapter: epochs={epochs}, max_reference_cells={max_reference_cells}, "
        f"max_spatial_cells={max_spatial_cells}, max_genes={max_genes}"
    ]
    member_kwargs: dict[str, Any] = dict(
        reference_h5ad=reference_h5ad,
        spatial_h5ad=spatial_h5ad,
        label_column=label_column,
        python_bin=python_bin,
        source_root=source_root,
        max_genes=max_genes,
        max_reference_cells=max_reference_cells,
        max_spatial_cells=max_spatial_cells,
        epochs=epochs,
        n_pass=n_pass,
        batch_size=batch_size,
        warnings=warnings,
    )

    # N=1 -> single subprocess straight into out_dir (behaviorally identical to the legacy path).
    if n_seeds == 1:
        result = _run_one_stamapper_member(out_dir, subsample_seed=base_seed, **member_kwargs)
        result["n_members"] = 1
        return result

    # N>1 -> independent members in out_dir/member_i, then per-cell majority-vote consensus (NOT best-of).
    output_csv = out_dir / "stamapper_predictions.csv"
    agreement_csv = out_dir / "stamapper_agreement.csv"
    output_csv.unlink(missing_ok=True)  # drop any stale canonical so a mid-run abort cannot leave bad data
    agreement_csv.unlink(missing_ok=True)
    member_dirs: list[str] = []
    member_predictions: list[pd.DataFrame] = []
    member_failures: list[str] = []
    n_genes_used = 0
    for i in range(n_seeds):
        member_dir = out_dir / f"member_{i}"
        try:
            member_result = _run_one_stamapper_member(member_dir, subsample_seed=base_seed + i, **member_kwargs)
        except Exception as exc:  # one member's failure must not kill a multi-member consensus (quorum)
            member_failures.append(f"member_{i} (seed={base_seed + i}): {exc}")
            continue
        member_dirs.append(member_dir.resolve().as_posix())
        member_predictions.append(pd.read_csv(member_result["output_csv"]))
        n_genes_used = int(member_result.get("n_genes_used", n_genes_used))

    if len(member_predictions) < 2:
        raise RuntimeError(
            f"STAMapper consensus needs >=2 surviving members, got {len(member_predictions)}/{n_seeds}. "
            f"Failures: {member_failures}"
        )

    consensus = consensus_vote(member_predictions)
    consensus[["cell_id", "predicted_celltype"]].to_csv(output_csv, index=False)
    consensus.to_csv(agreement_csv, index=False)
    mean_agreement = float(consensus["agreement"].mean())
    n_members = len(member_predictions)
    # Members diverge via STAMapper's UNSEEDED training; the per-member subsample seed only matters when
    # reference/spatial sub-sampling is active (at full scale it is inert) — describe the real mechanism.
    warn = (
        f"ct_consensus: deployed output is the per-cell majority-vote consensus of {n_members} independent "
        f"STAMapper members (members diverge via STAMapper's unseeded training; the per-member subsample seed "
        f"only affects a member when reference/spatial sub-sampling is active); mean_agreement={mean_agreement:.4f}"
    )
    if member_failures:
        warn += f" [{len(member_failures)}/{n_seeds} members failed and were excluded]"
    return {
        "schema_version": CELL_TYPE_RESULT_SCHEMA_VERSION,
        "tool": "stamapper",
        "reference_h5ad": reference_h5ad.resolve().as_posix(),
        "spatial_h5ad": spatial_h5ad.resolve().as_posix(),
        "label_column": label_column,
        "n_cells_predicted": int(len(consensus)),
        "n_genes_used": n_genes_used,
        "output_csv": output_csv.resolve().as_posix(),
        "n_members": n_members,
        "n_members_requested": n_seeds,
        "consensus": True,
        "mean_agreement": mean_agreement,
        "agreement_csv": agreement_csv.resolve().as_posix(),
        "member_dirs": member_dirs,
        "member_failures": member_failures,
        "warnings": warnings + [warn],
    }


def _build_singler_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(SingleR)
})

read_expression <- function(path) {
  df <- read.csv(path, check.names = FALSE, row.names = 1)
  mat <- as.matrix(df)
  storage.mode(mat) <- "numeric"
  mat
}

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
ref_mat <- read_expression(inputs$reference_expr_csv)
test_mat <- read_expression(inputs$spatial_expr_csv)
ref_labels_df <- read.csv(inputs$reference_labels_csv, check.names = FALSE)
if (!("label" %in% colnames(ref_labels_df))) {
  stop("reference_labels_csv missing label column")
}
ref_labels <- factor(as.character(ref_labels_df$label))
if (ncol(ref_mat) != length(ref_labels)) {
  stop("reference label count does not match reference matrix columns")
}
pred <- SingleR(
  test = test_mat,
  ref = ref_mat,
  labels = ref_labels,
  num.threads = 1,
  de.method = "classic"
)
pred_df <- data.frame(
  cell_id = colnames(test_mat),
  predicted_celltype = as.character(pred$labels),
  stringsAsFactors = FALSE
)
write.csv(pred_df, inputs$output_csv, row.names = FALSE)
out <- list(
  schema_version = "cell_type_annotation_result.v1",
  tool = "singler",
  reference_h5ad = inputs$reference_h5ad,
  spatial_h5ad = inputs$spatial_h5ad,
  label_column = inputs$label_column,
  n_cells_predicted = nrow(pred_df),
  n_genes_used = nrow(test_mat),
  output_csv = inputs$output_csv,
  warnings = character(0)
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def _build_celldex_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(SingleR)
  library(celldex)
})

read_expression <- function(path) {
  df <- read.csv(path, check.names = FALSE, row.names = 1)
  mat <- as.matrix(df)
  storage.mode(mat) <- "numeric"
  mat[!is.finite(mat)] <- 0
  mat
}

load_celldex_reference <- function(name) {
  if (name == "MouseRNAseqData") {
    return(celldex::MouseRNAseqData(ensembl = FALSE, cell.ont = "none"))
  } else if (name == "ImmGenData") {
    return(celldex::ImmGenData(ensembl = FALSE, cell.ont = "none"))
  } else if (name == "BlueprintEncodeData") {
    return(celldex::BlueprintEncodeData(ensembl = FALSE, cell.ont = "none"))
  } else if (name == "HumanPrimaryCellAtlasData") {
    return(celldex::HumanPrimaryCellAtlasData(ensembl = FALSE, cell.ont = "none"))
  } else if (name == "DatabaseImmuneCellExpressionData") {
    return(celldex::DatabaseImmuneCellExpressionData())
  } else if (name == "MonacoImmuneData") {
    return(celldex::MonacoImmuneData())
  } else if (name == "NovershternHematopoieticData") {
    return(celldex::NovershternHematopoieticData())
  }
  stop(paste("unsupported Celldex reference:", name))
}

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
test_mat <- read_expression(inputs$spatial_expr_csv)
ref <- load_celldex_reference(inputs$celldex_reference)
label_col <- inputs$celldex_label_column
if (!(label_col %in% colnames(colData(ref)))) {
  candidates <- c("label.main", "label.fine", "label.ont")
  present <- candidates[candidates %in% colnames(colData(ref))]
  if (length(present) == 0) {
    stop("Celldex reference has no supported label column")
  }
  label_col <- present[[1]]
}
ref_labels <- as.character(colData(ref)[[label_col]])
ref_mat <- as.matrix(assay(ref, 1))
storage.mode(ref_mat) <- "numeric"
ref_mat[!is.finite(ref_mat)] <- 0
common <- intersect(rownames(ref_mat), rownames(test_mat))
if (length(common) < 2) {
  stop(paste("Celldex reference and spatial matrix have too few overlapping genes:", length(common)))
}
ref_mat <- ref_mat[common, , drop = FALSE]
test_mat <- test_mat[common, , drop = FALSE]
pred <- SingleR(
  test = test_mat,
  ref = ref_mat,
  labels = ref_labels,
  num.threads = 1,
  de.method = "classic"
)
pred_df <- data.frame(
  cell_id = colnames(test_mat),
  predicted_celltype = as.character(pred$labels),
  stringsAsFactors = FALSE
)
write.csv(pred_df, inputs$output_csv, row.names = FALSE)
out <- list(
  schema_version = "cell_type_annotation_result.v1",
  tool = "celldex",
  mode = "celldex_reference_provider_singler",
  reference_h5ad = inputs$reference_h5ad,
  spatial_h5ad = inputs$spatial_h5ad,
  label_column = inputs$label_column,
  celldex_reference = inputs$celldex_reference,
  celldex_label_column = label_col,
  n_cells_predicted = nrow(pred_df),
  n_genes_used = nrow(test_mat),
  output_csv = inputs$output_csv,
  warnings = inputs$warnings
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
# Celldex is a reference provider, not a standalone annotation algorithm.
'''


def _build_seurat_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(Seurat)
})

read_expression <- function(path) {
  df <- read.csv(path, check.names = FALSE, row.names = 1)
  mat <- as.matrix(df)
  storage.mode(mat) <- "numeric"
  mat[!is.finite(mat)] <- 0
  mat[mat < 0] <- 0
  mat
}

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
ref_mat <- read_expression(inputs$reference_expr_csv)
query_mat <- read_expression(inputs$spatial_expr_csv)
labels_df <- read.csv(inputs$reference_labels_csv, check.names = FALSE)
if (!("label" %in% colnames(labels_df))) {
  stop("reference_labels_csv missing label column")
}
ref_labels <- as.character(labels_df$label)
if (ncol(ref_mat) != length(ref_labels)) {
  stop("reference label count does not match reference matrix columns")
}
features <- intersect(rownames(ref_mat), rownames(query_mat))
if (length(features) < 2) {
  stop("Seurat reference transfer requires at least two shared genes")
}
ref_mat <- ref_mat[features, , drop = FALSE]
query_mat <- query_mat[features, , drop = FALSE]

ref_meta <- data.frame(label = ref_labels, row.names = colnames(ref_mat), stringsAsFactors = FALSE)
reference <- CreateSeuratObject(
  counts = ref_mat,
  meta.data = ref_meta,
  project = "spatial_explorer_reference",
  min.cells = 0,
  min.features = 0
)
query <- CreateSeuratObject(
  counts = query_mat,
  project = "spatial_explorer_query",
  min.cells = 0,
  min.features = 0
)

reference <- NormalizeData(reference, verbose = FALSE)
query <- NormalizeData(query, verbose = FALSE)
reference <- FindVariableFeatures(
  reference,
  selection.method = "vst",
  nfeatures = min(as.integer(inputs$max_features), nrow(ref_mat)),
  verbose = FALSE
)
selected_features <- intersect(VariableFeatures(reference), rownames(query))
if (length(selected_features) < 2) {
  selected_features <- features
}
selected_features <- selected_features[seq_len(min(length(selected_features), as.integer(inputs$max_features)))]
reference <- ScaleData(reference, features = selected_features, verbose = FALSE)
query <- ScaleData(query, features = selected_features, verbose = FALSE)

npcs <- min(
  as.integer(inputs$npcs),
  length(selected_features) - 1,
  ncol(ref_mat) - 1,
  ncol(query_mat) - 1
)
if (is.na(npcs) || npcs < 1) {
  stop("Seurat reference transfer requires at least two cells and two genes after bounding")
}
reference <- RunPCA(reference, features = selected_features, npcs = npcs, verbose = FALSE)
dims <- seq_len(npcs)
k_anchor <- max(1, min(as.integer(inputs$k_anchor), ncol(ref_mat) - 1, ncol(query_mat) - 1))
k_score <- max(k_anchor, min(as.integer(inputs$k_score), ncol(ref_mat) - 1, ncol(query_mat) - 1))
k_weight <- max(1, min(as.integer(inputs$k_weight), ncol(ref_mat), ncol(query_mat)))
anchors <- FindTransferAnchors(
  reference = reference,
  query = query,
  features = selected_features,
  reduction = "pcaproject",
  npcs = npcs,
  dims = dims,
  k.anchor = k_anchor,
  k.filter = NA,
  k.score = k_score,
  max.features = min(as.integer(inputs$max_features), length(selected_features)),
  verbose = FALSE
)
pred <- TransferData(
  anchorset = anchors,
  refdata = reference$label,
  dims = dims,
  k.weight = k_weight,
  verbose = FALSE
)
if (!("predicted.id" %in% colnames(pred))) {
  stop("Seurat TransferData output missing predicted.id")
}
pred_df <- data.frame(
  cell_id = colnames(query_mat),
  predicted_celltype = as.character(pred$predicted.id),
  stringsAsFactors = FALSE
)
write.csv(pred_df, inputs$output_csv, row.names = FALSE)
out <- list(
  schema_version = "cell_type_annotation_result.v1",
  tool = "seurat",
  mode = "seurat_reference_label_transfer",
  reference_h5ad = inputs$reference_h5ad,
  spatial_h5ad = inputs$spatial_h5ad,
  label_column = inputs$label_column,
  n_cells_predicted = nrow(pred_df),
  n_genes_used = length(selected_features),
  output_csv = inputs$output_csv,
  warnings = inputs$warnings,
  parameters = list(
    npcs = npcs,
    k_anchor = k_anchor,
    k_score = k_score,
    k_weight = k_weight,
    max_features = as.integer(inputs$max_features)
  )
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def run_seurat_adapter(
    reference_h5ad: Path,
    spatial_h5ad: Path,
    out_dir: Path,
    label_column: str = "celltype",
    max_genes: int = 500,
    max_reference_cells: int = 5000,
) -> dict[str, Any]:
    """Run bounded Seurat reference label transfer on h5ad reference/spatial inputs."""
    import anndata as ad
    import numpy as np
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(13)
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        keep = np.sort(rng.choice(reference.n_obs, size=max_reference_cells, replace=False))
        reference = reference[keep, :].copy()
    max_spatial_cells = int(os.environ.get("SPATIAL_EXPLORER_SEURAT_MAX_SPATIAL_CELLS", "2000"))
    if max_spatial_cells > 0 and spatial.n_obs > max_spatial_cells:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spatial_cells, replace=False))
        spatial = spatial[keep, :].copy()

    work_dir = Path(tempfile.mkdtemp(prefix="seurat_adapter_", dir=out_dir.resolve().as_posix()))
    reference_expr_csv = _adata_to_expression_csv(reference, work_dir / "reference_expr.csv")
    spatial_expr_csv = _adata_to_expression_csv(spatial, work_dir / "spatial_expr.csv")
    reference_labels_csv = work_dir / "reference_labels.csv"
    pd.DataFrame(
        {
            "cell_id": reference.obs_names.astype(str),
            "label": reference.obs[label_column].astype(str).to_numpy(),
        }
    ).to_csv(reference_labels_csv, index=False)
    output_csv = (out_dir / "seurat_predictions.csv").resolve()
    warnings = [
        f"bounded Seurat reference transfer adapter: max_reference_cells={max_reference_cells}, "
        f"max_spatial_cells={max_spatial_cells}, max_genes={max_genes}",
        "Seurat route uses FindTransferAnchors/TransferData reference label transfer; this is not an Azimuth benchmark",
    ]
    payload = {
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "reference_expr_csv": reference_expr_csv.as_posix(),
        "spatial_expr_csv": spatial_expr_csv.as_posix(),
        "reference_labels_csv": reference_labels_csv.as_posix(),
        "output_csv": output_csv.as_posix(),
        "warnings": warnings,
        "npcs": int(os.environ.get("SPATIAL_EXPLORER_SEURAT_NPCS", "30")),
        "k_anchor": int(os.environ.get("SPATIAL_EXPLORER_SEURAT_K_ANCHOR", "5")),
        "k_score": int(os.environ.get("SPATIAL_EXPLORER_SEURAT_K_SCORE", "30")),
        "k_weight": int(os.environ.get("SPATIAL_EXPLORER_SEURAT_K_WEIGHT", "50")),
        "max_features": max(2, int(max_genes)),
    }
    r_result = run_rscript(
        _build_seurat_r_body(),
        inputs=payload,
        timeout_sec=int(os.environ.get("SPATIAL_EXPLORER_SEURAT_TIMEOUT_SECONDS", "1800")),
        cwd=work_dir,
    )
    (out_dir / "seurat_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "seurat_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"Seurat R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != CELL_TYPE_RESULT_SCHEMA_VERSION:
        raise ValueError("Seurat adapter returned invalid schema_version")
    if result.get("tool") != "seurat":
        raise ValueError("Seurat adapter returned mismatched tool id")
    if not Path(result["output_csv"]).exists():
        raise ValueError("Seurat adapter output_csv does not exist")
    shutil.rmtree(work_dir, ignore_errors=True)
    return result


def _build_celltrek_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(Seurat)
  library(CellTrek)
})

options(Seurat.object.assay.version = "v3")
set.seed(as.integer(Sys.getenv("SPATIAL_EXPLORER_CELLTREK_SEED", "13")))

read_expression <- function(path) {
  df <- read.csv(path, row.names = 1, check.names = FALSE)
  mat <- as.matrix(df)
  storage.mode(mat) <- "numeric"
  mat[!is.finite(mat)] <- 0
  if (min(mat) < 0) {
    mat <- mat - min(mat)
  }
  mat
}

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
ref_mat <- read_expression(inputs$reference_expr_csv)
labels_df <- read.csv(inputs$reference_labels_csv, check.names = FALSE)
dist_mat <- as.matrix(read.csv(inputs$distance_csv, row.names = 1, check.names = FALSE))
storage.mode(dist_mat) <- "numeric"
coord_df <- read.csv(inputs$spatial_coords_csv, check.names = FALSE)
if (!all(c("cell_id", "x", "y") %in% colnames(coord_df))) {
  stop("spatial_coords_csv must contain cell_id/x/y")
}
coord_df <- data.frame(
  coord_x = as.numeric(coord_df$x),
  coord_y = as.numeric(coord_df$y),
  row.names = as.character(coord_df$cell_id)
)
if (nrow(coord_df) < 5) {
  stop("CellTrek public celltrek_from_dist requires at least five spatial locations for kNN spot-distance estimation")
}
if (!all(rownames(dist_mat) %in% colnames(ref_mat))) {
  stop("distance_csv rownames must be reference cell IDs")
}
if (!all(colnames(dist_mat) %in% rownames(coord_df))) {
  stop("distance_csv columns must be spatial cell IDs present in spatial_coords_csv")
}
ref_mat <- ref_mat[, rownames(dist_mat), drop = FALSE]
labels_df <- labels_df[match(colnames(ref_mat), as.character(labels_df$cell_id)), , drop = FALSE]
if (any(is.na(labels_df$label))) {
  stop("reference_labels_csv does not cover all reference cells")
}
ref_meta <- data.frame(
  celltrek_label = as.character(labels_df$label),
  row.names = colnames(ref_mat),
  stringsAsFactors = FALSE
)
ref_meta[[inputs$label_column]] <- ref_meta$celltrek_label

sc_data <- CreateSeuratObject(
  counts = ref_mat,
  assay = "RNA",
  meta.data = ref_meta,
  project = "spatial_explorer_celltrek_reference",
  min.cells = 0,
  min.features = 0
)
sc_data <- NormalizeData(sc_data, verbose = FALSE)
features <- rownames(ref_mat)
sc_data <- ScaleData(sc_data, features = features, verbose = FALSE)
npcs <- min(as.integer(inputs$npcs), length(features) - 1, ncol(ref_mat) - 1)
if (is.na(npcs) || npcs < 2) {
  stop("CellTrek bounded adapter requires at least three reference cells and three shared genes")
}
sc_data <- RunPCA(sc_data, features = features, npcs = npcs, verbose = FALSE)
umap_neighbors <- max(2, min(as.integer(inputs$umap_neighbors), ncol(ref_mat) - 1))
sc_data <- RunUMAP(sc_data, dims = seq_len(min(2, npcs)), n.neighbors = umap_neighbors, verbose = FALSE)
sc_data$id <- rownames(sc_data@meta.data)

celltrek_result <- CellTrek::celltrek_from_dist(
  dist_mat = dist_mat,
  coord_df = coord_df[colnames(dist_mat), , drop = FALSE],
  dist_cut = as.numeric(inputs$dist_cut),
  top_spot = as.integer(inputs$top_spot),
  spot_n = as.integer(inputs$spot_n),
  repel_r = as.numeric(inputs$repel_r),
  repel_iter = as.integer(inputs$repel_iter),
  sc_data = sc_data,
  sc_assay = "RNA"
)$celltrek

meta <- data.frame(celltrek_result@meta.data, check.names = FALSE)
if (!all(c("id_raw", "id_new", "coord_x", "coord_y") %in% colnames(meta))) {
  stop("CellTrek output metadata missing id_raw/id_new/coord_x/coord_y")
}
label_col <- inputs$label_column
if (!(label_col %in% colnames(meta))) {
  label_col <- "celltrek_label"
}
mapped <- data.frame(
  cell_id = as.character(meta$id_new),
  reference_cell_id = as.character(meta$id_raw),
  predicted_celltype = as.character(meta[[label_col]]),
  mapped_x = as.numeric(meta$coord_x),
  mapped_y = as.numeric(meta$coord_y),
  stringsAsFactors = FALSE
)
mapped <- mapped[is.finite(mapped$mapped_x) & is.finite(mapped$mapped_y), , drop = FALSE]
if (nrow(mapped) == 0) {
  stop("CellTrek produced no finite mapped coordinates")
}
pred <- mapped[, c("cell_id", "predicted_celltype"), drop = FALSE]
write.csv(pred, inputs$output_csv, row.names = FALSE)
write.csv(mapped, inputs$mapped_coordinates_csv, row.names = FALSE)
out <- list(
  schema_version = "cell_type_annotation_result.v1",
  tool = "celltrek",
  mode = "celltrek_scrna_to_spatial_coordinate_mapping_from_distance",
  reference_h5ad = inputs$reference_h5ad,
  spatial_h5ad = inputs$spatial_h5ad,
  label_column = inputs$label_column,
  n_cells_predicted = nrow(pred),
  n_reference_cells = ncol(ref_mat),
  n_spatial_locations = ncol(dist_mat),
  n_genes_used = nrow(ref_mat),
  output_csv = inputs$output_csv,
  mapped_coordinates_csv = inputs$mapped_coordinates_csv,
  warnings = inputs$warnings,
  parameters = list(
    npcs = npcs,
    dist_cut = as.numeric(inputs$dist_cut),
    top_spot = as.integer(inputs$top_spot),
    spot_n = as.integer(inputs$spot_n),
    repel_r = as.numeric(inputs$repel_r),
    repel_iter = as.integer(inputs$repel_iter),
    distance_source = "python_cosine_expression_distance",
    celltrek_function = "CellTrek::celltrek_from_dist"
  )
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def _log_normalized_dense(adata: Any) -> Any:
    import numpy as np

    x = adata.X.toarray() if hasattr(adata.X, "toarray") else np.asarray(adata.X)
    x = np.asarray(x, dtype=float)
    x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
    if x.size and float(np.nanmin(x)) < 0:
        x = x - float(np.nanmin(x))
    totals = x.sum(axis=1, keepdims=True)
    scaled = np.divide(x, totals, out=np.zeros_like(x), where=totals > 0) * 1e4
    return np.log1p(scaled)


def run_celltrek_adapter(
    reference_h5ad: Path,
    spatial_h5ad: Path,
    out_dir: Path,
    label_column: str = "celltype",
    max_genes: int = 500,
    max_reference_cells: int = 5000,
) -> dict[str, Any]:
    """Run a bounded CellTrek scRNA-to-ST coordinate mapping contract."""
    import anndata as ad
    import numpy as np
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs < 3:
        raise ValueError("CellTrek requires at least three labeled reference cells")
    if spatial.n_obs < 5:
        raise ValueError("CellTrek requires at least five spatial locations for bounded charting")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) < 3:
        raise ValueError("CellTrek requires at least three overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(13)
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        keep = np.sort(rng.choice(reference.n_obs, size=max_reference_cells, replace=False))
        reference = reference[keep, :].copy()
    max_spatial_cells = int(os.environ.get("SPATIAL_EXPLORER_CELLTREK_MAX_SPATIAL_CELLS", "120"))
    if max_spatial_cells > 0 and spatial.n_obs > max_spatial_cells:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spatial_cells, replace=False))
        spatial = spatial[keep, :].copy()
    if spatial.n_obs < 5:
        raise ValueError("CellTrek bounded spatial subset has fewer than five spatial locations")

    ref_x = _log_normalized_dense(reference)
    spatial_x = _log_normalized_dense(spatial)
    ref_norm = np.linalg.norm(ref_x, axis=1, keepdims=True)
    spatial_norm = np.linalg.norm(spatial_x, axis=1, keepdims=True)
    ref_unit = np.divide(ref_x, ref_norm, out=np.zeros_like(ref_x), where=ref_norm > 0)
    spatial_unit = np.divide(spatial_x, spatial_norm, out=np.zeros_like(spatial_x), where=spatial_norm > 0)
    distance = 1.0 - ref_unit @ spatial_unit.T
    distance = np.nan_to_num(distance, nan=1.0, posinf=2.0, neginf=0.0)
    distance = np.clip(distance, 0.0, 2.0)

    work_dir = Path(tempfile.mkdtemp(prefix="celltrek_adapter_", dir=out_dir.resolve().as_posix()))
    reference_expr_csv = _adata_to_expression_csv(reference, work_dir / "reference_expr.csv")
    reference_labels_csv = work_dir / "reference_labels.csv"
    pd.DataFrame(
        {
            "cell_id": reference.obs_names.astype(str),
            "label": reference.obs[label_column].astype(str).to_numpy(),
        }
    ).to_csv(reference_labels_csv, index=False)
    distance_csv = work_dir / "celltrek_distance.csv"
    pd.DataFrame(
        distance,
        index=reference.obs_names.astype(str),
        columns=spatial.obs_names.astype(str),
    ).to_csv(distance_csv)
    spatial_coords_csv = _write_spatial_coords_csv(spatial, work_dir / "spatial_coords.csv")

    output_csv = (out_dir / "celltrek_predictions.csv").resolve()
    mapped_coordinates_csv = (out_dir / "celltrek_mapped_coordinates.csv").resolve()
    warnings = [
        f"bounded CellTrek coordinate-mapping adapter: max_reference_cells={max_reference_cells}, "
        f"max_spatial_cells={max_spatial_cells}, max_genes={max_genes}",
        "CellTrek maps scRNA-seq cells back to ST coordinates; this is not ordinary ST spot label transfer.",
        "This bounded route uses CellTrek::celltrek_from_dist with a Python-computed expression cosine-distance matrix; it does not claim the full traint/random-forest/interpolation paper workflow.",
    ]
    payload = {
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "reference_expr_csv": reference_expr_csv.as_posix(),
        "reference_labels_csv": reference_labels_csv.as_posix(),
        "distance_csv": distance_csv.as_posix(),
        "spatial_coords_csv": spatial_coords_csv.as_posix(),
        "output_csv": output_csv.as_posix(),
        "mapped_coordinates_csv": mapped_coordinates_csv.as_posix(),
        "warnings": warnings,
        "npcs": int(os.environ.get("SPATIAL_EXPLORER_CELLTREK_NPCS", "20")),
        "umap_neighbors": int(os.environ.get("SPATIAL_EXPLORER_CELLTREK_UMAP_NEIGHBORS", "10")),
        "dist_cut": float(os.environ.get("SPATIAL_EXPLORER_CELLTREK_DIST_CUT", "2.0")),
        "top_spot": int(os.environ.get("SPATIAL_EXPLORER_CELLTREK_TOP_SPOT", "5")),
        "spot_n": int(os.environ.get("SPATIAL_EXPLORER_CELLTREK_SPOT_N", "10")),
        "repel_r": float(os.environ.get("SPATIAL_EXPLORER_CELLTREK_REPEL_R", "0.5")),
        "repel_iter": int(os.environ.get("SPATIAL_EXPLORER_CELLTREK_REPEL_ITER", "5")),
    }
    r_result = run_rscript(
        _build_celltrek_r_body(),
        inputs=payload,
        timeout_sec=int(os.environ.get("SPATIAL_EXPLORER_CELLTREK_TIMEOUT_SECONDS", "1800")),
        cwd=work_dir,
    )
    (out_dir / "celltrek_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "celltrek_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"CellTrek R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != CELL_TYPE_RESULT_SCHEMA_VERSION:
        raise ValueError("CellTrek adapter returned invalid schema_version")
    if result.get("tool") != "celltrek":
        raise ValueError("CellTrek adapter returned mismatched tool id")
    if not Path(result["output_csv"]).exists():
        raise ValueError("CellTrek adapter output_csv does not exist")
    if not Path(result["mapped_coordinates_csv"]).exists():
        raise ValueError("CellTrek adapter mapped_coordinates_csv does not exist")
    shutil.rmtree(work_dir, ignore_errors=True)
    return result


def _build_sctype_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(openxlsx)
  library(HGNChelper)
  library(scales)
})

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
source(inputs$gene_sets_prepare_r)
source(inputs$sctype_score_r)

expr_df <- read.csv(inputs$spatial_expr_csv, check.names = FALSE, row.names = 1)
expr_mat <- as.matrix(expr_df)
storage.mode(expr_mat) <- "numeric"
expr_mat[!is.finite(expr_mat)] <- 0
if (nrow(expr_mat) == 0 || ncol(expr_mat) == 0) {
  stop("scType input expression matrix is empty")
}
if (!requireNamespace("openxlsx", quietly = TRUE)) {
  stop("R package openxlsx is required for scType database reading")
}
if (!requireNamespace("HGNChelper", quietly = TRUE)) {
  stop("R package HGNChelper is required by scType gene_sets_prepare")
}
if (!requireNamespace("scales", quietly = TRUE)) {
  stop("R package scales is required by scType scoring")
}
database_xlsx <- inputs$database_xlsx
if (!file.exists(database_xlsx)) {
  stop("scType database_xlsx does not exist")
}
gs_list <- gene_sets_prepare(database_xlsx, inputs$tissue_type)
if (length(gs_list$gs_positive) == 0) {
  stop(paste0("scType returned no marker gene sets for tissue_type=", inputs$tissue_type))
}
scores <- sctype_score(
  scRNAseqData = expr_mat,
  scaled = FALSE,
  gs = gs_list$gs_positive,
  gs2 = gs_list$gs_negative,
  gene_names_to_uppercase = TRUE
)
if (is.null(scores) || nrow(scores) == 0 || ncol(scores) == 0) {
  stop("scType returned an empty score matrix")
}
score_mat <- as.matrix(scores)
score_mat[!is.finite(score_mat)] <- NA
best_idx <- apply(score_mat, 2, function(x) {
  if (all(is.na(x))) {
    return(NA_integer_)
  }
  which.max(x)
})
best_score <- sapply(seq_along(best_idx), function(i) {
  idx <- best_idx[[i]]
  if (is.na(idx)) {
    return(NA_real_)
  }
  as.numeric(score_mat[idx, i])
})
best_type <- sapply(best_idx, function(idx) {
  if (is.na(idx)) {
    return("Unknown")
  }
  rownames(score_mat)[idx]
})
min_score <- as.numeric(inputs$min_score)
best_type[is.na(best_score) | best_score < min_score] <- "Unknown"
pred_df <- data.frame(
  cell_id = colnames(score_mat),
  predicted_celltype = as.character(best_type),
  sctype_score = as.numeric(best_score),
  stringsAsFactors = FALSE
)
write.csv(pred_df, inputs$output_csv, row.names = FALSE)
out <- list(
  schema_version = "cell_type_annotation_result.v1",
  tool = "sctype",
  mode = "sctype_marker_database_scoring",
  reference_h5ad = inputs$reference_h5ad,
  spatial_h5ad = inputs$spatial_h5ad,
  label_column = inputs$label_column,
  tissue_type = inputs$tissue_type,
  n_cells_predicted = nrow(pred_df),
  n_genes_used = nrow(expr_mat),
  output_csv = inputs$output_csv,
  warnings = inputs$warnings
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def run_sctype_adapter(
    reference_h5ad: Path,
    spatial_h5ad: Path,
    out_dir: Path,
    label_column: str = "celltype",
    max_genes: int = 500,
    max_reference_cells: int = 5000,
) -> dict[str, Any]:
    """Run bounded scType marker database scoring on spatial cells."""
    import anndata as ad
    import numpy as np
    from spatial_explorer.bridges.r_bridge import run_rscript

    del max_reference_cells

    source_root = _sctype_source_root()
    gene_sets_prepare_r = source_root / "R/gene_sets_prepare.R"
    sctype_score_r = source_root / "R/sctype_score_.R"
    database_xlsx = source_root / os.environ.get("SPATIAL_EXPLORER_SCTYPE_DATABASE", "ScTypeDB_full.xlsx")
    missing = [
        path
        for path in (gene_sets_prepare_r, sctype_score_r, database_xlsx)
        if not path.exists()
    ]
    if missing:
        raise FileNotFoundError("missing scType source/database files: " + ", ".join(path.as_posix() for path in missing))

    out_dir.mkdir(parents=True, exist_ok=True)
    spatial = ad.read_h5ad(spatial_h5ad)
    spatial = _select_hvg(spatial, max_genes=max_genes)
    max_spatial_cells = int(os.environ.get("SPATIAL_EXPLORER_SCTYPE_MAX_SPATIAL_CELLS", "2000"))
    if max_spatial_cells > 0 and spatial.n_obs > max_spatial_cells:
        rng = np.random.default_rng(13)
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spatial_cells, replace=False))
        spatial = spatial[keep, :].copy()
    spatial = _normalize_for_singler(spatial)

    work_dir = Path(tempfile.mkdtemp(prefix="sctype_adapter_", dir=out_dir.resolve().as_posix()))
    spatial_expr_csv = _adata_to_expression_csv(spatial, work_dir / "spatial_expr.csv")
    output_csv = (out_dir / "sctype_predictions.csv").resolve()
    tissue_type = _sctype_tissue_type()
    warnings = [
        f"bounded scType marker database adapter: tissue_type={tissue_type}, "
        f"max_spatial_cells={max_spatial_cells}, max_genes={max_genes}",
        "scType is marker database scoring; it does not use the provided reference h5ad for label transfer",
        "scType predictions depend on ScTypeDB tissue markers and should not be interpreted as a reference-atlas transfer benchmark",
    ]
    payload = {
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "spatial_expr_csv": spatial_expr_csv.as_posix(),
        "gene_sets_prepare_r": gene_sets_prepare_r.as_posix(),
        "sctype_score_r": sctype_score_r.as_posix(),
        "database_xlsx": database_xlsx.as_posix(),
        "tissue_type": tissue_type,
        "min_score": float(os.environ.get("SPATIAL_EXPLORER_SCTYPE_MIN_SCORE", "0")),
        "output_csv": output_csv.as_posix(),
        "warnings": warnings,
    }
    r_result = run_rscript(
        _build_sctype_r_body(),
        inputs=payload,
        timeout_sec=int(os.environ.get("SPATIAL_EXPLORER_SCTYPE_TIMEOUT_SECONDS", "1800")),
        cwd=work_dir,
    )
    (out_dir / "sctype_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "sctype_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"scType R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != CELL_TYPE_RESULT_SCHEMA_VERSION:
        raise ValueError("scType adapter returned invalid schema_version")
    if result.get("tool") != "sctype":
        raise ValueError("scType adapter returned mismatched tool id")
    if not Path(result["output_csv"]).exists():
        raise ValueError("scType adapter output_csv does not exist")
    shutil.rmtree(work_dir, ignore_errors=True)
    return result


def _build_spatialanno_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(Matrix)
  library(SpatialAnno)
})

read_expression <- function(path) {
  df <- read.csv(path, check.names = FALSE, row.names = 1)
  mat <- as.matrix(df)
  storage.mode(mat) <- "numeric"
  mat[!is.finite(mat)] <- 0
  mat[mat < 0] <- 0
  mat
}

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
expr_gene_cell <- read_expression(inputs$spatial_expr_csv)
rownames(expr_gene_cell) <- toupper(rownames(expr_gene_cell))
if (any(duplicated(rownames(expr_gene_cell)))) {
  expr_gene_cell <- rowsum(expr_gene_cell, group = rownames(expr_gene_cell), reorder = FALSE)
}
expr_mat <- t(expr_gene_cell)
adj_df <- read.csv(inputs$adjacency_csv, check.names = FALSE, row.names = 1)
adj <- as.matrix(adj_df)
storage.mode(adj) <- "numeric"
adj[!is.finite(adj)] <- 0
adj[adj != 0] <- 1
if (nrow(adj) != nrow(expr_mat) || ncol(adj) != nrow(expr_mat)) {
  stop("SpatialAnno adjacency dimensions do not match spatial expression rows")
}
adj <- Matrix(adj, sparse = TRUE)
markers <- fromJSON(inputs$markers_json, simplifyVector = FALSE)
if (length(markers) == 0) {
  stop("SpatialAnno marker list is empty")
}
markers <- lapply(markers, function(x) intersect(toupper(as.character(x)), colnames(expr_mat)))
markers <- markers[lengths(markers) > 0]
if (length(markers) == 0) {
  stop("SpatialAnno marker list has no overlap with spatial expression genes")
}
positive_genes <- colnames(expr_mat)[colSums(expr_mat) > 0]
markers <- lapply(markers, function(x) intersect(x, positive_genes))
markers <- markers[lengths(markers) > 0]
if (length(markers) == 0) {
  stop("SpatialAnno marker list has no positive expression in spatial data")
}
marker_genes <- unique(unlist(markers, use.names = FALSE))
non_marker_genes <- setdiff(colnames(expr_mat), marker_genes)
if (length(non_marker_genes) > 0) {
  non_marker_var <- apply(expr_mat[, non_marker_genes, drop = FALSE], 2, stats::var)
  keep_non_marker <- names(non_marker_var)[is.finite(non_marker_var) & non_marker_var > as.numeric(inputs$min_non_marker_variance)]
  expr_mat <- expr_mat[, c(marker_genes, keep_non_marker), drop = FALSE]
}
markers <- lapply(markers, function(x) intersect(x, colnames(expr_mat)))
markers <- markers[lengths(markers) > 0]
if (length(markers) == 0) {
  stop("SpatialAnno marker list has no overlap after expression filtering")
}
mode <- inputs$mode
initial <- inputs$initial
fit <- SpatialAnno(
  X = expr_mat,
  Adj_sp = adj,
  markers = markers,
  initial = initial,
  mode = mode,
  q = as.integer(inputs$q)
)
rho <- marker_list_to_mat(markers, include_other = TRUE)
pred <- colnames(rho)[fit$type]
pred[is.na(pred)] <- "Unknown"
pred_df <- data.frame(
  cell_id = rownames(expr_mat),
  predicted_celltype = as.character(pred),
  stringsAsFactors = FALSE
)
write.csv(pred_df, inputs$output_csv, row.names = FALSE)
out <- list(
  schema_version = "cell_type_annotation_result.v1",
  tool = "spatialanno",
  mode = "spatialanno_marker_derived_annotation",
  reference_h5ad = inputs$reference_h5ad,
  spatial_h5ad = inputs$spatial_h5ad,
  label_column = inputs$label_column,
  n_cells_predicted = nrow(pred_df),
  n_genes_used = ncol(expr_mat),
  n_marker_genes = length(unique(unlist(markers))),
  output_csv = inputs$output_csv,
  warnings = inputs$warnings,
  parameters = list(
    mode = mode,
    initial = initial,
    q = as.integer(inputs$q),
    neighbor_k = as.integer(inputs$neighbor_k),
    min_non_marker_variance = as.numeric(inputs$min_non_marker_variance)
  )
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def run_spatialanno_adapter(
    reference_h5ad: Path,
    spatial_h5ad: Path,
    out_dir: Path,
    label_column: str = "celltype",
    max_genes: int = 500,
    max_reference_cells: int = 5000,
) -> dict[str, Any]:
    """Run bounded SpatialAnno using markers derived from the labeled reference h5ad."""
    import anndata as ad
    import numpy as np
    from spatial_explorer.bridges.r_bridge import run_rscript

    source_root = _spatialanno_source_root()
    if not source_root.exists():
        raise FileNotFoundError(f"SpatialAnno source root not found: {source_root}")

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(13)
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        keep = np.sort(rng.choice(reference.n_obs, size=max_reference_cells, replace=False))
        reference = reference[keep, :].copy()
    max_spatial_cells = int(os.environ.get("SPATIAL_EXPLORER_SPATIALANNO_MAX_SPATIAL_CELLS", "1000"))
    if max_spatial_cells > 0 and spatial.n_obs > max_spatial_cells:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spatial_cells, replace=False))
        spatial = spatial[keep, :].copy()

    reference = _normalize_for_singler(reference)
    spatial = _normalize_for_singler(spatial)
    max_markers_per_type = int(os.environ.get("SPATIAL_EXPLORER_SPATIALANNO_MARKERS_PER_TYPE", "5"))
    min_cells_per_type = int(os.environ.get("SPATIAL_EXPLORER_SPATIALANNO_MIN_CELLS_PER_TYPE", "2"))
    markers = _derive_reference_marker_dict(
        reference,
        label_column,
        max_markers_per_type=max_markers_per_type,
        min_cells_per_type=min_cells_per_type,
    )
    if not markers:
        raise ValueError("SpatialAnno marker derivation produced no marker sets")
    min_non_marker_variance = float(os.environ.get("SPATIAL_EXPLORER_SPATIALANNO_MIN_NON_MARKER_VARIANCE", "1e-12"))
    spatial = _filter_spatialanno_expression_genes(
        spatial,
        markers,
        min_non_marker_variance=min_non_marker_variance,
    )
    markers = _filter_marker_dict_to_genes(markers, spatial.var_names.astype(str))
    if not markers:
        raise ValueError("SpatialAnno marker list has no positive expression in spatial data")

    work_dir = Path(tempfile.mkdtemp(prefix="spatialanno_adapter_", dir=out_dir.resolve().as_posix()))
    spatial_expr_csv = _adata_to_expression_csv(spatial, work_dir / "spatial_expr.csv")
    neighbor_k = int(os.environ.get("SPATIAL_EXPLORER_SPATIALANNO_NEIGHBOR_K", "6"))
    adjacency_csv = _write_adjacency_csv(spatial, work_dir / "spatial_adjacency.csv", k=neighbor_k)
    markers_json = work_dir / "spatialanno_markers.json"
    markers_json.write_text(json.dumps(markers, indent=2, ensure_ascii=False), encoding="utf-8")
    output_csv = (out_dir / "spatialanno_predictions.csv").resolve()
    mode = os.environ.get("SPATIAL_EXPLORER_SPATIALANNO_MODE", "annotation").strip() or "annotation"
    initial = os.environ.get("SPATIAL_EXPLORER_SPATIALANNO_INITIAL", "SCINA").strip() or "SCINA"
    warnings = [
        f"bounded SpatialAnno marker-derived adapter: mode={mode}, initial={initial}, "
        f"max_reference_cells={max_reference_cells}, max_spatial_cells={max_spatial_cells}, "
        f"max_genes={max_genes}, markers_per_type={max_markers_per_type}, neighbor_k={neighbor_k}, "
        f"min_non_marker_variance={min_non_marker_variance:g}",
        "SpatialAnno uses marker-derived annotation from reference h5ad labels; this is not reference-atlas label transfer",
        "SpatialAnno output is route/output-contract evidence only unless separately benchmarked with validated target labels",
    ]
    payload = {
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "spatial_expr_csv": spatial_expr_csv.as_posix(),
        "adjacency_csv": adjacency_csv.as_posix(),
        "markers_json": markers_json.as_posix(),
        "output_csv": output_csv.as_posix(),
        "warnings": warnings,
        "mode": mode,
        "initial": initial,
        "q": int(os.environ.get("SPATIAL_EXPLORER_SPATIALANNO_Q", "5")),
        "neighbor_k": neighbor_k,
        "min_non_marker_variance": min_non_marker_variance,
    }
    r_result = run_rscript(
        _build_spatialanno_r_body(),
        inputs=payload,
        timeout_sec=int(os.environ.get("SPATIAL_EXPLORER_SPATIALANNO_TIMEOUT_SECONDS", "1800")),
        cwd=work_dir,
    )
    (out_dir / "spatialanno_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "spatialanno_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"SpatialAnno R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != CELL_TYPE_RESULT_SCHEMA_VERSION:
        raise ValueError("SpatialAnno adapter returned invalid schema_version")
    if result.get("tool") != "spatialanno":
        raise ValueError("SpatialAnno adapter returned mismatched tool id")
    if not Path(result["output_csv"]).exists():
        raise ValueError("SpatialAnno adapter output_csv does not exist")
    shutil.rmtree(work_dir, ignore_errors=True)
    return result


def run_singler_adapter(
    reference_h5ad: Path,
    spatial_h5ad: Path,
    out_dir: Path,
    label_column: str = "celltype",
    max_genes: int = 500,
    max_reference_cells: int = 5000,
) -> dict[str, Any]:
    """Run SingleR on bounded reference/spatial h5ad inputs through Rscript."""
    import anndata as ad
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")

    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    if reference.n_obs > max_reference_cells:
        import numpy as np

        rng = np.random.default_rng(13)
        keep = np.sort(rng.choice(reference.n_obs, size=max_reference_cells, replace=False))
        reference = reference[keep, :].copy()

    reference = _normalize_for_singler(reference)
    spatial = _normalize_for_singler(spatial)

    work_dir = Path(tempfile.mkdtemp(prefix="singler_adapter_", dir=out_dir.resolve().as_posix()))
    reference_expr_csv = _adata_to_expression_csv(reference, work_dir / "reference_expr.csv")
    spatial_expr_csv = _adata_to_expression_csv(spatial, work_dir / "spatial_expr.csv")
    reference_labels_csv = work_dir / "reference_labels.csv"
    pd.DataFrame(
        {
            "cell_id": reference.obs_names.astype(str),
            "label": reference.obs[label_column].astype(str).to_numpy(),
        }
    ).to_csv(reference_labels_csv, index=False)
    output_csv = (out_dir / "singler_predictions.csv").resolve()

    payload = {
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "reference_expr_csv": reference_expr_csv.as_posix(),
        "spatial_expr_csv": spatial_expr_csv.as_posix(),
        "reference_labels_csv": reference_labels_csv.as_posix(),
        "output_csv": output_csv.as_posix(),
    }
    r_result = run_rscript(_build_singler_r_body(), inputs=payload, timeout_sec=900, cwd=work_dir)
    if r_result.get("status") != "ok":
        raise RuntimeError(f"SingleR R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != CELL_TYPE_RESULT_SCHEMA_VERSION:
        raise ValueError("SingleR adapter returned invalid schema_version")
    if result.get("tool") != "singler":
        raise ValueError("SingleR adapter returned mismatched tool id")
    if "output_csv" not in result:
        raise ValueError("SingleR adapter missing output_csv")
    shutil.rmtree(work_dir, ignore_errors=True)
    return result


def _celldex_reference_name() -> str:
    return os.environ.get("SPATIAL_EXPLORER_CELLDEX_REFERENCE", "MouseRNAseqData").strip() or "MouseRNAseqData"


def _celldex_label_column() -> str:
    return os.environ.get("SPATIAL_EXPLORER_CELLDEX_LABEL_COLUMN", "label.main").strip() or "label.main"


def run_celldex_adapter(
    reference_h5ad: Path,
    spatial_h5ad: Path,
    out_dir: Path,
    label_column: str = "celltype",
    max_genes: int = 500,
    max_reference_cells: int = 5000,
) -> dict[str, Any]:
    """Run SingleR with a Celldex reference provider on bounded spatial h5ad inputs."""
    import anndata as ad
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    spatial = ad.read_h5ad(spatial_h5ad)
    spatial = _select_hvg(spatial, max_genes=max_genes)
    spatial = _normalize_for_singler(spatial)

    work_dir = Path(tempfile.mkdtemp(prefix="celldex_adapter_", dir=out_dir.resolve().as_posix()))
    spatial_expr_csv = _adata_to_expression_csv(spatial, work_dir / "spatial_expr.csv")
    output_csv = (out_dir / "celldex_predictions.csv").resolve()
    celldex_reference = _celldex_reference_name()
    warnings = [
        "Celldex is a reference provider, not a standalone annotation algorithm; this route uses SingleR with a Celldex reference.",
        f"bounded Celldex+SingleR adapter: reference={celldex_reference}, max_genes={max_genes}",
    ]

    payload = {
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "spatial_expr_csv": spatial_expr_csv.as_posix(),
        "output_csv": output_csv.as_posix(),
        "celldex_reference": celldex_reference,
        "celldex_label_column": _celldex_label_column(),
        "warnings": warnings,
    }
    r_result = run_rscript(_build_celldex_r_body(), inputs=payload, timeout_sec=1200, cwd=work_dir)
    if r_result.get("status") != "ok":
        raise RuntimeError(f"Celldex+SingleR R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != CELL_TYPE_RESULT_SCHEMA_VERSION:
        raise ValueError("Celldex adapter returned invalid schema_version")
    if result.get("tool") != "celldex":
        raise ValueError("Celldex adapter returned mismatched tool id")
    if "output_csv" not in result:
        raise ValueError("Celldex adapter missing output_csv")
    shutil.rmtree(work_dir, ignore_errors=True)
    return result


def _build_rctd_r_body() -> str:
    return r'''
suppressPackageStartupMessages({
  library(jsonlite)
  library(spacexr)
})

read_expression <- function(path) {
  df <- read.csv(path, check.names = FALSE, row.names = 1)
  mat <- as.matrix(df)
  storage.mode(mat) <- "numeric"
  mat <- round(mat)
  mat[mat < 0] <- 0
  mat
}

inputs <- fromJSON(Sys.getenv("SE_INPUT_JSON"))
ref_counts <- read_expression(inputs$reference_expr_csv)
spatial_counts <- read_expression(inputs$spatial_expr_csv)
labels_df <- read.csv(inputs$reference_labels_csv, check.names = FALSE)
coords_df <- read.csv(inputs$coords_csv, check.names = FALSE)
if (!("label" %in% colnames(labels_df))) {
  stop("reference_labels_csv missing label column")
}
if (!all(c("cell_id", "x", "y") %in% colnames(coords_df))) {
  stop("coords_csv missing cell_id/x/y columns")
}
coords <- coords_df[, c("x", "y")]
rownames(coords) <- as.character(coords_df$cell_id)
coords <- coords[colnames(spatial_counts), , drop = FALSE]
cell_types <- factor(as.character(labels_df$label))
if (ncol(ref_counts) != length(cell_types)) {
  stop("reference label count does not match reference matrix columns")
}
names(cell_types) <- colnames(ref_counts)
reference <- Reference(
  counts = ref_counts,
  cell_types = cell_types,
  nUMI = colSums(ref_counts),
  require_int = FALSE,
  min_UMI = 0
)
query <- SpatialRNA(
  coords = coords,
  counts = spatial_counts,
  nUMI = colSums(spatial_counts),
  require_int = FALSE
)
rctd <- create.RCTD(
  query,
  reference,
  max_cores = as.integer(inputs$max_cores),
  gene_cutoff = as.numeric(inputs$gene_cutoff),
  fc_cutoff = as.numeric(inputs$fc_cutoff),
  gene_cutoff_reg = as.numeric(inputs$gene_cutoff_reg),
  fc_cutoff_reg = as.numeric(inputs$fc_cutoff_reg),
  CELL_MIN_INSTANCE = as.integer(inputs$cell_min_instance),
  counts_MIN = as.integer(inputs$counts_min),
  UMI_min = 0,
  UMI_min_sigma = 0
)
rctd <- run.RCTD(rctd, doublet_mode = inputs$doublet_mode)
results <- rctd@results$results_df
if (!("first_type" %in% colnames(results))) {
  stop("RCTD results_df missing first_type column")
}
pred_df <- data.frame(
  cell_id = rownames(results),
  predicted_celltype = as.character(results$first_type),
  stringsAsFactors = FALSE
)
write.csv(pred_df, inputs$output_csv, row.names = FALSE)
out <- list(
  schema_version = "cell_type_annotation_result.v1",
  tool = "rctd",
  reference_h5ad = inputs$reference_h5ad,
  spatial_h5ad = inputs$spatial_h5ad,
  label_column = inputs$label_column,
  n_cells_predicted = nrow(pred_df),
  n_genes_used = nrow(spatial_counts),
  output_csv = inputs$output_csv,
  warnings = inputs$warnings
)
writeLines(toJSON(out, auto_unbox = TRUE, null = "null", digits = 15), Sys.getenv("SE_OUTPUT_JSON"))
'''


def run_rctd_adapter(
    reference_h5ad: Path,
    spatial_h5ad: Path,
    out_dir: Path,
    label_column: str = "celltype",
    max_genes: int = 500,
    max_reference_cells: int = 5000,
) -> dict[str, Any]:
    """Run RCTD/spacexr and use the dominant first_type as cell-type annotation."""
    import anndata as ad
    import numpy as np
    from spatial_explorer.bridges.r_bridge import run_rscript

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(13)
    min_cells_per_type = int(os.environ.get("SPATIAL_EXPLORER_RCTD_MIN_CELLS_PER_TYPE", "2"))
    label_values = reference.obs[label_column].astype(str)
    label_counts = label_values.value_counts()
    eligible_labels = set(label_counts[label_counts >= min_cells_per_type].index.astype(str))
    reference = reference[label_values.isin(eligible_labels).to_numpy(), :].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no cell types meeting RCTD min_cells_per_type")
    if max_reference_cells > 0 and reference.n_obs > max_reference_cells:
        labels = reference.obs[label_column].astype(str).to_numpy()
        selected: list[int] = []
        for label in sorted(set(labels)):
            label_idx = np.flatnonzero(labels == label)
            take = min(min_cells_per_type, len(label_idx))
            selected.extend(rng.choice(label_idx, size=take, replace=False).tolist())
        selected_set = set(selected)
        remaining = np.array([idx for idx in range(reference.n_obs) if idx not in selected_set])
        n_remaining = max_reference_cells - len(selected)
        if n_remaining > 0 and len(remaining) > 0:
            selected.extend(rng.choice(remaining, size=min(n_remaining, len(remaining)), replace=False).tolist())
        keep = np.sort(np.array(selected, dtype=int))
        reference = reference[keep, :].copy()
    max_spatial_cells = int(os.environ.get("SPATIAL_EXPLORER_RCTD_MAX_SPATIAL_CELLS", "500"))
    if max_spatial_cells > 0 and spatial.n_obs > max_spatial_cells:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spatial_cells, replace=False))
        spatial = spatial[keep, :].copy()

    # Same floor guard as the deconvolution RCTD adapter: RCTD aborts when the smallest reference
    # type is below CELL_MIN_INSTANCE (paper default 25); lower the floor instead of dropping types.
    requested_min_instance = int(os.environ.get("SPATIAL_EXPLORER_RCTD_CELL_MIN_INSTANCE", "1"))
    smallest_type = int(reference.obs[label_column].astype(str).value_counts().min())
    cell_min_instance = max(1, min(requested_min_instance, smallest_type))

    work_dir = Path(tempfile.mkdtemp(prefix="rctd_adapter_", dir=out_dir.resolve().as_posix()))
    reference_expr_csv = _adata_to_expression_csv(reference, work_dir / "reference_expr.csv")
    spatial_expr_csv = _adata_to_expression_csv(spatial, work_dir / "spatial_expr.csv")
    reference_labels_csv = work_dir / "reference_labels.csv"
    pd.DataFrame(
        {
            "cell_id": reference.obs_names.astype(str),
            "label": reference.obs[label_column].astype(str).to_numpy(),
        }
    ).to_csv(reference_labels_csv, index=False)
    coords_csv = _write_spatial_coords_csv(spatial, work_dir / "spatial_coords.csv")
    output_csv = (out_dir / "rctd_predictions.csv").resolve()
    warnings = [
        f"bounded RCTD adapter: max_reference_cells={max_reference_cells}, "
        f"max_spatial_cells={max_spatial_cells}, max_genes={max_genes}, "
        "prediction uses RCTD results_df first_type as dominant label"
    ]
    if cell_min_instance < requested_min_instance:
        warnings.append(
            f"RCTD CELL_MIN_INSTANCE lowered {requested_min_instance}->{cell_min_instance}: the smallest "
            f"reference cell type has {smallest_type} cells (RCTD aborts below the floor)"
        )
    payload = {
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "reference_expr_csv": reference_expr_csv.as_posix(),
        "spatial_expr_csv": spatial_expr_csv.as_posix(),
        "reference_labels_csv": reference_labels_csv.as_posix(),
        "coords_csv": coords_csv.as_posix(),
        "output_csv": output_csv.as_posix(),
        # One core by default: RCTD's PSOCK workers die intermittently on this machine (2 of 3
        # four-core runs on SpatialBenchmarking dataset14 lost a worker at startup; the master
        # then errors or hangs until the caller's timeout). Sequential mode opens no sockets
        # and was faster on the bounded run (33 s vs 42 s). Override with the env var.
        "max_cores": int(os.environ.get("SPATIAL_EXPLORER_RCTD_MAX_CORES", "1")),
        "cell_min_instance": cell_min_instance,
        "counts_min": int(os.environ.get("SPATIAL_EXPLORER_RCTD_COUNTS_MIN", "0")),
        "gene_cutoff": float(os.environ.get("SPATIAL_EXPLORER_RCTD_GENE_CUTOFF", "0")),
        "fc_cutoff": float(os.environ.get("SPATIAL_EXPLORER_RCTD_FC_CUTOFF", "0")),
        "gene_cutoff_reg": float(os.environ.get("SPATIAL_EXPLORER_RCTD_GENE_CUTOFF_REG", "0")),
        "fc_cutoff_reg": float(os.environ.get("SPATIAL_EXPLORER_RCTD_FC_CUTOFF_REG", "0")),
        "doublet_mode": os.environ.get("SPATIAL_EXPLORER_RCTD_DOUBLET_MODE", "doublet"),
        "warnings": warnings,
    }
    r_result = run_rscript(
        _build_rctd_r_body(),
        inputs=payload,
        timeout_sec=int(os.environ.get("SPATIAL_EXPLORER_RCTD_TIMEOUT_SECONDS", "1800")),
        cwd=work_dir,
    )
    (out_dir / "rctd_stdout.txt").write_text(r_result.get("stdout", ""), encoding="utf-8")
    (out_dir / "rctd_stderr.txt").write_text(r_result.get("stderr", ""), encoding="utf-8")
    if r_result.get("status") != "ok":
        raise RuntimeError(f"RCTD R bridge failed: {r_result.get('error')}")
    result = r_result.get("result") or {}
    if result.get("schema_version") != CELL_TYPE_RESULT_SCHEMA_VERSION:
        raise ValueError("RCTD adapter returned invalid schema_version")
    if result.get("tool") != "rctd":
        raise ValueError("RCTD adapter returned mismatched tool id")
    if not Path(result["output_csv"]).exists():
        raise ValueError("RCTD adapter output_csv does not exist")
    return result


def run_celltypist_adapter(
    reference_h5ad: Path,
    spatial_h5ad: Path,
    out_dir: Path,
    label_column: str = "celltype",
    max_genes: int = 500,
    max_reference_cells: int = 5000,
) -> dict[str, Any]:
    """Train a bounded CellTypist model on reference h5ad and annotate spatial h5ad."""
    import anndata as ad
    import celltypist
    import numpy as np

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    if reference.n_obs > max_reference_cells:
        rng = np.random.default_rng(13)
        keep = np.sort(rng.choice(reference.n_obs, size=max_reference_cells, replace=False))
        reference = reference[keep, :].copy()

    reference = _normalize_for_celltypist(reference)
    spatial = _normalize_for_celltypist(spatial)
    use_mini_batch = reference.n_obs > 1000
    model = celltypist.train(
        reference,
        labels=reference.obs[label_column].astype(str),
        check_expression=False,
        max_iter=100,
        n_jobs=1,
        use_SGD=True,
        mini_batch=use_mini_batch,
        batch_size=min(1000, max(1, reference.n_obs - 1 if use_mini_batch else reference.n_obs)),
        epochs=5,
    )
    predictions = celltypist.annotate(spatial, model=model)
    predicted_labels = predictions.predicted_labels
    if isinstance(predicted_labels, pd.DataFrame):
        if "predicted_labels" in predicted_labels.columns:
            labels = predicted_labels["predicted_labels"].astype(str)
        else:
            labels = predicted_labels.iloc[:, 0].astype(str)
    else:
        labels = pd.Series(predicted_labels, index=spatial.obs_names, dtype=str)

    table = pd.DataFrame({"cell_id": spatial.obs_names.astype(str), "predicted_celltype": labels.to_numpy()})
    csv_path = out_dir / "celltypist_predictions.csv"
    table.to_csv(csv_path, index=False)
    return {
        "schema_version": CELL_TYPE_RESULT_SCHEMA_VERSION,
        "tool": "celltypist",
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "n_cells_predicted": int(len(table)),
        "n_genes_used": int(reference.n_vars),
        "output_csv": csv_path.as_posix(),
        "warnings": [],
    }


def run_scanvi_adapter(
    reference_h5ad: Path,
    spatial_h5ad: Path,
    out_dir: Path,
    label_column: str = "celltype",
    max_genes: int = 500,
    max_reference_cells: int = 5000,
) -> dict[str, Any]:
    """Train a bounded scVI/scANVI model and annotate the spatial cells."""
    import anndata as ad
    import numpy as np
    from scvi.model import SCANVI, SCVI

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(13)
    if reference.n_obs > max_reference_cells:
        keep = np.sort(rng.choice(reference.n_obs, size=max_reference_cells, replace=False))
        reference = reference[keep, :].copy()
    max_spatial_cells = int(os.environ.get("SPATIAL_EXPLORER_SCANVI_MAX_SPATIAL_CELLS", "2000"))
    if max_spatial_cells > 0 and spatial.n_obs > max_spatial_cells:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spatial_cells, replace=False))
        spatial = spatial[keep, :].copy()

    label_key = "_spatial_explorer_scanvi_label"
    batch_key = "_spatial_explorer_scanvi_batch"
    unlabeled_category = "Unknown"
    reference.obs[label_key] = reference.obs[label_column].astype(str)
    spatial.obs[label_key] = unlabeled_category
    reference.obs[batch_key] = "reference"
    spatial.obs[batch_key] = "spatial"
    spatial_cell_ids = spatial.obs_names.astype(str)
    n_reference = reference.n_obs
    combined = ad.concat(
        [reference, spatial],
        label="_spatial_explorer_scanvi_dataset",
        keys=["reference", "spatial"],
        index_unique=None,
    )

    SCVI.setup_anndata(combined, batch_key=batch_key, labels_key=label_key)
    scvi_model = SCVI(
        combined,
        n_latent=int(os.environ.get("SPATIAL_EXPLORER_SCANVI_N_LATENT", "10")),
        n_layers=int(os.environ.get("SPATIAL_EXPLORER_SCANVI_N_LAYERS", "1")),
    )
    accelerator = os.environ.get("SPATIAL_EXPLORER_SCANVI_ACCELERATOR", "cpu")
    devices = os.environ.get("SPATIAL_EXPLORER_SCANVI_DEVICES", "1")
    batch_size = int(os.environ.get("SPATIAL_EXPLORER_SCANVI_BATCH_SIZE", "128"))
    scvi_epochs = int(os.environ.get("SPATIAL_EXPLORER_SCVI_EPOCHS", "20"))
    scanvi_epochs = int(os.environ.get("SPATIAL_EXPLORER_SCANVI_EPOCHS", "20"))
    scvi_model.train(
        max_epochs=scvi_epochs,
        accelerator=accelerator,
        devices=devices,
        batch_size=batch_size,
        train_size=0.9,
        enable_progress_bar=False,
        logger=False,
    )
    scanvi_model = SCANVI.from_scvi_model(
        scvi_model,
        unlabeled_category=unlabeled_category,
        labels_key=label_key,
    )
    scanvi_model.train(
        max_epochs=scanvi_epochs,
        accelerator=accelerator,
        devices=devices,
        batch_size=batch_size,
        train_size=0.9,
        enable_progress_bar=False,
        logger=False,
    )
    spatial_indices = np.arange(n_reference, n_reference + spatial.n_obs)
    labels = scanvi_model.predict(combined, indices=spatial_indices)
    table = pd.DataFrame({"cell_id": spatial_cell_ids, "predicted_celltype": pd.Series(labels).astype(str).to_numpy()})
    csv_path = out_dir / "scanvi_predictions.csv"
    table.to_csv(csv_path, index=False)
    return {
        "schema_version": CELL_TYPE_RESULT_SCHEMA_VERSION,
        "tool": "scanvi",
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "n_cells_predicted": int(len(table)),
        "n_genes_used": int(reference.n_vars),
        "output_csv": csv_path.as_posix(),
        "warnings": [
            f"bounded scANVI adapter: scvi_epochs={scvi_epochs}, scanvi_epochs={scanvi_epochs}, "
            f"max_reference_cells={max_reference_cells}, max_spatial_cells={max_spatial_cells}, max_genes={max_genes}"
        ],
    }


def run_scanpy_adapter(
    reference_h5ad: Path,
    spatial_h5ad: Path,
    out_dir: Path,
    label_column: str = "celltype",
    max_genes: int = 500,
    max_reference_cells: int = 5000,
) -> dict[str, Any]:
    """Run Scanpy ingest reference label transfer as a bounded annotation route."""
    import anndata as ad
    import numpy as np
    import scanpy as sc

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(13)
    if reference.n_obs > max_reference_cells:
        keep = np.sort(rng.choice(reference.n_obs, size=max_reference_cells, replace=False))
        reference = reference[keep, :].copy()
    max_spatial_cells = int(os.environ.get("SPATIAL_EXPLORER_SCANPY_MAX_SPATIAL_CELLS", "2000"))
    if max_spatial_cells > 0 and spatial.n_obs > max_spatial_cells:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spatial_cells, replace=False))
        spatial = spatial[keep, :].copy()

    reference = _normalize_for_scanpy_ingest(reference)
    spatial = _normalize_for_scanpy_ingest(spatial)
    reference.obs[label_column] = reference.obs[label_column].astype(str).astype("category")

    n_pcs = min(
        int(os.environ.get("SPATIAL_EXPLORER_SCANPY_N_PCS", "30")),
        max(1, reference.n_obs - 1),
        max(1, reference.n_vars - 1),
    )
    n_neighbors = min(
        int(os.environ.get("SPATIAL_EXPLORER_SCANPY_N_NEIGHBORS", "15")),
        max(1, reference.n_obs - 1),
    )
    sc.tl.pca(reference, n_comps=n_pcs, svd_solver="arpack", random_state=13)
    sc.pp.neighbors(reference, n_neighbors=n_neighbors, n_pcs=n_pcs, random_state=13)
    sc.tl.ingest(
        spatial,
        reference,
        obs=label_column,
        embedding_method="pca",
        labeling_method="knn",
    )
    if label_column not in spatial.obs:
        raise ValueError("Scanpy ingest did not write predicted labels to spatial.obs")
    labels = spatial.obs[label_column].astype(str)
    table = pd.DataFrame({"cell_id": spatial.obs_names.astype(str), "predicted_celltype": labels.to_numpy()})
    csv_path = out_dir / "scanpy_predictions.csv"
    table.to_csv(csv_path, index=False)
    return {
        "schema_version": CELL_TYPE_RESULT_SCHEMA_VERSION,
        "tool": "scanpy",
        "mode": "scanpy_ingest_reference_label_transfer",
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "n_cells_predicted": int(len(table)),
        "n_genes_used": int(reference.n_vars),
        "output_csv": csv_path.as_posix(),
        "warnings": [
            f"bounded Scanpy ingest adapter: n_pcs={n_pcs}, n_neighbors={n_neighbors}, "
            f"max_reference_cells={max_reference_cells}, max_spatial_cells={max_spatial_cells}, max_genes={max_genes}",
            "Scanpy ingest is reference label transfer route evidence, not a standalone marker-discovery benchmark",
        ],
    }


def run_tangram_adapter(
    reference_h5ad: Path,
    spatial_h5ad: Path,
    out_dir: Path,
    label_column: str = "celltype",
    max_genes: int = 500,
    max_reference_cells: int = 5000,
) -> dict[str, Any]:
    """Run Tangram cluster-mode label transfer and annotate by max projected probability."""
    import anndata as ad
    import numpy as np
    import tangram as tg

    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ad.read_h5ad(reference_h5ad)
    spatial = ad.read_h5ad(spatial_h5ad)
    if label_column not in reference.obs:
        raise ValueError(f"reference h5ad missing label column: {label_column}")
    reference = reference[reference.obs[label_column].notna()].copy()
    if reference.n_obs == 0:
        raise ValueError("reference h5ad has no labeled cells after filtering")

    common_genes = reference.var_names.intersection(spatial.var_names)
    if len(common_genes) == 0:
        raise ValueError("reference and spatial h5ad have no overlapping genes")
    reference = reference[:, common_genes].copy()
    spatial = spatial[:, common_genes].copy()
    reference = _select_hvg(reference, max_genes=max_genes)
    spatial = spatial[:, reference.var_names].copy()

    rng = np.random.default_rng(13)
    if reference.n_obs > max_reference_cells:
        keep = np.sort(rng.choice(reference.n_obs, size=max_reference_cells, replace=False))
        reference = reference[keep, :].copy()
    max_spatial_cells = int(os.environ.get("SPATIAL_EXPLORER_TANGRAM_MAX_SPATIAL_CELLS", "2000"))
    if max_spatial_cells > 0 and spatial.n_obs > max_spatial_cells:
        keep = np.sort(rng.choice(spatial.n_obs, size=max_spatial_cells, replace=False))
        spatial = spatial[keep, :].copy()

    reference.obs[label_column] = reference.obs[label_column].astype(str)
    genes = list(reference.var_names.astype(str))
    tg.pp_adatas(reference, spatial, genes=genes, gene_to_lowercase=False)
    adata_map = tg.map_cells_to_space(
        reference,
        spatial,
        cluster_label=label_column,
        mode="clusters",
        device=os.environ.get("SPATIAL_EXPLORER_TANGRAM_DEVICE", "cpu"),
        num_epochs=int(os.environ.get("SPATIAL_EXPLORER_TANGRAM_EPOCHS", "100")),
        verbose=False,
        random_state=13,
        density_prior=os.environ.get("SPATIAL_EXPLORER_TANGRAM_DENSITY_PRIOR", "uniform"),
    )
    tg.project_cell_annotations(adata_map, spatial, annotation=label_column)
    probabilities = spatial.obsm["tangram_ct_pred"]
    labels = probabilities.idxmax(axis=1).astype(str)
    table = pd.DataFrame({"cell_id": spatial.obs_names.astype(str), "predicted_celltype": labels.to_numpy()})
    csv_path = out_dir / "tangram_predictions.csv"
    table.to_csv(csv_path, index=False)
    return {
        "schema_version": CELL_TYPE_RESULT_SCHEMA_VERSION,
        "tool": "tangram",
        "reference_h5ad": reference_h5ad.as_posix(),
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "label_column": label_column,
        "n_cells_predicted": int(len(table)),
        "n_genes_used": int(reference.n_vars),
        "output_csv": csv_path.as_posix(),
        "warnings": [
            f"bounded Tangram adapter: epochs={os.environ.get('SPATIAL_EXPLORER_TANGRAM_EPOCHS', '100')}, "
            f"max_reference_cells={max_reference_cells}, max_spatial_cells={max_spatial_cells}, max_genes={max_genes}"
        ],
    }


CELL_TYPE_ADAPTERS: dict[str, CellTypeAdapter] = {
    "celldex": run_celldex_adapter,
    "celltypist": run_celltypist_adapter,
    "celltrek": run_celltrek_adapter,
    "rctd": run_rctd_adapter,
    "scanpy": run_scanpy_adapter,
    "scanvi": run_scanvi_adapter,
    "seurat": run_seurat_adapter,
    "sctype": run_sctype_adapter,
    "spatialanno": run_spatialanno_adapter,
    "stamapper": run_stamapper_adapter,
    "singler": run_singler_adapter,
    "tangram": run_tangram_adapter,
}


def run_cell_type_adapter(
    *,
    tool_id: str,
    reference_h5ad: Path,
    spatial_h5ad: Path,
    out_dir: Path,
    label_column: str = "celltype",
    max_genes: int = 500,
    max_reference_cells: int = 5000,
) -> Path:
    if tool_id not in CELL_TYPE_ADAPTERS:
        known = ", ".join(sorted(CELL_TYPE_ADAPTERS))
        raise ValueError(f"unknown cell type adapter {tool_id!r}; known adapters: {known}")
    payload = CELL_TYPE_ADAPTERS[tool_id](
        reference_h5ad,
        spatial_h5ad,
        out_dir,
        label_column,
        max_genes,
        max_reference_cells,
    )
    if payload.get("schema_version") != CELL_TYPE_RESULT_SCHEMA_VERSION:
        raise ValueError(f"cell type adapter {tool_id!r} returned invalid schema_version")
    if payload.get("tool") != tool_id:
        raise ValueError(f"cell type adapter {tool_id!r} returned mismatched tool id")
    warnings = payload.get("warnings", [])
    if isinstance(warnings, str):
        payload["warnings"] = [warnings]
    elif warnings is None:
        payload["warnings"] = []
    elif not isinstance(warnings, list):
        payload["warnings"] = [str(warnings)]
    return _write_json(out_dir / f"{tool_id}_cell_type_result.v1.json", payload)
