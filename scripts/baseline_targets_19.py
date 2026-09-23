#!/usr/bin/env python
"""19 个基线数据集要超过的基线指标：有哪些、是多少、能不能直接比。

只读 data/targets/*/*_target_to_beat.csv，不跑任何分析。
关键字段：
  comparison_status —— 该目标当前能否用于正面对比（表自身记录的，不是我判断的）
  evidence_tier     —— 数字的出处强度
两者都照原样报告，不做合并、不做"择优"。
"""

from __future__ import annotations

import csv
import glob
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# run20 的 19 个数据集
D19 = [
    "dlpfc151507_visium", "dlpfc151508_visium", "dlpfc151509_visium", "dlpfc151510_visium",
    "dlpfc151669_visium", "dlpfc151670_visium", "dlpfc151671_visium", "dlpfc151672_visium",
    "dlpfc151673_visium", "dlpfc151674_visium", "dlpfc151675_visium", "dlpfc151676_visium",
    "starmap_benchmarkst", "her2st_f1", "ipmn_hg1_cci", "mosta_e105_cci",
    "seqfish_plus_deconv", "celltype_merfish_retina", "celltype_merfish_hypothalamic",
]

# 能用于正面对比的状态（表自身的取值；其余状态一律列出但标注不可直接比）
DIRECT = {"ready", "ari_only_target", "headline_reference", "paper_table_mean_target"}


def load() -> list[dict]:
    rows = []
    for f in sorted(glob.glob(str(ROOT / "data/targets/*/*_target_to_beat.csv"))):
        rows += list(csv.DictReader(open(f, encoding="utf-8")))
    return rows


def main() -> int:
    rows = load()
    print(f"目标总数 {len(rows)} 条，覆盖 {len(set(r['function'] for r in rows))} 个功能\n")

    print("=" * 96)
    print("一、按功能：有多少条目标，其中多少条能直接用于正面对比")
    print("=" * 96)
    print(f"{'功能':<28}{'总数':>6}{'可直接比':>9}  {'主要状态（表自身标注）'}")
    for fn in sorted(set(r["function"] for r in rows)):
        sub = [r for r in rows if r["function"] == fn]
        direct = [r for r in sub if r["comparison_status"] in DIRECT]
        st = Counter(r["comparison_status"] for r in sub).most_common(2)
        print(f"{fn:<28}{len(sub):>6}{len(direct):>9}  {', '.join(f'{k}×{v}' for k, v in st)}")

    print()
    print("=" * 96)
    print("二、可直接对比的目标明细 —— 这些就是要超过的数字")
    print("=" * 96)
    direct = [r for r in rows if r["comparison_status"] in DIRECT]
    by_fn = defaultdict(list)
    for r in direct:
        by_fn[r["function"]].append(r)
    for fn in sorted(by_fn):
        print(f"\n【{fn}】")
        print(f"  {'数据集范围':<26}{'指标':<8}{'方向':<6}{'目标值':>10}  {'最佳方法':<26}{'来源'}")
        for r in sorted(by_fn[fn], key=lambda x: (x["dataset_id"], x["metric"])):
            try:
                tv = f"{float(r['target_value']):.4f}"
            except Exception:
                tv = r["target_value_text"] or r["target_value"]
            print(f"  {r['dataset_id'][:24]:<26}{r['metric']:<8}{r['direction']:<6}{tv:>10}  "
                  f"{r['best_method'][:24]:<26}{r['benchmark']}")

    print()
    print("=" * 96)
    print("三、不可直接对比的目标：原因分布 —— 不是没有基线，是还不能这样比")
    print("=" * 96)
    other = [r for r in rows if r["comparison_status"] not in DIRECT]
    for st, n in Counter(r["comparison_status"] for r in other).most_common():
        fns = sorted(set(r["function"] for r in other if r["comparison_status"] == st))
        print(f"  {st:<52}{n:>5} 条   {', '.join(fns)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
