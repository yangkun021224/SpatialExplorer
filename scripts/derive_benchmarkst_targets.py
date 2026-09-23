#!/usr/bin/env python
"""从 BenchmarkST 原始 ARI 结果重新推导逐片基线目标，并与现有目标表核对。

为什么不直接用 data/targets/sdd/sdd_target_to_beat.csv：
该表的中间汇总 docs/validation_audits/hu2024_ari_leaderboard.csv **本地不存在**，
只剩下 BenchmarkST 仓库里的原始 ari_results/*.txt。核对发现该表在 mHypothalamus
的 4 片上**漏选了 stagate_aris**，导致目标值偏低（最多低 0.178）——
偏低的基线会让我们的结果显得更好，必须纠正。

规则（与该表自身一致）：
  · 每个方法文件对每个数据集有 20 次重复；方法得分 = 20 次的均值
  · 该片的目标 = 全部方法文件中的最大者（即"逐片最佳"）
注意 ari_results 下同一方法有两套文件（如 STAGATE.txt 与 stagate_aris.txt，
数值相差可达 18 倍），本脚本两套都计入，与目标表的既有做法一致。
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ARI_DIR = ROOT / ("data/benchmarks/benchmarkst/code/BenchmarkST/BenchmarkST-main/ari_results")
TARGETS = ROOT / "data/targets/sdd/sdd_target_to_beat.csv"

SETS = {
    "Her2ST": ["Her2tumorA1", "Her2tumorB1", "Her2tumorC1", "Her2tumorD1",
               "Her2tumorE1", "Her2tumorF1", "Her2tumorG2", "Her2tumorH1"],
    "mHypothalamus": ["mHypothalamus-0.04", "mHypothalamus-0.09", "mHypothalamus-0.14",
                      "mHypothalamus-0.19", "mHypothalamus-0.24"],
    "mPFC": ["mPFC20180417_BZ5_control", "mPFC20180419_BZ9_control",
             "mPFC20180424_BZ14_control"],
}


def scan() -> dict[str, dict[str, tuple[float, int]]]:
    """dataset -> {method_file: (20 次重复均值, 重复数)}"""
    out: dict[str, dict[str, tuple[float, int]]] = {}
    for f in sorted(ARI_DIR.glob("*.txt")):
        for line in f.read_text().splitlines():
            parts = line.split()
            if len(parts) < 2:
                continue
            try:
                vals = [float(x) for x in parts[1:]]
            except ValueError:
                continue
            if vals:
                out.setdefault(parts[0], {})[f.stem] = (float(np.mean(vals)), len(vals))
    return out


def csv_targets() -> dict[str, tuple[float, str]]:
    if not TARGETS.is_file():
        return {}
    return {r["dataset_id"]: (float(r["target_value"]), r["best_method"])
            for r in csv.DictReader(TARGETS.open(encoding="utf-8"))
            if r["comparison_status"] == "ari_only_target"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path, default=ROOT / "outputs/benchmarkst16_targets.json")
    args = ap.parse_args()

    data, csvt = scan(), csv_targets()
    print(f"原始文件 {len(list(ARI_DIR.glob('*.txt')))} 个，覆盖 {len(data)} 个数据集\n")

    out, mismatches = {}, []
    for name, ids in SETS.items():
        print(f"【{name}】")
        print(f"  {'切片':<26}{'目标(重算)':>11}{'最佳方法':<16}{'方法数':>6}{'重复':>5}  {'目标表':>9}  核对")
        vals = []
        for d in ids:
            ms = data.get(d, {})
            if not ms:
                print(f"  {d:<26}  原始文件中没有该数据集")
                continue
            bm = max(ms, key=lambda m: ms[m][0])
            bv, nrep = ms[bm]
            cv, cm = csvt.get(d, (float("nan"), "—"))
            ok = abs(bv - cv) < 5e-4
            if not ok:
                mismatches.append((d, cv, cm, bv, bm))
            vals.append(bv)
            out[d] = {"set": name, "target_ari": round(bv, 6), "best_method_file": bm,
                      "n_methods": len(ms), "n_replicates": nrep,
                      "csv_target": cv, "csv_method": cm, "agrees_with_csv": ok}
            print(f"  {d:<26}{bv:>11.4f}{bm[:14]:<16}{len(ms):>6}{nrep:>5}  {cv:>9.4f}  "
                  f"{'一致' if ok else '✗ 表偏低'}")
        if vals:
            print(f"  {'该组均值':<26}{np.mean(vals):>11.4f}\n")

    allv = [v["target_ari"] for v in out.values()]
    print(f"16 片总均值（重算） {np.mean(allv):.4f}   区间 {min(allv):.4f}–{max(allv):.4f}")
    if mismatches:
        print(f"\n与目标表不符 {len(mismatches)} 片（表偏低，会让我们显得更好）：")
        for d, cv, cm, bv, bm in mismatches:
            print(f"  {d:<26}表 {cv:.4f}({cm}) → 实际 {bv:.4f}({bm})  差 {bv-cv:+.4f}")

    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nwritten: {args.json.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
