#!/usr/bin/env python
"""Build a feedback report comparing LLM selection to real post-run winners."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.llm_selection_feedback_report import (
    write_llm_selection_feedback_report,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LLM = (
    ROOT
    / "outputs/agent_runtime_representative_top4_20260611/inputs/"
    "representative_top4_llm_selection_evidence.v1.json"
)
DEFAULT_POSTRUN = (
    ROOT
    / "outputs/agent_runtime_representative_top4_20260611/postrun/"
    "agent_runtime_postrun_execution.v1.json"
)
DEFAULT_OUT = (
    ROOT
    / "outputs/agent_runtime_representative_top4_20260611/postrun/"
    "representative_top4_llm_selection_feedback_report.v1.json"
)


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--llm-selection-evidence", type=Path, default=DEFAULT_LLM)
    parser.add_argument("--postrun-execution", type=Path, default=DEFAULT_POSTRUN)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    llm_path = _resolve(args.llm_selection_evidence)
    postrun_path = _resolve(args.postrun_execution)
    out = _resolve(args.out)
    payload = write_llm_selection_feedback_report(
        llm_selection_evidence=json.loads(llm_path.read_text(encoding="utf-8")),
        postrun_execution=json.loads(postrun_path.read_text(encoding="utf-8")),
        out=out,
    )
    print(f"wrote {out}")
    print(
        "top1_hit={hit}/{tasks} topn_coverage={coverage}/{tasks}".format(
            hit=payload["top1_hit_count"],
            coverage=payload["topn_coverage_count"],
            tasks=payload["task_count"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
