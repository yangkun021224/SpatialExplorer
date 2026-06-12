"""PlatformContext: structured data description for downstream LLM agents.

Produced by DataAnalystAgent (or built directly from spatial_metadata),
injected into Planner and Analyst prompts so they know:
- What kind of data this is (targeted panel vs whole transcriptome)
- What NOT to do (e.g., don't do HVG on 280-gene Xenium)
- Coordinate system details
- Available ground truth
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any

from spatial_explorer.data_io.platform_aliases import canonical_platform
from spatial_explorer.ground_truth import ground_truth_n_classes


@dataclass
class PlatformContext:
    """Platform-specific context injected into Planner/Analyst prompts."""

    platform: str
    n_obs: int
    n_vars: int
    resolution_um: float
    coord_unit: str = "um"

    is_targeted_panel: bool = False
    skip_hvg_selection: bool = False
    resolution_category: str = "spot"  # "spot" / "single_cell" / "bead" / "bin"

    sparsity: float = 0.0
    median_counts_per_cell: float = 0.0
    coord_range_x: tuple[float, float] = (0.0, 0.0)
    coord_range_y: tuple[float, float] = (0.0, 0.0)

    has_he_image: bool = False
    has_ground_truth: bool = False
    ground_truth_col: str | None = None
    ground_truth_n_classes: int | None = None

    platform_notes: list[str] = field(default_factory=list)
    validation_status: str = "passed"  # "passed" / "fixed" / "failed"
    fixes_applied: list[str] = field(default_factory=list)

    def to_prompt_section(self) -> str:
        """Format as markdown section for injection into LLM prompts."""
        lines = [
            "## PLATFORM CONTEXT (from DataAnalystAgent)",
            f"- Platform: {self.platform}",
            f"- Resolution: {self.resolution_category} ({self.resolution_um}μm)",
            f"- Gene panel: {'targeted' if self.is_targeted_panel else 'whole_transcriptome'} ({self.n_vars} genes)",
            f"- Cells/spots: {self.n_obs:,}",
            f"- Sparsity: {self.sparsity:.1%}",
            f"- Coordinates: {self.coord_unit}, "
            f"x=[{self.coord_range_x[0]:.0f}, {self.coord_range_x[1]:.0f}], "
            f"y=[{self.coord_range_y[0]:.0f}, {self.coord_range_y[1]:.0f}]",
            f"- H&E available: {self.has_he_image}",
            f"- Ground truth: {self.ground_truth_col or 'none'}"
            + (f" ({self.ground_truth_n_classes} classes)" if self.ground_truth_n_classes else ""),
            f"- Data validation: {self.validation_status}",
        ]

        if self.fixes_applied:
            lines.append(f"- Fixes applied: {', '.join(self.fixes_applied)}")

        if self.platform_notes:
            lines.append("")
            lines.append("### IMPORTANT notes for code generation:")
            for note in self.platform_notes:
                lines.append(f"- {note}")

        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_adata(
        cls,
        adata,
        platform: str,
        ground_truth_col: str | None = None,
        validation_status: str = "passed",
        fixes_applied: list[str] | None = None,
    ) -> "PlatformContext":
        """Build PlatformContext directly from an AnnData object."""
        import numpy as np

        n_obs, n_vars = adata.shape
        is_targeted = n_vars < 500
        platform = canonical_platform(platform)

        # Resolution category
        res_cat = _infer_resolution_category(platform)

        # Sparsity
        if hasattr(adata.X, "nnz"):
            total = adata.X.shape[0] * adata.X.shape[1]
            sparsity = 1.0 - (adata.X.nnz / total) if total > 0 else 0.0
        else:
            sparsity = 0.0

        # Coordinate range
        coord_range_x = (0.0, 0.0)
        coord_range_y = (0.0, 0.0)
        if "spatial" in adata.obsm:
            coords = np.asarray(adata.obsm["spatial"])
            if coords.shape[0] > 0 and not np.isnan(coords).all():
                valid = ~np.isnan(coords).any(axis=1)
                if valid.any():
                    c = coords[valid]
                    coord_range_x = (float(c[:, 0].min()), float(c[:, 0].max()))
                    coord_range_y = (float(c[:, 1].min()), float(c[:, 1].max()))

        # Median counts
        median_counts = 0.0
        try:
            if hasattr(adata.X, "sum"):
                counts = np.asarray(adata.X.sum(axis=1)).ravel()
                median_counts = float(np.median(counts))
        except Exception:
            pass

        # H&E
        spatial_meta = adata.uns.get("spatial_metadata", {}) or {}
        has_he = bool(spatial_meta.get("has_he", False))
        resolution_um = float(spatial_meta.get("resolution_um", 0.0))
        coord_unit = str(spatial_meta.get("coord_unit", "um") or "um")

        # Ground truth
        has_gt = ground_truth_col is not None and ground_truth_col in adata.obs.columns
        gt_n_classes = None
        if has_gt:
            gt_n_classes = ground_truth_n_classes(adata.obs[ground_truth_col])

        # Platform notes
        notes = _build_platform_notes(platform, n_vars, is_targeted, has_he, res_cat)

        return cls(
            platform=platform,
            n_obs=n_obs,
            n_vars=n_vars,
            resolution_um=resolution_um,
            coord_unit=coord_unit,
            is_targeted_panel=is_targeted,
            skip_hvg_selection=is_targeted,
            resolution_category=res_cat,
            sparsity=sparsity,
            median_counts_per_cell=median_counts,
            coord_range_x=coord_range_x,
            coord_range_y=coord_range_y,
            has_he_image=has_he,
            has_ground_truth=has_gt,
            ground_truth_col=ground_truth_col if has_gt else None,
            ground_truth_n_classes=gt_n_classes,
            platform_notes=notes,
            validation_status=validation_status,
            fixes_applied=fixes_applied or [],
        )

    @classmethod
    def empty(cls, platform: str = "unknown") -> "PlatformContext":
        """Return a degraded context when Agent fails."""
        return cls(
            platform=platform,
            n_obs=0,
            n_vars=0,
            resolution_um=0.0,
            validation_status="failed",
            platform_notes=["DataAnalystAgent failed — platform context unavailable"],
        )


def _infer_resolution_category(platform: str) -> str:
    """Map platform to resolution category."""
    platform = canonical_platform(platform)
    mapping = {
        "visium": "spot",
        "visium_hd": "bin",
        "xenium": "single_cell",
        "merfish": "single_cell",
        "starmap": "single_cell",
        "slide_seq": "bead",
        "stereo_seq": "bin",
        "cosmx": "single_cell",
    }
    return mapping.get(platform, "spot")


def _build_platform_notes(
    platform: str, n_vars: int, is_targeted: bool, has_he: bool, res_cat: str
) -> list[str]:
    """Generate platform-specific notes for LLM code generation."""
    platform = canonical_platform(platform)
    notes = []

    if is_targeted:
        notes.append(
            f"This is a {n_vars}-gene TARGETED PANEL — "
            f"DO NOT perform HVG selection or standard PCA. Use all genes directly."
        )

    if res_cat == "single_cell":
        notes.append(
            "Single-cell resolution — use cell-level analysis methods "
            "(niche analysis, cell type annotation), not spot-level domain detection."
        )
    elif res_cat == "bead":
        notes.append(
            "Bead-level resolution (~10μm) — each bead captures 1-5 cells. "
            "Suitable for spatial domain detection but not single-cell methods."
        )

    if not has_he:
        notes.append("No H&E image available — VLM morphology analysis will be skipped.")

    # Platform-specific
    if platform == "merfish":
        notes.append(
            "MERFISH expression values are NORMALIZED (not raw counts) — "
            "DO NOT apply sc.pp.normalize_total() or sc.pp.log1p()."
        )
        notes.append("Blank control probes have been removed from the expression matrix.")
    elif platform == "xenium":
        notes.append(
            "Xenium coordinates are in microns (verified). "
            "Do NOT use sc.pl.spatial(spot_size=...) — use scatter plots instead."
        )
    elif platform == "starmap":
        notes.append(
            "STARmap is cell-level spatial transcriptomics — treat observations "
            "as cells and avoid spot-only assumptions."
        )
    elif platform == "slide_seq":
        notes.append(
            "Slide-seq has very high sparsity (>98%) — "
            "consider filtering genes with < 10 expressing beads before analysis."
        )
    elif platform == "stereo_seq":
        notes.append(
            "Stereo-seq MOSTA data contains multiple organ systems — "
            "topology is 'mixed'. The 'annotation' column has 23 organ/tissue categories."
        )
    elif platform == "cosmx":
        notes.append(
            "CosMx coordinates were converted from pixels (×0.18 μm/pixel). "
            "Y-axis values may be very large (>25,000 μm) — this is normal."
        )

    return notes
