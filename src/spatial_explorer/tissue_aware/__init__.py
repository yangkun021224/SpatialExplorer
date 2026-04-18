"""
tissue_aware — Tissue-Aware Spatial Analysis Module

Core differentiator from CellVoyager: H&E morphology-guided
hypothesis generation and spatial analysis.
"""
from .morphology_analyzer import TissueMorphologyAnalyzer
from .region_mapper import RegionMapper
from .spatial_planner import MultiScaleSpatialPlanner, SpatialScale
from .spatial_validator import SpatialValidator
from .summary import get_morphology_summary

__all__ = ["TissueMorphologyAnalyzer", "RegionMapper",
           "MultiScaleSpatialPlanner", "SpatialScale",
           "SpatialValidator", "get_morphology_summary"]
