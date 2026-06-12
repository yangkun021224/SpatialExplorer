#!/usr/bin/env python
"""Build a candidate-level representative top-N run status report."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.representative_topn_status_report import (
    build_representative_topn_status_report,
    render_representative_topn_status_report_markdown,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE = ROOT / "outputs/agent_runtime_representative_top4_20260611"
DEFAULT_POSTRUN_EXECUTION = DEFAULT_BASE / "postrun/agent_runtime_postrun_execution.v1.json"
DEFAULT_OUT_JSON = DEFAULT_BASE / "postrun/representative_topn_status_report.v1.json"
DEFAULT_OUT_MD = DEFAULT_BASE / "postrun/REPRESENTATIVE_TOPN_STATUS_REPORT.md"


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--postrun-execution", type=Path, default=DEFAULT_POSTRUN_EXECUTION)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()

    payload = build_representative_topn_status_report(
        postrun_execution=_load_json(args.postrun_execution),
    )
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text(
        render_representative_topn_status_report_markdown(payload),
        encoding="utf-8",
    )
    print(f"wrote {args.out_json}")
    print(f"wrote {args.out_md}")
    print(
        "tasks={ready}/{tasks} candidates_ranked={ranked}/{candidates} blocked={blocked}".format(
            ready=payload["task_claim_ready_count"],
            tasks=payload["task_count"],
            ranked=payload["candidate_ranked_count"],
            candidates=payload["candidate_count"],
            blocked=payload["candidate_blocked_count"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
