#!/usr/bin/env python3
"""Summarize a Core8 result contract into report-ready JSON and Markdown."""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "src" / "spatial_explorer" / "core8_evidence_summary.py"


def _load_summary_module():
    spec = importlib.util.spec_from_file_location("spatial_explorer_core8_evidence_summary", MODULE_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load Core8 evidence summary module from {MODULE_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("contract_path", type=Path)
    parser.add_argument("--out-json", type=Path, default=None)
    parser.add_argument("--out-md", type=Path, default=None)
    args = parser.parse_args()

    summary_module = _load_summary_module()
    summary = summary_module.write_core8_evidence_summary(
        args.contract_path,
        out_json=args.out_json,
        out_md=args.out_md,
    )
    if args.out_json is not None:
        print(args.out_json)
    if args.out_md is not None:
        print(args.out_md)
    print(f"status={summary['contract_status']} functions={summary['result_count']}")


if __name__ == "__main__":
    main()
