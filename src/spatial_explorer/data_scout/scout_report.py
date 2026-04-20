"""DataScoutReport: unified output of DataScoutAgent (Task 3.4).

Consumed by Orchestrator (Task 3.5) to provide data-aware context to
Planner and Debate agents. Serializable to JSON for persistence.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.data_scout.data_profile import DataProfile
from spatial_explorer.data_scout.topology_result import TopologyResult
from spatial_explorer.tool_registry.tool_match import ToolMatch


SCOUT_REPORT_VERSION = "1.0"


@dataclass
class DataScoutReport:
    """Complete structured scout output for a single dataset run.

    Fields:
        dataset_name: Identifier of the dataset (e.g., "mouse_brain").
        timestamp: ISO-format timestamp when scout was run.
        scout_version: Schema version for forward compatibility.
        profile: DataProfile from DataProfiler (Task 3.1).
        topology: TopologyResult from TopologyClassifier (Task 3.2).
        tool_recommendations: Dict mapping category -> list[ToolMatch].
            Current scout queries only spatial_domain_detection; extensible.
        elapsed_seconds: Timing per sub-step for transparency.
        morphology_summary: Optional H&E-derived morphology text forwarded
            from tissue_aware.get_morphology_summary. Populated by
            DataScoutAgent.scout so downstream consumers (Planner,
            Moderator) can share the same histology context that the
            TopologyClassifier already used.
    """
    dataset_name: str
    timestamp: str
    profile: DataProfile
    topology: TopologyResult
    tool_recommendations: dict[str, list[ToolMatch]] = field(default_factory=dict)
    elapsed_seconds: dict[str, float] = field(default_factory=dict)
    scout_version: str = SCOUT_REPORT_VERSION
    morphology_summary: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to JSON-safe dict. Excludes raw tool dicts from ToolMatch
        (use to_dict_full for complete serialization)."""
        return {
            "dataset_name": self.dataset_name,
            "timestamp": self.timestamp,
            "scout_version": self.scout_version,
            "profile": self.profile.to_dict(),
            "topology": self.topology.to_dict(),
            "tool_recommendations": {
                category: [m.to_dict() for m in matches]
                for category, matches in self.tool_recommendations.items()
            },
            "elapsed_seconds": dict(self.elapsed_seconds),
            "morphology_summary": self.morphology_summary,
        }

    def to_dict_full(self) -> dict[str, Any]:
        """Serialize including raw tool dicts inside ToolMatch objects."""
        return {
            "dataset_name": self.dataset_name,
            "timestamp": self.timestamp,
            "scout_version": self.scout_version,
            "profile": self.profile.to_dict(),
            "topology": self.topology.to_dict(),
            "tool_recommendations": {
                category: [m.to_dict_full() for m in matches]
                for category, matches in self.tool_recommendations.items()
            },
            "elapsed_seconds": dict(self.elapsed_seconds),
            "morphology_summary": self.morphology_summary,
        }

    def save_json(self, path: str | Path, include_full_tools: bool = False) -> Path:
        """Persist report to JSON file.

        Args:
            path: Destination file path. Parent directories must exist.
            include_full_tools: If True, include raw tool dicts (larger file).
                Default False for lean scout_report.json.

        Returns:
            Path to the written file.
        """
        p = Path(path)
        data = self.to_dict_full() if include_full_tools else self.to_dict()
        with p.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)
        return p

    def summary_lines(self) -> list[str]:
        """Human-readable multi-line summary for logging."""
        lines = [
            f"DataScoutReport for {self.dataset_name} (v{self.scout_version}, {self.timestamp})",
            f"  Profile:  n_obs={self.profile.n_obs}, scale={self.profile.scale_bin}, "
            f"sparsity={self.profile.sparsity_bin}, platform={self.profile.platform_guess}, "
            f"species={self.profile.species_guess}",
            f"  Topology: {self.topology.topology_label} ({self.topology.confidence} confidence)",
        ]
        for category, matches in self.tool_recommendations.items():
            lines.append(f"  Tools/{category}:")
            for i, m in enumerate(matches, 1):
                lines.append(f"    #{i} {m.tool_name} (id={m.tool_id}) score={m.score:.2f}")
        total_elapsed = sum(self.elapsed_seconds.values())
        if total_elapsed:
            lines.append(
                f"  Timing: total={total_elapsed:.1f}s  "
                f"({', '.join(f'{k}={v:.1f}s' for k, v in self.elapsed_seconds.items())})"
            )
        return lines
