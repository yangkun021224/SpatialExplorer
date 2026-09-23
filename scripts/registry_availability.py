#!/usr/bin/env python3
"""四个基准注册表里，哪些数据集在本地真实可用。

存在的理由：注册表登记了 71 个数据集，但其中多数指向
`data/derived/unpacked_benchmarks/`——一个需要先解包才存在的位置
（`scripts/extract_benchmark_archives.py`）。"注册了"不等于"能跑"，
这个脚本把两者分开，避免又一次把"没解包"误判成"没有数据"。

    python scripts/registry_availability.py            # 汇总
    python scripts/registry_availability.py --missing  # 只列缺失的
"""
from __future__ import annotations

import argparse
import inspect
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

# 路径字段按优先级排列：先看解包后的正式位置，再看原始档案位置。
from spatial_explorer.unpacked_paths import resolve_unpacked

PATH_KEYS = ("data_path", "current_data_path", "h5ad_path",
             "combined_h5ad_path", "cache_h5ad_path", "source_archive_path")


def registries() -> dict:
    from spatial_explorer.istbench_registry import build_istbench_datasets
    from spatial_explorer.sdmbench_registry import build_sdmbench_datasets
    from spatial_explorer.benchmarkst_registry import build_benchmarkst_datasets
    from spatial_explorer.mender_registry import build_mender_validation_datasets
    from spatial_explorer.function_benchmark_registry import build_function_benchmark_datasets
    out = {}
    for name, fn in (("iSTBench", build_istbench_datasets),
                     ("SDMBench", build_sdmbench_datasets),
                     ("BenchmarkST", build_benchmarkst_datasets),
                     ("MENDER", build_mender_validation_datasets),
                     ("FunctionBenchmarks", build_function_benchmark_datasets)):
        out[name] = fn() if not inspect.signature(fn).parameters else fn(ROOT)
    return out


def resolve(p) -> Path | None:
    """把注册表路径解析到磁盘。与流水线共用 `resolve_unpacked`。

    注意：这里**必须**用注册表自己用的那个解析函数。检查器若自带一套
    更宽松的解析，就会把流水线其实打不开的数据集报成"可用"。
    """
    if not p:
        return None
    q = Path(p)
    if not q.is_absolute():
        q = ROOT / q
    return resolve_unpacked(q)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--missing", action="store_true", help="只列不可用的")
    args = ap.parse_args()

    rows = []
    for bench, d in registries().items():
        for key, meta in d.items():
            hit = None
            for pk in PATH_KEYS:
                q = resolve(meta.get(pk))
                if q and q.exists():
                    hit = pk
                    break
            rows.append(dict(bench=bench, key=key, ok=hit is not None, via=hit,
                             platform=meta.get("platform"),
                             tissue=meta.get("tissue_type"),
                             want=meta.get("data_path") or meta.get("h5ad_path")))

    ok = sum(r["ok"] for r in rows)
    print(f"{'基准':<14}{'可用':>6} / {'注册':>4}")
    print("-" * 28)
    for b in ("iSTBench", "SDMBench", "BenchmarkST", "MENDER"):
        sub = [r for r in rows if r["bench"] == b]
        print(f"{b:<14}{sum(r['ok'] for r in sub):>6} / {len(sub):>4}")
    print("-" * 28)
    print(f"{'合计':<13}{ok:>6} / {len(rows):>4}")

    if ok:
        print(f"\n平台覆盖: {dict(Counter(r['platform'] for r in rows if r['ok']))}")
        print(f"组织覆盖: {dict(Counter(r['tissue'] for r in rows if r['ok']))}")

    bad = [r for r in rows if not r["ok"]]
    if bad and (args.missing or len(bad) <= 20):
        print(f"\n不可用 {len(bad)} 个：")
        for r in bad:
            print(f"  {r['bench']:<13}{r['key']:<30}{str(r['want'])[:60]}")
    elif bad:
        print(f"\n不可用 {len(bad)} 个（--missing 查看明细）")

    out = ROOT / "outputs/registry_availability.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"available": ok, "registered": len(rows),
                               "rows": rows}, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    print(f"\nwritten: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
