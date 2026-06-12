#!/usr/bin/env python
"""Build a no-execution handoff for real Agent leaderboard run readiness."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.real_run_readiness_handoff import (
    build_real_run_readiness_handoff,
    render_real_run_readiness_handoff_markdown,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_OUT_JSON = DEFAULT_DIR / "agent_runtime_real_run_readiness_handoff.v1.json"
DEFAULT_OUT_MD = DEFAULT_DIR / "AGENT_RUNTIME_REAL_RUN_READINESS_HANDOFF.md"


REQUIRED_ARTIFACTS = {
    "manifest": "leaderboard10_manifest.v1.json",
    "selection_report": "agent_runtime_selection_report.v1.json",
    "readiness_report": "agent_runtime_readiness_report.v1.json",
    "execution_manifest": "agent_runtime_execution_manifest.v1.json",
    "scoring_gate": "agent_runtime_scoring_arbitration_gate.v1.json",
    "scorer_preflight": "agent_runtime_scorer_preflight.v1.json",
    "scorer_input_audit": "agent_runtime_scorer_input_audit.v1.json",
    "scorer_input_resolution_audit": "agent_runtime_scorer_input_resolution_audit.v1.json",
    "scorer_input_mapping_gate": "agent_runtime_scorer_input_mapping_gate.v1.json",
    "consistency_audit": "agent_runtime_consistency_audit.v1.json",
    "artifact_dependency_audit": "agent_runtime_artifact_dependency_audit.v1.json",
    "preflight_gate": "agent_runtime_real_run_preflight_gate.v1.json",
    "partial_run_readiness": "agent_runtime_partial_run_readiness.v1.json",
    "partial_run_command_audit": "agent_runtime_partial_run_command_audit.v1.json",
    "cci_scope_resolution_audit": "agent_runtime_cci_scope_resolution_audit.v1.json",
}


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_artifacts(root_dir: Path) -> dict[str, dict]:
    return {
        key: _load_json(root_dir / filename)
        for key, filename in REQUIRED_ARTIFACTS.items()
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root-dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()

    payload = build_real_run_readiness_handoff(**_load_artifacts(args.root_dir))
    markdown = render_real_run_readiness_handoff_markdown(payload)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text(markdown, encoding="utf-8")
    print(f"wrote {args.out_json}")
    print(f"wrote {args.out_md}")
    print(
        "planned={planned} blocked={blocked} commands={commands} "
        "explicit_scorer_inputs={scorer_inputs}/{scorer_total} "
        "real_run_allowed={allowed}".format(
            planned=payload["planned_task_count"],
            blocked=payload["blocked_task_count"],
            commands=payload["planned_command_count"],
            scorer_inputs=payload["explicit_scorer_input_count"],
            scorer_total=payload["scorer_input_command_count"],
            allowed=payload["real_run_allowed"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
