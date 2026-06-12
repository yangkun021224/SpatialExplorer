#!/usr/bin/env python
"""Build a no-execution hybrid selection preview artifact."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.selection_hybrid_preview import (
    DEFAULT_DATA_FEATURE_RANK_WEIGHT,
    DEFAULT_STATIC_RANK_WEIGHT,
    build_selection_hybrid_preview,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SELECTION_REPORT = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_report.v1.json"
)
DEFAULT_SHADOW_RANKING = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_shadow_ranking.v1.json"
)
DEFAULT_HANDOFF_REVIEW = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_handoff_review.v1.json"
)
DEFAULT_OUT = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_hybrid_preview.v1.json"
)


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def _relative_path(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection-report", type=Path, default=DEFAULT_SELECTION_REPORT)
    parser.add_argument("--shadow-ranking", type=Path, default=DEFAULT_SHADOW_RANKING)
    parser.add_argument("--handoff-review", type=Path, default=DEFAULT_HANDOFF_REVIEW)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--static-rank-weight", type=float, default=DEFAULT_STATIC_RANK_WEIGHT)
    parser.add_argument(
        "--data-feature-rank-weight",
        type=float,
        default=DEFAULT_DATA_FEATURE_RANK_WEIGHT,
    )
    args = parser.parse_args()

    selection_path = _resolve(args.selection_report)
    shadow_path = _resolve(args.shadow_ranking)
    review_path = _resolve(args.handoff_review)
    out = _resolve(args.out)
    preview = build_selection_hybrid_preview(
        selection_report=json.loads(selection_path.read_text(encoding="utf-8")),
        shadow_ranking=json.loads(shadow_path.read_text(encoding="utf-8")),
        handoff_review=json.loads(review_path.read_text(encoding="utf-8")),
        selection_report_source=_relative_path(selection_path),
        shadow_ranking_source=_relative_path(shadow_path),
        handoff_review_source=_relative_path(review_path),
        static_rank_weight=args.static_rank_weight,
        data_feature_rank_weight=args.data_feature_rank_weight,
    )
    payload = preview.to_dict()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out}")
    print(
        "status={status} recommended_action={action} tasks={tasks} "
        "hybrid_order_changed={changed} data_feature_top_disagreements={disagree} "
        "executes_tools={executes} would_update_selection={would_update}".format(
            status=payload["preview_status"],
            action=payload["recommended_action"],
            tasks=payload["task_count"],
            changed=payload["hybrid_order_changed_count"],
            disagree=payload["data_feature_top_disagreement_count"],
            executes=payload["executes_tools"],
            would_update=payload["would_update_selection"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
