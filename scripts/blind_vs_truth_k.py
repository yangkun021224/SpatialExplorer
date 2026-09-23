#!/usr/bin/env python3
"""12 片逐片对比：盲态 K vs 标注给 K。

两个口径只差一处——K 的来源。工具池、选工具、重启、打分全部相同，
所以逐片差值就是"把最后一处标注依赖去掉"的净代价。

均值会被单片极端值主导，因此同时报中位数与胜/平/负计数。
不做任何剔除：12 片全部计入每一个统计量。

    python scripts/blind_vs_truth_k.py
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
M, B = ROOT/"outputs/tool_dataset_matrix", ROOT/"outputs/blind_k_dlpfc12"
POOL = ("graphst", "stagate")
SL = [f"dlpfc151{s}_visium" for s in
      ["507","508","509","510","669","670","671","672","673","674","675","676"]]


def pick(root: Path, d: str, reps):
    per = {}
    for t in POOL:
        for r in reps:
            f = root/d/t/f"rep{r}"/"cell.json"
            if not f.is_file(): continue
            c = json.loads(f.read_text())
            if c.get("status") == "ok":
                per.setdefault(r, {})[t] = (c["delivered_pas"], c["delivered"]["ari"],
                                            c["n_clusters_target"])
    rows = [(min(POOL, key=lambda t: v[t][0]), v) for v in per.values() if set(v) == set(POOL)]
    if not rows: return None, None, None
    t0, v0 = rows[0]
    return (float(np.mean([v[t][1] for t, v in rows])),
            sorted({t for t, _ in rows}), v0[t0][2])


def main() -> int:
    print("DLPFC-12 逐片对比：盲态 K（不读标注） vs 标注给 K")
    print("两口径仅 K 的来源不同；工具池 / 选工具 / 重启 / 打分完全相同\n")
    print(f"{'切片':<12}{'真值K':>6}{'K̂':>4}{'|误差|':>7}"
          f"{'标注给K':>10}{'盲态K':>9}{'差值':>10}{'结果':>7}{'选中':>9}")
    print("-"*76)
    rows = []
    for d in SL:
        a_t, tools_t, k_t = pick(M, d, range(3))
        a_b, tools_b, k_b = pick(B, d, range(1))
        if a_t is None or a_b is None:
            print(f"{d[5:11]:<12}  缺数据"); continue
        diff = a_b - a_t
        mark = "持平" if abs(diff) < 1e-9 else ("盲态更好" if diff > 0 else "盲态更差")
        rows.append(dict(s=d[5:11], kt=k_t, kh=k_b, err=abs(k_b-k_t),
                         at=a_t, ab=a_b, diff=diff, tool="/".join(tools_b)))
        print(f"{d[5:11]:<12}{k_t:>6}{k_b:>4}{abs(k_b-k_t):>7}"
              f"{a_t:>10.4f}{a_b:>9.4f}{diff:>+10.4f}{mark:>9}{'/'.join(tools_b):>9}")
    print("-"*76)
    dt = np.array([r["diff"] for r in rows])
    at = np.array([r["at"] for r in rows]); ab = np.array([r["ab"] for r in rows])
    print(f"{'均值':<12}{'':>6}{'':>4}{'':>7}{at.mean():>10.4f}{ab.mean():>9.4f}{dt.mean():>+10.4f}")
    print(f"{'中位数':<12}{'':>6}{'':>4}{'':>7}{np.median(at):>10.4f}"
          f"{np.median(ab):>9.4f}{np.median(dt):>+10.4f}")
    print(f"{'最坏单片':<12}{'':>6}{'':>4}{'':>7}{at.min():>10.4f}{ab.min():>9.4f}")

    win = sum(1 for x in dt if x > 1e-9); tie = sum(1 for x in dt if abs(x) < 1e-9)
    lose = len(dt) - win - tie
    print(f"\n胜 / 平 / 负 = {win} / {tie} / {lose}   （盲态相对标注给 K）")
    print(f"差值中位数 {np.median(dt):+.4f}，均值 {dt.mean():+.4f}"
          f" —— 均值被单片主导，两者都报")

    worst = min(rows, key=lambda r: r["diff"])
    print(f"单片最大损失：{worst['s']}  {worst['diff']:+.4f}"
          f"（占总差距 {abs(worst['diff'])/len(dt)/abs(dt.mean())*100:.0f}%）")

    print(f"\n按 |K̂ − 真值K| 分组（无剔除，12 片全计入）：")
    print(f"{'误差':>6}{'片数':>6}{'平均差值':>11}{'中位差值':>11}   切片")
    for e in sorted({r["err"] for r in rows}):
        g = [r for r in rows if r["err"] == e]
        v = np.array([r["diff"] for r in g])
        print(f"{e:>6}{len(g):>6}{v.mean():>+11.4f}{np.median(v):>+11.4f}   "
              f"{' '.join(r['s'] for r in g)}")

    out = B/"BLIND_VS_TRUTH_K.json"
    out.write_text(json.dumps({
        "per_slice": rows,
        "mean": {"truth_k": float(at.mean()), "blind_k": float(ab.mean()),
                 "diff": float(dt.mean())},
        "median": {"truth_k": float(np.median(at)), "blind_k": float(np.median(ab)),
                   "diff": float(np.median(dt))},
        "worst_slice": {"truth_k": float(at.min()), "blind_k": float(ab.min())},
        "win_tie_loss": [win, tie, lose],
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nwritten: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
