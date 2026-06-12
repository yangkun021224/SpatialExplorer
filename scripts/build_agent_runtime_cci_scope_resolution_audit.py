#!/usr/bin/env python
"""Build a no-execution CCI DLPFC S36B scope-resolution audit."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.cci_scope_resolution_audit import (
    build_cci_scope_resolution_audit,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_LEADERBOARD_MANIFEST = DEFAULT_DIR / "leaderboard10_manifest.v1.json"
DEFAULT_EXECUTION = DEFAULT_DIR / "agent_runtime_execution_manifest.v1.json"
DEFAULT_PREPARED = DEFAULT_DIR / "agent_runtime_cci_prepared_h5ad_manifest.v1.json"
DEFAULT_MAPPING_PREVIEW = (
    DEFAULT_DIR / "agent_runtime_scorer_input_manifest_mapping_preview.v1.json"
)
DEFAULT_TARGET_CSV = (
    ROOT
    / "data/datasets/targets/cell_communication/cell_communication_target_to_beat.csv"
)
DEFAULT_CCI_DATA_DIR = ROOT / "data/datasets/Cell_Communication/data"
DEFAULT_OUT = DEFAULT_DIR / "agent_runtime_cci_scope_resolution_audit.v1.json"


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def _relative(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--leaderboard-manifest", type=Path, default=DEFAULT_LEADERBOARD_MANIFEST)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--prepared-h5ad-manifest", type=Path, default=DEFAULT_PREPARED)
    parser.add_argument("--mapping-preview", type=Path, default=DEFAULT_MAPPING_PREVIEW)
    parser.add_argument("--target-csv", type=Path, default=DEFAULT_TARGET_CSV)
    parser.add_argument("--cci-data-dir", type=Path, default=DEFAULT_CCI_DATA_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    leaderboard_manifest_path = _resolve(args.leaderboard_manifest)
    execution_path = _resolve(args.execution_manifest)
    prepared_path = _resolve(args.prepared_h5ad_manifest)
    mapping_preview_path = _resolve(args.mapping_preview)
    target_csv = _resolve(args.target_csv)
    cci_data_dir = _resolve(args.cci_data_dir)
    out = _resolve(args.out)
    audit = build_cci_scope_resolution_audit(
        leaderboard_manifest=json.loads(leaderboard_manifest_path.read_text(encoding="utf-8")),
        execution_manifest=json.loads(execution_path.read_text(encoding="utf-8")),
        prepared_h5ad_manifest=json.loads(prepared_path.read_text(encoding="utf-8")),
        mapping_preview=json.loads(mapping_preview_path.read_text(encoding="utf-8")),
        target_csv=target_csv,
        cci_data_dir=cci_data_dir,
        source_paths={
            "leaderboard_manifest": _relative(leaderboard_manifest_path),
            "execution_manifest": _relative(execution_path),
            "prepared_h5ad_manifest": _relative(prepared_path),
            "mapping_preview": _relative(mapping_preview_path),
            "target_csv": _relative(target_csv),
            "cci_data_dir": _relative(cci_data_dir),
        },
    )
    payload = audit.to_dict()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out}")
    print(
        "status={status} required={required} manifest={manifest} prepared={prepared} "
        "missing_manifest={missing_manifest} missing_prepared={missing_prepared} "
        "executes_tools={executes} would_update_manifest={would_update}".format(
            status=payload["audit_status"],
            required=",".join(payload["required_slice_ids"]),
            manifest=",".join(payload["manifest_slice_ids"]),
            prepared=",".join(payload["prepared_slice_ids"]),
            missing_manifest=",".join(payload["missing_manifest_slice_ids"]),
            missing_prepared=",".join(payload["missing_prepared_h5ad_slice_ids"]),
            executes=payload["executes_tools"],
            would_update=payload["would_update_manifest"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
