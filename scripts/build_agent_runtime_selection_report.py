#!/usr/bin/env python
"""Build a no-execution Agent runtime tool selection report."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.selection_policy import (
    SELECTION_MODE_RETAINED_STATIC,
    build_selection_report,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "docs/leaderboard10_20260609/leaderboard10_manifest.v1.json"
DEFAULT_OUT = ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_report.v1.json"
DEFAULT_HYBRID_POLICY_SPEC = (
    ROOT
    / "docs/leaderboard10_20260609/agent_runtime_selection_hybrid_policy_spec.v1.json"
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
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--top-n", type=int, default=4)
    parser.add_argument("--hybrid-policy-spec", type=Path, default=DEFAULT_HYBRID_POLICY_SPEC)
    parser.add_argument(
        "--selector-mode",
        choices=[SELECTION_MODE_RETAINED_STATIC],
        default=SELECTION_MODE_RETAINED_STATIC,
        help="Currently only the retained static selector can rebuild the report.",
    )
    args = parser.parse_args()

    manifest_path = _resolve(args.manifest)
    out = _resolve(args.out)
    hybrid_policy_spec_path = _resolve(args.hybrid_policy_spec)
    hybrid_policy_spec = None
    hybrid_policy_spec_source = ""
    if hybrid_policy_spec_path.exists():
        hybrid_policy_spec = json.loads(hybrid_policy_spec_path.read_text(encoding="utf-8"))
        hybrid_policy_spec_source = _relative_path(hybrid_policy_spec_path)

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    report = build_selection_report(
        data.get("leaderboards", []) or [],
        top_n=args.top_n,
        root=ROOT,
        hybrid_policy_spec=hybrid_policy_spec,
        hybrid_policy_spec_source=hybrid_policy_spec_source,
        requested_selector_mode=args.selector_mode,
    )
    payload = report.to_dict()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out}")
    print(
        "tasks={tasks} selector_mode={selector_mode} executes_tools={executes} "
        "would_execute={would}".format(
            tasks=payload["task_count"],
            selector_mode=payload["selector_mode"],
            executes=payload["executes_tools"],
            would=payload["would_execute"],
        )
    )
    print("status_counts=" + json.dumps(payload["status_counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
