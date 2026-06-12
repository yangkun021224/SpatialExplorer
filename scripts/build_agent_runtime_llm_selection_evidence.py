#!/usr/bin/env python
"""Build redacted LLM tool-selection evidence for representative leaderboards."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from spatial_explorer.agent_runtime.llm_selection_evidence import (
    build_llm_selection_evidence,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EXECUTION = (
    ROOT
    / "outputs/agent_runtime_representative_top4_20260611/inputs/"
    "representative_top4_execution_manifest.v1.json"
)
DEFAULT_OUT = (
    ROOT
    / "outputs/agent_runtime_representative_top4_20260611/inputs/"
    "representative_top4_llm_selection_evidence.v1.json"
)


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--model", default=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6"))
    parser.add_argument("--max-workers", type=int, default=5)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    execution_path = _resolve(args.execution_manifest)
    out = _resolve(args.out)
    payload = build_llm_selection_evidence(
        execution_manifest=json.loads(execution_path.read_text(encoding="utf-8")),
        model=args.model,
        dry_run=args.dry_run,
        max_workers=args.max_workers,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote llm selection evidence {out}")
    print(
        "tasks={tasks} dry_run={dry_run} status_counts={counts}".format(
            tasks=payload["task_count"],
            dry_run=payload["dry_run"],
            counts=json.dumps(payload["status_counts"], sort_keys=True),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
