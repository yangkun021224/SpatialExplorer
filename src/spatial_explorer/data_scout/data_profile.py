"""DataProfile dataclass for structured data characterization.

Produced by DataProfiler, consumed by TopologyClassifier + ToolMatcher (Phase 3).
Pure data container — no logic, no LLM calls.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class DataProfile:
    """Structured characterization of a spatial transcriptomics AnnData object.

    All fields are deterministic — produced by DataProfiler.profile(adata).
    Used downstream by TopologyClassifier (LLM) and ToolMatcher (Python rules).
    """
    n_obs: int
    n_vars: int
    zero_ratio: float
    median_umi: float

    spatial_bbox_width: float
    spatial_bbox_height: float
    spot_density: float
    platform_guess: str
    platform_confidence: str

    # ── Spatial autocorrelation (top 20 genes by Moran's I from 200 HVG pool) ──
    morans_I_top20_mean: float
    morans_I_top20_max: float
    morans_I_top20_min: float
    morans_I_top5_genes: dict[str, float] = field(default_factory=dict)
    # Phase 5.x P5X-2: diagnostic status for Moran's I computation.
    # - "ok": computed successfully (values may still be zero on genuinely
    #   aspatial datasets — distinguish by whether top5 dict is populated)
    # - "failed_import": scanpy/squidpy unavailable
    # - "failed_timeout": computation exceeded a timeout budget (reserved;
    #   squidpy lacks native timeout support so currently unused)
    # - "failed_unknown": other exception (empty obsm, sparse-matrix OOM, etc.)
    morans_computation_status: str = "ok"

    has_he_image: bool = False
    has_reference_scrna: bool = False
    has_ground_truth: bool = False
    ground_truth_col: str | None = None
    ground_truth_n_classes: int | None = None
    # Blind K estimate (silhouette over KMeans) for genuinely unlabeled data — 16.11.
    # Used as the domain count ONLY when there is no usable ground truth; never from GT.
    suggested_n_classes: int | None = None

    species_guess: str = "unknown"
    species_confidence: str = "low"

    scale_bin: str = "medium"
    sparsity_bin: str = "medium"

    dataset_name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to plain dict for JSON persistence."""
        return asdict(self)


def bin_scale(n_obs: int) -> str:
    """Bin spot count into small/medium/large/xlarge."""
    if n_obs < 1000:
        return "small"
    if n_obs < 10000:
        return "medium"
    if n_obs < 50000:
        return "large"
    return "xlarge"


def bin_sparsity(zero_ratio: float) -> str:
    """Bin zero-ratio into low/medium/high.

    - low: < 0.85 (dense data, e.g. bulk)
    - medium: 0.85-0.95 (typical Visium)
    - high: > 0.95 (Slide-seq/Stereo-seq single-cell resolution)
    """
    if zero_ratio < 0.85:
        return "low"
    if zero_ratio < 0.95:
        return "medium"
    return "high"
