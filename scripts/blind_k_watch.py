#!/usr/bin/env python
"""跑批期间的实时诊断：判断这轮测量是否有效，是否该继续。

只读 outputs/blind_k_cross_platform/per_dataset/*.json，不碰实验本身。
判停准则见 docs/tier2/prereg/blind_k_cross_platform.md 修订 3.3——
本脚本只做汇总，不做裁决，也不看 K̂ 与真值 K 的关系去决定停不停。
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PER = ROOT / "outputs/blind_k_cross_platform/per_dataset"
TOTAL = 39


def load() -> list[dict]:
    out = []
    for f in sorted(PER.glob("*.json")):
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except Exception:
            pass
    return out


def main() -> int:
    rows = load()
    ok = [r for r in rows if r.get("status") == "ok"]
    print(f"进度 {len(rows)}/{TOTAL}（有效 {len(ok)}）")
    if not ok:
        print("尚无有效结果。")
        return 0

    # ---- P1：k_hat 是估计值，还是撞上限的兜底？ ----
    fired = [r for r in ok if r.get("rule_fired") is True]
    notfired = [r for r in ok if r.get("rule_fired") is False]
    unknown = [r for r in ok if r.get("rule_fired") is None]
    p1 = len(notfired) / len(ok)
    print(f"\n[P1] 判据触发 {len(fired)} / 未触发(兜底) {len(notfired)} / 未检 {len(unknown)}"
          f"   兜底占比 {p1:.0%}  {'⚠ 触发暂停' if p1 >= 0.5 else '正常'}")
    if notfired:
        print("     兜底的片:", [r["key"] for r in notfired][:6])

    # ---- 搜索上限是否被放宽 ----
    widened = [r for r in ok if (r.get("search_range") or [0, 20])[1] > 20]
    print(f"[--] 搜索上限被放宽(>20)的片: {len(widened)}/{len(ok)}"
          + (f"  最大到 {max((r['search_range'][1] for r in widened), default=0)}" if widened else ""))

    # ---- P2：k_hat 与区域级标注是否可比 ----
    # 早先这里查的是 resolution_context["comparable"]，但该字段不存在——
    # 真实字段是 resolution / measured_ratio_band / note，于是 `is False` 永不成立，
    # P2 整条是死代码，报"正常"是假的。改为按 resolution == "cellular" 判定：
    # 该分辨率下 k_hat 数的是细胞类型尺度的分群，与区域级标注不同尺度。
    incomp = [r for r in ok
              if isinstance(r.get("resolution_context"), dict)
              and r["resolution_context"].get("resolution") == "cellular"]
    rc_seen = [r for r in ok if isinstance(r.get("resolution_context"), dict)]
    p2 = len(incomp) / len(ok)
    print(f"[P2] 判定不可比 {len(incomp)} / 有该字段 {len(rc_seen)}"
          f"   占比 {p2:.0%}  {'⚠ 触发暂停' if p2 >= 0.5 else '正常'}")

    # ---- P3：与零模型是否有实质差异 ----
    inadm = [r for r in ok
             if isinstance(r.get("admissibility"), dict)
             and r["admissibility"].get("admissible") is False]
    adm_seen = [r for r in ok if isinstance(r.get("admissibility"), dict)]
    p3 = len(inadm) / len(ok)
    print(f"[P3] 零模型对照不合格 {len(inadm)} / 有该字段 {len(adm_seen)}"
          f"   占比 {p3:.0%}  {'⚠ 触发暂停' if p3 >= 0.5 else '正常'}")

    # ---- 观测（仅报告，不参与判停）----
    c = Counter(r["direction"] for r in ok)
    print(f"\n观测（不参与判停）: 命中 {c['命中']} / 低估 {c['低估']} / 高估 {c['高估']}")
    g = defaultdict(list)
    for r in ok:
        g[r["platform"]].append(r)
    for p, rs in sorted(g.items()):
        cc = Counter(x["direction"] for x in rs)
        mae = sum(abs(x["diff"]) for x in rs) / len(rs)
        nf = sum(1 for x in rs if x.get("rule_fired") is False)
        print(f"  {p:<12}n={len(rs):<3}命中{cc['命中']:<3}低估{cc['低估']:<3}高估{cc['高估']:<3}"
              f"MAE {mae:5.2f}  兜底 {nf}")

    verdict = ("⚠ 已触发判停条件，按修订 3.3：本轮无效，修完重跑全部 39 片"
               if (p1 >= 0.5 or p2 >= 0.5 or p3 >= 0.5)
               else "诊断正常 → 继续跑完 39 片，按 X1/X2/X3 裁决")
    print(f"\n{verdict}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
