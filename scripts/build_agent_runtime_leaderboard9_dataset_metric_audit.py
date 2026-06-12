#!/usr/bin/env python
"""Build a no-execution dataset/metric audit for the selected 9 leaderboards."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard9_dataset_metric_audit import (
    build_leaderboard9_dataset_metric_audit,
    render_leaderboard9_dataset_metric_audit_markdown,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_MANIFEST = DEFAULT_DIR / "leaderboard10_manifest.v1.json"
DEFAULT_EXECUTION_MANIFEST = DEFAULT_DIR / "agent_runtime_execution_manifest.v1.json"
DEFAULT_OUT_JSON = DEFAULT_DIR / "agent_runtime_leaderboard9_dataset_metric_audit.v1.json"
DEFAULT_OUT_MD = DEFAULT_DIR / "AGENT_RUNTIME_LEADERBOARD9_DATASET_METRIC_AUDIT.md"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION_MANIFEST)
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()

    payload = build_leaderboard9_dataset_metric_audit(
        manifest=_load(args.manifest),
        execution_manifest=_load(args.execution_manifest),
        repo_root=args.repo_root,
    )
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text(
        render_leaderboard9_dataset_metric_audit_markdown(payload),
        encoding="utf-8",
    )
    print(f"wrote {args.out_json}")
    print(f"wrote {args.out_md}")
    print(
        "status={status} leaderboards={count} excluded={excluded} errors={errors}".format(
            status=payload["audit_status"],
            count=payload["leaderboard_count"],
            excluded=len(payload["excluded_leaderboards"]),
            errors=json.dumps(payload["error_counts"], sort_keys=True),
        )
    )
    return 0 if payload["audit_status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
