#!/usr/bin/env python3
"""Build a Core8 result contract from an existing combined bridge smoke directory."""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "src" / "spatial_explorer" / "core8_result_contract.py"


def _load_contract_module():
    spec = importlib.util.spec_from_file_location("spatial_explorer_core8_result_contract", MODULE_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load Core8 result contract module from {MODULE_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    contract_module = _load_contract_module()
    contract = contract_module.build_core8_result_contract(args.source_dir)
    out = args.out or args.source_dir / "core8_result_contract.v1.json"
    contract.write_json(out)
    print(out)
    print(f"status={contract.status} results={len(contract.results)}")


if __name__ == "__main__":
    main()
