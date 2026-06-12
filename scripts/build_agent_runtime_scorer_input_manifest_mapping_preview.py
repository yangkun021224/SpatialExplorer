#!/usr/bin/env python
"""Build a no-execution preview of scorer input manifest mappings."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.scorer_input_manifest_mapping_preview import (
    build_scorer_input_manifest_mapping_preview,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_EXECUTION = DEFAULT_DIR / "agent_runtime_execution_manifest.v1.json"
DEFAULT_RESOLUTION = DEFAULT_DIR / "agent_runtime_scorer_input_resolution_audit.v1.json"
DEFAULT_OUT = DEFAULT_DIR / "agent_runtime_scorer_input_manifest_mapping_preview.v1.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--scorer-input-resolution-audit", type=Path, default=DEFAULT_RESOLUTION)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    preview = build_scorer_input_manifest_mapping_preview(
        execution_manifest=json.loads(args.execution_manifest.read_text(encoding="utf-8")),
        scorer_input_resolution_audit=json.loads(
            args.scorer_input_resolution_audit.read_text(encoding="utf-8")
        ),
        source_paths={
            "execution_manifest": args.execution_manifest.as_posix(),
            "scorer_input_resolution_audit": args.scorer_input_resolution_audit.as_posix(),
        },
    )
    payload = preview.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "preview_status={status} commands={commands} proposed={proposed} "
        "already_mapped={already} blocked={blocked} scope_warnings={warnings} "
        "executes_tools={executes} would_score={would_score}".format(
            status=payload["preview_status"],
            commands=payload["command_count"],
            proposed=payload["proposed_mapping_count"],
            already=payload["already_mapped_count"],
            blocked=payload["blocked_mapping_count"],
            warnings=payload["scope_warning_count"],
            executes=payload["executes_tools"],
            would_score=payload["would_score"],
        )
    )
    print("status_counts=" + json.dumps(payload["status_counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
