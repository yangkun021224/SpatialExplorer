#!/usr/bin/env python3
"""Score the fully blind DLPFC-12 run against the truth-K reproduction.

Protocol and the four things forbidden after seeing these numbers:
docs/tier2/prereg/blind_k_dlpfc12.md

Both numbers are printed side by side, each labelled with where its K came
from. Neither replaces the other.

    python scripts/blind_k_report.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
BLIND = ROOT / "outputs/blind_k_dlpfc12"
MATRIX = ROOT / "outputs/tool_dataset_matrix"
POOL = ("graphst", "stagate")

TRACE_ST = {
    "dlpfc151507_visium": 0.492, "dlpfc151508_visium": 0.497,
    "dlpfc151509_visium": 0.510, "dlpfc151510_visium": 0.481,
    "dlpfc151669_visium": 0.683, "dlpfc151670_visium": 0.591,
    "dlpfc151671_visium": 0.643, "dlpfc151672_visium": 0.671,
    "dlpfc151673_visium": 0.633, "dlpfc151674_visium": 0.602,
    "dlpfc151675_visium": 0.600, "dlpfc151676_visium": 0.573,
}


def pick(root: Path, dataset: str, reps: range):
    """min-PAS across the pool, per rep; returns (mean ARI, tools, n_reps)."""
    per = {}
    for t in POOL:
        for rep in reps:
            f = root / dataset / t / f"rep{rep}" / "cell.json"
            if not f.is_file():
                continue
            c = json.loads(f.read_text())
            if c.get("status") != "ok" or not isinstance(c.get("delivered"), dict):
                continue
            per.setdefault(rep, {})[t] = (c["delivered_pas"], c["delivered"]["ari"],
                                          c["n_clusters_target"])
    rows = [(min(POOL, key=lambda t: v[t][0]), v) for v in per.values()
            if set(v) == set(POOL)]
    if not rows:
        return None, None, 0, None
    aris = [v[t][1] for t, v in rows]
    ks = {v[t][2] for t, v in rows}
    return (float(np.mean(aris)), "/".join(sorted({t for t, _ in rows})),
            len(rows), sorted(ks))


def main() -> int:
    proto = BLIND / "PROTOCOL.json"
    if not proto.is_file():
        print("blind-K run has not started (no PROTOCOL.json)")
        return 2
    khat = json.loads(proto.read_text())["k_hat"]

    print("DLPFC-12：盲态 K（gap statistic，不读标签） vs 真值 K")
    print("预注册 docs/tier2/prereg/blind_k_dlpfc12.md —— 判准写在数字之前")
    print()
    print(f"{'切片':<22}{'真值K':>6}{'K̂':>5}{'TRACE-ST':>10}"
          f"{'真值K复现':>10}{'盲态K':>9}{'盲态-真值':>11}{'选中':>9}")
    print("-" * 84)
    b_all, g_all, t_all, kt_all, kh_all, incomplete = [], [], [], [], [], []
    for d in sorted(TRACE_ST):
        g_ari, g_tool, g_n, g_k = pick(MATRIX, d, range(3))
        b_ari, b_tool, b_n, b_k = pick(BLIND, d, range(1))
        kt = g_k[0] if g_k else None
        kh = khat.get(d)
        if b_ari is None:
            incomplete.append(d)
            print(f"{d:<22}{str(kt):>6}{str(kh):>5}{TRACE_ST[d]:>10.3f}"
                  f"{g_ari:>10.4f}{'待跑':>9}")
            continue
        b_all.append(b_ari); g_all.append(g_ari); t_all.append(TRACE_ST[d])
        kt_all.append(kt); kh_all.append(kh)
        print(f"{d:<22}{kt:>6}{kh:>5}{TRACE_ST[d]:>10.3f}{g_ari:>10.4f}"
              f"{b_ari:>9.4f}{b_ari-g_ari:>+11.4f}{b_tool:>9}")
    print("-" * 84)
    if incomplete:
        print(f"\n尚未跑完 {len(incomplete)} 片 —— 这不是裁决："
              f"{[d[5:11] for d in incomplete]}")
    if not b_all:
        return 0

    n = len(b_all)
    print(f"\n{'口径':<34}{'K 来源':<22}{'DLPFC-12 均值':>14}")
    print("-" * 72)
    print(f"{'TRACE-ST run19':<34}{'真值':<22}{np.mean(t_all):>14.4f}")
    print(f"{'本仓库复现':<34}{'真值':<22}{np.mean(g_all):>14.4f}")
    print(f"{'本仓库盲态':<34}{'gap statistic（不读标签）':<22}{np.mean(b_all):>14.4f}")
    print(f"\n盲态 − 真值K = {np.mean(b_all)-np.mean(g_all):+.4f}"
          f"   （在 {n}/12 片上）")

    exact = sum(1 for a, b in zip(kt_all, kh_all) if a == b)
    mae = float(np.mean([abs(a - b) for a, b in zip(kt_all, kh_all)]))
    print(f"K̂ 完全命中 {exact}/{n}，平均绝对误差 {mae:.2f}；"
          f"真值K {sorted(set(kt_all))}，K̂ {sorted(set(kh_all))}")

    worse = sum(1 for a, b in zip(b_all, g_all) if a < b)
    print(f"逐片：盲态更差 {worse}/{n}，更好 {n-worse-sum(1 for a,b in zip(b_all,g_all) if a==b)}/{n}")

    out = BLIND / "BLIND_K_REPORT.json"
    out.write_text(json.dumps({
        "prereg": "docs/tier2/prereg/blind_k_dlpfc12.md",
        "n_slices_scored": n, "incomplete": incomplete,
        "mean": {"trace_st_truth_k": float(np.mean(t_all)),
                 "ours_truth_k": float(np.mean(g_all)),
                 "ours_blind_k": float(np.mean(b_all))},
        "blind_minus_truth": float(np.mean(b_all) - np.mean(g_all)),
        "k_hat_exact": exact, "k_hat_mae": mae,
        "per_slice": {d: {"k_true": kt, "k_hat": kh}
                      for d, kt, kh in zip(sorted(TRACE_ST), kt_all, kh_all)},
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nwritten: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
