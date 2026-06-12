"""Factory function and loader registry for multi-platform data loading.

Auto-detection iterates loaders in priority order (most specific first).
Explicit platform= bypasses detection.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from spatial_explorer.data_io.base_loader import BaseLoader

if TYPE_CHECKING:
    import anndata as ad


def _build_registry() -> list[BaseLoader]:
    """Lazily construct the loader registry in priority order.

    Order: most specific format signatures first, generic fallbacks last.
    Import errors are caught per-loader so missing optional deps don't
    break the entire registry.
    """
    registry: list[BaseLoader] = []

    try:
        from spatial_explorer.data_io.loaders.xenium_loader import XeniumLoader
        registry.append(XeniumLoader())
    except ImportError:
        pass

    try:
        from spatial_explorer.data_io.loaders.visium_hd_loader import VisiumHDLoader
        registry.append(VisiumHDLoader())
    except ImportError:
        pass

    try:
        from spatial_explorer.data_io.loaders.cosmx_loader import CosMxLoader
        registry.append(CosMxLoader())
    except ImportError:
        pass

    try:
        from spatial_explorer.data_io.loaders.benchmarkst_tabular_loader import (
            BenchmarkSTHer2STLoader,
            BenchmarkSTMerfishHypothalamusLoader,
            BenchmarkSTStarMapMPFCLoader,
        )
        registry.append(BenchmarkSTHer2STLoader())
        registry.append(BenchmarkSTMerfishHypothalamusLoader())
        registry.append(BenchmarkSTStarMapMPFCLoader())
    except ImportError:
        pass

    try:
        from spatial_explorer.data_io.loaders.merfish_loader import MERFISHLoader
        registry.append(MERFISHLoader())
    except ImportError:
        pass

    try:
        from spatial_explorer.data_io.loaders.slide_seq_loader import SlideSeqLoader
        registry.append(SlideSeqLoader())
    except ImportError:
        pass

    try:
        from spatial_explorer.data_io.loaders.stereo_seq_loader import StereoSeqLoader
        registry.append(StereoSeqLoader())
    except ImportError:
        pass

    try:
        from spatial_explorer.data_io.loaders.starmap_loader import StarmapLoader
        registry.append(StarmapLoader())
    except ImportError:
        pass

    try:
        from spatial_explorer.data_io.loaders.visium_loader import VisiumLoader
        registry.append(VisiumLoader())
    except ImportError:
        pass

    return registry


_REGISTRY: list[BaseLoader] | None = None


def _get_registry() -> list[BaseLoader]:
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = _build_registry()
    return _REGISTRY


_PLATFORM_TO_LOADER_NAME: dict[str, str] = {
    "visium": "visium",
    "visium_hd": "visium_hd",
    "xenium": "xenium",
    "merfish": "merfish",
    "benchmarkst_her2st": "benchmarkst_her2st",
    "benchmarkst_mhypo": "benchmarkst_mhypo",
    "benchmarkst_mpfc": "benchmarkst_mpfc",
    "slide_seq": "slide_seq",
    "stereo_seq": "stereo_seq",
    "starmap": "starmap",
    "cosmx": "cosmx",
}


def load_dataset(
    path: str | Path,
    platform: str | None = None,
    **kwargs,
) -> "ad.AnnData":
    """Load a spatial transcriptomics dataset.

    Args:
        path: Directory or file path to the dataset.
        platform: Explicit platform name. If None, auto-detects by
            iterating the loader registry in priority order.
        **kwargs: Passed to the loader's load() method. Common kwargs:
            bin_size_um (int): For Visium HD (default 8).
            subsample_n (int): For Stereo-seq (default 100_000).

    Returns:
        AnnData with standardized spatial_metadata and micron coordinates.

    Raises:
        ValueError: If no loader can handle the path.
    """
    path = Path(path)
    registry = _get_registry()

    if platform is not None:
        target_name = _PLATFORM_TO_LOADER_NAME.get(platform, platform)
        for loader in registry:
            if loader.name == target_name:
                return loader.load(path, **kwargs)
        raise ValueError(
            f"No loader registered for platform '{platform}'. "
            f"Available: {[l.name for l in registry]}"
        )

    for loader in registry:
        try:
            if loader.detect_format(path):
                print(f"  [data_io] Auto-detected platform: {loader.name}")
                return loader.load(path, **kwargs)
        except Exception:
            continue

    raise ValueError(
        f"No loader could auto-detect the format at '{path}'. "
        f"Try specifying --platform explicitly. "
        f"Checked: {[l.name for l in registry]}"
    )
