#!/usr/bin/env python3
"""Audit Planner-facing contract parsing for representative tool reports."""
from __future__ import annotations

from pathlib import Path
import os
import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MPLBACKEND", "Agg")

from spatial_explorer.tool_registry import ToolSelectionContract


REPORTS = {
    "sdmbench_09_151673": ROOT / "docs/tool_strategy/tool_selection_report_dry_run_real_sdmbench_09_151673.json",
    "benchmarkst_mvc": ROOT / "docs/tool_strategy/tool_selection_report_dry_run_real_benchmarkst_mvc.json",
    "istbench_starmap": ROOT / "docs/tool_strategy/tool_selection_report_dry_run_real_istbench_starmap.json",
    "benchmarkst_mhypo_0_04": ROOT / "docs/tool_strategy/tool_selection_report_dry_run_real_benchmarkst_mhypo_0_04.json",
}
DEFAULT_OUT = ROOT / "docs/tool_strategy/TOOL_SELECTION_CONTRACT_AUDIT_20260602.md"


def render_contract_audit() -> str:
    lines = [
        "# Tool Selection Contract Audit",
        "",
        "Updated: 2026-06-02",
        "",
        "This audit verifies that real DataProfiler-backed `tool_selection_report` JSON artifacts can be parsed into a small Planner-facing contract. It does not execute tools and does not alter runtime Planner behavior.",
        "",
        "| dataset | SDD top1 | SDD top3 | scout-like recommendations |",
        "|---|---|---|---:|",
    ]
    summaries = []
    for dataset, path in REPORTS.items():
        contract = ToolSelectionContract.from_path(path)
        top3 = contract.top_tool_ids("spatial_domain_detection", limit=3)
        recs = contract.to_scout_recommendations()
        lines.append(
            f"| `{dataset}` | `{top3[0]}` | `{' ; '.join(top3)}` | {len(recs.get('spatial_domain_detection', []))} |"
        )
        summaries.append(contract.summary_for_planner(max_candidates=3))
    lines.extend(
        [
            "",
            "## Planner Summary Preview",
            "",
            "```text",
            "\n\n".join(summaries),
            "```",
            "",
            "## Interpretation",
            "",
            "- The contract layer accepts the current dry-run schema version only: `tool_selection_report.dry_run.v1`.",
            "- It exposes top tool IDs and scout-like recommendation dictionaries, but still requires an explicit Planner integration step before runtime use.",
            "- Blocked or review-only function reports are not exported as automatic recommendations.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    DEFAULT_OUT.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_OUT.write_text(render_contract_audit(), encoding="utf-8")
    print(f"wrote {DEFAULT_OUT}")


if __name__ == "__main__":
    main()
