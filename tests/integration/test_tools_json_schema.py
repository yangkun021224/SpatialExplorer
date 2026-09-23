"""Integration tests for the production tools.json schema.

Phase 5.x P5X-4 (commit 4/4, part 2). Future phases may grow the registry
from the current tool set; these schema-level assertions catch the common
shapes of regression without locking on specific tool ids or counts.

Assertions intentionally stay at the "every tool has minimal required
fields + allowed enum values" level so Q1-2 edits don't break CI.
"""
from __future__ import annotations

import json
import re


_REQUIRED_TOP_LEVEL = {"id", "name", "category"}
_ALLOWED_METADATA_CONFIDENCE = {"verified", "paper_only", "estimated"}
_ALLOWED_INSTALL_METHODS = {
    "pip",
    "api",
    "conda",
    "source",
    "github",
    "vendored",
    "isolated_uv_venv",
}

# Known baseline duplicates in the v2.1.0 registry. These predate
# Phase 5.x and are out-of-scope per current docs (tools.json is locked).
# The uniqueness test guards against NEW duplicates on top of these.
_KNOWN_DUPLICATE_IDS = {"scanorama"}


def _load_tools(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    assert "tools" in data, "tools.json must have a top-level 'tools' list"
    return data["tools"]


def test_tools_json_loads_and_has_tools(real_tools_json_path):
    tools = _load_tools(real_tools_json_path)
    assert len(tools) > 0, "production registry should not be empty"


def test_tools_json_description_count_matches_registry(real_tools_json_path):
    with open(real_tools_json_path, encoding="utf-8") as f:
        data = json.load(f)
    description = data.get("description", "")
    tools = data["tools"]
    # The wording changes ("150 Verified Tools" -> "150 Tools (140 verified + 10 ...)");
    # what must hold is that the numbers in it add up to the registry.
    total = re.search(r"(\d+)\s+(?:Verified\s+)?Tools", description)
    assert total, f"no tool count in description: {description!r}"
    assert int(total.group(1)) == len(tools)
    parts = re.search(r"\((\d+)\s+verified\s*\+\s*(\d+)\b", description)
    if parts:
        assert int(parts.group(1)) + int(parts.group(2)) == len(tools)


def test_every_tool_has_required_top_level_fields(real_tools_json_path):
    tools = _load_tools(real_tools_json_path)
    for t in tools:
        missing = _REQUIRED_TOP_LEVEL - set(t.keys())
        assert not missing, (
            f"tool {t.get('id', '?')!r} missing required fields: {missing}"
        )


def test_metadata_confidence_is_always_valid_when_present(real_tools_json_path):
    """metadata_confidence is optional but when present must be an enum value."""
    tools = _load_tools(real_tools_json_path)
    offenders = [
        t for t in tools
        if "metadata_confidence" in t
        and t["metadata_confidence"] not in _ALLOWED_METADATA_CONFIDENCE
    ]
    assert not offenders, (
        f"metadata_confidence must be one of {sorted(_ALLOWED_METADATA_CONFIDENCE)}; "
        f"offenders: {[(t['id'], t['metadata_confidence']) for t in offenders]}"
    )


def test_install_method_is_valid_when_present(real_tools_json_path):
    tools = _load_tools(real_tools_json_path)
    for t in tools:
        inst = t.get("install") or {}
        method = inst.get("method")
        if method is not None:
            assert method in _ALLOWED_INSTALL_METHODS, (
                f"{t['id']}: install.method={method!r} not in "
                f"{sorted(_ALLOWED_INSTALL_METHODS)}"
            )


def test_no_new_duplicate_tool_ids_beyond_baseline(real_tools_json_path):
    """Guard against NEW duplicates; known legacy duplicates are whitelisted."""
    tools = _load_tools(real_tools_json_path)
    ids = [t["id"] for t in tools]
    dups = {i for i in ids if ids.count(i) > 1}
    new_dups = dups - _KNOWN_DUPLICATE_IDS
    assert not new_dups, (
        f"new duplicate tool ids introduced: {sorted(new_dups)} "
        f"(known baseline dups: {sorted(_KNOWN_DUPLICATE_IDS)})"
    )


def test_data_feature_match_hard_requirements_are_numeric(real_tools_json_path):
    """When a tool declares min/max_spots, they must be integers."""
    tools = _load_tools(real_tools_json_path)
    for t in tools:
        fm = t.get("data_feature_match") or {}
        hard = fm.get("hard_requirements") or {}
        for key in ("min_spots", "max_spots"):
            if key in hard and hard[key] is not None:
                assert isinstance(hard[key], int), (
                    f"{t['id']}.data_feature_match.hard_requirements.{key}"
                    f" must be int, got {type(hard[key]).__name__}"
                )


def test_spatial_domain_detection_category_is_populated(real_tools_json_path):
    """Regression guard: spatial_domain_detection must always have ≥ 4 tools.

    The 4 Phase 4 verified tools (GraphST / STAGATE / Novae / BANKSY) are
    the baseline; any future purge that drops below 4 is almost certainly
    a mistake.
    """
    tools = _load_tools(real_tools_json_path)
    sdd = [t for t in tools if t.get("category") == "spatial_domain_detection"]
    assert len(sdd) >= 4, (
        f"spatial_domain_detection tools: {len(sdd)} (expected ≥ 4)"
    )
