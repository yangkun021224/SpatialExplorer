"""Knowledge resources for biological validation and cell type annotation."""
from __future__ import annotations

import json
import os

_ONTOLOGY_PATH = os.path.join(os.path.dirname(__file__), "cell_type_ontology.json")
_ontology_cache = None


def load_ontology() -> dict:
    """Load the cell type ontology (cached after first call)."""
    global _ontology_cache
    if _ontology_cache is None:
        with open(_ONTOLOGY_PATH, encoding="utf-8") as f:
            _ontology_cache = json.load(f)
    return _ontology_cache


def get_tissue_markers(tissue_type: str) -> dict:
    """Return expected cell types and their markers for a tissue type.

    Returns dict with keys: expected_types, rare_types, markers_by_type.
    """
    ontology = load_ontology()
    profiles = ontology.get("tissue_profiles", {})
    categories = ontology.get("categories", {})

    # Normalize tissue type name
    tissue_key = tissue_type.lower().replace(" ", "_").replace("-", "_")
    # Try common aliases
    aliases = {"dlpfc": "brain", "cortex": "brain", "breast_cancer": "breast",
               "idc": "breast", "mouse_brain": "brain", "colon": "intestine",
               "gut": "intestine", "lymph": "lymph_node"}
    tissue_key = aliases.get(tissue_key, tissue_key)

    profile = profiles.get(tissue_key, {})
    expected = profile.get("expected_types", [])
    rare = profile.get("rare_types", [])

    markers_by_type = {}
    for ct in expected + rare:
        cat = categories.get(ct, {})
        markers_by_type[ct] = {
            "markers": cat.get("markers", []),
            "subtypes": {k: v["markers"] for k, v in cat.get("subtypes", {}).items()},
            "expected": ct in expected,
        }

    return {
        "tissue_type": tissue_key,
        "description": profile.get("description", ""),
        "expected_types": expected,
        "rare_types": rare,
        "markers_by_type": markers_by_type,
        "extra": {k: v for k, v in profile.items()
                  if k not in ("description", "expected_types", "rare_types")},
    }


def get_all_markers_flat() -> dict[str, list[str]]:
    """Return a flat dict mapping cell type name -> marker gene list."""
    ontology = load_ontology()
    result = {}
    for name, cat in ontology.get("categories", {}).items():
        result[name] = cat.get("markers", [])
        for subname, sub in cat.get("subtypes", {}).items():
            result[subname] = sub.get("markers", [])
    return result
