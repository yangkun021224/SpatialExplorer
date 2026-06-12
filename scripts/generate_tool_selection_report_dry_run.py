#!/usr/bin/env python3
"""Generate dry-run tool_selection_report artifacts from the capability matrix.

This script does not execute tools, call an LLM, or change runtime Planner
behavior. It is a review artifact for hard-filter and candidate selection logic.
"""
from __future__ import annotations

import argparse
import csv
import json
import ast
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MATRIX = ROOT / "docs/tool_strategy/tool_capability_matrix.csv"
DEFAULT_OUT = ROOT / "docs/tool_strategy/tool_selection_report_dry_run_synthetic_visium.json"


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


TASK_TO_CATEGORIES = {
    "spatial_domain_detection": {"spatial_domain_detection"},
    "svg_detection": {"svg_detection", "spatial_statistics"},
    "pathway_enrichment": {"enrichment_analysis"},
    "cell_communication": {"cell_communication", "spatial_interaction"},
    "quality_control": {"quality_control"},
    "trajectory_analysis": {"trajectory_analysis"},
    "gene_network": {"gene_network", "regulatory_analysis"},
    "regulatory_analysis": {"regulatory_analysis", "gene_network"},
    "cnv_analysis": {"cnv_analysis"},
    "wsi_analysis": {"wsi_analysis"},
}


RISK_SCORE = {"low": 3.0, "medium": 1.5, "high": 0.0}
PROJECT_PRIOR_BONUS = {
    "graphst": 2.5,
    "stagate": 2.0,
    "banksy": 1.8,
    "novae": 1.0,
}


@dataclass(frozen=True)
class CompactDataProfile:
    dataset_id: str
    platform_guess: str = "unknown"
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

    def satisfies(self, requirement_field: str) -> bool:
        if not requirement_field.startswith("requires_"):
            raise ValueError(f"not a requirement field: {requirement_field}")
        profile_field = "has_" + requirement_field.removeprefix("requires_")
        return bool(getattr(self, profile_field))

    @classmethod
    def from_data_profile_dict(cls, data: dict[str, Any]) -> "CompactDataProfile":
        """Build a compact dry-run profile from DataProfile.to_dict().

        DataProfile currently lacks several future schema fields. Those advanced
        capabilities default to false until a real profiler proves them present.
        """
        dataset_id = str(
            data.get("dataset_id")
            or data.get("dataset_name")
            or data.get("name")
            or "dataset_profile"
        )
        n_obs = int(data.get("n_obs") or 0)
        n_vars = int(data.get("n_vars") or 0)
        bbox_w = float(data.get("spatial_bbox_width") or data.get("bbox_width") or 0.0)
        bbox_h = float(data.get("spatial_bbox_height") or data.get("bbox_height") or 0.0)
        has_spatial = bool(
            data.get("has_spatial_coordinates", (bbox_w > 0.0 and bbox_h > 0.0))
        )
        has_expression = bool(data.get("has_expression_matrix", (n_obs > 0 and n_vars > 0)))

        return cls(
            dataset_id=dataset_id,
            platform_guess=str(data.get("platform_guess") or data.get("platform") or "unknown"),
            has_spatial_coordinates=has_spatial,
            has_expression_matrix=has_expression,
            has_image=bool(data.get("has_image", False)),
            has_he_image=bool(data.get("has_he_image", False)),
            has_reference_scrna=bool(data.get("has_reference_scrna", False)),
            has_cell_type_labels=bool(data.get("has_cell_type_labels", False)),
            has_batch_labels=bool(data.get("has_batch_labels", False)),
            has_multi_slice=bool(data.get("has_multi_slice", False)),
            has_molecule_coordinates=bool(data.get("has_molecule_coordinates", False)),
            has_cancer_context=bool(data.get("has_cancer_context", False)),
            has_velocity_layers=bool(data.get("has_velocity_layers", False)),
            has_prior_network=bool(data.get("has_prior_network", False)),
            has_genomic_positions=bool(data.get("has_genomic_positions", False)),
            has_histology_tiles=bool(data.get("has_histology_tiles", False)),
        )


