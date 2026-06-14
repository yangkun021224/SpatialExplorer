"""Programmatic registry for the iSTBench multi-slice benchmark."""
from __future__ import annotations

import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
_IST_ROOT_CANDIDATES = (
    PROJECT_ROOT / "data" / "datasets" / "SDD" / "iSTBench",
    PROJECT_ROOT / "data" / "datasets" / "iSTBench",
)
IST_ROOT = next((path for path in _IST_ROOT_CANDIDATES if path.exists()), _IST_ROOT_CANDIDATES[0])
IST_DATA_ROOT = IST_ROOT / "iSTBench_dataset" / "Data"


def _slug(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^0-9a-z]+", "_", value)
    value = re.sub(r"_+", "_", value).strip("_")
    return value


def _entry(
    *,
    dataset_raw: str,
    platform: str,
    tissue_context: str,
    tissue_type: str = "brain",
    n_obs: int,
    n_vars: int,
    n_slices: int,
    task_family: str = "multi_slice_integration_clustering",
    role: str = "multi_slice_validation",
    slice_mode: str = "multi",
    evidence_tier: str = "official_repo_analysis_csv",
    note: str = "",
) -> tuple[str, dict[str, object]]:
    key = f"istbench_{_slug(dataset_raw)}"
    base = IST_DATA_ROOT / dataset_raw
    combined_h5ad = base / "sample_all_data" / "Slices_combind_data.h5ad"
    rds_path = base / "sample_all_data" / "Slices_combind_data.RDS"
    return key, {
        "benchmark": "iSTBench",
        "dataset_raw": dataset_raw,
        "dataset_key": key,
        "platform": platform,
        "platform_family": platform,
        "task_family": task_family,
        "role": role,
        "slice_mode": slice_mode,
        "formal_use": "validation_multi_slice" if role != "slice_representation_only" else "slice_representation_only",
        "evidence_tier": evidence_tier,
        "data_path": str(combined_h5ad),
        "current_data_path": str(base),
        "source_archive_path": str(base),
        "source_bundle_path": str(rds_path),
        "combined_h5ad_path": str(combined_h5ad),
        "ground_truth_col": "original_domain",
        "slice_col": "slices",
        "spatial_key": "spatial",
        "coordinate_cols": ["X", "Y"],
        "native_obs_cols": ["X", "Y", "barcode", "original_domain", "slices"],
        "n_obs": n_obs,
        "n_vars": n_vars,
        "n_slices": n_slices,
        "tissue_type": tissue_type,
        "tissue_context": tissue_context,
        "paper_summary": (
            "iSTBench multi-slice benchmark. "
            "Combined H5AD stores slice batch in obs['slices'] and domain GT in obs['original_domain']."
        ),
        "loader_kind": "istbench_combined_h5ad_multislice",
        "note": note,
    }


def _slice_rep_entry() -> tuple[str, dict[str, object]]:
    dataset_raw = "TNBC"
    key = f"istbench_{_slug(dataset_raw)}"
    base = IST_DATA_ROOT / dataset_raw
    combined_h5ad = base / "sample_all_data" / "Slices_combind_data.h5ad"
    return key, {
        "benchmark": "iSTBench",
        "dataset_raw": dataset_raw,
        "dataset_key": key,
        "platform": "mibi_tof",
        "platform_family": "mibi_tof",
        "task_family": "slice_representation",
        "role": "slice_representation_only",
        "slice_mode": "multi",
        "formal_use": "slice_representation_only",
        "evidence_tier": "official_repo_analysis_csv",
        "data_path": str(combined_h5ad),
        "current_data_path": str(base),
        "source_archive_path": str(base),
        "source_bundle_path": str(base / "sample_all_data" / "Slices_combind_data.RDS"),
        "combined_h5ad_path": str(combined_h5ad),
        "ground_truth_col": "original_domain",
        "slice_col": "slices",
        "spatial_key": "spatial",
        "coordinate_cols": ["X", "Y"],
        "native_obs_cols": ["X", "Y", "barcode", "celltype", "original_domain", "slices", "slices_class"],
        "n_obs": 197678,
        "n_vars": 36,
        "n_slices": 40,
        "tissue_type": "breast",
        "tissue_context": "iSTBench TNBC slice-representation benchmark",
        "paper_summary": (
            "iSTBench TNBC slice-representation benchmark. "
            "Use only for slice-representation tasks, not clustering/integration."
        ),
        "loader_kind": "istbench_tnbc_slice_representation_h5ad",
        "note": "Slice-representation only row; not a clustering/integration target.",
    }


