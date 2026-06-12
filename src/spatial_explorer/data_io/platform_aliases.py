"""Canonical platform aliases used by profiling and tool matching."""
from __future__ import annotations


_PLATFORM_ALIASES = {
    # BenchmarkST family-specific loaders expose source-aware platform names,
    # while downstream tool matching expects technology-level platform names.
    "benchmarkst_her2st": "visium",
    "benchmarkst_mhypo": "merfish",
    "benchmarkst_mpfc": "starmap",
    # iSTBench names 10x Visium rows explicitly; matching/tools use "visium".
    "10x_visium": "visium",
}


def canonical_platform(platform: str | None) -> str:
    """Return the technology-level platform name for matching and prompts."""
    if platform is None:
        return "unknown"
    key = str(platform).strip().lower()
    if not key:
        return "unknown"
    return _PLATFORM_ALIASES.get(key, key)
