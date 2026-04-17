"""DataScoutAgent package (Phase 3): data-feature-driven tool selection.

Modules:
- data_profile: DataProfile dataclass + binning helpers
- data_profiler: DataProfiler (deterministic AnnData -> DataProfile)
- (future) topology_classifier: LLM-based topology inference (Task 3.2)
- (future) data_scout_agent: Orchestration layer (Task 3.4)
"""
from spatial_explorer.data_scout.data_profile import (
    DataProfile,
    bin_scale,
    bin_sparsity,
)
from spatial_explorer.data_scout.data_profiler import DataProfiler

__all__ = ["DataProfile", "DataProfiler", "bin_scale", "bin_sparsity"]