def _as_bool(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _load_matrix(matrix_path: Path) -> list[dict[str, str]]:
    with matrix_path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _blocked_reasons(row: dict[str, str], profile: CompactDataProfile) -> list[str]:
    return [
        field
        for field in REQUIREMENT_FIELDS
        if _as_bool(row.get(field, "false")) and not profile.satisfies(field)
    ]


def _is_auto_candidate(row: dict[str, str]) -> bool:
    return (
        not _as_bool(row["needs_manual_review"])
        and not _as_bool(row["supporting_tool"])
        and row["selection_role"] not in {"supporting", "infrastructure"}
    )


def _benchmark_prior_bonus(row: dict[str, str]) -> tuple[float, str | None]:
    raw = row.get("benchmark_prior", "")
    if not raw or raw == "unknown":
        return 0.0, None
    try:
        parsed = ast.literal_eval(raw)
    except (SyntaxError, ValueError):
        return 0.0, None
    if not isinstance(parsed, dict):
        return 0.0, None
    numeric_values = [
        float(value)
        for value in parsed.values()
        if isinstance(value, int | float) and value is not None
    ]
    if not numeric_values:
        return 0.0, None
    best = max(numeric_values)
    return min(best * 4.0, 3.0), f"benchmark_prior best={best:.3f}"


def _platform_bonus(row: dict[str, str], profile: CompactDataProfile) -> tuple[float, str]:
    platform = profile.platform_guess.lower()
    supported = {
        item.strip().lower()
        for item in row.get("supports_platforms", "").split("|")
        if item.strip()
    }
    if platform == "unknown":
        return 0.5, "platform unknown -> +0.50"
    if platform in supported:
        return 2.0, f"platform {platform} supported -> +2.00"
    if "any_or_unknown" in supported or "any" in supported:
        return 1.0, f"platform {platform} neutral(any_or_unknown) -> +1.00"
    return 0.0, f"platform {platform} not listed -> +0.00"


def score_candidate(row: dict[str, str], profile: CompactDataProfile) -> tuple[float, list[str]]:
    """Deterministic dry-run score for auto-eligible candidates.

    This is a ranking aid for review artifacts. It is not a scientific metric
    and does not replace real tool execution or result arbitration.
    """
    score = 0.0
    rationale: list[str] = ["input requirements satisfied", "auto eligible"]

    risk = row.get("failure_risk", "medium")
    risk_score = RISK_SCORE.get(risk, 1.0)
    score += risk_score
    rationale.append(f"failure_risk={risk} -> +{risk_score:.2f}")

    availability = row.get("availability_status", "unknown")
    if availability in {"verified_linux", "verified"}:
        score += 2.0
        rationale.append(f"availability_status={availability} -> +2.00")
    else:
        rationale.append(f"availability_status={availability} -> +0.00")

    if row.get("output_contract"):
        score += 1.0
        rationale.append("output_contract present -> +1.00")

    platform_score, platform_note = _platform_bonus(row, profile)
    score += platform_score
    rationale.append(platform_note)

    benchmark_bonus, benchmark_note = _benchmark_prior_bonus(row)
    if benchmark_bonus:
        score += benchmark_bonus
        rationale.append(f"{benchmark_note} -> +{benchmark_bonus:.2f}")

    project_bonus = PROJECT_PRIOR_BONUS.get(row["tool_id"], 0.0)
    if project_bonus:
        score += project_bonus
        rationale.append(f"representative_project_prior -> +{project_bonus:.2f}")

    return round(score, 4), rationale


def _candidate_record(row: dict[str, str], rank: int, score: float, rationale: list[str]) -> dict[str, Any]:
    return {
        "tool_id": row["tool_id"],
        "rank": rank,
        "selector_score": score,
        "confidence": "dry_run",
        "selection_role": "primary_candidate",
        "expected_output_contract": row["output_contract"],
        "rationale": rationale,
        "risks": [row["failure_risk"]],
    }


def _manual_record(row: dict[str, str]) -> dict[str, Any]:
    return {
        "tool_id": row["tool_id"],
        "selection_role": row["selection_role"],
        "expected_output_contract": row["output_contract"],
        "reasons": [
            "needs_manual_review" if _as_bool(row["needs_manual_review"]) else "",
            "supporting_tool" if _as_bool(row["supporting_tool"]) else "",
            "non_primary_role" if row["selection_role"] in {"supporting", "infrastructure"} else "",
        ],
    }


def _blocked_record(row: dict[str, str], reasons: list[str]) -> dict[str, Any]:
    return {
        "tool_id": row["tool_id"],
        "registry_category": row["registry_category"],
        "reasons": reasons,
        "expected_output_contract": row["output_contract"],
    }


def generate_tool_selection_report(
    profile: CompactDataProfile,
    task_requests: list[str],
    matrix_path: Path | str = DEFAULT_MATRIX,
    max_candidates_per_function: int = 5,
) -> dict[str, Any]:
    rows = _load_matrix(Path(matrix_path))
    function_reports = []
    global_warnings: list[str] = []

    for task in task_requests:
        categories = TASK_TO_CATEGORIES.get(task)
        if not categories:
            function_reports.append(
                {
                    "function": task,
                    "status": "blocked",
                    "auto_eligible_count": 0,
                    "manual_review_count": 0,
                    "blocked_count": 0,
                    "candidate_tools": [],
                    "manual_review_tools": [],
                    "blocked_tools": [],
                    "warnings": [f"unknown task request: {task}"],
                }
            )
            global_warnings.append(f"unknown task request: {task}")
            continue

        scoped_rows = [r for r in rows if r["registry_category"] in categories]
        blocked = []
        manual = []
        candidates = []

        for row in scoped_rows:
            reasons = _blocked_reasons(row, profile)
            if reasons:
                blocked.append(_blocked_record(row, reasons))
            elif _is_auto_candidate(row):
                candidates.append(row)
            else:
                manual.append(_manual_record(row))

        scored_candidates = []
        for row in candidates:
            score, rationale = score_candidate(row, profile)
            scored_candidates.append((score, rationale, row))
        scored_candidates.sort(key=lambda item: (-item[0], item[2]["tool_id"]))
        candidate_tools = [
            _candidate_record(row, rank=i + 1, score=score, rationale=rationale)
            for i, (score, rationale, row) in enumerate(
                scored_candidates[:max_candidates_per_function]
            )
        ]

        if candidate_tools:
            status = "ready"
        elif manual:
            status = "needs_review"
        else:
            status = "blocked"

        function_reports.append(
            {
                "function": task,
                "status": status,
                "auto_eligible_count": len(candidates),
                "manual_review_count": len(manual),
                "blocked_count": len(blocked),
                "candidate_tools": candidate_tools,
                "manual_review_tools": manual,
                "blocked_tools": blocked,
                "warnings": [],
            }
        )

    return {
        "schema_version": "tool_selection_report.dry_run.v1",
        "dataset_id": profile.dataset_id,
        "data_profile": asdict(profile),
        "capability_matrix_rows": len(rows),
        "task_requests": task_requests,
        "function_reports": function_reports,
        "global_warnings": global_warnings,
    }


def built_in_profile(name: str) -> CompactDataProfile:
    if name == "synthetic_visium":
        return CompactDataProfile(dataset_id="synthetic_visium", platform_guess="visium")
    if name == "no_spatial":
        return CompactDataProfile(
            dataset_id="no_spatial",
            platform_guess="unknown",
            has_spatial_coordinates=False,
            has_expression_matrix=True,
        )
    if name == "sdmbench_09_151673":
        return CompactDataProfile(dataset_id="sdmbench_09_151673", platform_guess="visium")
    if name == "benchmarkst_mvc":
        return CompactDataProfile(dataset_id="benchmarkst_mvc", platform_guess="starmap")
    if name == "istbench_starmap":
        return CompactDataProfile(dataset_id="istbench_starmap", platform_guess="starmap")
    if name == "benchmarkst_mhypo_0_04":
        return CompactDataProfile(dataset_id="benchmarkst_mhypo_0_04", platform_guess="merfish")
    if name == "xenium_with_image_and_cells":
        return CompactDataProfile(
            dataset_id="xenium_with_image_and_cells",
            platform_guess="xenium",
            has_image=True,
            has_he_image=True,
            has_cell_type_labels=True,
            has_molecule_coordinates=True,
            has_histology_tiles=True,
        )
    raise ValueError(f"unknown built-in profile: {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="synthetic_visium")
    parser.add_argument(
        "--profile-json",
        type=Path,
        default=None,
        help="Optional DataProfile/DataScout profile JSON. Overrides --profile.",
    )
    parser.add_argument(
        "--tasks",
        default="spatial_domain_detection,svg_detection,pathway_enrichment",
        help="Comma-separated task requests.",
    )
    parser.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    if args.profile_json is not None:
        with args.profile_json.open(encoding="utf-8") as fh:
            data = json.load(fh)
        if "profile" in data and isinstance(data["profile"], dict):
            data = data["profile"]
        profile = CompactDataProfile.from_data_profile_dict(data)
    else:
        profile = built_in_profile(args.profile)
    tasks = [item.strip() for item in args.tasks.split(",") if item.strip()]
    report = generate_tool_selection_report(profile, tasks, matrix_path=args.matrix)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
