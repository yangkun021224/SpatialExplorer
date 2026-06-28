#!/usr/bin/env python3
"""Dry-run hard-filter checks for the current tool capability matrix.

This script validates selection strategy logic against synthetic data profiles.
It does not execute tools and does not change runtime selection behavior.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MATRIX = ROOT / "docs/tool_strategy/tool_capability_matrix.csv"
DEFAULT_OUT = ROOT / "docs/tool_strategy/HARD_FILTER_DRY_RUN_AUDIT_20260602.md"


REQUIREMENT_FIELDS = [
    "requires_spatial_coordinates",
    "requires_expression_matrix",
    "requires_image",
    "requires_he_image",
    "requires_reference_scrna",
    "requires_cell_type_labels",
    "requires_batch_labels",
    "requires_multi_slice",
    "requires_molecule_coordinates",
    "requires_cancer_context",
    "requires_velocity_layers",
    "requires_prior_network",
    "requires_genomic_positions",
    "requires_histology_tiles",
]


@dataclass(frozen=True)
class SyntheticProfile:
    """Small data-profile subset needed for matrix hard-filter dry-runs."""

    name: str
    has_spatial_coordinates: bool = True
    has_expression_matrix: bool = True
    has_image: bool = False
    has_he_image: bool = False
    has_reference_scrna: bool = False
    has_cell_type_labels: bool = False
    has_batch_labels: bool = False
    has_multi_slice: bool = False
    has_molecule_coordinates: bool = False
    has_cancer_context: bool = False
    has_velocity_layers: bool = False
    has_prior_network: bool = False
    has_genomic_positions: bool = False
    has_histology_tiles: bool = False

    def has_requirement(self, requirement_field: str) -> bool:
        if not requirement_field.startswith("requires_"):
            raise ValueError(f"not a requirement field: {requirement_field}")
        profile_field = "has_" + requirement_field.removeprefix("requires_")
        return bool(getattr(self, profile_field))


def _as_bool(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _load_matrix(matrix_path: Path) -> list[dict[str, str]]:
    with matrix_path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def evaluate_matrix_hard_filters(
    profile: SyntheticProfile,
    matrix_path: Path | str = DEFAULT_MATRIX,
) -> dict[str, Any]:
    """Apply matrix hard filters to one synthetic profile.

    Returns grouped statistics rather than a candidate ranking. This keeps the
    check focused on hard-filter correctness before runtime scoring is added.
    """
    rows = _load_matrix(Path(matrix_path))
    eligible_by_category: Counter[str] = Counter()
    auto_eligible_by_category: Counter[str] = Counter()
    manual_review_eligible_by_category: Counter[str] = Counter()
    blocked_by_requirement: Counter[str] = Counter()
    blocked_tools: list[dict[str, Any]] = []
    eligible_tools: list[dict[str, str]] = []
    auto_eligible_tools: list[dict[str, str]] = []
    manual_review_eligible_tools: list[dict[str, str]] = []

    for row in rows:
        reasons = [
            req
            for req in REQUIREMENT_FIELDS
            if _as_bool(row.get(req, "false")) and not profile.has_requirement(req)
        ]
        if reasons:
            for reason in reasons:
                blocked_by_requirement[reason] += 1
            blocked_tools.append(
                {
                    "tool_id": row["tool_id"],
                    "registry_category": row["registry_category"],
                    "reasons": reasons,
                }
            )
            continue

        eligible_by_category[row["registry_category"]] += 1
        eligible_tool = {
            "tool_id": row["tool_id"],
            "registry_category": row["registry_category"],
            "selection_role": row["selection_role"],
            "needs_manual_review": row["needs_manual_review"],
            "supporting_tool": row["supporting_tool"],
        }
        eligible_tools.append(eligible_tool)

        auto_candidate = (
            not _as_bool(row["needs_manual_review"])
            and not _as_bool(row["supporting_tool"])
            and row["selection_role"] not in {"supporting", "infrastructure"}
        )
        if auto_candidate:
            auto_eligible_by_category[row["registry_category"]] += 1
            auto_eligible_tools.append(eligible_tool)
        else:
            manual_review_eligible_by_category[row["registry_category"]] += 1
            manual_review_eligible_tools.append(eligible_tool)

    return {
        "profile": {field.name: getattr(profile, field.name) for field in fields(profile)},
        "summary": {
            "total_tools": len(rows),
            "eligible_tools": len(eligible_tools),
            "auto_eligible_tools": len(auto_eligible_tools),
            "manual_review_or_supporting_eligible_tools": len(manual_review_eligible_tools),
            "blocked_tools": len(blocked_tools),
            "eligible_by_category": dict(sorted(eligible_by_category.items())),
            "auto_eligible_by_category": dict(sorted(auto_eligible_by_category.items())),
        },
        "manual_review_eligible_by_category": dict(sorted(manual_review_eligible_by_category.items())),
        "blocked_by_requirement": dict(sorted(blocked_by_requirement.items())),
        "blocked_tools": blocked_tools,
        "eligible_tools": eligible_tools,
        "auto_eligible_tools": auto_eligible_tools,
        "manual_review_or_supporting_eligible_tools": manual_review_eligible_tools,
    }


def default_profiles() -> list[SyntheticProfile]:
    return [
        SyntheticProfile(name="visium_expression_no_image_no_reference"),
        SyntheticProfile(
            name="xenium_with_image_and_cells",
            has_image=True,
            has_he_image=True,
            has_cell_type_labels=True,
            has_molecule_coordinates=True,
            has_histology_tiles=True,
        ),
        SyntheticProfile(
            name="multi_slice_with_batch",
            has_batch_labels=True,
            has_multi_slice=True,
        ),
        SyntheticProfile(
            name="cancer_with_genomic_positions",
            has_cancer_context=True,
            has_genomic_positions=True,
            has_cell_type_labels=True,
        ),
        SyntheticProfile(
            name="expression_without_spatial_coordinates",
            has_spatial_coordinates=False,
            has_expression_matrix=True,
        ),
    ]


def render_markdown(reports: list[dict[str, Any]]) -> str:
    lines = [
        "# Hard Filter Dry-run Audit",
        "",
        "Updated: 2026-06-02",
        "",
        "This audit applies capability-matrix hard filters to synthetic data profiles. It does not execute tools and does not alter runtime selection.",
        "",
        "## Summary",
        "",
        "| profile | input-eligible | auto-eligible | manual/supporting eligible | blocked | top auto-eligible categories | top blocked requirements |",
        "|---|---:|---:|---:|---:|---|---|",
    ]
    for report in reports:
        profile_name = report["profile"]["name"]
        summary = report["summary"]
        categories = Counter(summary["auto_eligible_by_category"]).most_common(5)
        requirements = Counter(report["blocked_by_requirement"]).most_common(5)
        category_text = "; ".join(f"{key}: {value}" for key, value in categories) or "none"
        requirement_text = "; ".join(f"{key}: {value}" for key, value in requirements) or "none"
        lines.append(
            f"| `{profile_name}` | {summary['eligible_tools']} | {summary['auto_eligible_tools']} | {summary['manual_review_or_supporting_eligible_tools']} | {summary['blocked_tools']} | {category_text} | {requirement_text} |"
        )

    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "- Spatial expression profiles should keep SDD/SVG candidates while blocking image, reference, velocity, CNV, WSI/FM, and prior-network tools when inputs are missing.",
            "- Profiles without spatial coordinates should block spatial structure tools as primary candidates.",
            "- `input-eligible` only means no hard input requirement failed. `auto-eligible` additionally excludes manual-review, supporting, and infrastructure tools.",
            "- This dry-run validates hard-filter coverage only; scoring, LLM review, trial execution, and result arbitration are later stages.",
            "",
            "## JSON Detail",
            "",
            "```json",
            json.dumps(reports, indent=2, ensure_ascii=False),
            "```",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    reports = [evaluate_matrix_hard_filters(profile, args.matrix) for profile in default_profiles()]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render_markdown(reports), encoding="utf-8")
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
