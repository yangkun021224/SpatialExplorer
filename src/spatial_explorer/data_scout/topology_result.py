"""TopologyResult dataclass for TopologyClassifier output (Task 3.2).

Produced by TopologyClassifier, consumed by ToolMatcher (Task 3.3) and
DataScoutAgent (Task 3.4).
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


VALID_TOPOLOGIES = ("discrete_patches", "continuous_gradient", "layered", "mixed")
VALID_CONFIDENCES = ("high", "medium", "low")


@dataclass
class TopologyResult:
    """Structured output of TopologyClassifier.

    Fields:
        topology_label: Primary classification (one of VALID_TOPOLOGIES).
        confidence: Classifier confidence (high/medium/low).
        reasoning: 1-3 sentence LLM rationale grounded in DataProfile fields.
        alternative_labels: Fallback labels ranked by LLM plausibility, empty
            list if the primary is high-confidence unambiguous.
        raw_llm_output: Optional raw LLM JSON for debugging/audit.
    """
    topology_label: str
    confidence: str
    reasoning: str
    alternative_labels: list[str] = field(default_factory=list)
    raw_llm_output: dict[str, Any] | None = None

    def __post_init__(self):
        if self.topology_label not in VALID_TOPOLOGIES:
            raise ValueError(
                f"Invalid topology_label: {self.topology_label!r}. "
                f"Must be one of {VALID_TOPOLOGIES}"
            )
        if self.confidence not in VALID_CONFIDENCES:
            raise ValueError(
                f"Invalid confidence: {self.confidence!r}. "
                f"Must be one of {VALID_CONFIDENCES}"
            )
        for alt in self.alternative_labels:
            if alt not in VALID_TOPOLOGIES:
                raise ValueError(
                    f"Invalid alternative label: {alt!r}. "
                    f"Must be one of {VALID_TOPOLOGIES}"
                )

    def to_dict(self) -> dict[str, Any]:
        """Serialize to plain dict for JSON persistence."""
        return asdict(self)
