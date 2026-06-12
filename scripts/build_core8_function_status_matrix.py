#!/usr/bin/env python3
"""Build the Core8 function-level smoke/benchmark/status matrix."""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "src" / "spatial_explorer" / "core8_function_status.py"


def _load_status_module():
    spec = importlib.util.spec_from_file_location("spatial_explorer_core8_function_status", MODULE_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load Core8 function status module from {MODULE_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--out-json", type=Path, default=None)
    parser.add_argument("--out-md", type=Path, default=None)
    args = parser.parse_args()

    status_module = _load_status_module()
    matrix = status_module.write_core8_function_status_matrix(
        args.root,
        out_json=args.out_json,
        out_md=args.out_md,
    )
    if args.out_json is not None:
        print(args.out_json)
    if args.out_md is not None:
        print(args.out_md)
    print(
        "functions={functions} smoke_passed={smoke} benchmark_ready={bench}".format(
            functions=matrix["summary"]["function_count"],
            smoke=matrix["summary"]["minimal_bridge_smoke_passed_count"],
            bench=matrix["summary"]["full_benchmark_ready_count"],
        )
    )


if __name__ == "__main__":
    main()
