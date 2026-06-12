"""SpatialExplorer: Hypothesis-Driven Autonomous Spatial Transcriptomics Agent."""

from __future__ import annotations

from importlib import import_module
from typing import Any

from spatial_explorer._compat import configure_dask_dataframe_backend


configure_dask_dataframe_backend()

_LAZY_EXPORTS = {
    "SpatialToolkit": ("spatial_explorer.scomni_wrapper", "SpatialToolkit"),
    "SpatialAnalysisAgent": ("spatial_explorer.agent", "SpatialAnalysisAgent"),
    "SpatialFindingVerifier": ("spatial_explorer.verification", "SpatialFindingVerifier"),
    "SkillManager": ("spatial_explorer.skills", "SkillManager"),
    "ToolSelector": ("spatial_explorer.tool_registry.tool_selector", "ToolSelector"),
    "PlannerAgent": ("spatial_explorer.agents", "PlannerAgent"),
    "AnalystAgent": ("spatial_explorer.agents", "AnalystAgent"),
    "InterpreterAgent": ("spatial_explorer.agents", "InterpreterAgent"),
    "KnowledgeValidator": ("spatial_explorer.agents", "KnowledgeValidator"),
    "Orchestrator": ("spatial_explorer.agents", "Orchestrator"),
}

__all__ = list(_LAZY_EXPORTS)


def __getattr__(name: str) -> Any:
    if name not in _LAZY_EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attr_name = _LAZY_EXPORTS[name]
    attr = getattr(import_module(module_name), attr_name)
    globals()[name] = attr
    return attr
