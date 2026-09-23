#!/usr/bin/env python3
"""Build a bounded platform-aware SVG tool selection policy."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import mean
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FULL50_SPARKX_MORAN = (
    ROOT
    / "outputs"
    / "overnight_core8_20260604_2224"
    / "svg_full50_sparkx_moran_100"
    / "svg_trial_result.v1.json"
)
DEFAULT_FULL50_SPANVE = (
    ROOT
    / "outputs"
    / "overnight_core8_20260604_2224"
    / "svg_full50_spanve_100"
    / "svg_trial_result.v1.json"
)
DEFAULT_FULL49_NNSVG = (
    ROOT
    / "outputs"
    / "overnight_core8_20260604_2224"
    / "svg_full49_nnsvg_100"
    / "svg_trial_result.v1.json"
)
DEFAULT_SELECTION_EVIDENCE = (
    ROOT
    / "data"
    / "derived"
    / "_audits"
    / "svg_selection_evidence_20260603"
    / "svg_selection_evidence.v1.json"
)
DEFAULT_STEREO_100 = (
    ROOT
    / "data"
    / "derived"
    / "_audits"
    / "svg_stereo_seq_control_evidence_20260604"
    / "svg_stereo_seq_control_evidence.v1.json"
)
DEFAULT_STEREO_300 = (
    ROOT
    / "outputs"
    / "overnight_core8_20260604_2224"
    / "svg_stereo_seq_all5_four_tool_300"
    / "svg_stereo_seq_all5_four_tool_300_summary.v1.json"
)
DEFAULT_SPATIALDE_PARTIAL = (
    ROOT
    / "outputs"
    / "overnight_core8_20260604_2224"
    / "svg_spatialde_visium5_100_20260605"
    / "svg_spatialde_visium5_partial_summary.v1.json"
)
DEFAULT_OUT_JSON = (
    ROOT
    / "data"
    / "derived"
    / "_audits"
    / "svg_platform_policy_20260605"
    / "svg_platform_policy.v1.json"
)
DEFAULT_DOC_OUT = ROOT / "docs" / "SVG_PLATFORM_AWARE_POLICY_20260605.md"


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _mean(values: list[Any]) -> float | None:
    numeric = [float(value) for value in values if value is not None]
    return mean(numeric) if numeric else None


def _trial_method_summary(path: Path) -> dict[str, dict[str, Any]]:
    payload = _load_json(path)
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in payload.get("method_results", []):
        grouped.setdefault(str(row.get("method")), []).append(row)

    summaries: dict[str, dict[str, Any]] = {}
    for method, rows in sorted(grouped.items()):
        completed = [
            row
            for row in rows
            if row.get("status", "completed") == "completed" and row.get("aupr") is not None
        ]
        summaries[method] = {
            "n_completed": len(completed),
            "n_results": len(rows),
            "n_failed": len(rows) - len(completed),
            "dataset_count": len({str(row.get("dataset")) for row in rows if row.get("dataset")}),
            "mean_aupr": _mean([row.get("aupr") for row in completed]),
            "mean_kendall": _mean([row.get("kendall") for row in completed]),
            "mean_joined_rows": _mean([row.get("n_joined_rows") for row in completed]),
            "source": _rel(path),
        }
    return summaries


def _source_status(path: Path) -> dict[str, Any]:
    return {
        "path": _rel(path),
        "exists": path.exists(),
    }


def _safe_methods_from_selection(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    payload = _load_json(path)
    return dict(payload.get("methods", {}))


def _stereo_100_summary(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    payload = _load_json(path)
    return {
        "source": _rel(path),
        "scope": payload.get("evidence_scope"),
        "summary": payload.get("summary", {}),
        "by_method": payload.get("by_method", {}),
        "by_dataset_best": payload.get("by_dataset_best", {}),
    }


def _stereo_300_summary(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    payload = _load_json(path)
    return {
        "source": _rel(path),
        "scope": payload.get("scope"),
        "max_genes": payload.get("max_genes"),
        "completed_count": payload.get("completed_count"),
        "run_count": payload.get("run_count"),
        "by_method": {str(row["method"]): row for row in payload.get("tool_summary", [])},
        "policy_note": payload.get("policy_note"),
    }


def _spatialde_summary(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    payload = _load_json(path)
    return {
        "source": _rel(path),
        "tool": payload.get("tool", "spatialde"),
        "evidence_level": payload.get("evidence_level"),
        "completed_count": payload.get("completed_count"),
        "dataset_count_requested": payload.get("dataset_count_requested"),
        "aborted_or_failed_count": payload.get("aborted_or_failed_count"),
        "mean_aupr_completed": payload.get("mean_aupr_completed"),
        "mean_kendall_completed": payload.get("mean_kendall_completed"),
        "limitation_note": payload.get("limitation_note"),
    }


def _tool_order(primary: str, rest: list[str]) -> list[str]:
    order = [primary]
    for tool in rest:
        if tool not in order:
            order.append(tool)
    return order


def recommend_svg_tool_order(
    *,
    platform: str | None = None,
    objective: str | None = None,
    execution_budget: str = "standard",
) -> list[str]:
    """Return the conservative SVG adapter order encoded by this policy."""
    platform_norm = (platform or "").strip().lower().replace("-", "_")
    objective_norm = (objective or "").strip().lower().replace("-", "_")
    budget_norm = execution_budget.strip().lower().replace("-", "_")

    rank_sensitive = any(token in objective_norm for token in ("kendall", "rank", "stability"))
    broad_sensitive = any(token in objective_norm for token in ("aupr", "auprc", "broad", "recall"))
    is_stereo = "stereo" in platform_norm

    if is_stereo and rank_sensitive:
        return _tool_order("moran_i", ["sparkx", "nnsvg", "spanve", "spatialde"])
    if broad_sensitive:
        return _tool_order("sparkx", ["moran_i", "nnsvg", "spanve", "spatialde"])
    if budget_norm in {"smoke", "small", "fast"}:
        return _tool_order("moran_i", ["sparkx", "spanve", "nnsvg", "spatialde"])
    return _tool_order("sparkx", ["moran_i", "spanve", "nnsvg", "spatialde"])


def build_svg_platform_policy(
    *,
    full50_sparkx_moran: Path = DEFAULT_FULL50_SPARKX_MORAN,
    full50_spanve: Path = DEFAULT_FULL50_SPANVE,
    full49_nnsvg: Path = DEFAULT_FULL49_NNSVG,
    selection_evidence: Path = DEFAULT_SELECTION_EVIDENCE,
    stereo_100: Path = DEFAULT_STEREO_100,
    stereo_300: Path = DEFAULT_STEREO_300,
    spatialde_partial: Path = DEFAULT_SPATIALDE_PARTIAL,
) -> dict[str, Any]:
    full_scope = {}
    for source in [full50_sparkx_moran, full50_spanve, full49_nnsvg]:
        if source.exists():
            full_scope.update(_trial_method_summary(source))

    selected_five = _safe_methods_from_selection(selection_evidence)
    stereo_100_payload = _stereo_100_summary(stereo_100)
    stereo_300_payload = _stereo_300_summary(stereo_300)
    spatialde_payload = _spatialde_summary(spatialde_partial)

    broad_default_order = recommend_svg_tool_order(objective="broad_auprc")
    stereo_kendall_order = recommend_svg_tool_order(platform="stereo_seq", objective="kendall_rank_stability")
    smoke_order = recommend_svg_tool_order(execution_budget="small")

    return {
        "schema_version": "svg_platform_policy.v1",
        "created_date": "2026-06-05",
        "evidence_level": "bounded_platform_aware_tool_selection_policy",
        "function": "spatial_variable_genes",
        "not_full_paper_leaderboard": True,
        "claim_boundary": (
            "This policy selects connected SVG adapters from bounded contract evidence. "
            "It is not a full 14-method or full paper leaderboard claim."
        ),
        "source_status": {
            "full50_sparkx_moran": _source_status(full50_sparkx_moran),
            "full50_spanve": _source_status(full50_spanve),
            "full49_nnsvg": _source_status(full49_nnsvg),
            "selected_five": _source_status(selection_evidence),
            "stereo_seq_100": _source_status(stereo_100),
            "stereo_seq_300": _source_status(stereo_300),
            "spatialde_partial": _source_status(spatialde_partial),
        },
        "evidence_summary": {
            "full_scope_100_gene": full_scope,
            "selected_five": selected_five,
            "stereo_seq_100_gene_controls": stereo_100_payload,
            "stereo_seq_300_gene_controls": stereo_300_payload,
            "spatialde_partial": spatialde_payload,
        },
        "policy": {
            "default_broad_discovery": {
                "primary_tool": broad_default_order[0],
                "tool_order": broad_default_order,
                "rationale": [
                    "SPARK-X has the strongest bounded full-scope mean auPRC among connected SVG adapters.",
                    "SPARK-X completed the 50/50 bounded 100-gene SVG run and remains strongest on selected-five evidence.",
                ],
            },
            "stereo_seq_rank_stability": {
                "primary_tool": stereo_kendall_order[0],
                "tool_order": stereo_kendall_order,
                "rationale": [
                    "MoranI has the strongest bounded mean Kendall on stereo-seq controls at max_genes=100.",
                    "MoranI remains strongest by bounded mean Kendall on all five stereo-seq controls at max_genes=300.",
                    "Use this route when the planning/reporting objective emphasizes Kendall, rank stability, or ordered SVG recovery on stereo-seq.",
                ],
            },
            "small_or_smoke_budget": {
                "primary_tool": smoke_order[0],
                "tool_order": smoke_order,
                "rationale": [
                    "MoranI is the fastest connected SVG adapter and is suitable for smoke/bridge validation.",
                    "This is an engineering-route policy, not the highest bounded auPRC policy.",
                ],
            },
            "secondary_controls": {
                "tools": ["spanve", "nnsvg"],
                "rationale": [
                    "Spanve and nnSVG have completed bounded full-scope control runs and are useful as corroborating SVG adapters.",
                    "They are not current primary defaults because their bounded full-scope means are below SPARK-X, and stereo-seq Kendall is below MoranI.",
                ],
            },
            "manual_review_or_low_budget_only": {
                "tools": ["spatialde"],
                "rationale": [
                    "SpatialDE is connected and contract-visible but only has bounded partial evidence with a high-CPU/scalability limitation signal.",
                    "Use SpatialDE for small-input checks or explicit legacy-method audits, not as an automatic broad default.",
                ],
            },
        },
        "recommendation_matrix": [
            {
                "platform_scope": "any",
                "objective": "broad_discovery_or_auprc",
                "execution_budget": "standard_or_large",
                "primary_tool": broad_default_order[0],
                "tool_order": broad_default_order,
            },
            {
                "platform_scope": "stereo_seq",
                "objective": "kendall_or_rank_stability",
                "execution_budget": "standard_or_large",
                "primary_tool": stereo_kendall_order[0],
                "tool_order": stereo_kendall_order,
            },
            {
                "platform_scope": "any",
                "objective": "bridge_smoke_or_fast_screen",
                "execution_budget": "small_or_smoke",
                "primary_tool": smoke_order[0],
                "tool_order": smoke_order,
            },
        ],
        "guardrails": [
            "Require spatial coordinates before running any SVG adapter.",
            "Keep SPARK-X and MoranI results metric-specific; do not collapse auPRC and Kendall into one global claim.",
            "Do not report SpatialDE as scalable full-scope evidence until a bounded batch completes without high-CPU aborts.",
            "Treat all max_genes=100/300 outputs as bounded adapter evidence, not paper-default performance.",
        ],
    }


def _fmt(value: Any) -> str:
    if value is None:
        return ""
    try:
        return f"{float(value):.6f}"
    except (TypeError, ValueError):
        return str(value)


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    full = payload["evidence_summary"]["full_scope_100_gene"]
    stereo_100 = payload["evidence_summary"]["stereo_seq_100_gene_controls"].get("by_method", {})
    stereo_300 = payload["evidence_summary"]["stereo_seq_300_gene_controls"].get("by_method", {})
    spatialde = payload["evidence_summary"]["spatialde_partial"]
    lines = [
        "# SVG Platform-Aware Policy",
        "",
        "Date: 2026-06-05",
        "",
        "## Scope",
        "",
        "This policy converts bounded SVG adapter evidence into a conservative tool-selection order for the Agent. It is not a full SVG paper leaderboard claim.",
        "",
        "## Policy",
        "",
        "| scenario | primary | order |",
        "|---|---|---|",
    ]
    for row in payload["recommendation_matrix"]:
        lines.append(
            f"| {row['platform_scope']} / {row['objective']} / {row['execution_budget']} | {row['primary_tool']} | {', '.join(row['tool_order'])} |"
        )
    lines.extend(
        [
            "",
            "## Full-Scope 100-Gene Evidence",
            "",
            "| tool | completed | mean auPRC | mean Kendall | source |",
            "|---|---:|---:|---:|---|",
        ]
    )
    for tool, row in sorted(full.items()):
        lines.append(
            f"| {tool} | {row['n_completed']}/{row['n_results']} | {_fmt(row['mean_aupr'])} | {_fmt(row['mean_kendall'])} | `{row['source']}` |"
        )
    lines.extend(
        [
            "",
            "## Stereo-Seq Controls",
            "",
            "### max_genes=100",
            "",
            "| tool | completed | mean auPRC | mean Kendall |",
            "|---|---:|---:|---:|",
        ]
    )
    for tool, row in sorted(stereo_100.items()):
        lines.append(
            f"| {tool} | {row['n_completed']}/{row['n_results']} | {_fmt(row['mean_aupr'])} | {_fmt(row['mean_kendall'])} |"
        )
    lines.extend(
        [
            "",
            "### max_genes=300",
            "",
            "| tool | completed | mean auPRC | mean Kendall |",
            "|---|---:|---:|---:|",
        ]
    )
    for tool, row in sorted(stereo_300.items()):
        lines.append(
            f"| {tool} | {row['completed']}/{row['attempted']} | {_fmt(row['mean_aupr'])} | {_fmt(row['mean_kendall'])} |"
        )
    lines.extend(
        [
            "",
            "## SpatialDE Limitation",
            "",
            f"- Completed: {spatialde.get('completed_count')}/{spatialde.get('dataset_count_requested')}",
            f"- Mean completed auPRC: {_fmt(spatialde.get('mean_aupr_completed'))}",
            f"- Mean completed Kendall: {_fmt(spatialde.get('mean_kendall_completed'))}",
            f"- Note: {spatialde.get('limitation_note') or ''}",
            "",
            "## Guardrails",
            "",
        ]
    )
    lines.extend(f"- {item}" for item in payload["guardrails"])
    lines.extend(
        [
            "",
            "## Output",
            "",
            f"- `{_rel(DEFAULT_OUT_JSON)}`",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_svg_platform_policy(
    payload: dict[str, Any],
    *,
    out_json: Path = DEFAULT_OUT_JSON,
    doc_out: Path | None = DEFAULT_DOC_OUT,
) -> tuple[Path, Path | None]:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    if doc_out is not None:
        _write_markdown(doc_out, payload)
    return out_json, doc_out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full50-sparkx-moran", type=Path, default=DEFAULT_FULL50_SPARKX_MORAN)
    parser.add_argument("--full50-spanve", type=Path, default=DEFAULT_FULL50_SPANVE)
    parser.add_argument("--full49-nnsvg", type=Path, default=DEFAULT_FULL49_NNSVG)
    parser.add_argument("--selection-evidence", type=Path, default=DEFAULT_SELECTION_EVIDENCE)
    parser.add_argument("--stereo-100", type=Path, default=DEFAULT_STEREO_100)
    parser.add_argument("--stereo-300", type=Path, default=DEFAULT_STEREO_300)
    parser.add_argument("--spatialde-partial", type=Path, default=DEFAULT_SPATIALDE_PARTIAL)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--doc-out", type=Path, default=DEFAULT_DOC_OUT)
    args = parser.parse_args()

    payload = build_svg_platform_policy(
        full50_sparkx_moran=args.full50_sparkx_moran,
        full50_spanve=args.full50_spanve,
        full49_nnsvg=args.full49_nnsvg,
        selection_evidence=args.selection_evidence,
        stereo_100=args.stereo_100,
        stereo_300=args.stereo_300,
        spatialde_partial=args.spatialde_partial,
    )
    out_json, doc_out = write_svg_platform_policy(payload, out_json=args.out_json, doc_out=args.doc_out)
    print(f"Wrote {_rel(out_json)}")
    if doc_out is not None:
        print(f"Wrote {_rel(doc_out)}")
    default = payload["policy"]["default_broad_discovery"]["primary_tool"]
    stereo = payload["policy"]["stereo_seq_rank_stability"]["primary_tool"]
    print(f"policy_default={default} stereo_rank_stability={stereo}")
    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
