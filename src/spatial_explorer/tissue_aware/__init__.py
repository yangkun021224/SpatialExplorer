"""
tissue_aware — Tissue-Aware Spatial Analysis Module

Core differentiator from CellVoyager: H&E morphology-guided
hypothesis generation and spatial analysis.
"""
from .morphology_analyzer import TissueMorphologyAnalyzer
from .region_mapper import RegionMapper

__all__ = ["TissueMorphologyAnalyzer", "RegionMapper"]
