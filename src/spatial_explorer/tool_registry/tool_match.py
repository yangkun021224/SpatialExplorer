"""ToolMatch dataclass for ToolMatcher output (Task 3.3).

Produced by ToolSelector.match_by_data_features, consumed by DataScoutAgent
(Task 3.4) for DataScoutReport assembly.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class ToolMatch:
    """A single tool candidate from data-feature-driven matching.

    Fields:
        tool_id: Tool identifier from tools.json (e.g., "banksy").
        tool_name: Human-readable name (e.g., "BANKSY").
        category: Tool category (e.g., "spatial_domain_detection").
        score: Final weighted score (higher = better fit).
        rationale: Ordered list of scoring contributions for transparency.
        warnings: Soft mismatches that reduced score but didn't disqualify.
        tool: Full tool dict from tools.json (for downstream access to
              code_template, alternatives, publication, etc.).
    """
    tool_id: str
    tool_name: str
    category: str
    score: float
    rationale: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    tool: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize, excluding the large raw tool dict by default."""
        d = asdict(self)
        d.pop("tool", None)
        return d

    def to_dict_full(self) -> dict[str, Any]:
        """Serialize including the full tool dict."""
        return asdict(self)