def build_istbench_datasets() -> dict[str, dict[str, object]]:
    """Return dataset specs for the 18 multi-slice iSTBench validation rows plus TNBC."""
    datasets: dict[str, dict[str, object]] = {}

    entries = [
        ("BaristaSeq", "baristaseq", "BaristaSeq", 5257, 79, 3),
        ("DLPFC_sample1", "10x_visium", "10X Visium / DLPFC sample 1", 17985, 33538, 4),
        ("DLPFC_sample2", "10x_visium", "10X Visium / DLPFC sample 2", 15101, 33538, 4),
        ("DLPFC_sample3", "10x_visium", "10X Visium / DLPFC sample 3", 14243, 33538, 4),
        ("MERFISH", "merfish", "MERFISH preoptic / mouse brain integration", 28317, 155, 5),
        ("MERFISH_Brain_S2", "merfish", "MERFISH brain sample S2", 40484, 374, 2),
        ("MERFISH_Brain_S3", "merfish", "MERFISH brain sample S3", 35347, 374, 2),
        ("MERFISH_Brain_S4", "merfish", "MERFISH brain sample S4", 31508, 374, 3),
        ("MERFISH_Brain_S5", "merfish", "MERFISH brain sample S5", 29371, 374, 3),
        ("MERFISH_Brain_S6", "merfish", "MERFISH brain sample S6", 25907, 374, 3),
        ("MERFISH_Brain_S7", "merfish", "MERFISH brain sample S7", 32792, 374, 3),
        ("MERFISH_Brain_S8", "merfish", "MERFISH brain sample S8", 38338, 374, 3),
        ("MERFISH_Brain_S9", "merfish", "MERFISH brain sample S9", 33868, 374, 3),
        ("MERFISH_Brain_S10", "merfish", "MERFISH brain sample S10", 28105, 374, 3),
        ("MERFISH_Brain_S11", "merfish", "MERFISH brain sample S11", 28955, 374, 3),
        ("MERFISH_Brain_S12", "merfish", "MERFISH brain sample S12", 33241, 374, 2),
        ("Mouse", "merfish", "MERFISH large-scale mouse benchmark", 161384, 254, 33),
        ("STARMap", "starmap", "STARmap multi-slice benchmark", 3190, 166, 3),
    ]
    for dataset_raw, platform, tissue_context, n_obs, n_vars, n_slices in entries:
        key, spec = _entry(
            dataset_raw=dataset_raw,
            platform=platform,
            tissue_context=tissue_context,
            n_obs=n_obs,
            n_vars=n_vars,
            n_slices=n_slices,
            note="Multi-slice benchmark axis; keep separate from single-slice DLPFC IDs.",
        )
        datasets[key] = spec

    key, spec = _slice_rep_entry()
    datasets[key] = spec
    return datasets


def get_istbench_spec(dataset: str) -> dict[str, object]:
    """Return the spec for a dataset key or raw dataset name."""
    datasets = build_istbench_datasets()
    if dataset in datasets:
        return datasets[dataset]
    for spec in datasets.values():
        if spec.get("dataset_raw") == dataset:
            return spec
    raise KeyError(f"dataset {dataset!r} not in iSTBench registry")


def load_istbench_dataset(dataset: str, *, backed: str | None = None):
    """Load one iSTBench combined H5AD and validate the multi-slice contract."""
    import anndata as ad

    spec = get_istbench_spec(dataset)
    path = Path(str(spec["combined_h5ad_path"]))
    if not path.exists():
        raise FileNotFoundError(path)
    adata = ad.read_h5ad(path, backed=backed)

    gt_col = str(spec["ground_truth_col"])
    slice_col = str(spec["slice_col"])
    spatial_key = str(spec["spatial_key"])
    for col in (gt_col, slice_col):
        if col not in adata.obs.columns:
            raise KeyError(f"{path} missing obs[{col!r}]")
    if spatial_key not in adata.obsm:
        raise KeyError(f"{path} missing obsm[{spatial_key!r}]")

    if backed is None:
        adata.obs[gt_col] = adata.obs[gt_col].astype(str).astype("category")
        adata.obs[slice_col] = adata.obs[slice_col].astype(str).astype("category")
        for col in list(adata.obs.columns):
            if str(adata.obs[col].dtype) == "object":
                adata.obs[col] = adata.obs[col].astype(str).astype("category")
        adata.uns["spatial_metadata"] = {
            "benchmark": "iSTBench",
            "platform": spec["platform"],
            "slice_col": slice_col,
            "ground_truth_col": gt_col,
            "spatial_key": spatial_key,
            "n_slices": spec["n_slices"],
            "task_family": spec["task_family"],
        }
    return adata


def load_istbench_datasets() -> dict[str, dict[str, object]]:
    """Compatibility alias used by file-path loaders and tests."""
    return build_istbench_datasets()
