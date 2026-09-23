#!/usr/bin/env python
"""Build a strict no-execution integrity audit for the selected 10 leaderboards."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard10_integrity_audit import (
    build_leaderboard10_integrity_audit,
    render_leaderboard10_integrity_audit_markdown,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_MANIFEST = DEFAULT_DIR / "leaderboard10_manifest.v1.json"
DEFAULT_EXECUTION_MANIFEST = DEFAULT_DIR / "agent_runtime_execution_manifest.v1.json"
DEFAULT_ZIP_AUDIT_ROOT = ROOT / "data/derived/_audits/deconvolution_zip_audit_20260610"
DEFAULT_STDECONV_BENCHMARK_MAIN_ZIP_AUDIT = (
    ROOT
    / "data/derived/_audits/stdeconv_benchmark_main_zip_audit_20260610/"
    "stdeconv_benchmark_main_zip_audit.v1.json"
)
DEFAULT_OUT_JSON = DEFAULT_DIR / "agent_runtime_leaderboard10_integrity_audit.v1.json"
DEFAULT_OUT_MD = DEFAULT_DIR / "AGENT_RUNTIME_LEADERBOARD10_INTEGRITY_AUDIT.md"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION_MANIFEST)
    parser.add_argument("--deconvolution-zip-audit-root", type=Path, default=DEFAULT_ZIP_AUDIT_ROOT)
    parser.add_argument(
        "--stdeconv-benchmark-main-zip-audit",
        type=Path,
        default=DEFAULT_STDECONV_BENCHMARK_MAIN_ZIP_AUDIT,
    )
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()

    payload = build_leaderboard10_integrity_audit(
        manifest=_load(args.manifest),
        execution_manifest=_load(args.execution_manifest),
        repo_root=args.repo_root,
        deconvolution_zip_audit_root=args.deconvolution_zip_audit_root,
        stdeconv_benchmark_main_zip_audit_path=args.stdeconv_benchmark_main_zip_audit,
    )
    markdown = render_leaderboard10_integrity_audit_markdown(payload)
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
        "status={status} formal_run_completed={completed}/{total} "
        "paper_target_verified={paper}/{total} planned={planned} blocked={blocked}".format(
            status=payload["overall_status"],
            completed=payload["formal_run_completed_count"],
            total=payload["leaderboard_count"],
            paper=payload["paper_target_verified_count"],
            planned=payload["planned_leaderboard_count"],
            blocked=payload["blocked_leaderboard_count"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
