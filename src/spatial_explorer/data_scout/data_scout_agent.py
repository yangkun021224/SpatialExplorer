"""DataScoutAgent: unified orchestrator combining Profiler + Classifier + Matcher.

Produces DataScoutReport — the Phase 3 core output that feeds Planner and
Debate agents via Orchestrator (Task 3.5).

Zero decision logic — this is pure composition. All intelligence is in
DataProfiler (Task 3.1, deterministic Python) and TopologyClassifier
(Task 3.2, LLM with temperature=0) and ToolMatcher (Task 3.3, deterministic
Python).
"""
from __future__ import annotations

import time
from typing import TYPE_CHECKING

from spatial_explorer.data_scout.data_profiler import DataProfiler
from spatial_explorer.data_scout.topology_classifier import TopologyClassifier
from spatial_explorer.data_scout.scout_report import DataScoutReport
from spatial_explorer.tool_registry.tool_selector import ToolSelector

if TYPE_CHECKING:
    import anndata as ad


# Default categories scouted for recommendations. Extensible in future.
DEFAULT_SCOUT_CATEGORIES = ("spatial_domain_detection",)


class DataScoutAgent:
    """Compose Profiler + Classifier + Matcher into a single DataScoutReport.

    Usage::

        scout = DataScoutAgent()
        report = scout.scout(adata, dataset_name="mouse_brain",
                             ground_truth_col="cluster", has_he_image=True)
        print(report.summary_lines())
        report.save_json("outputs/mouse_brain_20260101/scout_report.json")

    For testing, inject mocks::

        scout = DataScoutAgent(
            profiler=mock_profiler,
            classifier=mock_classifier,
            selector=mock_selector,
        )
    """

    def __init__(
        self,
        profiler: DataProfiler | None = None,
        classifier: TopologyClassifier | None = None,
        selector: ToolSelector | None = None,
        categories: tuple[str, ...] = DEFAULT_SCOUT_CATEGORIES,
        top_k_per_category: int = 5,
    ):
        """Initialize scout with optional dependency injection for testing.

        Args:
            profiler: DataProfiler instance. Default: new DataProfiler().
            classifier: TopologyClassifier. Default: new TopologyClassifier().
            selector: ToolSelector for matching. Default: new ToolSelector().
            categories: Tool categories to query. Default: only spatial_domain_detection.
            top_k_per_category: How many top tools per category. Default 5
                (bumped from 3 on 2026-04-23: top-3 truncation filtered STAGATE
                out of planner visibility on DLPFC because of benchmark
                tiebreaker; 5 gives planner the full front of the Pareto).
        """
        self._profiler = profiler if profiler is not None else DataProfiler()
        self._classifier = classifier if classifier is not None else TopologyClassifier()
        self._selector = selector if selector is not None else ToolSelector()
        self._categories = tuple(categories)
        self._top_k = top_k_per_category

    def scout(
        self,
        adata: "ad.AnnData",
        dataset_name: str,
        ground_truth_col: str | None = None,
        has_he_image: bool = False,
        has_reference_scrna: bool = False,
        morphology_summary: str | None = None,
    ) -> DataScoutReport:
        """Run full Profiler -> Classifier -> Matcher pipeline.

        Args:
            adata: AnnData object (same contract as DataProfiler.profile).
            dataset_name: Identifier (e.g., "mouse_brain").
            ground_truth_col: Optional GT column in adata.obs.
            has_he_image: Caller-provided HE availability.
            has_reference_scrna: Caller-provided scRNA reference availability.
            morphology_summary: Optional H&E-derived morphology text
                (from tissue_aware.get_morphology_summary). When provided,
                threaded into TopologyClassifier so the topology label can
                incorporate visual histology evidence (Task 4.4-d).

        Returns:
            DataScoutReport ready for persistence or Planner consumption.
        """
        elapsed: dict[str, float] = {}

        # Step 1: Profile (deterministic, ~10s for Moran's I)
        t0 = time.time()
        profile = self._profiler.profile(
            adata,
            dataset_name=dataset_name,
            ground_truth_col=ground_truth_col,
            has_he_image=has_he_image,
            has_reference_scrna=has_reference_scrna,
        )
        elapsed["profile_s"] = time.time() - t0

        # Step 2: Classify topology (LLM, ~5-15s). Task 4.4-d: morphology_summary
        # fused into the classifier's user prompt when provided.
        t1 = time.time()
        topology = self._classifier.classify(
            profile, morphology_summary=morphology_summary
        )
        elapsed["classify_s"] = time.time() - t1

        # Step 3: Match tools across requested categories (Python, <100ms)
        t2 = time.time()
        tool_recommendations: dict[str, list] = {}
        for category in self._categories:
            matches = self._selector.match_by_data_features(
                profile,
                topology=topology.topology_label,
                category=category,
                top_k=self._top_k,
            )
            tool_recommendations[category] = matches
        elapsed["match_s"] = time.time() - t2

        # Assemble report
        timestamp = time.strftime("%Y-%m-%dT%H:%M:%S")
        return DataScoutReport(
            dataset_name=dataset_name,
            timestamp=timestamp,
            profile=profile,
            topology=topology,
            tool_recommendations=tool_recommendations,
            elapsed_seconds=elapsed,
            morphology_summary=morphology_summary,
        )
