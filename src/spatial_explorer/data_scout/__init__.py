"""DataScoutAgent package (Phase 3): data-feature-driven tool selection.

Modules:
- data_profile: DataProfile dataclass + binning helpers
- data_profiler: DataProfiler (deterministic AnnData -> DataProfile)
- topology_result: TopologyResult dataclass + label enums
- topology_classifier: TopologyClassifier (LLM-based topology inference)
- scout_report: DataScoutReport unified output
- data_scout_agent: DataScoutAgent orchestrator (Task 3.4)
"""
from spatial_explorer.data_scout.data_profile import (
    DataProfile,
    bin_scale,
    bin_sparsity,
)
from spatial_explorer.data_scout.data_profiler import DataProfiler
from spatial_explorer.data_scout.topology_classifier import TopologyClassifier
from spatial_explorer.data_scout.topology_result import (
    TopologyResult,
    VALID_TOPOLOGIES,
    VALID_CONFIDENCES,
)
from spatial_explorer.data_scout.scout_report import (
    DataScoutReport,
    SCOUT_REPORT_VERSION,
)
from spatial_explorer.data_scout.data_scout_agent import (
    DataScoutAgent,
    DEFAULT_SCOUT_CATEGORIES,
)
from spatial_explorer.data_scout.dataset_intake import (
    CORE8_FUNCTIONS,
    DatasetIntakeContract,
    DatasetIntakeResources,
    FunctionReadiness,
    build_core8_plan_steps,
    build_dataset_intake_contract,
)

__all__ = [
    "DataProfile",
    "DataProfiler",
    "bin_scale",
    "bin_sparsity",
    "TopologyClassifier",
    "TopologyResult",
    "VALID_TOPOLOGIES",
    "VALID_CONFIDENCES",
    "DataScoutReport",
    "SCOUT_REPORT_VERSION",
    "DataScoutAgent",
    "DEFAULT_SCOUT_CATEGORIES",
    "CORE8_FUNCTIONS",
    "DatasetIntakeContract",
    "DatasetIntakeResources",
    "FunctionReadiness",
    "build_core8_plan_steps",
    "build_dataset_intake_contract",
]
