#!/usr/bin/env python3
"""Build Core8 result arbitration from a completed Core8 result contract."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "src" / "spatial_explorer" / "result_arbitration.py"


def _load_arbitration_module():
    spec = importlib.util.spec_from_file_location("spatial_explorer_result_arbitration", MODULE_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load result arbitration module from {MODULE_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("contract_path", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    arbitration_module = _load_arbitration_module()
    report = arbitration_module.arbitrate_core8_result_contract(args.contract_path)
    out = args.out or args.contract_path.parent / "core8_result_arbitration.v1.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(out)
    print(f"selected={report['selected_count']} blocked={report['blocked_count']}")


if __name__ == "__main__":
    main()
