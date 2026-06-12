"""Shared no-execution readiness status for selected leaderboard tasks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _repo_path(path_text: str, *, root: Path) -> Path:
    path = Path(path_text)
    return path if path.is_absolute() else root / path


def _json_schema_matches(path_text: str, schema_version: str, *, root: Path) -> bool:
    path = _repo_path(path_text, root=root)
    if not path.is_file():
        return False
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return payload.get("schema_version") == schema_version


def _text_blob(item: dict[str, Any]) -> str:
    parts = [
        str(item.get("leaderboard_id") or ""),
        str(item.get("function") or ""),
        str(item.get("paper_or_source") or ""),
        str(item.get("selection_reason") or ""),
        json.dumps(item.get("target_filter") or {}, sort_keys=True),
        json.dumps(item.get("target_summary") or {}, sort_keys=True),
    ]
    return " ".join(parts).lower()


def _cci_mosta_s37b_ready_for_fresh_planning(*, root: Path) -> tuple[bool, list[str]]:
    required_paths = {
        "MOSTA prepared h5ad": (
            "data/derived/agent_runtime_prepared_inputs/cci/"
            "E10.5_E2S1.MOSTA_exprsn_df.h5ad"
        ),
        "MOSTA expression csv": (
            "data/datasets/Cell_Communication/data/E10.5_E2S1.MOSTA_exprsn_df.csv"
        ),
        "MOSTA Table S3 truth json": (
            "data/derived/cell_communication_trials/table_s3_pathway_truth.v1.json"
        ),
    }
    missing = [
        label
        for label, path_text in required_paths.items()
        if not _repo_path(path_text, root=root).is_file()
    ]
    blockers = [
        f"Missing paper-aligned CCI MOSTA planning resource: {label}."
        for label in missing
    ]
    truth_path = required_paths["MOSTA Table S3 truth json"]
    if (
        not missing
        and not _json_schema_matches(
            truth_path,
            "cell_communication_pathway_truth.v1",
            root=root,
        )
    ):
        blockers.append(
            "MOSTA Table S3 truth JSON is present but does not match "
            "cell_communication_pathway_truth.v1."
        )
    return not blockers, blockers


def resolve_fresh_execution_status(
    item: dict[str, Any],
    *,
    root: Path | str = Path("."),
) -> tuple[str, list[str]]:
    """Return the conservative fresh execution status shared by planning layers."""

    root_path = Path(root)
    status = str(item.get("agent_status") or "")
    leaderboard_id = str(item.get("leaderboard_id") or "")
    claim_boundary = str(item.get("claim_boundary") or "")
    text = f"{status} {_text_blob(item)} {claim_boundary}".lower()

    if "missing_gt" in status or "missing gt" in text or "gtspot" in text:
        return (
            "blocked",
            ["Missing spot-level composition ground truth or matching paper prediction resources."],
        )

    if status == "not_run_for_selected_leaderboard":
        if leaderboard_id == "cci_mosta_s37b_detail":
            ready, blockers = _cci_mosta_s37b_ready_for_fresh_planning(
                root=root_path,
            )
            if ready:
                return (
                    "planned",
                    [
                        "Existing MOSTA bounded evidence is not claim-ready; fresh "
                        "Agent top-N rerun with Table S3 scorer truth is required."
                    ],
                )
            if blockers:
                return "needs_resource_review", blockers
        return (
            "needs_resource_review",
            ["Needs paper-aligned truth/scoring artifacts and claim gate before execution."],
        )

    if (
        "bounded" in status
        or "partial" in status
        or "supplemental" in status
        or "rerun" in status
        or "below_target" in status
        or "below-target" in text
        or "below targets" in text
        or "diagnostic non-claim-ready" in text
    ):
        return (
            "planned",
            ["Existing retained evidence is bounded/partial; fresh Agent top-N rerun required."],
        )

    if "claim_ready_subset" in status:
        return (
            "planned",
            ["Existing subset evidence is not a full top-N fresh Agent run."],
        )

    return "planned", []
