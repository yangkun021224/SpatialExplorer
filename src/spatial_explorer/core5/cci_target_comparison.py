"""Build a conservative CCI target-comparison summary from retained audits."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "cell_communication_target_comparison.v1"
DEFAULT_SUMMARY_PATHS = (
    Path("data/derived/_audits/cell_communication_trials/cci_dlpfc_s36b_spacci_full4_summary_20260605.v1.json"),
    Path("data/derived/_audits/cell_communication_trials/cci_dlpfc_s36b_cellphonedb_full4_summary_20260605.v1.json"),
)


def build_cci_target_comparison(
    root: Path,
    *,
    summary_paths: tuple[Path, ...] | list[Path] = DEFAULT_SUMMARY_PATHS,
) -> dict[str, Any]:
    root = Path(root)
    rows: list[dict[str, Any]] = []
    slice_rows: list[dict[str, Any]] = []

    for relative in summary_paths:
        path = relative if Path(relative).is_absolute() else root / relative
        if not path.exists():
            continue
        payload = _read_json(path)
        row = _tool_row(root, path, payload)
        rows.append(row)
        slice_rows.extend(_slice_rows(row, payload))

    rows = sorted(rows, key=lambda row: (-float(row["avg_f1"]), row["tool"]))
    beating_count = sum(1 for row in rows if row["beats_dataset_level_target"])
    status = "claim_ready_target_met" if rows and beating_count == len(rows) else "claim_ready_below_paper_targets"
    if not rows:
        status = "missing_claim_ready_target_summaries"

    return {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "root": root.as_posix(),
        "summary": {
            "dataset_scope": "DLPFC_S36B",
            "claim_ready_tool_count": len(rows),
            "tools_beating_dataset_target_count": beating_count,
            "tools_below_dataset_target_count": len(rows) - beating_count,
            "best_tool_by_avg_f1": rows[0]["tool"] if rows else None,
            "best_avg_f1": rows[0]["avg_f1"] if rows else None,
        },
        "rows": rows,
        "slice_rows": slice_rows,
        "warnings": [
            "This summary only compares retained claim-gated DLPFC_S36B SpaCCI/CellPhoneDB artifacts against paper target rows.",
            "Do not generalize these values to CellNEST, COMMOT, CellChat, SpatialDM, LR coexpression, or Core8 bridge smoke.",
            "CellPhoneDB_v3 uses an explicit alias-aware score row because native pathway labels differ from KEGG truth descriptions; no fuzzy matching is used.",
        ],
    }


def write_cci_target_comparison(
    root: Path,
    *,
    out_json: Path | None = None,
    out_md: Path | None = None,
) -> dict[str, Any]:
    payload = build_cci_target_comparison(root)
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    if out_md is not None:
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(render_cci_target_comparison_markdown(payload), encoding="utf-8")
    return payload


def render_cci_target_comparison_markdown(payload: dict[str, Any]) -> str:
    summary = payload.get("summary") or {}
    lines = [
        "# CCI Target Comparison",
        "",
        f"- schema: `{payload['schema_version']}`",
        f"- status: `{payload['status']}`",
        f"- dataset scope: `{summary.get('dataset_scope')}`",
        f"- claim-ready tools compared: `{summary.get('claim_ready_tool_count')}`",
        f"- tools beating dataset target: `{summary.get('tools_beating_dataset_target_count')}`",
        f"- tools below paper target: `{summary.get('tools_below_dataset_target_count')}`",
        "",
        "## Dataset-Level Rows",
        "",
        "| tool | score mode | target | Avg F1 | gap | target met | source |",
        "|---|---|---:|---:|---:|---|---|",
    ]
    for row in payload.get("rows", []):
        lines.append(
            "| {tool} | {score_mode} | {dataset_level_target_avg_f1:.6f} | {avg_f1:.6f} | {avg_f1_gap:.6f} | {beats_dataset_level_target} | `{source_summary}` |".format(
                **row
            )
        )

    if payload.get("slice_rows"):
        lines.extend(
            [
                "",
                "## Slice Rows",
                "",
                "| tool | slice | target | F1 | gap | target met |",
                "|---|---|---:|---:|---:|---|",
            ]
        )
        for row in payload["slice_rows"]:
            lines.append(
                "| {tool} | {dataset_id} | {target_f1:.6f} | {f1:.6f} | {target_f1_gap:.6f} | {beats_target} |".format(
                    **row
                )
            )

    if payload.get("warnings"):
        lines.extend(["", "## Warnings", ""])
        for warning in payload["warnings"]:
            lines.append(f"- {warning}")
    return "\n".join(lines) + "\n"


def _tool_row(root: Path, path: Path, payload: dict[str, Any]) -> dict[str, Any]:
    tool = str(payload.get("tool") or path.stem)
    aggregate = payload.get("aggregate_scores") or {}
    target = payload.get("dataset_level_target") or {}
    if tool == "CellPhoneDB_v3":
        score_mode = "unified_alias_aware"
        avg_f1 = float(aggregate.get("unified_alias_aware_avg_f1") or 0.0)
        avg_gap = float(aggregate.get("unified_alias_aware_avg_f1_gap") or 0.0)
        beats = bool(aggregate.get("unified_alias_aware_beats_dataset_level_target"))
        strict_avg = _optional_float(aggregate.get("strict_native_pathway_text_avg_f1"))
    else:
        score_mode = "paper_aligned_native"
        avg_f1 = float(aggregate.get("avg_f1") or 0.0)
        avg_gap = float(aggregate.get("avg_f1_gap") or 0.0)
        beats = bool(aggregate.get("beats_dataset_level_target"))
        strict_avg = None

    return {
        "tool": tool,
        "dataset_scope": str(payload.get("dataset_scope") or "DLPFC_S36B"),
        "score_mode": score_mode,
        "claim_ready": str(payload.get("status") or "").startswith("claim_ready"),
        "target_id": target.get("target_id"),
        "dataset_level_target_avg_f1": float(target.get("target_value") or aggregate.get("dataset_level_target_avg_f1") or 0.0),
        "avg_f1": avg_f1,
        "avg_f1_gap": avg_gap,
        "beats_dataset_level_target": beats,
        "n_slices": int(aggregate.get("n_slices") or len(payload.get("slices") or [])),
        "slice_targets_met_count": int(aggregate.get("slice_targets_met_count") or 0),
        "slice_targets_missed_count": int(aggregate.get("slice_targets_missed_count") or 0),
        "strict_native_pathway_text_avg_f1": strict_avg,
        "source_summary": _relative_to_root(root, path),
    }


def _slice_rows(tool_row: dict[str, Any], payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for item in payload.get("slices") or []:
        if tool_row["tool"] == "CellPhoneDB_v3":
            score = item.get("unified_alias_aware_score") or {}
            strict = item.get("strict_native_pathway_text_score") or {}
        else:
            score = item.get("score") or {}
            strict = {}
        target = item.get("target") or {}
        rows.append(
            {
                "tool": tool_row["tool"],
                "dataset_scope": tool_row["dataset_scope"],
                "dataset_id": str(item.get("dataset_id") or ""),
                "score_mode": tool_row["score_mode"],
                "claim_ready": tool_row["claim_ready"],
                "target_f1": float(target.get("target_value") or 0.0),
                "f1": float(score.get("f1") or 0.0),
                "target_f1_gap": float(score.get("target_f1_gap") or 0.0),
                "beats_target": bool(score.get("beats_target")),
                "strict_native_pathway_text_f1": _optional_float(strict.get("f1")),
            }
        )
    return rows


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


def _relative_to_root(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))
