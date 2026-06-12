#!/usr/bin/env python
"""Apply LLM ranking evidence to a no-execution runtime manifest."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.llm_ranking_overlay import apply_llm_ranking_overlay


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE = ROOT / "outputs/agent_runtime_representative_top4_20260611"
DEFAULT_EXECUTION = DEFAULT_BASE / "inputs/representative_top4_execution_manifest.v1.json"
DEFAULT_LLM = DEFAULT_BASE / "inputs/representative_top4_llm_selection_evidence.v1.json"
DEFAULT_OVERLAY_DIR = DEFAULT_BASE / "inputs_llm_overlay"
DEFAULT_OUTPUT_ROOT = (
    "outputs/agent_runtime_representative_top4_20260611/llm_overlay_candidate_outputs"
)


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--llm-selection-evidence", type=Path, default=DEFAULT_LLM)
    parser.add_argument("--output-root", default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument(
        "--out-manifest",
        type=Path,
        default=DEFAULT_OVERLAY_DIR / "representative_top4_llm_overlay_execution_manifest.v1.json",
    )
    parser.add_argument(
        "--out-scoring-gate",
        type=Path,
        default=DEFAULT_OVERLAY_DIR / "representative_top4_llm_overlay_scoring_arbitration_gate.v1.json",
    )
    parser.add_argument(
        "--out-report",
        type=Path,
        default=DEFAULT_OVERLAY_DIR / "representative_top4_llm_ranking_overlay_report.v1.json",
    )
    args = parser.parse_args()

    execution_path = _resolve(args.execution_manifest)
    llm_path = _resolve(args.llm_selection_evidence)
    out_manifest = _resolve(args.out_manifest)
    out_scoring = _resolve(args.out_scoring_gate)
    out_report = _resolve(args.out_report)
    payload = apply_llm_ranking_overlay(
        execution_manifest=json.loads(execution_path.read_text(encoding="utf-8")),
        llm_selection_evidence=json.loads(llm_path.read_text(encoding="utf-8")),
        output_root=args.output_root,
        source_execution_path=execution_path,
    )
    _write_json(out_manifest, payload["execution_manifest"])
    _write_json(out_scoring, payload["scoring_gate"])
    report = {
        key: value
        for key, value in payload.items()
        if key not in {"execution_manifest", "scoring_gate"}
    }
    _write_json(out_report, report)
    print(f"wrote {out_manifest}")
    print(f"wrote {out_scoring}")
    print(f"wrote {out_report}")
    print(
        "reordered={reordered}/{tasks} dropped_candidates={dropped}".format(
            reordered=payload["reordered_task_count"],
            tasks=payload["task_count"],
            dropped=payload["dropped_candidate_count"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
