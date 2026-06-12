#!/usr/bin/env python
"""Build a report comparing real Agent metrics with paper-best targets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.paper_target_gap_report import (
    write_paper_target_gap_report,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE = ROOT / "outputs/agent_runtime_representative_top4_20260611"
DEFAULT_EXECUTION = DEFAULT_BASE / "inputs/representative_top4_execution_manifest.v1.json"
DEFAULT_POSTRUN = DEFAULT_BASE / "postrun/agent_runtime_postrun_execution.v1.json"
DEFAULT_OUT_JSON = DEFAULT_BASE / "postrun/representative_top4_paper_target_gap_report.v1.json"
DEFAULT_OUT_MD = DEFAULT_BASE / "postrun/REPRESENTATIVE_TOP4_PAPER_TARGET_GAP_REPORT.md"


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--postrun-execution", type=Path, default=DEFAULT_POSTRUN)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()

    execution_path = _resolve(args.execution_manifest)
    postrun_path = _resolve(args.postrun_execution)
    out_json = _resolve(args.out_json)
    out_md = _resolve(args.out_md)
    payload = write_paper_target_gap_report(
        execution_manifest=json.loads(execution_path.read_text(encoding="utf-8")),
        postrun_execution=json.loads(postrun_path.read_text(encoding="utf-8")),
        out_json=out_json,
        out_md=out_md,
    )
    print(f"wrote {out_json}")
    print(f"wrote {out_md}")
    print(
        "targets={beaten}/{total} beaten missing={missing}".format(
            beaten=payload["beaten_target_count"],
            total=payload["target_count"],
            missing=payload["missing_agent_metric_target_count"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
