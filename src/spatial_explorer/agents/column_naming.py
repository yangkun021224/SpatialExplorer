"""Shared spatial-domain tool-name tokens (Phase 5.x P5X-5).

Single source of truth for the set of known spatial-domain tool IDs.
Used by both:

- ``run_agent._AGENT_PATTERNS`` — heuristic substring detection of
  agent-created columns in ``_find_accuracy``.
- ``column_normalizer._KNOWN_DOMAIN_TOOLS`` — canonical rename targets
  (``{tool}_domains``) and tool-tagged fallback sweep.

Adding a new verified spatial-domain tool is the only reason to touch
this list.
"""
from __future__ import annotations

AGENT_COLUMN_TOKENS: frozenset[str] = frozenset({
    "adept",
    "banksy",
    "bass",
    "bayesspace",
    "ccst",
    "cellcharter",
    "const",
    "deepst",
    "graphst",
    "mclust",
    "mender",
    "nicheformer",
    "novae",
    "precast",
    "sedr",
    "spaceflow",
    "spacel",
    "spagcn",
    "spatialmgcn",
    "spatialpca",
    "stagate",
    "staligner",
    "stlearn",
})
