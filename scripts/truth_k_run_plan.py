#!/usr/bin/env python
"""真值 K 口径跑批的清单与成本估算（只读，不执行任何分析）。

判定"可跑"= run_agent.DATASETS 里的路径能解析到磁盘 且 真值列存在且类数 ≥2。
路径解析与注册表、core5 共用 spatial_explorer.unpacked_paths.resolve_unpacked，
避免检查器比流水线宽松（见 memory: probe-must-use-the-real-call-path）。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from spatial_explorer.unpacked_paths import resolve_unpacked  # noqa: E402

PATH_KEYS = ("h5ad_path", "data_path", "current_data_path", "combined_h5ad_path")


def datasets() -> dict:
    spec = importlib.util.spec_from_file_location("ra", ROOT / "run_agent.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["ra"] = m
    try:
        spec.loader.exec_module(m)
    except SystemExit:
        pass
    return m.DATASETS


def resolve(spec: dict):
    for k in PATH_KEYS:
        v = spec.get(k)
        if not v:
            continue
        p = resolve_unpacked(v)
        if p.exists():
            return p
    return None


def truth_k(path: Path, col: str | None):
    """真值类数。只读 obs，backed 模式。"""
    import anndata as ad

    if path.is_dir():
        return None, "目录型（需专用 loader）"
    try:
        a = ad.read_h5ad(path, backed="r")
    except Exception as e:
        return None, f"打不开: {type(e).__name__}"
    try:
        if not col or col not in a.obs.columns:
            return None, f"无真值列 {col!r}"
        s = a.obs[col]
        k = int(s[s.notna() & (s.astype(str) != "nan")].nunique())
        return (k, "ok") if k >= 2 else (k, f"真值只有 {k} 类")
    finally:
        try:
            a.file.close()
        except Exception:
            pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--done-dir", action="append", default=[],
                    help="已完成运行的输出目录，用于标记 skip（可多次）")
    ap.add_argument("--json", type=Path, default=ROOT / "outputs/truth_k_run_plan.json")
    args = ap.parse_args()

    done = set()
    for d in args.done_dir:
        p = ROOT / d
        if p.is_dir():
            done |= {f.stem for f in p.glob("*.DONE")}
            done |= {f.name for f in p.iterdir() if f.is_dir()}

    import anndata as ad  # noqa: F401  (确保依赖在，早失败)

    rows, skipped = [], []
    for key, spec in sorted(datasets().items()):
        path = resolve(spec)
        if path is None:
            skipped.append({"key": key, "why": "路径不存在"})
            continue
        k, why = truth_k(path, spec.get("ground_truth_col"))
        if k is None or why != "ok":
            skipped.append({"key": key, "why": why})
            continue
        import anndata as _ad
        a = _ad.read_h5ad(path, backed="r")
        n_obs = int(a.n_obs)
        a.file.close()
        rows.append({
            "key": key, "platform": spec.get("platform") or "?",
            "tissue": spec.get("tissue_type") or "?",
            "benchmark": spec.get("benchmark") or "-",
            "truth_col": spec.get("ground_truth_col"), "k_true": k,
            "n_obs": n_obs, "path": str(path.relative_to(ROOT)),
            "done": key in done,
        })

    todo = [r for r in rows if not r["done"]]
    print(f"可跑 {len(rows)} 个（其中已完成 {len(rows)-len(todo)}，待跑 {len(todo)}）")
    print(f"不可跑 {len(skipped)} 个\n")
    print("按平台:", dict(Counter(r["platform"] for r in rows)))
    print("按组织:", dict(Counter(r["tissue"] for r in rows)))
    print("真值K 分布:", dict(sorted(Counter(r["k_true"] for r in rows).items())))
    print(f"\n待跑总细胞数 {sum(r['n_obs'] for r in todo):,}")
    print("\n不可跑的原因:", dict(Counter(s["why"] for s in skipped)))

    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps({"runnable": rows, "skipped": skipped},
                                    indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nwritten: {args.json.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
