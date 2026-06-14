"""Function-specific runtime capability cards for Agent selection audits.

These cards are a conservative overlay for runtime policy tool IDs whose
`tools.json` registry cards are missing, aliased, or shared across functions.
They do not execute tools and do not change selector ranking.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from spatial_explorer.agent_runtime.taxonomy import canonical_function


_COMMON_SPATIAL_PLATFORMS = [
    "visium",
    "stereo_seq",
    "slide_seq",
    "merfish",
    "seqfish",
    "xenium",
    "cosmx",
    "starmap",
]


def _data_feature_match(
    *,
    min_spots: int = 50,
    max_spots: int = 1_000_000,
    requires_reference_scrna: bool = False,
    requires_gpu: bool = False,
    sparsity_tolerance: str = "high",
    platform_compatibility: list[str] | None = None,
    metadata_confidence: str = "estimated",
) -> dict[str, Any]:
    return {
        "hard_requirements": {
            "min_spots": min_spots,
            "max_spots": max_spots,
            "requires_he_image": False,
            "requires_reference_scrna": requires_reference_scrna,
            "requires_gpu": requires_gpu,
        },
        "topology_fit": {
            "discrete_patches": "moderate",
            "continuous_gradient": "moderate",
            "layered": "moderate",
            "mixed": "moderate",
        },
        "scale_fit": {
            "small": "moderate",
            "medium": "moderate",
            "large": "moderate",
            "xlarge": "weak",
        },
        "sparsity_tolerance": sparsity_tolerance,
        "platform_compatibility": list(
            platform_compatibility or _COMMON_SPATIAL_PLATFORMS
        ),
        "species_support": ["any"],
        "metadata_confidence": metadata_confidence,
    }


def _card(
    *,
    tool_id: str,
    category: str,
    requires_reference_scrna: bool = False,
    requires_gpu: bool = False,
    metadata_confidence: str = "estimated",
) -> dict[str, Any]:
    return {
        "id": tool_id,
        "category": category,
        "data_feature_match": _data_feature_match(
            requires_reference_scrna=requires_reference_scrna,
            requires_gpu=requires_gpu,
            metadata_confidence=metadata_confidence,
        ),
    }


RUNTIME_SELECTION_CAPABILITY_OVERLAY: dict[str, dict[str, dict[str, Any]]] = {
    "spatial_variable_genes": {
        tool_id: _card(tool_id=tool_id, category="svg_detection")
        for tool_id in ("sparkx", "moran_i", "spanve", "nnsvg")
    },
    "cell_type_annotation": {
        tool_id: _card(
            tool_id=tool_id,
            category="cell_type_annotation",
            requires_reference_scrna=True,
        )
        for tool_id in ("stamapper", "rctd", "tangram", "singler")
    },
    "deconvolution": {
        tool_id: _card(
            tool_id=tool_id,
            category="deconvolution",
            requires_reference_scrna=True,
            requires_gpu=tool_id == "cell2location",
        )
        for tool_id in ("spatialdwls", "rctd", "card", "cell2location")
    },
    "cell_communication": {
        tool_id: _card(tool_id=tool_id, category="cell_communication")
        for tool_id in ("spacci", "cellphonedb", "commot", "spatalk", "spatialdm")
    },
}


def runtime_selection_capability_card(
    function_name: str,
    tool_id: str,
) -> dict[str, Any] | None:
    """Return a function-specific capability overlay card when one is curated."""

    function = canonical_function(function_name)
    normalized_tool_id = str(tool_id or "").strip().lower()
    card = RUNTIME_SELECTION_CAPABILITY_OVERLAY.get(function, {}).get(
        normalized_tool_id
    )
    return deepcopy(card) if card is not None else None
